# admin.py
from .models import User, Expense, Income, Credential
from .views import admin_site
from django.contrib import admin
from hijack.contrib.admin import HijackUserAdminMixin
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group
from social_django.models import UserSocialAuth, Nonce, Association



class UserAdmin(HijackUserAdminMixin, admin.ModelAdmin):  # mixin primeiro
    list_display = ("id", "username", "password", "email")


class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "method", "user")

class IncomeAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "user")

class CredentialAdmin(admin.ModelAdmin):
    list_display = ("service_name", "username", "user")


# Registra apenas no seu site customizado
admin_site.register(User, UserAdmin)
admin_site.register(Expense, ExpenseAdmin)
admin_site.register(Income, IncomeAdmin)
admin_site.register(Credential, CredentialAdmin)

admin_site.register(LogEntry)
admin_site.register(Group)

admin_site.register(UserSocialAuth)
admin_site.register(Nonce)
admin_site.register(Association)

admin_site