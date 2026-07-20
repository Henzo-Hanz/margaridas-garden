"""
Configuracoes do Django para o projeto Rebuild (Margarida's Garden).

Carrega variaveis de ambiente do arquivo .env e define todas as
configuracoes da aplicacao organizadas em secoes:

Seguranca:
    - SECRET_KEY, DEBUG, ALLOWED_HOSTS
    - CSP, HSTS, headers de seguranca
    - CSRF moderno, honeypot para formularios

Autenticacao:
    - OAuth2: Google, GitHub, Steam, Discord
    - Backend Django como fallback
    - Custom User model (core.User)
    - Rate limiting para login e APIs

Infraestrutura:
    - SQLite (dev) / PostgreSQL (prod - comentado)
    - Cache: LocMemCache (dev) / Redis recomendado (prod)
    - Email: SMTP Gmail
    - Static files: WhiteNoise
    - Logging para Vercel
"""

from django.utils import timezone
from pathlib import Path
from environ import environ
import os
import sys
import tempfile

env = environ.Env(DEBUG=(bool, False))

# =============================================================================
# CAMINHOS
# =============================================================================

BASE_DIR = Path(__file__).resolve().parent.parent
env.read_env(os.path.join(BASE_DIR, '.env'))

# =============================================================================
# SEGURANCA BASICA
# =============================================================================

SECRET_KEY = env.str('SECRET_KEY')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost:8000', '127.0.0.1:8000']) + ['testserver']

if DEBUG:
    allowed = ALLOWED_HOSTS
    if any(h not in ('localhost', '127.0.0.1', '.vercel.app', 'testserver') for h in allowed):
        import warnings
        warnings.warn(
            "DEBUG=True com ALLOWED_HOSTS contendo dominios de producao! "
            "Isso pode vazar informacoes sensiveis em producao.",
            RuntimeWarning
        )

# =============================================================================
# TESTING MODE DETECTION
# =============================================================================

TESTING = any(arg in sys.argv for arg in ('test', 'test_coverage', 'jenkins', 'pytest'))

# =============================================================================
# APLICACOES INSTALADAS
# =============================================================================

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'social_django',
    'core.apps.CoreConfig',
    'hijack',
    'hijack.contrib.admin',
    'modern_csrf',
    'honeypot',
    'admin_honeypot',
    'csp',
    'mfa',
    'captcha',
]

# =============================================================================
# MIDDLEWARE
# =============================================================================

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'modern_csrf.middleware.ModernCsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'hijack.middleware.HijackUserMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'csp.middleware.CSPMiddleware',
    'social_django.middleware.SocialAuthExceptionMiddleware',
    'utils.midlewares.ErrorNotificationMiddleware',
    'utils.midlewares.LoginSessionMiddleware',
]

if not TESTING:
    MIDDLEWARE.insert(
        MIDDLEWARE.index('social_django.middleware.SocialAuthExceptionMiddleware'),
        'core.middleware.MFAEnforceMiddleware',
    )

# =============================================================================
# URLS, TEMPLATES, WSGI
# =============================================================================

ROOT_URLCONF = 'Rebuild.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'core' / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.csrf',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'social_django.context_processors.backends',
                'social_django.context_processors.login_redirect',
                'core.context_processors.social_accounts',
            ],
        },
    },
]

WSGI_APPLICATION = 'Rebuild.wsgi.application'

# =============================================================================
# DATABASE
# =============================================================================

# database padrão do django 

# DATABASES = {
#     'default': {
#         'ENGINE': 'django.db.backends.sqlite3',
#         'NAME': BASE_DIR / 'db.sqlite3',
#     }
# }

# configs para prod 

DATABASES = {
    'default': env.db('DATABASE_URL', default='sqlite:///db.sqlite3')
}
# ponytail: Supavisor / PgBouncer mode transaction = no prepared statements
DATABASES['default']['DISABLE_SERVER_SIDE_CURSORS'] = True
DATABASES['default']['CONN_MAX_AGE'] = 0

# =============================================================================
# AUTENTICACAO
# =============================================================================

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    {'NAME': 'core.validators.CustomPasswordStrengthValidator'},
]

AUTH_USER_MODEL = 'core.User'

AUTHENTICATION_BACKENDS = [
    'social_core.backends.google.GoogleOAuth2',
    'social_core.backends.github.GithubOAuth2',
    'social_core.backends.steam.SteamOpenId',
    'social_core.backends.discord.DiscordOAuth2',
    'django.contrib.auth.backends.ModelBackend',
]

LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
LOGOUT_URL = '/logout/'
LOGOUT_REDIRECT_URL = '/index/'
SOCIAL_AUTH_LOGIN_REDIRECT_URL = '/oauth2/checkin/'
SOCIAL_AUTH_LOGIN_ERROR_URL = '/login/'
SOCIAL_AUTH_RAISE_EXCEPTIONS = True
RAISE_EXCEPTIONS = True
SOCIAL_AUTH_REDIRECT_IS_HTTPS = True

MFA_DOMAIN = env.str('MFA_DOMAIN', default='rebuild-margaridas-garden.vercel.app')
MFA_SITE_TITLE = "Margarida's Garden"

# =============================================================================
# HIJACK — IMPERSONACAO DE USUARIOS (admin apenas)
# =============================================================================

HIJACK_AUTHORIZE_STAFF = True
HIJACK_ALLOW_GET_REQUESTS = False
HIJACK_LOGOUT_REDIRECT_URL = LOGIN_URL

# =============================================================================
# CACHE (usado pelo Rate Limiter)
# =============================================================================

# DatabaseCache: contadores persistem no banco compartilhado (PostgreSQL via
# Supabase). Funciona no Vercel porque o banco e remoto, nao um arquivo local.
# Essencial para serverless — LocMemCache zera a cada cold start, tornando o
# rate limiter ineficaz. A tabela 'django_cache_table' e criada
# automaticamente no startup por Is_Cold_Start.ready().
#
# Para alto throughput, trocar para Redis: django.core.cache.backends.redis.RedisCache.

CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.filebased.FileBasedCache',
        'LOCATION': os.path.join(tempfile.gettempdir(), 'django_cache'),
    },
    'rate_limit': {
        'BACKEND': 'django.core.cache.backends.db.DatabaseCache',
        'LOCATION': 'django_cache_table',
    },
}
# ponytail: default = FileBasedCache em /tmp. rate_limit = DatabaseCache (persiste
# entre cold starts e compartilha entre multiplas instancias Vercel).

# =============================================================================
# SEGURANCA AVANCADA
# =============================================================================

# Fallback intencional para SECRET_KEY quando CREDENTIALS_ENCRYPT_KEY nao
# for definido — veja _get_encryption_key() em core/security.py.
CREDENTIALS_ENCRYPT_KEY = env.str('CREDENTIALS_ENCRYPT_KEY', default=None)
INTERNAL_API_KEY = env.str('INTERNAL_API_KEY', default=None)

PASSWORD_HASHERS=[
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher", # fallback for mock passwords | fix this later 
]

LOGIN_RATE_LIMIT = 5
LOGIN_RATE_TIMEOUT = 900
API_RATE_LIMIT = 100
API_RATE_TIMEOUT = 60
MFA_FAILURE_LIMIT = 5
MFA_LOCKOUT_MINUTES = 15
MFA_TRUST_DAYS = 7  # fallback global (User.mfa_trust_days sobrescreve)

# Numero de proxies reversos confiaveis na borda (Vercel = 1)
TRUSTED_PROXY_COUNT = 1

# =============================================================================
# INTERNATIONALIZATION
# =============================================================================

LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
def TIME_NOW():
    """Retorna timestamp atual formatado. Avaliado por chamada, nao no import."""
    return timezone.now().strftime("%d/%m/%Y às %H:%M")
USE_I18N = True
USE_TZ = True

# =============================================================================
# STATIC FILES (WhiteNoise)
# =============================================================================

STATIC_URL = '/staticfiles/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'core', 'static'),
]
STORAGES = {
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# =============================================================================
# EMAIL (SMTP Gmail)
# =============================================================================

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = env.str('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = env.str('EMAIL_HOST_PASSWORD')
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER
EMAIL_ADMIN = env.str('EMAIL_ADMIN')

ADMINS = [("Admin", EMAIL_ADMIN)]

# =============================================================================
# OAUTH2 - SOCIAL AUTH KEYS
# =============================================================================

SOCIAL_AUTH_GOOGLE_OAUTH2_KEY = env.str('SOCIAL_AUTH_GOOGLE_OAUTH2_KEY')
SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET = env.str('SOCIAL_AUTH_GOOGLE_OAUTH2_SECRET')

# Google OAuth2 (google-oauth2) escope definitions
SOCIAL_AUTH_GOOGLE_OAUTH2_IGNORE_DEFAULT_SCOPE = True
SOCIAL_AUTH_GOOGLE_OAUTH2_SCOPE = [
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/userinfo.profile'
]
SOCIAL_AUTH_GOOGLE_OAUTH2_AUTH_EXTRA_ARGUMENTS = {'prompt': 'select_account'}

SOCIAL_AUTH_STEAM_API_KEY = env.str('SOCIAL_AUTH_STEAM_API_KEY')
SOCIAL_AUTH_STEAM_EXTRA_DATA = ['player']

SOCIAL_AUTH_GITHUB_KEY = env.str('SOCIAL_AUTH_GITHUB_KEY')
SOCIAL_AUTH_GITHUB_SECRET = env.str('SOCIAL_AUTH_GITHUB_SECRET')
SOCIAL_AUTH_GITHUB_SCOPE = ['user:email', 'read:user']

SOCIAL_AUTH_DISCORD_KEY = env.str('SOCIAL_AUTH_DISCORD_KEY')
SOCIAL_AUTH_DISCORD_SECRET = env.str('SOCIAL_AUTH_DISCORD_SECRET')
SOCIAL_AUTH_DISCORD_OAUTH2_SCOPE = ['identify', 'email', 'openid']


SOCIAL_AUTH_PIPELINE = (
    'social_core.pipeline.social_auth.social_details',
    'social_core.pipeline.social_auth.social_uid',
    'social_core.pipeline.social_auth.auth_allowed',
    'social_core.pipeline.social_auth.social_user',
    'social_core.pipeline.social_auth.associate_by_email',
    'social_core.pipeline.user.get_username',
    'social_core.pipeline.user.create_user',
    'social_core.pipeline.social_auth.associate_user',
    'social_core.pipeline.social_auth.load_extra_data',
    'social_core.pipeline.user.user_details',
    'utils.pipeline_pfp.save_avatar_url',
) 

# =============================================================================
# WARNINGS / FILTROS
# =============================================================================

SILENCED_SYSTEM_CHECKS = ['urls.W005']

import warnings

warnings.filterwarnings(
    "ignore",
    message="User is not registered in the default admin.*",
    category=UserWarning,
)

# =============================================================================
# LOGGING (otimizado para Vercel)
# =============================================================================

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "WARNING",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
}

# =============================================================================
# HONEYPOT
# =============================================================================

HONEYPOT_FIELD_NAME = 'botfield'
HONEYPOT_VALUE = ''

# =============================================================================
# URL BASE
# =============================================================================

VERCEL_URL = os.environ.get('VERCEL_URL')
BASE_DOMAIN = env.str('BASE_DOMAIN', default=VERCEL_URL or 'localhost')
BASE_URL = (
    'http://localhost:8000'
    if DEBUG
    else f'https://{BASE_DOMAIN}'
)

# =============================================================================
# HEADERS DE SEGURANCA (SEC-007)
# =============================================================================

SECURE_SSL_REDIRECT = False
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:8000',
    'https://' + BASE_DOMAIN,
]
# Removed in Django 6.0 — X-XSS-Protection header no longer supported by browsers
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin-allow-popups'
SECURE_CROSS_ORIGIN_RESOURCE_POLICY = 'same-origin'
SECURE_PERMISSIONS_POLICY = "camera=(), microphone=(), geolocation=()"

CSP_DEFAULT_SRC = ("'self'",)
CSP_SCRIPT_SRC = ("'self'", "https://cdn.jsdelivr.net")
CSP_STYLE_SRC = ("'self'", "https://fonts.googleapis.com")
CSP_IMG_SRC = ("'self'", "data:", "https://cdn.simpleicons.org", "https://developers.google.com", "https://store.steampowered.com")
CSP_FONT_SRC = ("'self'", "https://fonts.gstatic.com")
CSP_CONNECT_SRC = ("'self'",)
CSP_FRAME_SRC = ("'self'",)
CSP_OBJECT_SRC = ("'none'",)
CSP_BASE_URI = ("'self'",)
CSP_FORM_ACTION = ("'self'", "https://steamcommunity.com/openid/login")
# =============================================================================
# CSP — Report-Only mode (watching violations via /csp-report/)
# To enforce: comment CSP_REPORT_ONLY below and set CSP_REPORT_ONLY = False
# =============================================================================
# Remove (or set False) to enforce CSP:
CSP_REPORT_ONLY = True
# After collecting reports for a few days with zero unexpected violations,
# switch to enforcement by removing the CSP_REPORT_ONLY line above.
CSP_REPORT_URI = "/csp-report/"

SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = not DEBUG

