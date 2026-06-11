"""
Utilitarios de email para o Margarida's Garden.

Fornece funcoes para envio de emails genericos e notificacao
de inicializacao/deploy para o administrador.

Nota: O import 'from Rebuild import settings' sobrescreve
'django.conf.settings' intencionalmente para acesso direto
as configuracoes do projeto.
"""

from django.core.mail import send_mail
from django.conf import settings 
from Rebuild import settings


def enviar_email_generico(assunto, mensagem, destinatarios=None):
    """Envia um email generico para um ou mais destinatarios.

    Args:
        assunto (str): Assunto do email.
        mensagem (str): Corpo do email em texto plano.
        destinatarios (list, optional): Lista de emails destinatarios.
            Se None, usa settings.EMAIL_ADMIN.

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
        fail_silently=False,
    )


def init_admin_email():
    """Envia notificacao de inicio do servidor para o administrador.

    Inclui:
        - Timestamp do startup (settings.TIME_NOW)
        - Modo Debug ativo ou nao
        - URL base da aplicacao
        - URL protegida do admin (via _current_secret)

    Nota: Esta funcao e chamada automaticamente em Is_Cold_Start.ready()
    quando um novo deploy e detectado.
    """
    from utils.admin_url import _current_secret

    mensagem = (
        f"O servidor foi iniciado as {settings.TIME_NOW} \n\n"
        f"modo Debug: {settings.DEBUG}.\n\n"
        f"Link to index: {settings.BASE_URL}\n\n"
        f"Link protegido para admin: {settings.BASE_URL}/{_current_secret}/\n\n"
    )
    assunto = "Status do Server"
    enviar_email_generico(assunto, mensagem)


