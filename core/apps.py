"""
Configuracao de inicializacao (AppConfig) do Margarida's Garden.

Gerencia no startup:
    - Validacao de variaveis de ambiente e OAuth
    - Criacao da tabela de cache
    - Em local: printa URL secreta do admin no console
    - Em deploy Vercel novo: envia email com a URL do admin
"""

from django.apps import AppConfig
import os
import sys
import warnings


class CoreConfig(AppConfig):
    """Configuracao principal do app core.

    No startup:
        - Valida variaveis de ambiente e OAuth
        - Cria tabela de cache se necessario
        - Em local: printa URL secreta do admin no console
        - Em deploy Vercel novo: envia email com a URL do admin
    """

    name = 'core'
    default_auto_field = 'django.db.models.BigAutoField'

    def _ensure_cache_table(self):
        try:
            from django.core.cache import cache
            cache.set('__cache_table_check__', 1, 1)
        except Exception:
            from django.core.management import call_command
            call_command('createcachetable', 'django_cache_table', verbosity=0)

    def ready(self):
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message="Accessing the database during app initialization"
            )

            from .config_validator import validate_on_startup
            validate_on_startup()

            self._ensure_cache_table()

            try:
                from .models import SiteConfig
                from utils.email_admin import init_admin_email
                from utils.admin_url import _current_secret
                from django.conf import settings

                deploy_id = os.environ.get("VERCEL_DEPLOYMENT_ID", "local")
                config, criado = SiteConfig.objects.get_or_create(
                    chave="last_notified_deploy",
                    defaults={"valor": deploy_id}
                )

                if deploy_id == "local":
                    is_main = os.environ.get('RUN_MAIN') or ('runserver' in sys.argv and '--noreload' in sys.argv)
                    if is_main:
                        print(f"\n[Admin] URL real (secreta): {settings.BASE_URL}/{_current_secret}/")
                        print(f"[Admin] Honeypot (fake):    {settings.BASE_URL}/admin/\n")
                elif config.valor != deploy_id:
                    init_admin_email()
                    config.valor = deploy_id
                    config.save()

            except Exception:
                pass

