# admin.py

# cada um dos models criados, aqui serão importados para serem registrados no admin do django,
# para que seja possível visualizar os dados armazenados no banco de dados,
# e também para facilitar a manipulação dos dados, como criar, editar e excluir registros.
from .models import User, Expense, Income, Credential

# importa o site customizado para registrar os models nele, ao invés do admin padrão do django
from .views import admin_site

#importa para poder instaciar as classes como UserAdmin e etc...
from django.contrib import admin

#importa para possibilitar o hijack, que permite ao admin logar como outro usuário para testar funcionalidades
#e resolver problemas, sem precisar da senha do usuário.
from hijack.contrib.admin import HijackUserAdminMixin

# importa as "tabelas padrão" do django admin para registrar no admin personalizado
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group

# importa as tabelas do social auth para registrar no admin personalizado
from social_django.models import UserSocialAuth, Nonce, Association

# cada list display define os campos que serão exibidos na listagem de cada model no admin,
# para facilitar a visualização dos dados,se ainda tiver dúvidas consulte: https://docs.djangoproject.com/en/6.0/ref/contrib/admin/#django.contrib.admin.ModelAdmin.empty_value_display


class UserAdmin(HijackUserAdminMixin, admin.ModelAdmin):  # mixin primeiro
    list_display = ("id", "username", "password", "email")


class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "method", "user")

class IncomeAdmin(admin.ModelAdmin):
    list_display = ("name", "value", "date", "user")

class CredentialAdmin(admin.ModelAdmin):
    list_display = ("service_name", "username", "user")


# Registra no admin personalizado

# models
admin_site.register(User, UserAdmin)
admin_site.register(Expense, ExpenseAdmin)
admin_site.register(Income, IncomeAdmin)
admin_site.register(Credential, CredentialAdmin)

# tabelas padrão do django admin
admin_site.register(LogEntry)
admin_site.register(Group)

#social auth tables
admin_site.register(UserSocialAuth)
admin_site.register(Nonce)
admin_site.register(Association)
