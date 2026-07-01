"""
Utilitario de criptografia para senhas de credenciais.

Usa Fernet (symmetric encryption) do pacote cryptography.
A chave de criptografia e derivada de CREDENTIALS_ENCRYPT_KEY
via Argon2id KDF com resultado cacheado em memoria.

SEC-006: CHAVE DE CRIPTOGRAFIA SEPARADA

Security note:
    - Se CREDENTIALS_ENCRYPT_KEY for alterada, todas as senhas
      existentes se tornam indecifraveis.
    - Para rotacao segura, defina CREDENTIALS_ENCRYPT_KEY_PREVIOUS
      com a chave anterior — decrypt_password tenta ambas.
    - Fernet inclui HMAC, garantindo autenticacao do ciphertext.
"""

import argon2.low_level
from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib
import logging

logger = logging.getLogger(__name__)

_fernet_key_cache = None


def _derive_fernet_key(source_key: str) -> bytes:
    """Deriva uma chave Fernet de 32 bytes usando Argon2id.

    Resultado cacheado em memoria — roda uma vez por processo.

    Args:
        source_key (str): String de origem (ex: CREDENTIALS_ENCRYPT_KEY).

    Returns:
        bytes: Chave Fernet de 32 bytes codificada em base64 URL-safe.
    """
    global _fernet_key_cache
    if _fernet_key_cache is not None:
        return _fernet_key_cache

    salt = hashlib.sha256(settings.SECRET_KEY.encode()).digest()[:16]
    key = argon2.low_level.hash_secret_raw(
        secret=source_key.encode(),
        salt=salt,
        time_cost=4,
        memory_cost=262144,   # 256 MiB
        parallelism=1,
        hash_len=32,
        type=argon2.low_level.Type.ID
    )
    fernet_key = base64.urlsafe_b64encode(key)
    _fernet_key_cache = fernet_key
    return fernet_key


def _get_encryption_key():
    """Retorna a chave de criptografia de CREDENTIALS_ENCRYPT_KEY.

    CREDENTIALS_ENCRYPT_KEY e obrigatoria (sem fallback para SECRET_KEY)
    para evitar perda de dados ao rotacionar o SECRET_KEY.

    Returns:
        bytes: Chave Fernet derivada.

    Raises:
        ImproperlyConfigured: Se CREDENTIALS_ENCRYPT_KEY nao estiver definido.
    """
    enc_key = getattr(settings, 'CREDENTIALS_ENCRYPT_KEY', None)
    if not enc_key:
        from django.core.exceptions import ImproperlyConfigured
        raise ImproperlyConfigured(
            "CREDENTIALS_ENCRYPT_KEY nao definido. "
            "Defina CREDENTIALS_ENCRYPT_KEY no .env para proteger as senhas "
            "armazenadas. Gere uma chave com: "
            "python -c \"from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())\""
        )
    return _derive_fernet_key(enc_key)


def _get_previous_encryption_key():
    """Retorna a chave anterior (para decrypt durante rotacao).

    Returns:
        bytes | None: Chave Fernet derivada da chave anterior, ou None.
    """
    prev_key = getattr(settings, 'CREDENTIALS_ENCRYPT_KEY_PREVIOUS', None)
    if not prev_key:
        return None
    return _derive_fernet_key(prev_key)


def _get_fernet():
    """Cria uma instancia Fernet com a chave de criptografia atual.

    Returns:
        Fernet: Instancia pronta para encrypt/decrypt.
    """
    fernet_key = _get_encryption_key()
    return Fernet(fernet_key)


def encrypt_password(plain_password: str) -> str:
    """Criptografa uma senha em texto plano usando Fernet.

    Args:
        plain_password (str): Senha em texto plano.

    Returns:
        str: Senha criptografada em formato string.
    """
    f = _get_fernet()
    return f.encrypt(plain_password.encode()).decode()


def decrypt_password(encrypted_password: str) -> str:
    """Descriptografa uma senha previamente criptografada.

    Tenta a chave atual primeiro. Se falhar, tenta a chave anterior
    (CREDENTIALS_ENCRYPT_KEY_PREVIOUS) para suportar rotacao segura.

    Args:
        encrypted_password (str): Senha criptografada (formato string).

    Returns:
        str: Senha em texto plano.

    Raises:
        Exception: Se a descriptografia falhar com ambas as chaves.
    """
    f = _get_fernet()
    try:
        return f.decrypt(encrypted_password.encode()).decode()
    except Exception:
        prev_key = _get_previous_encryption_key()
        if prev_key:
            try:
                return Fernet(prev_key).decrypt(encrypted_password.encode()).decode()
            except Exception as e:
                logger.error(f"Falha ao descriptografar senha: {e}")
                raise
        raise
