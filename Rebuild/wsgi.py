"""
WSGI config for Rebuild project.
"""

import os
import sys
from django.core.wsgi import get_wsgi_application

# --- CORREÇÃO CRÍTICA PARA VERCEL ---
# Calcula o caminho absoluto da RAIZ do projeto (um nível acima de Rebuild/wsgi.py)
# Isso garante que 'Rebuild' seja encontrado como um módulo de nível superior
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)

# Adiciona a raiz do projeto ao sys.path se ainda não estiver lá
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# --- Fim da correção ---

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'Rebuild.settings')

application = get_wsgi_application()

# Necessário para a Vercel identificar o app WSGI corretamente
app = application