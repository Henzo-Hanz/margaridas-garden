"""
Utilitário de criptografia para senhas de credenciais.
Usa Fernet (symmetric encryption) do pacote cryptography.

SEC-006: CHAVE DE CRIPTOGRAFIA SEPARADA
"""

from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib
import logging

logger = logging.getLogger(__name__)

def _derive_fernet_key(source_key: str) -> bytes:
    """Deriva uma chave Fernet de 32 bytes a partir de uma string."""
    key = hashlib.sha256(source_key.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key)
    return fernet_key

def _get_encryption_key():
    """
    Retorna a chave de criptografia para senhas de credenciais.
    
    PRIORIDADE:
    1. CREDENTIALS_ENCRYPT_KEY (configurável em .env)
    2. SECRET_KEY (fallback para compatibilidade)
    """
    if hasattr(settings, 'CREDENTIALS_ENCRYPT_KEY') and settings.CREDENTIALS_ENCRYPT_KEY:
        return _derive_fernet_key(settings.CREDENTIALS_ENCRYPT_KEY)
    return _derive_fernet_key(settings.SECRET_KEY)

def _get_fernet():
    """Gera uma instância Fernet com a chave de criptografia atual."""
    fernet_key = _get_encryption_key()
    return Fernet(fernet_key)


def encrypt_password(plain_password: str) -> str:
    """Criptografa uma senha em texto plano."""
    f = _get_fernet()
    return f.encrypt(plain_password.encode()).decode()


def decrypt_password(encrypted_password: str) -> str:
    """Descriptografa uma senha criptografada."""
    f = _get_fernet()
    try:
        return f.decrypt(encrypted_password.encode()).decode()
    except Exception as e:
        logger.error(f"Falha ao descriptografar senha: {e}")
        raise
