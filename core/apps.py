"""
Configuracoes de inicializacao (AppConfig) do Margarida's Garden.

Gerencia dois processos automaticos no startup da aplicacao:
    1. check_env_status: validacao de variaveis de ambiente e OAuth
    2. IsColdStart: deteccao de novo deploy e notificacao ao admin

Nota: Os nomes das classes nao seguem PEP8 (capitalizacao CamelCase)
por compatibilidade com a configuracao existente.
"""

from django.apps import AppConfig
import os


class check_env_status(AppConfig):
    """Valida configuracoes de ambiente ao iniciar a aplicacao.

    Executa validate_on_startup() no metodo ready() para verificar
    se todas as variaveis de ambiente necessarias estao presentes.

    Attributes:
        name: Nome do AppConfig (usado em INSTALLED_APPS).
    """

    name = 'check_env_status'
    default_auto_field = 'django.db.models.BigAutoField'

    def ready(self):
        """Executa validacoes de leitura da env ao iniciar a aplicacao.

        Chama validate_on_startup() que verifica:
            - Existencia do arquivo .env
            - Chaves OAuth2 carregadas
            - Configuracoes gerais (SECRET_KEY, EMAIL)
        """
        from .config_validator import validate_on_startup
        validate_on_startup()


class Is_Cold_Start(AppConfig):
    """Detecta novo deploy e notifica o admin por email.

    Compara o VERCEL_DEPLOYMENT_ID atual com o ultimo registrado
    no banco (SiteConfig). Se for diferente, envia email de
    notificacao e atualiza o registro.

    Isso evita que ambientes serverless (Vercel) enviem
    notificacoes a cada reinicializacao (cold start).

    Attributes:
        name: Nome do AppConfig (usado em INSTALLED_APPS).
    """

    name = "Is_Cold_Start"

    def ready(self):
        """Verifica se houve novo deploy e notifica o admin.

        Em caso de erro (ex: banco ainda nao migrado),
        a excecao e silenciada para nao impedir o startup.
        """
        try:
            from .models import SiteConfig
            from utils.email_admin import init_admin_email

            deploy_id = os.environ.get("VERCEL_DEPLOYMENT_ID", "local")
            config, criado = SiteConfig.objects.get_or_create(
                chave="last_notified_deploy",
                defaults={"valor": deploy_id}
            )

            if config.valor != deploy_id:
                init_admin_email()
                config.valor = deploy_id
                config.save()

        except Exception:
            pass

