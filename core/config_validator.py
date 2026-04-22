"""
Utilitário para validar configurações de OAuth e ambiente no startup.
Use este arquivo para adicionar validações em manage.py ready() do Django.
"""

import os
from pathlib import Path
from django.conf import settings


class ConfigurationValidator:
    """Valida se todas as configurações necessárias estão presentes."""
    
    # Chaves obrigatórias para o projeto funcionar
    REQUIRED_OAUTH_SETTINGS = [
        'SOCIAL_AUTH_GOOGLE_OAUTH2_KEY',
        'SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET',
        'SOCIAL_AUTH_FACEBOOK_OAUTH2_KEY',
        'SOCIAL_AUTH_FACEBOOK_OAUTH2_SECRET',
        'SOCIAL_AUTH_GITHUB_KEY',
        'SOCIAL_AUTH_GITHUB_SECRET',
        'SOCIAL_AUTH_DISCORD_KEY',
        'SOCIAL_AUTH_DISCORD_SECRET',
    ]
    
    REQUIRED_GENERAL_SETTINGS = [
        'SECRET_KEY',
        'EMAIL_HOST_USER',
        'EMAIL_HOST_PASSWORD',
    ]
    
    @classmethod
    def validate_env_file(cls):
        """Verifica se arquivo .env existe."""
        env_path = Path(settings.BASE_DIR) / '.env'
        if not env_path.exists():
            print(f"⚠️ AVISO: Arquivo .env não encontrado em {env_path}")
            return False
        print(f"✓ Arquivo .env encontrado")
        return True
    
    @classmethod
    def validate_oauth_settings(cls):
        """Validar se todas as chaves OAuth estão carregadas."""
        missing = []
        for setting in cls.REQUIRED_OAUTH_SETTINGS:
            value = getattr(settings, setting, None)
            if not value:
                missing.append(setting)
        
        if missing:
            print(f"\n❌ ERRO: Chaves OAuth faltando ou vazias:")
            for setting in missing:
                print(f"   - {setting}")
            return False
        
        print(f"✓ Todas as {len(cls.REQUIRED_OAUTH_SETTINGS)} chaves OAuth carregadas")
        return True
    
    @classmethod
    def validate_general_settings(cls):
        """Validar se configurações gerais estão presentes."""
        missing = []
        for setting in cls.REQUIRED_GENERAL_SETTINGS:
            value = getattr(settings, setting, None)
            if not value:
                missing.append(setting)
        
        if missing:
            print(f"\n⚠️ AVISO: Configurações gerais faltando:")
            for setting in missing:
                print(f"   - {setting}")
            return False
        
        print(f"✓ Todas as configurações gerais carregadas")
        return True
    
    @classmethod
    def run_all_validations(cls, raise_errors=False):
        """Executa todas as validações."""
        print("\n" + "="*60)
        print("🔍 VALIDANDO CONFIGURAÇÕES DO PROJETO")
        print("="*60 + "\n")
        
        results = {
            'env_file': cls.validate_env_file(),
            'oauth': cls.validate_oauth_settings(),
            'general': cls.validate_general_settings(),
        }
        
        print("\n" + "="*60)
        if all(results.values()):
            print("✅ TODAS AS VALIDAÇÕES PASSARAM")
        else:
            print("❌ ALGUMAS VALIDAÇÕES FALHARAM")
        print("="*60 + "\n")
        
        if raise_errors and not all(results.values()):
            raise ValueError("Falhas na validação de configuração. Veja acima.")
        
        return results


# Função para usar em apps.py
def validate_on_startup():
    """
    Chame isto em core/apps.py ready() method.
    
    Exemplo:
        from core.config_validator import validate_on_startup
        
        class CoreConfig(AppConfig):
            default_auto_field = 'django.db.models.BigAutoField'
            name = 'core'
            
            def ready(self):
                validate_on_startup()
    """
    try:
        ConfigurationValidator.run_all_validations(raise_errors=False)
    except Exception as e:
        import logging
        logging.error(f"Erro ao validar configurações: {e}")
