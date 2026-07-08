"""
Utilitarios de email para o Margarida's Garden.

Fornece funcoes para envio de emails genericos e notificacao
de inicializacao/deploy para o administrador.
"""

from django.core.mail import send_mail
from django.conf import settings


def enviar_email_generico(assunto, mensagem, destinatarios=None, html_message=None):
    """Envia um email generico para um ou mais destinatarios.

    Args:
        assunto (str): Assunto do email.
        mensagem (str): Corpo do email em texto plano.
        destinatarios (list, optional): Lista de emails destinatarios.
            Se None, usa settings.EMAIL_ADMIN.
        html_message (str, optional): Versao HTML do corpo do email.

    Raises:
        Exception: Se o envio falhar (fail_silently=False).
    """
    if destinatarios is None:
        destinatarios = [settings.EMAIL_ADMIN]
    send_mail(
        subject=assunto,
        message=mensagem,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=destinatarios,
        html_message=html_message,
        fail_silently=False,
    )


def init_admin_email():
    """Envia notificacao de inicio do servidor para o administrador.

    So envia o email se a URL do admin mudou desde a ultima notificacao
    (comparando pelo valor do slug, nao por timestamp).

    Inclui:
        - Timestamp do startup
        - Modo Debug ativo ou nao
        - URL base da aplicacao
        - URL protegida do admin (via _current_secret)
    """
    from utils.admin_url import _current_secret
    from core.models import SiteConfig

    base_url = f"{settings.BASE_URL}{settings.ALLOWED_HOSTS[0]}".rstrip('/')
    admin_url = f"{base_url}/{_current_secret}/"

    config, _ = SiteConfig.objects.get_or_create(
        chave="last_notified_admin_slug",
        defaults={"valor": _current_secret}
    )

    if config.valor == _current_secret:
        return

    assunto = "[Margarida's Garden] Servidor Iniciado"
    timestamp = settings.TIME_NOW()
    debug = settings.DEBUG

    html_message = f"""<html><body style="font-family:sans-serif;padding:20px;max-width:600px">
<h2 style="color:#4DA63A">Margarida's Garden — Servidor Iniciado</h2>
<table style="border-collapse:collapse;width:100%">
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Timestamp</td><td style="padding:8px;border:1px solid #ddd">{timestamp}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Modo Debug</td><td style="padding:8px;border:1px solid #ddd">{'Ativado' if debug else 'Desativado'}</td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">URL Base</td><td style="padding:8px;border:1px solid #ddd"><a href="{base_url}/">{base_url}/</a></td></tr>
<tr><td style="padding:8px;border:1px solid #ddd;font-weight:bold">Admin</td><td style="padding:8px;border:1px solid #ddd"><a href="{admin_url}">{admin_url}</a></td></tr>
</table>
</body></html>"""

    mensagem = (
        f"Margarida's Garden — Servidor Iniciado\n\n"
        f"Timestamp: {timestamp}\n"
        f"Modo Debug: {debug}\n"
        f"URL Base: {base_url}/\n"
        f"Admin: {admin_url}\n"
    )
    enviar_email_generico(assunto, mensagem, html_message=html_message)

    config.valor = _current_secret
    config.save()


