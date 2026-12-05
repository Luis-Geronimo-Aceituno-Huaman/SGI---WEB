from django.urls import path

from . import views

app_name = "seguridad"
urlpatterns = [
    path("ingresar/", views.iniciar_sesion, name="login"),
    path("salir/", views.cerrar_sesion, name="logout"),
    path("clave/", views.CambiarClave.as_view(), name="cambiar_clave"),
    path("usuarios/", views.usuarios, name="usuarios"),
    path("usuarios/nuevo/", views.usuario_form, name="usuario_nuevo"),
    path("usuarios/<int:pk>/", views.usuario_form, name="usuario_editar"),
    path("usuarios/<int:pk>/desbloquear/", views.usuario_desbloquear, name="usuario_desbloquear"),
    path("auditoria/", views.auditoria, name="auditoria"),
]
