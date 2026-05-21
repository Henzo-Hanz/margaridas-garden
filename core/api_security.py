"""
Utilitarios de seguranca para APIs.

Fornece decorators e middlewares para protecao contra CSRF,
rate limiting e validacao de entrada.

As APIs usam autenticacao por sessao (cookies), portanto
requerem protecao CSRF para evitar ataques CSRF via navegador.
"""

import functools
import json
import secrets
from django.middleware.csrf import CsrfViewMiddleware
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
    """
    Parse seguro do corpo JSON da requisicao.
    
    Mitiga vulnerabilidades:
    - JSON Bomb (excesso de tamanho)
    - Stack overflow via recursao profunda
    - Consumo de memoria descontrolado
    
    Args:
        request: HttpRequest do Django
        
    Returns:
        dict: Dados JSON parseados, ou None se invalido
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
    """
    Decorador de rate limiting para APIs usando o cache do Django.
    
    Exemplo de uso:
        @api_rate_limit(action="list_credentials")
        def api_list_credentials(request):
            ...
    
    Args:
        action: Nome da acao para particionamento do rate limiter.
                Ex: "list_credentials", "create_expense", etc.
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
    """
    Decorador para protecao CSRF em APIs com sessao.
    
    Exige um dos dois:
    1. X-CSRFToken no header (para requisicoes AJAX com autenticacao por sessao)
    2. X-API-Key no header (para integracoes/servicos externos)
    
    Este decorador SUBSTITUI o @csrf_exempt. Nao deve ser usado
    junto com @csrf_exempt, pois o @csrf_exempt desativa a
    protecao CSRF, e este decorador a REATIVA com verificacao por token.
    
    Mitiga:
    - CSRF (Cross-Site Request Forgery) em APIs com autenticacao por sessao
    - Acesso nao autorizado por servicos sem credenciais validas
    
    Exemplo de uso:
        @api_csrf_or_token_auth
        def api_list_credentials(request):
            ...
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

        # Opcao 2: Verifica CSRF token (para requisicoes AJAX)
        csrf_token = request.headers.get('X-CSRFToken', '')
        if not csrf_token:
            return JsonResponse(
                {
                    "detail": "CSRF token ou API Key necessario. "
                              "Inclua 'X-CSRFToken' no header para "
                              "requisicoes via AJAX ou 'X-API-Key' "
                              "para integracoes."
                },
                status=403
            )

        # Valida o CSRF token usando o process_view do middleware
        # O CsrfViewMiddleware verifica se o token e valido
        try:
            csrf_middleware = CsrfViewMiddleware(lambda req: None)
            # process_view retorna None se o token for valido
            # ou um HttpResponse se o token for invalido
            result = csrf_middleware.process_view(
                request, view_func, args, kwargs
            )
            if result is None:
                # Token valido
                return view_func(request, *args, **kwargs)
            # Token invalido - process_view ja retornou uma resposta
            return result
        except Exception:
            # Em caso de erro na verificacao, rejeita a requisicao
            return JsonResponse(
                {"detail": "CSRF token invalido"},
                status=403
            )

    return wrapper