"""
URL do admin é derivada de SECRET + janela de tempo atual.
Muda a cada WINDOW_MINUTES minutos, mas é estável dentro da janela.
"""
from Rebuild.settings import SECRET_KEY
import hmac, hashlib, os, time

WINDOW_MINUTES = 10_080  #  quantos minutos a URL fica válida ,  7 dias em minutos (60 * 24 * 7) 

def _derive_admin_slug(offset: int = 0) -> str:
    """
    Deriva slug a partir da secret + janela de tempo.
    offset=0 → janela atual, offset=-1 → janela anterior (grace period).
    """
    secret = SECRET_KEY

    window = int(time.time() // (WINDOW_MINUTES * 60)) + offset
    digest = hmac.new(
        secret.encode(),
        f"admin-{window}".encode(),
        hashlib.sha256
    ).hexdigest()
    return digest


# Registra as duas janelas: atual + anterior (evita quebrar no virar da janela)
_current_secret = _derive_admin_slug(offset=0)
