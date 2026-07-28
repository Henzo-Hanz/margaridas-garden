"""
Utilitarios de seguranca para APIs do Margarida's Garden.

Fornece decorators e funcoes para:
    - Protecao CSRF via double-submit cookie ou API Key
    - Rate limiting por acao (cache-based)
    - Validacao de entrada JSON (tamanho e profundidade)

Arquitetura de seguranca:
    1. CsrfViewMiddleware (Django nativo) - protecao basica
    2. ModernCsrfViewMiddleware - protecao via Sec-Fetch-Site/Origin
    3. api_csrf_or_token_auth - double-submit cookie + API Key
    4. api_rate_limit - controle de taxa por acao/IP/usuario
"""

import functools
import hashlib
import json
import logging
import secrets
from datetime import timedelta
from django.http import JsonResponse
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F
from django.middleware.csrf import _does_token_match
from django.utils import timezone
from django.utils.deprecation import MiddlewareMixin
from django.views.decorators.csrf import csrf_exempt
from utils.midlewares import notify_error
from .ratelimiters import get_client_ip

logger = logging.getLogger(__name__)


# ============================================================================
# CONSTANTES DE SEGURANCA
# ============================================================================

# Tamanho maximo do corpo JSON antes de decodificar (1 MB)
# Mitiga DoS via JSON muito grande (CWE-400)
MAX_JSON_BODY_SIZE = 1024 * 1024

# Profundidade maxima permitida para JSON aninhado
# Previne stack overflow em parsers recursivos (CWE-674)
MAX_JSON_DEPTH = 10

# Nome do cookie CSRF padrao do Django
CSRF_COOKIE_NAME = 'csrftoken'


# ============================================================================
# VALIDACAO DE CORPO JSON SEGURO
# ============================================================================

def _strip_null_bytes(obj: any) -> any:
    """Remove null bytes de strings recursivamente.
    
    Previne ValueError ao salvar strings com \\x00 no banco de dados.
    CWE-626: Null Byte Injection.
    
    Args:
        obj: Objeto Python (dict, list, str, etc.)
        
    Returns:
        Objeto com null bytes removidos das strings.
    """
    if isinstance(obj, str):
        return obj.replace('\x00', '')
    elif isinstance(obj, dict):
        return {k: _strip_null_bytes(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_strip_null_bytes(item) for item in obj]
    return obj


def _check_json_depth(obj: any, current_depth: int = 0) -> None:
    """
    Verifica se a profundidade do JSON excede o limite seguro.
    
    Previne ataques de DoS via JSON com recursao profunda (JSON Bomb).
    CWE-674: Uncontrolled Recursion
    
    Args:
        obj: Objeto Python (dict, list, str, int, etc)
        current_depth: Profundidade atual
        
    Raises:
        ValueError: Se a profundidade exceder MAX_JSON_DEPTH
    """
    if current_depth > MAX_JSON_DEPTH:
        raise ValueError("JSON depth exceeded maximum allowed")

    if isinstance(obj, dict):
        for value in obj.values():
            _check_json_depth(value, current_depth + 1)
    elif isinstance(obj, list):
        for item in obj:
            _check_json_depth(item, current_depth + 1)


def parse_json_body_safe(request) -> dict | None:
    """Parse seguro do corpo JSON da requisicao.

    Mitiga vulnerabilidades:
        - JSON Bomb (excesso de tamanho) - verifica Content-Length
        - Stack overflow via recursao profunda - verifica MAX_JSON_DEPTH
        - Consumo de memoria descontrolado

    Args:
        request: HttpRequest do Django.

    Returns:
        dict: Dados JSON parseados, ou None se invalido ou muito grande.
    """
    # Verificar Content-Length antes de tocar no body
    content_length = request.META.get('CONTENT_LENGTH')
    if content_length:
        try:
            content_length = int(content_length)
            if content_length > MAX_JSON_BODY_SIZE:
                return None
        except (ValueError, TypeError):
            return None
    # Verificar tamanho real do body (defesa em profundidade — Django ja carregou,
    # mas esta checa antes do parse para evitar processar payloads acima do limite)
    body = request.body
    if len(body) > MAX_JSON_BODY_SIZE:
        return None
    try:
        data = json.loads(body)
        # Remover null bytes para prevenir ValueError no banco
        data = _strip_null_bytes(data)
        # Verificar profundidade maxima
        _check_json_depth(data)
        return data
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        return None


# ============================================================================
# DECORADOR DE RATE LIMITING PARA APIs
# ============================================================================

def _increment_rate_counter(identifier: str, timeout: int) -> int:
    """Incrementa contador de rate limit atomicamente no banco.

    Usa select_for_update para evitar condicao de corrida sem
    depender de cache externo. Cria o contador se nao existir
    ou se estiver expirado (reset).
    """
    from core.models import RateLimitCounter

    now = timezone.now()
    expires_at = now + timedelta(seconds=timeout)

    with transaction.atomic():
        counter = RateLimitCounter.objects.select_for_update().filter(
            identifier=identifier, expires_at__gt=now
        ).first()

        if counter:
            counter.count = F('count') + 1
            counter.save(update_fields=['count'])
            counter.refresh_from_db()
            return counter.count
        else:
            RateLimitCounter.objects.filter(identifier=identifier).delete()
            try:
                RateLimitCounter.objects.create(
                    identifier=identifier,
                    expires_at=expires_at,
                )
            except IntegrityError:
                pass  # ponytail: race on create, row already exists
            return 1


def api_rate_limit(action: str = "api"):
    """Decorador de rate limiting para APIs usando banco de dados.

    Identifica o requisitante por user.id (se autenticado) ou IP.
    Cada acao tem seu proprio contador independente.
    Usa RateLimitCounter (ORM) em vez de cache para evitar culling.

    Exemplo::

        @api_rate_limit(action="list_credentials")
        def api_list_credentials(request):
            ...

    Args:
        action (str): Nome da acao para particionamento do rate limiter.
            Ex: "list_credentials", "create_expense", "analytics".

    Returns:
        function: Decorator que retorna 429 se limite excedido.
    """
    def decorator(view_func):
        @functools.wraps(view_func)
        def wrapper(request, *args, **kwargs):
            ip = get_client_ip(request)

            if request.user.is_authenticated:
                identifier = f"user_{request.user.id}_{action}"
            else:
                identifier = f"ip_{ip}_{action}"

            limit = getattr(settings, "API_RATE_LIMIT", 100)
            timeout = getattr(settings, "API_RATE_TIMEOUT", 60)

            if action == 'reveal_credential':
                limit = 5
                timeout = 60

            try:
                counter = _increment_rate_counter(identifier, timeout)
            except Exception as e:
                logger.error("Rate limit counter falhou: %s", e)
                notify_error(
                    request,
                    f"Rate limit counter falhou (acao={action}): {e}",
                    error_type="rate_limit_counter"
                )
                return JsonResponse(
                    {"detail": "Erro interno. Tente novamente."},
                    status=429
                )

            if counter > limit:
                try:
                    from core.models import RateLimitAuditLog
                    RateLimitAuditLog.objects.create(
                        event_type="api",
                        ip_address=ip,
                        action=action,
                        attempt_count=counter,
                        user_agent=request.META.get("HTTP_USER_AGENT", "")[:500],
                        path=request.path[:500]
                    )
                except Exception as e:
                    logger.error("Falha ao registrar auditoria de rate limit: %s", e)
                response = JsonResponse(
                    {"detail": "Limite de requisicoes excedido. Aguarde um momento."},
                    status=429
                )
                response["Retry-After"] = str(timeout)
                return response

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


# ============================================================================
# DECORADOR CSRF OU API KEY
# ============================================================================

def api_csrf_or_token_auth(view_func):
    """Decorador para protecao CSRF em APIs com autenticacao por sessao.

    Exige um dos seguintes metodos de autenticacao:
        1. X-CSRFToken no header (requisicoes AJAX com sessao)
        2. X-API-Key no header (integracoes/servicos externos)

    Metodos seguros (GET, HEAD, OPTIONS) nao exigem token CSRF,
    apenas autenticacao.

    Importante: Este decorador SUBSTITUI o @csrf_exempt. Nao usar juntos.

    Mitiga:
        - CSRF (Cross-Site Request Forgery) em APIs com sessao
        - Acesso nao autorizado sem credenciais validas

    Exemplo::

        @api_csrf_or_token_auth
        def api_list_credentials(request):
            ...

    Args:
        view_func: Funcao view a ser protegida.

    Returns:
        function: Wrapper que valida autenticacao + CSRF ou API Key.
    """
    @functools.wraps(view_func)
    @csrf_exempt
    def wrapper(request, *args, **kwargs):
        request.csrf_processing_done = True
        # Se nao estiver autenticado, nao ha risco de CSRF
        if not request.user.is_authenticated:
            return JsonResponse(
                {"detail": "Autenticacao necessaria"},
                status=401
            )

        # Metodos seguros (GET, HEAD, OPTIONS) nao precisam de CSRF
        # Apenas requerem autenticacao (verificada acima)
        # O Django CsrfViewMiddleware tambem isenta esses metodos
        # Ref: https://docs.djangoproject.com/en/5.0/ref/csrf/
        SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS')
        if request.method in SAFE_METHODS:
            return view_func(request, *args, **kwargs)

        # Opcao 1: Verifica API Key (para integracoes externas)
        api_key = request.headers.get('X-API-Key')
        if api_key:
            expected_key = getattr(settings, 'INTERNAL_API_KEY', None)
            if expected_key and secrets.compare_digest(api_key, expected_key):
                # API Key valida, prossegue
                return view_func(request, *args, **kwargs)
            return JsonResponse(
                {"detail": "API Key invalida"},
                status=403
            )

        # Opcao 2: Valida CSRF via double-submit cookie direto
        cookie_token = request.COOKIES.get(settings.CSRF_COOKIE_NAME, '')
        header_token = request.META.get('HTTP_X_CSRFTOKEN', '')

        if not cookie_token or not header_token:
            return JsonResponse(
                {
                    "detail": "CSRF token ou API Key necessario. "
                              "Inclua 'X-CSRFToken' no header para "
                              "requisicoes via AJAX ou 'X-API-Key' "
                              "para integracoes."
                },
                status=403
            )

        if not _does_token_match(header_token, cookie_token):
            return JsonResponse(
                {"detail": "CSRF token invalido"},
                status=403
            )

        return view_func(request, *args, **kwargs)

    return wrapper