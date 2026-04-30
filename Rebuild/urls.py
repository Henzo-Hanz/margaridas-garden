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

# import do django-admin padrão 
from django.contrib import admin

from django.urls import path, include

#admin personalizado com honeypot 
from core.views import admin_site

import secrets
#isso é necessário pois por não ser uma config built-in do django,
#ela não pode ser importada diretamente no settings, então importamos aqui
#e depois passamos para a url 
Safe_url = secrets.token_urlsafe(128)  # 



urlpatterns = [
    #path(f'{Safe_url}', admin_site.urls),
    path(f'{Safe_url}', admin.site.urls),  # admin padrão, para evitar problemas de acesso ao admin, caso o personalizado gere algum erro
    path('hijack/', include('hijack.urls')),
    # importa todas as urls de rebuild/core (a aplicação), ou seja, apenas importa urls de cada projeto
    path("",include("core.urls")),
]

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"
handler403 = "core.views.handler403"