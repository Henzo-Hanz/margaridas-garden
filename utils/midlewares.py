"""
Utilitarios de notificacao de erro e middleware.

Fornece:
    - notify_error(): envia email para o admin com contexto do request
    - ErrorNotificationMiddleware: captura 500s e excecoes nao tratadas

Nota: Notificacoes so sao enviadas em modo de producao
(settings.DEBUG = False).
"""

from Rebuild import settings
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
import logging

logger = logging.getLogger(__name__)

DEBOUNCE_TIMEOUT = 300


def notify_error(request, error_message, error_type="generic"):
    """Envia notificacao de erro para o admin com contexto do request.

    Inclui no email: view, path, metodo, usuario, IP, user-agent, referer.
    Respeita debounce por error_type para evitar flood de emails.
    So envia em producao (settings.DEBUG = False).

    Args:
        request: HttpRequest do Django (para extrair contexto).
        error_message (str): Descricao do erro ocorrido.
        error_type (str): Chave de debounce. Erros do mesmo tipo dentro
            de DEBOUNCE_TIMEOUT segundos sao suprimidos.
    """
    try:
        from utils.email_admin import enviar_email_generico

        debounce_key = f"notify_error_debounce:{error_type}"
        if cache.get(debounce_key):
            return
        cache.set(debounce_key, True, DEBOUNCE_TIMEOUT)

        forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
        view = request.resolver_match.view_name if request.resolver_match else "desconhecida"

        user_label = (
            str(request.user)
            if not isinstance(request.user, AnonymousUser)
            else "nao logado/desconhecido"
        )

        mensagem = (
            f"view={view}\n"
            f"path={request.path} | method={request.method}\n"
            f"user={user_label} | ip={ip}\n"
            f"user_agent={request.headers.get('User-Agent', '')}\n"
            f"referer={request.headers.get('Referer', '')}\n"
            f"error={error_message}"
        )

        logger.error(mensagem)
        if not settings.DEBUG:
            enviar_email_generico("Erro encontrado na aplicacao", mensagem)

    except Exception as e:
        logger.error(f"Falha ao enviar notificacao de erro: {e}")


class ErrorNotificationMiddleware:
    """Middleware que notifica o admin sobre erros HTTP 500 e excecoes.

    Em producao, envia um email com detalhes do erro para
    settings.EMAIL_ADMIN sempre que uma resposta 500 ou excecao
    nao tratada ocorrer. Delega a notificacao para notify_error().

    Attributes:
        get_response: Callable que processa a requisicao e retorna response.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)
            if response.status_code == 500:
                notify_error(
                    request,
                    "sem excecao para a aplicacao",
                    error_type="http_500"
                )
            return response
        except Exception as exc:
            notify_error(
                request,
                str(exc),
                error_type="unhandled_exception"
            )
            raise
