"""
Utilitario de criptografia para senhas de credenciais.

Usa Fernet (symmetric encryption) do pacote cryptography.
A chave de criptografia e derivada de CREDENTIALS_ENCRYPT_KEY
(variavel de ambiente) ou SECRET_KEY como fallback.

SEC-006: CHAVE DE CRIPTOGRAFIA SEPARADA

Security note:
    - Se CREDENTIALS_ENCRYPT_KEY for alterada, todas as senhas
      existentes se tornam indecifraveis.
    - Nao ha mecanismo de rotacao de chave implementado.
    - Fernet inclui HMAC, garantindo autenticacao do ciphertext.
"""

from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib
import logging

logger = logging.getLogger(__name__)


def _derive_fernet_key(source_key: str) -> bytes:
    """Deriva uma chave Fernet de 32 bytes a partir de uma string de origem.

    Usa SHA-256 para converter qualquer string em exatamente 32 bytes,
    depois codifica em base64 URL-safe (formato exigido pelo Fernet).

    Args:
        source_key (str): String de origem (ex: CREDENTIALS_ENCRYPT_KEY).

    Returns:
        bytes: Chave Fernet de 32 bytes codificada em base64 URL-safe.
    """
    key = hashlib.sha256(source_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key)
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

    Args:
        encrypted_password (str): Senha criptografada (formato string).

    Returns:
        str: Senha em texto plano.

    Raises:
        Exception: Se a descriptografia falhar (chave invalida,
                   ciphertext corrompido, etc.). Loga o erro antes.
    """
    f = _get_fernet()
    try:
        return f.decrypt(encrypted_password.encode()).decode()
    except Exception as e:
        logger.error(f"Falha ao descriptografar senha: {e}")
        raise
