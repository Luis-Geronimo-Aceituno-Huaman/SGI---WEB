from django.urls import path

from . import views

app_name = "core"
urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("tablero/", views.tablero, name="tablero"),
    path("alertas/", views.alertas, name="alertas"),
    path("notificaciones/", views.notificaciones, name="notificaciones"),
    path("notificaciones/<int:pk>/", views.notificacion_abrir, name="notificacion_abrir"),
    path("notificaciones/marcar-leidas/", views.notificaciones_leidas, name="notificaciones_leidas"),
    path("exportacion/", views.exportacion, name="exportacion"),
    path("exportacion/datos.zip", views.exportar_todo, name="exportar_todo"),
    path("exportacion/respaldo.json.gz", views.descargar_respaldo, name="respaldo"),
    path("salud/", views.salud, name="salud"),
]
