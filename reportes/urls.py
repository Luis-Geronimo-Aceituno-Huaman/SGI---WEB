from django.urls import path

from . import views

app_name = "reportes"
urlpatterns = [
    path("", views.mensual, name="mensual"),
    path("exportar/<str:formato>/", views.exportar, name="exportar"),
]
