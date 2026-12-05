from django.contrib import admin

from .models import DocumentoTrabajador, Trabajador


@admin.register(Trabajador)
class TrabajadorAdmin(admin.ModelAdmin):
    list_display = ("codigo", "apellidos", "nombres", "cargo", "estado")
    search_fields = ("codigo", "apellidos", "nombres")


admin.site.register(DocumentoTrabajador)
