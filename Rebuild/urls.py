"""
URLs raiz do projeto Rebuild (Margarida's Garden).

Inclui:
    - Admin personalizado (honeypoted_admin) em /admin/
    - Hijack (impersonacao de usuarios) em /hijack/
    - Todas as URLs do app core (incluindo APIs e pages)

Nota: Safe_url gera uma URL secreta para o admin, mas atualmente
nao esta sendo utilizada (admin permanece em /admin/).
"""

from django.urls import path, include
from core.views import admin_site
from utils.admin_url import _current_secret
from django.contrib import admin

urlpatterns = [
    path(f'{_current_secret}/', admin_site.urls),
    path('hijack/', include('hijack.urls')),
    path('admin/', admin.site.urls),
    path("", include("core.urls")),
]

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"
handler403 = "core.views.handler403"