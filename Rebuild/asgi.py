"""
ASGI config para o projeto Rebuild (Margarida's Garden).

Ponto de entrada para servidores ASGI (Daphne, Uvicorn).
Expoe o callable 'application' para servidores assincronos.

Para mais informacoes:
    https://docs.djangoproject.com/en/6.0/howto/deployment/asgi/
"""

import os
from django.core.asgi import get_asgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')

application = get_asgi_application()
