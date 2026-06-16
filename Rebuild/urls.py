"""
URLs raiz do projeto Rebuild (Margarida's Garden).

Inclui:
    - Admin real em URL secreta rotativa (derivada de SECRET_KEY + tempo)
    - Fake admin honeypot em /admin/ (admin_honeypot)
    - Hijack (impersonacao de usuarios) em /hijack/
    - Todas as URLs do app core (incluindo APIs e pages)

O admin real usa um path converter que valida dinamicamente
se o slug pertence a janela atual ou anterior, evitando que
a URL se torne inacessivel apos 7 dias.
"""

from django.urls import path, include
from core.views import admin_site
from utils.admin_url import _current_secret, _previous_secret


urlpatterns = [
    # honeypoted admin
    path('admin/', include('admin_honeypot.urls', namespace='admin_honeypot')),
    # real admin: registra slug atual + anterior (14 dias de cobertura)
    path(f'{_current_secret}/', admin_site.urls),
    path(f'{_previous_secret}/', admin_site.urls),
    # hijack lib
    path('hijack/', include('hijack.urls')),
    # apliccation urls
    path("", include("core.urls")),
]

handler404 = "core.views.handler404"
handler500 = "core.views.handler500"
handler403 = "core.views.handler403"