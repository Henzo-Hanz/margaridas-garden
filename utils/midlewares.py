"""
Middleware personalizado para notificacao de erros.

ErrorNotificationMiddleware captura respostas HTTP 500 e excecoes
nao tratadas, e envia um email de notificacao para o administrador
com detalhes do erro (view, path, usuario, IP, user-agent).

Nota: Notificacoes so sao enviadas em modo de producao
(settings.DEBUG = False).
"""

from Rebuild import settings
from django.contrib.auth.models import AnonymousUser
import logging

logger = logging.getLogger(__name__)


class ErrorNotificationMiddleware:
    """Middleware que notifica o admin sobre erros HTTP 500 e excecoes.

    Em producao, envia um email com detalhes do erro para
    settings.EMAIL_ADMIN sempre que uma resposta 500 ou excecao
    nao tratada ocorrer.

    Attributes:
        get_response: Callable que processa a requisicao e retorna response.
    """

    def __init__(self, get_response):
        """Inicializa o middleware.

        Args:
            get_response: Funcao de processamento da requisicao.
        """
        self.get_response = get_response

    def __call__(self, request):
        """Processa a requisicao e captura erros.

        Args:
            request: HttpRequest do Django.

        Returns:
            HttpResponse: Resposta da aplicacao.
        """
        try:
            response = self.get_response(request)
            if response.status_code == 500:
                self._notify_error(request, response=response)
            return response
        except Exception as exc:
            self._notify_error(request, exc=exc)
            raise

    def _notify_error(self, request, response=None, exc=None):
        """Monta e envia a notificacao de erro.

        Coleta informacoes contextuais: view, path, metodo, usuario,
        IP, user-agent, referer, e mensagem da excecao.

        Args:
            request: HttpRequest do Django.
            response: HttpResponse com erro (opcional).
            exc: Excecao capturada (opcional).
        """
        try:
            from utils.email_admin import enviar_email_generico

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
                f"path={request.path} | method={request.method} | "
                f"status={response.status_code if response else 500}\n"
                f"user={user_label} | ip={ip}\n"
                f"user_agent={request.headers.get('User-Agent', '')}\n"
                f"referer={request.headers.get('Referer', '')}\n"
                f"error={str(exc) if exc else 'sem excecao para a aplicacao'}"
            )

            logger.error(mensagem)
            if not settings.DEBUG:
                enviar_email_generico("Erro encontrado na aplicação", mensagem)

        except Exception as e:
            logger.error(f"Falha ao enviar email de erro: {e}")