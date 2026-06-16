"""
URL do admin é derivada de SECRET + janela de tempo atual.
Muda a cada WINDOW_MINUTES minutos, mas é estável dentro da janela.

Resolve dinamicamente no request time para que a URL funcione
mesmo depois da janela de tempo mudar.
"""
from django.conf import settings
import hmac, hashlib, time

WINDOW_MINUTES = 10_080  # 7 dias em minutos (60 * 24 * 7)

def _derive_admin_slug(offset: int = 0) -> str:
    """
    Deriva slug a partir da secret + janela de tempo.
    offset=0 → janela atual, offset=-1 → janela anterior (grace period).
    """
    secret = settings.SECRET_KEY

    window = int(time.time() // (WINDOW_MINUTES * 60)) + offset
    digest = hmac.new(
        secret.encode(),
        f"admin-{window}".encode(),
        hashlib.sha256
    ).hexdigest()
    return digest


def is_valid_admin_slug(slug: str) -> bool:
    """Verifica se o slug corresponde a janela atual ou anterior."""
    return slug == _derive_admin_slug(offset=0) or slug == _derive_admin_slug(offset=-1)


# Mantido para compatibilidade com urls.py — usado como fallback
_current_secret = _derive_admin_slug(offset=0)
_previous_secret = _derive_admin_slug(offset=-1)
