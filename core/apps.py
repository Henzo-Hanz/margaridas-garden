#pequena implementação de apps.py para validar configurações e variáveis de ambiente ao iniciar a aplicação,
#para evitar erros em tempo de execução, ja retornando os erros no terminal.

# from django.apps import AppConfig


# class CoreConfig(AppConfig):
#     name = 'core'
#     default_auto_field = 'django.db.models.BigAutoField'
    
#     def ready(self):
#         """Executa validações ao iniciar a aplicação."""
#         from .config_validator import validate_on_startup
#         validate_on_startup()
