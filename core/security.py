"""
Utilitário de criptografia para senhas de credenciais.
Usa Fernet (symmetric encryption) do pacote cryptography.
"""

from cryptography.fernet import Fernet
from django.conf import settings
import base64
import hashlib


def _get_fernet():
    """Gera uma chave Fernet derivada do SECRET_KEY do Django."""
    # Derivar uma chave de 32 bytes a partir do SECRET_KEY
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(key)
    return Fernet(fernet_key)


def encrypt_password(plain_password: str) -> str:
    """Criptografa uma senha em texto plano."""
    f = _get_fernet()
    return f.encrypt(plain_password.encode()).decode()


def decrypt_password(encrypted_password: str) -> str:
    """Descriptografa uma senha criptografada."""
    f = _get_fernet()
    return f.decrypt(encrypted_password.encode()).decode()
