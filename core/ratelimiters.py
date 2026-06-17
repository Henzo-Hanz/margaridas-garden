"""
Rate Limiting para protecao contra Brute Force e DoS.

Utiliza DatabaseCache do Django como backend de persistencia
(tabela django_cache_table no PostgreSQL via Supabase).
Essencial para ambiente serverless (Vercel) onde LocMemCache
seria zerado a cada cold start, tornando o rate limiter ineficaz.

SEC-002: MITIGACAO DE BRUTE FORCE E CREDENTIAL STUFFING

Aplicacoes:
    - Login: ate 5 tentativas a cada 15 minutos por IP e por email

Nota sobre deployment:
    O backend atual e DatabaseCache (PostgreSQL via Supabase).
    Para alto throughput, trocar para Redis:
    django.core.cache.backends.redis.RedisCache.
"""

import hashlib
import ipaddress
import logging
import time
from django.core.cache import cache
from django.conf import settings
from utils.midlewares import notify_error

logger = logging.getLogger(__name__)


def get_client_ip(request):
    """Extrai o IP real do cliente considerando proxies reversos confiaveis.

    Usa TRUSTED_PROXY_COUNT para navegar pela cadeia X-Forwarded-For
    e encontrar o IP do cliente original, ignorando proxies intermediarios.

    Args:
        request: HttpRequest do Django.

    Returns:
        str: Endereco IP do cliente validado.
    """
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        trusted_proxy_count = getattr(settings, 'TRUSTED_PROXY_COUNT', 1)
        ips = [ip.strip() for ip in xff.split(',')]
        # O IP do cliente real esta na posicao [-TRUSTED_PROXY_COUNT - 1]
        # contando da direita (o proxy mais a direita e o da borda confiavel)
        try:
            client_ip = ips[-(trusted_proxy_count + 1)]
        except IndexError:
            client_ip = ips[0]
        try:
            ipaddress.ip_address(client_ip)
            return client_ip
        except ValueError:
            pass
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


class RateLimiter:
    """Gerenciador de rate limiting baseado em cache com sliding window.

    Controla o numero de tentativas/requisicoes por identificador
    (IP, email, user ID) usando o cache do Django como backend.

    Utiliza sliding window com lista de timestamps no DatabaseCache
    para evitar o problema de double burst do fixed window.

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
            timeout (int): Tamanho da janela deslizante em segundos.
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

    def _get_active_timestamps(self, key):
        """Retorna timestamps ativos dentro da janela deslizante.

        Args:
            key: Chave de cache.

        Returns:
            list: Lista de timestamps ainda dentro da janela.
        """
        timestamps = cache.get(key) or []
        agora = time.time()
        return [t for t in timestamps if agora - t < self.timeout]

    def is_allowed(self, identifier):
        """Verifica se o identificador pode prosseguir.

        Usa sliding window: conta apenas timestamps dentro da janela.

        Args:
            identifier: Identificador a verificar.

        Returns:
            bool: True se abaixo do limite, False se bloqueado.
        """
        key = self._get_key(identifier)
        ativos = self._get_active_timestamps(key)
        return len(ativos) < self.default_limit

    def hit(self, identifier):
        """Registra uma tentativa com timestamp na sliding window.

        Adiciona o timestamp atual a lista e persiste no cache.

        Args:
            identifier: Identificador a registrar.

        Returns:
            bool: True se o cache funcionou, False se falhou.
        """
        key = self._get_key(identifier)
        try:
            timestamps = self._get_active_timestamps(key)
            agora = time.time()
            timestamps.append(agora)
            cache.set(key, timestamps, self.timeout)
            return True
        except Exception as e:
            logger.error("Cache falhou no rate limiter: %s", e)
            return False

    def get_remaining(self, identifier):
        """Retorna o numero de tentativas restantes na janela.

        Args:
            identifier: Identificador a consultar.

        Returns:
            int: Tentativas restantes (minimo 0).
        """
        key = self._get_key(identifier)
        ativos = self._get_active_timestamps(key)
        return max(0, self.default_limit - len(ativos))

    def get_retry_after(self, identifier):
        """Retorna segundos ate a janela deslizante liberar uma tentativa.

        Calcula o tempo restante para o timestamp mais antigo expirar.

        Args:
            identifier: Identificador a consultar.

        Returns:
            int: Segundos ate poder tentar novamente (0 se permitido).
        """
        key = self._get_key(identifier)
        timestamps = cache.get(key) or []
        agora = time.time()
        ativos = sorted([t for t in timestamps if agora - t < self.timeout])
        if not ativos:
            return 0
        return int(self.timeout - (agora - ativos[0])) + 1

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


def _log_rate_limit_block(event_type, ip_address, email=None, action=None,
                          attempt_count=0, request=None):
    """Registra um bloqueio de rate limit no log de auditoria.

    Usa import lazy de RateLimitAuditLog para evitar circular import.
    Falha no log nunca bloqueia o response (try/except silencioso).

    Args:
        event_type: Tipo do evento (login_ip, login_email, api).
        ip_address: IP do requisitante.
        email: Email para hash (opcional, apenas login_email).
        action: Nome da action (opcional, apenas api).
        attempt_count: Numero de tentativas ativas no bloqueio.
        request: HttpRequest para extrair user_agent e path.
    """
    try:
        from core.models import RateLimitAuditLog
        kwargs = {
            "event_type": event_type,
            "ip_address": ip_address,
            "attempt_count": attempt_count,
        }
        if email:
            kwargs["email_hash"] = hashlib.sha256(email.encode()).hexdigest()
        if action:
            kwargs["action"] = action
        if request:
            kwargs["user_agent"] = request.META.get("HTTP_USER_AGENT", "")[:500]
            kwargs["path"] = request.path[:500]
        RateLimitAuditLog.objects.create(**kwargs)
    except Exception as e:
        logger.error("Falha ao registrar auditoria de rate limit: %s", e)


def check_login_rate_limit(request, email=None):
    """Verifica se o IP/email do cliente pode tentar login.

    Rastreia por IP e por email para mitigar ataques de botnet
    (que compartilham o mesmo email de IPs diferentes).

    Quando bloqueia, registra o evento no log de auditoria.

    Args:
        request: HttpRequest do Django.
        email: Email do usuario tentando login (opcional).

    Returns:
        tuple: (permitido, mensagem_de_erro, retry_after_segundos).
               retry_after_segundos e 0 quando permitido=True.
    """
    ip = get_client_ip(request)
    if not login_ratelimiter.is_allowed(ip):
        retry_after = login_ratelimiter.get_retry_after(ip)
        remaining = login_ratelimiter.get_remaining(ip)
        attempt_count = max(0, login_ratelimiter.default_limit - remaining)
        _log_rate_limit_block(
            event_type="login_ip",
            ip_address=ip,
            attempt_count=attempt_count,
            request=request
        )
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente.", retry_after
    if email and not login_ratelimiter.is_allowed(email):
        retry_after = login_ratelimiter.get_retry_after(email)
        remaining = login_ratelimiter.get_remaining(email)
        attempt_count = max(0, login_ratelimiter.default_limit - remaining)
        _log_rate_limit_block(
            event_type="login_email",
            ip_address=ip,
            email=email,
            attempt_count=attempt_count,
            request=request
        )
        return False, "Muitas tentativas. Aguarde 15 minutos antes de tentar novamente.", retry_after
    return True, None, 0


def record_login_attempt(request, success=False, email=None):
    """Registra o resultado de uma tentativa de login.

    Reseta o contador em caso de sucesso; incrementa em caso de falha.
    Rastreia por IP e por email para prevenir contorno via botnet.

    NOTA: Nao cria logs de auditoria — isso e responsabilidade de
    check_login_rate_limit e api_rate_limit.

    Se o cache falhar, notifica o admin com contexto do request.

    Args:
        request: HttpRequest do Django.
        success (bool): True se o login foi bem-sucedido.
        email: Email do usuario (opcional).
    """
    ip = get_client_ip(request)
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
