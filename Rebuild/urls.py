"""
URL configuration for Rebuild project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""


from django.contrib import admin
from django.urls import path, include
# import secrets 
# Safe_url=secrets.token_urlsafe(128) 
# '''Gerar uma URL segura para o admin site, dificultando ataques de força bruta.
# A URL é gerada aleatoriamente a cada execução do servidor, garantindo que não seja previsível. 
# Isso ajuda a proteger contra tentativas de acesso não autorizado ao painel de administração.'''
# subistitua "admin" por "path(f'{Safe_url}', admin.site.urls)"


urlpatterns = [
    path("admin", admin.site.urls),
    path('hijack/', include('hijack.urls')),
    # importa todas as urls de rebuild/core (a aplicação), ou seja, apenas importa urls de cada projeto
    path("",include("core.urls")),
]

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"
handler403 = "core.views.handler403"