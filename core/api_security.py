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
import json
import secrets
from django.http import JsonResponse
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin
from django.core.cache import cache


# ============================================================================
# CONSTANTES DE SEGURANCA
# ============================================================================

MAX_JSON_BODY_SIZE = 1024 * 1024
"""Tamanho maximo do corpo JSON em bytes (1 MB). CWE-400: DoS via JSON."""

MAX_BASE64_PAYLOAD_SIZE = 2_786_535
"""Tamanho maximo do payload base64 (~2.67 MB)."""

MAX_JSON_DEPTH = 10
"""Profundidade maxima permitida para JSON aninhado. CWE-674."""

CSRF_COOKIE_NAME = 'csrftoken'
"""Nome padrao do cookie CSRF do Django."""


# ============================================================================
# VALIDACAO DE CORPO JSON SEGURO
# ============================================================================

def _check_json_depth(obj: any, current_depth: int = 0) -> None:
    """Verifica se a profundidade do JSON excede o limite seguro.

    Previne ataques de DoS via JSON com recursao profunda (JSON Bomb).
    CWE-674: Uncontrolled Recursion.

    Args:
        obj: Objeto Python (dict, list, str, int, etc) a verificar.
        current_depth: Profundidade atual na recursao.

    Raises:
        ValueError: Se a profundidade exceder MAX_JSON_DEPTH.
    """

import functools
import json
import secrets
from django.http import JsonResponse
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin
from django.core.cache import cache


# ============================================================================
# CONSTANTES DE SEGURANCA
# ============================================================================

# Tamanho maximo do corpo JSON antes de decodificar (1 MB)
# Mitiga DoS via JSON muito grande (CWE-400)
MAX_JSON_BODY_SIZE = 1024 * 1024

# Tamanho maximo do payload base64 (~2.67 MB)
# Base64~: 4 chars para cada 3 bytes de dados originais.
# Para uma imagem de 2MB, o base64 sera ~2.67MB
MAX_BASE64_PAYLOAD_SIZE = 2_786_535

# Profundidade maxima permitida para JSON aninhado
# Previne stack overflow em parsers recursivos (CWE-674)
MAX_JSON_DEPTH = 10

# Nome do cookie CSRF padrao do Django
CSRF_COOKIE_NAME = 'csrftoken'


# ============================================================================
# VALIDACAO DE CORPO JSON SEGURO
# ============================================================================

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
    try:
        data = json.loads(request.body)
        # Verificar profundidade maxima
        _check_json_depth(data)
        return data
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        return None


# ============================================================================
# DECORADOR DE RATE LIMITING PARA APIs
# ============================================================================

def api_rate_limit(action: str = "api"):
    """Decorador de rate limiting para APIs usando o cache do Django.

    Identifica o requisitante por user.id (se autenticado) ou IP.
    Cada acao tem seu proprio contador independente.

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
            # Obtem o identificador: IP ou usuario autenticado
            ip = request.META.get(
                'HTTP_X_FORWARDED_FOR',
                request.META.get('REMOTE_ADDR', '0.0.0.0')
            )
            # Pega o primeiro IP se houver uma lista (X-Forwarded-For)
            ip = ip.split(',')[0].strip()

            # Prioriza identificador por usuario se autenticado
            if request.user.is_authenticated:
                identifier = f"user_{request.user.id}_{action}"
            else:
                identifier = f"ip_{ip}_{action}"

            # Cria chave de cache
            cache_key = f"api_ratelimit:{identifier}"
            limit = getattr(settings, "API_RATE_LIMIT", 100)
            timeout = getattr(settings, "API_RATE_TIMEOUT", 60)

            # Verifica e incrementa o contador atomico
            counter = cache.get(cache_key, 0)
            if not isinstance(counter, int):
                counter = 0

            # Se excedeu o limite, bloqueia
            if counter >= limit:
                return JsonResponse(
                    {"detail": "Limite de requisicoes excedido. Aguarde 1 minuto."},
                    status=429  # HTTP 429 Too Many Requests
                )

            # Incrementa o contador
            try:
                cache.set(cache_key, counter + 1, timeout)
            except Exception:
                # Em caso de falha no cache, nao bloqueia
                pass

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
    def wrapper(request, *args, **kwargs):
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
        cookie_token = request.META.get('CSRF_COOKIE', '')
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

        if not secrets.compare_digest(cookie_token, header_token):
            return JsonResponse(
                {"detail": "CSRF token invalido"},
                status=403
            )

        return view_func(request, *args, **kwargs)

    return wrapper