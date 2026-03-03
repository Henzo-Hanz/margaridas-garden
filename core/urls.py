from django.urls import path
from .views import index, login

urlpatterns = [
    path('', index),
    # esse path esta fazendo a validação em JS, fix that "POST /api/auth/login HTTP/1.1" 404 2511
    path('login/', login),
]