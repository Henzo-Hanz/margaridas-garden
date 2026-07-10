"""
Utilitarios de notificacao de erro, middleware e sessoes de login.

Fornece:
    - notify_error(): envia email para o admin com contexto do request
    - ErrorNotificationMiddleware: captura 500s e excecoes nao tratadas
    - LoginSessionMiddleware: registra logins e atualiza atividade

Nota: Notificacoes so sao enviadas em modo de producao
(settings.DEBUG = False).
"""

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver
import logging
import traceback
import sys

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
            f"user_id={request.user.pk}"
            if not isinstance(request.user, AnonymousUser)
            else "nao logado/desconhecido"
        )

        user_agent = request.headers.get('User-Agent', '')
        referer = request.headers.get('Referer', '')
        path = request.path
        method = request.method

        txt_msg = (
            f"view={view}\n"
            f"path={path} | method={method}\n"
            f"user={user_label} | ip={ip}\n"
            f"user_agent={user_agent}\n"
            f"referer={referer}\n"
            f"error={error_message}"
        )

        html_msg = f"""<html><body style="font-family:sans-serif;padding:20px;max-width:600px">
<h2 style="color:#c0392b">Erro: {error_type}</h2>
<table style="border-collapse:collapse;width:100%">
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Tipo</td><td style="padding:8px;border:1px solid #ddd">{error_type}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">View</td><td style="padding:8px;border:1px solid #ddd">{view}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Path</td><td style="padding:8px;border:1px solid #ddd">{path} ({method})</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Usuário</td><td style="padding:8px;border:1px solid #ddd">{user_label}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">IP</td><td style="padding:8px;border:1px solid #ddd">{ip}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">User-Agent</td><td style="padding:8px;border:1px solid #ddd" style="font-size:0.8em">{user_agent}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Referer</td><td style="padding:8px;border:1px solid #ddd">{referer}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Erro</td><td style="padding:8px;border:1px solid #ddd;color:#c0392b"><pre style="white-space:pre-wrap;margin:0">{error_message}</pre></td></tr>
</table>
</body></html>"""

        logger.error(txt_msg)
        if not settings.DEBUG:
            assunto = f"[Margarida's Garden] Erro: {error_type} — {path}"
            enviar_email_generico(assunto, txt_msg, html_message=html_msg)

    except Exception as e:
        logger.error(f"Falha ao enviar notificacao de erro: {e}")


from django.core.signals import got_request_exception


def _capture_exception(sender, request, **kwargs):
    exc_info = sys.exc_info()
    exc = exc_info[1] if exc_info and exc_info[1] else None
    if exc is not None:
        tb = "".join(traceback.format_exception(*exc_info)) if exc_info[2] else str(exc)
        request._caught_exception = tb


class ErrorNotificationMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        got_request_exception.connect(_capture_exception, weak=False)

    def __call__(self, request):
        try:
            response = self.get_response(request)
            if response.status_code == 500:
                exc_info = sys.exc_info()
                exc = exc_info[1] if exc_info and exc_info[1] else None
                if exc:
                    msg = "".join(traceback.format_exception(*exc_info))
                else:
                    msg = getattr(request, '_caught_exception', None)
                notify_error(request, msg or "sem excecao para a aplicacao", error_type="http_500")
            return response
        except Exception as exc:
            tb = traceback.format_exc()
            notify_error(request, f"{type(exc).__name__}: {exc}\n\n{tb}", error_type="unhandled_exception")
            raise


@receiver(user_logged_in)
def record_login_session(sender, request, user, **kwargs):
    """Signal handler: registra sessao de login no banco."""
    from core.models import LoginSession
    LoginSession.record_login(user, request)


class LoginSessionMiddleware:
    """Atualiza last_activity da LoginSession a cada requisicao.

    Deve ser inserido depois da AuthenticationMiddleware no
    MIDDLEWARE setting para garantir que request.user exista.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if request.user.is_authenticated and request.session.session_key:
            from core.models import LoginSession
            LoginSession.objects.filter(
                user=request.user,
                session_key=request.session.session_key
            ).update(
                last_activity=__import__('django.utils.timezone', fromlist=['now']).now()
            )

        return response
