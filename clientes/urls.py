from django.urls import path

from . import views

app_name = "clientes"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuevo/", views.form, name="nuevo"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/editar/", views.form, name="editar"),
    path("<int:pk>/contactos/", views.contacto_agregar, name="contacto_agregar"),
    path("contactos/<int:pk>/eliminar/", views.contacto_eliminar, name="contacto_eliminar"),
    path("contratos/", views.contratos, name="contratos"),
    path("contratos/nuevo/", views.contrato_form, name="contrato_nuevo"),
    path("contratos/<int:pk>/", views.contrato_form, name="contrato_editar"),
]
