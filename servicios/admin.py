from django.contrib import admin

from .models import Asignacion, HistorialEstado, Servicio, Supervision

admin.site.register([Servicio, Asignacion, HistorialEstado, Supervision])
