from django.contrib import admin
from .models import User, Expense, Income, Credential
from .views import admin_site
from hijack.contrib import admin as hijack_admin

class UserAdmin(admin.ModelAdmin,hijack_admin.HijackUserAdminMixin):
    list_display = ("id","username","password", "email")

# class UserAdmin(admin.ModelAdmin):
#     list_display = ("id","username","password", "email")

class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "method", "user")

class IncomeAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "user")

class CredentialAdmin(admin.ModelAdmin):
    list_display = ("service_name", "username", "user")

admin_site.register(User, UserAdmin)
admin_site.register(Expense, ExpenseAdmin)
admin_site.register(Income, IncomeAdmin)
admin_site.register(Credential, CredentialAdmin)

# admin.site.register(User, UserAdmin)
# admin.site.register(Expense, ExpenseAdmin)
# admin.site.register(Income, IncomeAdmin)
# admin.site.register(Credential, CredentialAdmin)