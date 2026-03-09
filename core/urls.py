from django.urls import path
from .views import index, login, cadastro, dashboard, treasury, garden, logout

urlpatterns = [
    path("", index),
    path("login/", login),
    path("cadastro/", cadastro),
    path("dashboard/", dashboard),
    path("treasury/", treasury),
    path("garden/", garden),
    path("logout/", logout),
]
