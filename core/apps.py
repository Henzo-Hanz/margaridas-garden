"""
Configuracao de inicializacao (AppConfig) do Margarida's Garden.

Gerencia no startup:
    - Validacao de variaveis de ambiente e OAuth
    - Criacao da tabela de cache
    - Em local: printa URL secreta do admin no console
    - Em deploy Vercel novo: envia email com a URL do admin
    - Monkey-patch do mfa.methods.totp para criptografar secrets TOTP
"""

from django.apps import AppConfig
import os
import sys
import warnings


def _patch_totp_encryption():
    """Monkey-patch mfa TOTP methods para criptografar secrets com Fernet.
    Acessa o sistema de models apenas quando ready() e chamado.
    """
    try:
        from mfa.methods import totp
        from core.security import encrypt_password, decrypt_password
        import pyotp
        from mfa import settings as mfa_settings

        name = totp.name

        original_register_begin = totp.register_begin

        def patched_register_begin(user):
            data, secret = original_register_begin(user)
            return data, encrypt_password(secret)

        totp.register_begin = patched_register_begin

        original_register_complete = totp.register_complete

        def patched_register_complete(state, request_data):
            decrypted = decrypt_password(state)
            totp_obj = pyotp.TOTP(decrypted)
            if not totp_obj.verify(request_data):
                raise ValueError
            return state

        totp.register_complete = patched_register_complete

        original_authenticate_complete = totp.authenticate_complete

        def patched_authenticate_complete(state, user, request_data):
            keys = user.mfakey_set.filter(method=name)
            for key in keys:
                try:
                    decrypted = decrypt_password(key.secret)
                except Exception:
                    decrypted = key.secret
                totp_obj = pyotp.TOTP(decrypted)
                if (totp_obj.verify(request_data, valid_window=mfa_settings.TOTP_VALID_WINDOW)
                        and request_data != key.last_code):
                    key.last_code = request_data
                    key.save()
                    return
            raise ValueError

        totp.authenticate_complete = patched_authenticate_complete
    except Exception:
        pass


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
        _patch_totp_encryption()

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

                is_vercel = os.environ.get("VERCEL")
                config, criado = SiteConfig.objects.get_or_create(
                    chave="last_notified_admin_slug",
                    defaults={"valor": _current_secret}
                )

                if not is_vercel:
                    is_main = os.environ.get('RUN_MAIN') or ('runserver' in sys.argv and '--noreload' in sys.argv)
                    if is_main:
                        print(f"\n[Admin] URL real (secreta): {settings.BASE_URL}/{_current_secret}/")
                        print(f"[Admin] Honeypot (fake):    {settings.BASE_URL}/admin/\n")
                elif config.valor != _current_secret:
                    init_admin_email()
                    config.valor = _current_secret
                    config.save()

            except Exception:
                pass

