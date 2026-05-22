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
import secrets

Safe_url = secrets.token_urlsafe(128)
"""URL unica para acesso ao admin (nao implementada - admin em /admin/)."""

urlpatterns = [
    path('admin/', admin_site.urls),
    path('hijack/', include('hijack.urls')),
    path("", include("core.urls")),
]

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"
handler403 = "core.views.handler403"