from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from core.models import LoginSession, RateLimitAuditLog, CredentialAccessLog


class Command(BaseCommand):
    help = 'Remove dados expirados conforme politica de retencao LGPD'

    def handle(self, *args, **options):
        now = timezone.now()

        login_deleted, _ = LoginSession.objects.filter(
            last_activity__lt=now - timedelta(days=90)
        ).exclude(last_activity=None).delete()
        self.stdout.write(f"Sessoes de login expiradas removidas: {login_deleted}")

        rate_deleted, _ = RateLimitAuditLog.objects.filter(
            timestamp__lt=now - timedelta(days=180)
        ).delete()
        self.stdout.write(f"Logs de rate limit expirados removidos: {rate_deleted}")

        access_deleted, _ = CredentialAccessLog.objects.filter(
            timestamp__lt=now - timedelta(days=365)
        ).delete()
        self.stdout.write(f"Logs de acesso a credenciais expirados removidos: {access_deleted}")

        self.stdout.write(self.style.SUCCESS("Limpeza de dados expirados concluida."))
