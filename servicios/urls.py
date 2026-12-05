from django.urls import path

from . import views

app_name = "servicios"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuevo/", views.form, name="nuevo"),
    path("mis-servicios/", views.mis_servicios, name="mis_servicios"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/editar/", views.form, name="editar"),
    path("<int:pk>/estado/", views.cambiar_estado, name="estado"),
    path("<int:pk>/asignar/", views.asignar, name="asignar"),
    path("asignaciones/<int:pk>/quitar/", views.quitar_asignacion, name="quitar_asignacion"),
    path("<int:pk>/supervisar/", views.supervisar, name="supervisar"),
    path("supervisiones/<int:pk>/foto/", views.foto_supervision, name="foto"),
]
