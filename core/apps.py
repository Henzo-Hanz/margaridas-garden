from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'
    default_auto_field = 'django.db.models.BigAutoField'
    
    def ready(self):
        """Executa validações ao iniciar a aplicação."""
        from .config_validator import validate_on_startup
        validate_on_startup()
