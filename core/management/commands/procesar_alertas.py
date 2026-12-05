from django.core.management.base import BaseCommand

from core.alertas import procesar_alertas


class Command(BaseCommand):
    help = "Emite las alertas de 24 h y los escalamientos de 40 h de las incidencias sin atención."

    def handle(self, *args, **opts):
        a, e = procesar_alertas()
        self.stdout.write(self.style.SUCCESS(f"Alertas emitidas: {a} · escalamientos: {e}"))
