from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from core.models import LoginSession, RateLimitAuditLog, CredentialAccessLog, RateLimitCounter


class Command(BaseCommand):
    help = 'Remove dados expirados conforme politica de retencao LGPD'

    def handle(self, *args, **options):
        now = timezone.now()

        login_deleted, _ = LoginSession.objects.filter(
            logged_in_at__lt=now - timedelta(days=30)
        ).delete()
        self.stdout.write(f"Sessoes de login expiradas removidas: {login_deleted}")

        rate_deleted, _ = RateLimitAuditLog.objects.filter(
            timestamp__lt=now - timedelta(days=180)
        ).delete()
        self.stdout.write(f"Logs de rate limit expirados removidos: {rate_deleted}")

        access_deleted, _ = CredentialAccessLog.objects.filter(
            timestamp__lt=now - timedelta(days=365)
        ).delete()
        self.stdout.write(f"Logs de acesso a credenciais expirados removidos: {access_deleted}")

        counter_deleted, _ = RateLimitCounter.objects.filter(
            expires_at__lt=now
        ).delete()
        self.stdout.write(f"Contadores de rate limit expirados removidos: {counter_deleted}")

        self.stdout.write(self.style.SUCCESS("Limpeza de dados expirados concluida."))
