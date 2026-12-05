import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from seguridad.roles import ADMIN


class Command(BaseCommand):
    help = "Crea el usuario administrador inicial a partir de ADMIN_USUARIO, ADMIN_CLAVE y ADMIN_CORREO (si no existe)."

    def handle(self, *args, **opts):
        usuario, clave = os.environ.get("ADMIN_USUARIO"), os.environ.get("ADMIN_CLAVE")
        if not (usuario and clave):
            self.stdout.write("ADMIN_USUARIO o ADMIN_CLAVE no están definidos; no se crea el administrador.")
            return
        User = get_user_model()
        if User.objects.filter(username=usuario).exists():
            self.stdout.write(f"El usuario {usuario} ya existe.")
            return
        u = User.objects.create_superuser(usuario, os.environ.get("ADMIN_CORREO", ""), clave, first_name="Administrador")
        u.groups.add(Group.objects.get_or_create(name=ADMIN)[0])
        self.stdout.write(self.style.SUCCESS(f"Administrador {usuario} creado."))
