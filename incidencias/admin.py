from django.contrib import admin

from .models import Incidencia, Seguimiento

admin.site.register([Incidencia, Seguimiento])
