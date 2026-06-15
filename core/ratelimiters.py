"""
Rate Limiting para protecao contra Brute Force e DoS.

Utiliza o cache do Django (LocMemCache por padrao,
Redis recomendado para producao multiplos workers).

SEC-002: MITIGACAO DE BRUTE FORCE E CREDENTIAL STUFFING

Aplicacoes:
    - Login: ate 5 tentativas a cada 15 minutos por IP

Nota sobre deployment:
    LocMemCache nao funciona entre multiplos workers do Gunicorn.
    Para producao com escalabilidade, configure Redis ou Memcached.
    O rate limit de API e implementado via decorator em api_security.py.
"""

import hashlib
import logging
from django.core.cache import cache
from django.conf import settings
from utils.midlewares import notify_error

logger = logging.getLogger(__name__)


class RateLimiter:
    """Gerenciador de rate limiting baseado em cache.

    Controla o numero de tentativas/requisicoes por identificador
    (IP, email, user ID) usando o cache do Django como backend.

    Attributes:
        key_prefix: Prefixo para chaves de cache (evita colisao).
        default_limit: Numero maximo de tentativas permitidas.
        timeout: Janela de tempo em segundos para expiracao.
    """

    def __init__(self, key_prefix="rl", default_limit=5, timeout=900):
        """Inicializa o RateLimiter.

        Args:
            key_prefix (str): Prefixo para chaves de cache.
            default_limit (int): Limite de tentativas.
            timeout (int): TTL do cache em segundos.
        """
        self.key_prefix = key_prefix
        self.default_limit = default_limit
        self.timeout = timeout

    def _get_key(self, identifier):
        """Gera uma chave de cache unica e segura via hash.

        Usa SHA-256 para evitar key injection no cache.

        Args:
            identifier: Identificador (IP, email, etc.).

        Returns:
            str: Chave de cache no formato "prefixo:hash".
        """
        identifier_hash = hashlib.sha256(str(identifier).encode()).hexdigest()[:16]
        return f"{self.key_prefix}:{identifier_hash}"

    def is_allowed(self, identifier):
        """Verifica se o identificador pode prosseguir.

        Args:
            identifier: Identificador a verificar.

        Returns:
            bool: True se abaixo do limite, False se bloqueado.
        """
        key = self._get_key(identifier)
        count = cache.get(key, 0)
        if count >= self.default_limit:
            return False
        return True

    def hit(self, identifier, increment=1):
        """Registra uma tentativa via incremento atomico.

        Usa cache.incr() para evitar race conditions entre requisicoes
        concorrentes (CWE-367: Time-of-check Time-of-use).

        Args:
            identifier: Identificador a registrar.
            increment (int): Quantidade a incrementar. Padrao: 1.

        Returns:
            bool: True se o cache funcionou, False se falhou.
        """
        key = self._get_key(identifier)
        try:
            cache.add(key, 0, self.timeout)
            cache.incr(key, increment)
            return True
        except Exception as e:
            logger.error("Cache falhou no rate limiter (rate limiting desativado): %s", e)
            return False

    def get_remaining(self, identifier):
        """Retorna o numero de tentativas restantes.

        Args:
            identifier: Identificador a consultar.

        Returns:
            int: Tentativas restantes (minimo 0).
        """
        key = self._get_key(identifier)
        count = cache.get(key, 0)
        return max(0, self.default_limit - count)

    def reset(self, identifier):
        """Reseta o contador para um identificador.

        Args:
            identifier: Identificador a resetar.
        """
        key = self._get_key(identifier)
        cache.delete(key)


login_ratelimiter = RateLimiter(
    key_prefix="login",
    default_limit=getattr(settings, "LOGIN_RATE_LIMIT", 5),
    timeout=getattr(settings, "LOGIN_RATE_TIMEOUT", 900)
)
"""Instancia global de RateLimiter para login: 5 tentativas / 15 min."""


def check_login_rate_limit(request, email=None):
    """Verifica se o IP/email do cliente pode tentar login.

    Rastreia por IP e por email para mitigar ataques de botnet
    (que compartilham o mesmo email de IPs diferentes).

    Considera o header X-Forwarded-For para ambientes com proxy/reverso.

    Args:
        request: HttpRequest do Django.
        email: Email do usuario tentando login (opcional).

    Returns:
        tuple: (bool, str | None) - (permitido, mensagem_de_erro).
    """
    ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
    ip = ip.split(',')[0].strip()
    if not login_ratelimiter.is_allowed(ip):
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente."
    if email and not login_ratelimiter.is_allowed(email):
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente."
    return True, None


def record_login_attempt(request, success=False, email=None):
    """Registra o resultado de uma tentativa de login.

    Reseta o contador em caso de sucesso; incrementa em caso de falha.
    Rastreia por IP e por email para prevenir contorno via botnet.

    Se o cache falhar, notifica o admin com contexto do request.

    Args:
        request: HttpRequest do Django.
        success (bool): True se o login foi bem-sucedido.
        email: Email do usuario (opcional).
    """
    ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '0.0.0.0'))
    ip = ip.split(',')[0].strip()
    if success:
        login_ratelimiter.reset(ip)
        if email:
            login_ratelimiter.reset(email)
    else:
        if not login_ratelimiter.hit(ip):
            notify_error(
                request,
                "Cache falhou no rate limiter de login",
                error_type="cache_login_rate_limiter"
            )
        if email:
            login_ratelimiter.hit(email)
