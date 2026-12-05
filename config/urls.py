from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "SGI · Administración técnica"
admin.site.site_title = "SGI"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cuenta/", include("seguridad.urls")),
    path("clientes/", include("clientes.urls")),
    path("personal/", include("personal.urls")),
    path("servicios/", include("servicios.urls")),
    path("incidencias/", include("incidencias.urls")),
    path("reportes/", include("reportes.urls")),
    path("", include("core.urls")),
]

handler403 = "core.views.error_403"
handler404 = "core.views.error_404"
handler500 = "core.views.error_500"
