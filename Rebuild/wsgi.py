"""
WSGI config para o projeto Rebuild (Margarida's Garden).

Ponto de entrada para servidores WSGI compatíveis (Gunicorn, Vercel).
Adiciona o diretorio raiz ao sys.path para garantir a resolucao
correta de imports em ambientes serverless.

A variavel 'app' e um alias de 'application' exigido pela Vercel
para identificar o callable WSGI.
"""

import os
import sys
from django.core.wsgi import get_wsgi_application

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)

if project_root not in sys.path:
    sys.path.insert(0, project_root)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')

application = get_wsgi_application()
app = application

