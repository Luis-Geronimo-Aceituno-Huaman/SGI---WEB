from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from seguridad.roles import ROLES


class Command(BaseCommand):
    help = "Crea los grupos que representan los roles de la plataforma."

    def handle(self, *args, **opts):
        for r in ROLES:
            Group.objects.get_or_create(name=r)
        self.stdout.write(self.style.SUCCESS(f"Roles disponibles: {', '.join(ROLES)}"))
