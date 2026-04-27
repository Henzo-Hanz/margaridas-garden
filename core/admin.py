from django.contrib import admin
# from hijack.contrib.admin import HijackUserAdminMixin
# from . import models
# Register your models here.
from .models import User

class UserAdmin(admin.ModelAdmin):
    list_display = ("id","username","password", "email")


admin.site.register(User, UserAdmin)






# @admin.register(models.Post)
# class PostAdmin(HijackUserAdminMixin, admin.ModelAdmin):
#     def get_hijack_user(self, obj):
#         return obj.author