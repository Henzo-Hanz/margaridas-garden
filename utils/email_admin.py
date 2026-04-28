from django.core.mail import send_mail
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from rebuild.settings import EMAIL_ADMIN
from rebuild.settings import ALLOWED_HOSTS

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
    """Função para enviar um e-mail de teste ao administrador."""
    mensagem = f"""O servidor foi iniciado às {settings.TIME_NOW} e está funcionando no host {ALLOWED_HOSTS}.
            no link {settings.BASE_URL}{settings.ALLOWED_HOSTS[1]} com {settings.ERRORS}"""
    assunto = "Status do Server"
    
                
    enviar_email_generico(assunto, mensagem)