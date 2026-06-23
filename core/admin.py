"""
Configuracao do admin personalizado do Margarida's Garden.

Registra todos os modelos no AdminSite customizado (honeypoted_admin)
em vez do admin padrao do Django, permitindo maior controle de acesso.

Inclui:
    - Modelos da aplicacao: User, Expense, Income, Credential
    - Modelos nativos do Django: LogEntry, Group
    - Modelos do social-auth: UserSocialAuth, Nonce, Association
    - Mixin HijackUserAdminMixin para impersonacao de usuarios
"""

from .models import User, Expense, Income, Credential, CredentialAccessLog, RateLimitAuditLog, TrustedDevice
from .views import admin_site
from django.contrib import admin
from hijack.contrib.admin import HijackUserAdminMixin
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group
from social_django.models import UserSocialAuth, Nonce, Association
from admin_honeypot.models import LoginAttempt


class UserAdmin(HijackUserAdminMixin, admin.ModelAdmin):
    """Admin do modelo User com suporte a hijack.

    Security note: 'password' em list_display expoe o hash da senha
    na listagem. Em producao, considere usar um campo computado ou
    remover 'password' do list_display.
    """

    list_display = ("id", "username", "email")


class ExpenseAdmin(admin.ModelAdmin):
    """Admin do modelo Expense com campos mais relevantes em lista."""

    list_display = ("name", "value", "date", "method", "user")


class IncomeAdmin(admin.ModelAdmin):
    """Admin do modelo Income com campos mais relevantes em lista."""

    list_display = ("name", "value", "date", "user")


class CredentialAdmin(admin.ModelAdmin):
    """Admin do modelo Credential (senha criptografada nao exibida).

    O campo encrypted_password nao esta em list_display por seguranca.
    Apenas metadados como service_name e username sao exibidos.
    """

    list_display = ("service_name", "username", "user")

class CredentialAccessLogAdmin(admin.ModelAdmin):
    """Admin do log de auditoria de acesso a credenciais."""

    list_display = ("user", "credential", "action", "ip_address", "timestamp")
    list_filter = ("action", "timestamp")
    search_fields = ("user__username", "credential__service_name", "ip_address")
    readonly_fields = ("user", "credential", "action", "ip_address", "timestamp")


class RateLimitAuditLogAdmin(admin.ModelAdmin):
    """Admin do log de bloqueios por rate limiting."""
    list_display  = ("event_type", "ip_address", "action", "attempt_count", "path", "timestamp")
    list_filter   = ("event_type", "timestamp")
    search_fields = ("ip_address", "action", "path")
    readonly_fields = (
        "event_type", "ip_address", "email_hash",
        "action", "attempt_count", "timestamp", "user_agent", "path"
    )
    ordering = ("-timestamp",)


class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ('username', 'ip_address','user_agent' ,'session_key', 'timestamp',)
    search_fields = ('username', 'ip_address')
    ordering = ('-timestamp',)

class UserSocialAuthAdmin(admin.ModelAdmin):
    list_display = (
        "id",              
        "user",
        "provider",        
        "uid",              
        "extra_data",      
    )

# Registro dos modelos no admin personalizado
admin_site.register(User, UserAdmin)
admin_site.register(Expense, ExpenseAdmin)
admin_site.register(Income, IncomeAdmin)
admin_site.register(Credential, CredentialAdmin)
admin_site.register(LogEntry)
admin_site.register(Group)
admin_site.register(UserSocialAuth, UserSocialAuthAdmin)
admin_site.register(Nonce)
admin_site.register(Association)
admin_site.register(CredentialAccessLog, CredentialAccessLogAdmin)
admin_site.register(RateLimitAuditLog, RateLimitAuditLogAdmin)
admin_site.register(LoginAttempt, LoginAttemptAdmin)


class TrustedDeviceAdmin(admin.ModelAdmin):
    list_display = ("user", "method", "device_hash_short", "trusted_at", "expires_at", "interval_days")
    list_filter = ("method", "trusted_at", "expires_at")
    search_fields = ("user__username", "user__email")
    readonly_fields = ("device_hash", "trusted_at", "last_used_at")

    @admin.display(description="Device Hash (primeiros 12)")
    def device_hash_short(self, obj):
        return obj.device_hash[:12] + "..."


admin_site.register(TrustedDevice, TrustedDeviceAdmin)
