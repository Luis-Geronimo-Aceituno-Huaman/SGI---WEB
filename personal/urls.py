from django.urls import path

from . import views

app_name = "personal"
urlpatterns = [
    path("", views.lista, name="lista"),
    path("nuevo/", views.form, name="nuevo"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/editar/", views.form, name="editar"),
    path("<int:pk>/documentos/", views.documento_agregar, name="documento_agregar"),
    path("documentos/<int:pk>/archivo/", views.documento_archivo, name="documento_archivo"),
    path("documentos/<int:pk>/eliminar/", views.documento_eliminar, name="documento_eliminar"),
]
