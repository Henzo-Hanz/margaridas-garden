from django.urls import path
from .views import index, login, cadastro, dashboard

urlpatterns = [
    path("", index),
    path("login/", login),
    path("cadastro/", cadastro),
    path("dashboard/", dashboard),
]
