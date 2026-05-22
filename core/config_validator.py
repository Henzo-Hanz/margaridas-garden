"""
Utilitario para validar configuracoes de OAuth e ambiente no startup.

Executado via apps.py ready() para verificar se todas as variaveis
de ambiente necessarias estao presentes antes de a aplicacao
comecar a aceitar requisicoes.

Validacoes realizadas:
    - Existencia do arquivo .env
    - Presenca de todas as chaves OAuth2 (Google, Steam, GitHub, Discord)
    - Presenca de configuracoes gerais (SECRET_KEY, EMAIL)
"""

import os
from pathlib import Path
from django.conf import settings


class ConfigurationValidator:
    """Valida se todas as configuracoes necessarias estao presentes no startup.

    Realiza tres categorias de validacao:
        1. Arquivo .env existe
        2. Chaves OAuth2 estao carregadas
        3. Configuracoes gerais (SECRET_KEY, email) estao presentes

    Attributes:
        REQUIRED_OAUTH_SETTINGS: Lista de chaves OAuth obrigatorias.
        REQUIRED_GENERAL_SETTINGS: Lista de configs gerais obrigatorias.
    """

    REQUIRED_OAUTH_SETTINGS = [
        'SOCIAL_AUTH_GOOGLE_OAUTH2_KEY',
        'SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET',
        'SOCIAL_AUTH_STEAM_KEY',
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
        """Verifica se o arquivo .env existe no diretorio raiz.

        Returns:
            bool: True se o arquivo existe.
        """
        env_path = Path(settings.BASE_DIR) / '.env'
        if not env_path.exists():
            print(f"⚠️ AVISO: Arquivo .env não encontrado em {env_path}")
            return False
        print(f"✓ Arquivo .env encontrado")
        return True

    @classmethod
    def validate_oauth_settings(cls):
        """Valida se todas as chaves OAuth estao carregadas no settings.

        Returns:
            bool: True se todas as chaves estao presentes.
        """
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
        """Valida se configuracoes gerais estao presentes.

        Returns:
            bool: True se todas as configs estao presentes.
        """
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
        """Executa todas as validacoes e exibe o resumo no console.

        Args:
            raise_errors (bool): Se True, levanta ValueError se alguma
                                 validacao falhar. Padrao: False.

        Returns:
            dict: Resultados individuais de cada validacao.
        """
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


def validate_on_startup():
    """Executa todas as validacoes de configuracao no startup.

    Chamado em core/apps.py ready() method. Falhas sao logadas
    mas nao interrompem a inicializacao por padrao.

    Exemplo de uso em apps.py::

        class check_env_status(AppConfig):
            name = 'check_env_status'

            def ready(self):
                validate_on_startup()
    """
    try:
        ConfigurationValidator.run_all_validations(raise_errors=False)
    except Exception as e:
        import logging
        logging.error(f"Erro ao validar configurações: {e}")
