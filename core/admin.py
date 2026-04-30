from .models import User, Expense, Income, Credential
from .views import admin_site
from django.contrib import admin
from hijack.contrib.admin import HijackUserAdminMixin

@admin.register(User)
class UserAdmin(admin.ModelAdmin,HijackUserAdminMixin):
    list_display = ("id","username","password", "email")
    def get_hijack_user(self, obj):
        return obj.author


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "method", "user")

@admin.register(Income)
class IncomeAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "user")

@admin.register(Credential)
class CredentialAdmin(admin.ModelAdmin):
    list_display = ("service_name", "username", "user")



admin_site.register(User, UserAdmin)
admin_site.register(Expense, ExpenseAdmin)
admin_site.register(Income, IncomeAdmin)
admin_site.register(Credential, CredentialAdmin)