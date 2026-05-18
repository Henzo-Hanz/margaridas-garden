#pequena implementação de apps.py para validar configurações e variáveis de ambiente ao iniciar a aplicação,
#para evitar erros em tempo de execução, ja retornando os erros no terminal.

from django.apps import AppConfig
import os

class check_env_status(AppConfig):
    name = 'check_env_status'
    default_auto_field = 'django.db.models.BigAutoField'
    
    def ready(self):
        """Executa validações de leitura da env ao iniciar a aplicação."""
        from .config_validator import validate_on_startup
        validate_on_startup()

# valida se o id é o mesmo que o do banco, se for diferente, infere-se que 
# um deploy diferente foi feito, assim envia o e-mail ao admin

class Is_Cold_Start(AppConfig):
    name = "Is_Cold_Start"

    def ready(self):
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
            pass  # banco pode não estar pronto no primeiro migrate

