from django.urls import path

from . import views

app_name = "incidencias"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nueva/", views.nueva, name="nueva"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/asignar/", views.asignar, name="asignar"),
    path("<int:pk>/iniciar/", views.iniciar, name="iniciar"),
    path("<int:pk>/seguimiento/", views.seguimiento, name="seguimiento"),
    path("<int:pk>/atender/", views.atender, name="atender"),
    path("<int:pk>/cerrar/", views.cerrar, name="cerrar"),
    path("<int:pk>/reabrir/", views.reabrir, name="reabrir"),
]
