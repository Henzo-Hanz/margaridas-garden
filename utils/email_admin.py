from django.core.mail import send_mail
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from Rebuild import settings

from .error_collector import error_collector

def enviar_email_generico(assunto, mensagem, destinatarios=None):
    """Função genérica para enviar e-mails."""
    if destinatarios is None:
        destinatarios = [settings.EMAIL_ADMIN]  # define nas settings
    
    send_mail(
        subject=assunto,
        message=mensagem,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=destinatarios,
        fail_silently=False,  # False = levanta exceção se falhar
        #cc=[settings.EMAIL_COPY_1, settings.EMAIL_COPY_2],  # e-mails em cópia (opcional)
        #bcc=[settings.EMAIL_COPY_1, settings.EMAIL_COPY_2],  # e-mails em cópia (opcional)
    
    )

def init_admin_email():
    from Rebuild import urls
    """Função para enviar um e-mail de teste ao administrador e retornar status e rotas protegidas do servidor."""
    erros_formatados = error_collector.format_for_email()

    mensagem = (
        f"O servidor foi iniciado às {settings.TIME_NOW} \n\n"
        f"modo Debug: {settings.DEBUG}.\n\n"
        f"Link to index: {settings.BASE_URL}\n\n"
        f"Link protegido para admin: {settings.BASE_URL}/{urls.Safe_url}\n\n"
        f"=== ERROS REGISTRADOS ===\n"
        f"{erros_formatados}"
    )
    assunto = "Status do Server"
    
                
    enviar_email_generico(assunto, mensagem)

def enviar_erros_admin():
    """Envia apenas os erros acumulados e limpa o coletor."""
    if not error_collector.get_errors():
        return  # não envia e-mail se não houver erros

    mensagem = (
        f"=== ERROS DO SERVIDOR ===\n\n"
        f"{error_collector.format_for_email()}"
    )

    enviar_email_generico("⚠️ Erros no Servidor", mensagem)
    
    # se algum dia for necessário limpar, função ja implemnentada no coletor
    # error_collector.clear()  # 