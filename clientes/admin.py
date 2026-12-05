from django.contrib import admin

from .models import Cliente, Contacto, Contrato

admin.site.register([Cliente, Contacto, Contrato])
