# middleware.py
from Rebuild import settings
from  django.contrib.auth.models import AnonymousUser 
import logging
logger = logging.getLogger(__name__)

class ErrorNotificationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)

            if response.status_code == 500:
                self._notify_error(request, response=response)

            return response

        except Exception as exc:
            self._notify_error(request, exc=exc)
            raise

    def _notify_error(self, request, response=None, exc=None):
        try:
            from utils.email_admin import enviar_email_generico

            forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
            ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
            view = request.resolver_match.view_name if request.resolver_match else "desconhecida"

            mensagem = (
                f"view={view}\n"
                f"path={request.path} | method={request.method} |status={response.status_code if response else 500}\n"     
                f"user={str(request.user) if not isinstance(request.user,AnonymousUser)  else "não logado/desconhecido"} | ip={ip}\n"
                f"user_agent={request.headers.get('User-Agent', '')}\n"
                f"referer={request.headers.get('Referer', '')}\n"
                f"error={str(exc) if exc else 'sem exceção para a aplicação '}"
            )

            logger.error(mensagem)
            if not settings.DEBUG:
                enviar_email_generico("Erro encontrado na aplicação", mensagem)

        except Exception as e:
            logger.error(f"Falha ao enviar email de erro: {e}")