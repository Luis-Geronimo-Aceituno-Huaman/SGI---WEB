import gzip
import io
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from seguridad.auditoria import registrar


class Command(BaseCommand):
    help = "Genera un respaldo completo de la base de datos (JSON comprimido)."

    def add_arguments(self, parser):
        parser.add_argument("--carpeta", default="respaldos")
        parser.add_argument("--conservar", type=int, default=14, help="Cantidad de respaldos que se conservan")

    def handle(self, *args, **o):
        carpeta = Path(o["carpeta"])
        carpeta.mkdir(parents=True, exist_ok=True)
        buf = io.StringIO()
        call_command("dumpdata", "--natural-foreign", "--natural-primary", "--exclude=contenttypes", "--exclude=auth.permission",
                     "--exclude=sessions", "--exclude=admin.logentry", stdout=buf)
        archivo = carpeta / f"sgi_respaldo_{timezone.localtime():%Y%m%d_%H%M%S}.json.gz"
        archivo.write_bytes(gzip.compress(buf.getvalue().encode("utf-8")))
        for viejo in sorted(carpeta.glob("sgi_respaldo_*.json.gz"))[:-o["conservar"]]:
            viejo.unlink()
        registrar("respaldo", f"Respaldo automático {archivo.name}", usuario=None)
        self.stdout.write(self.style.SUCCESS(f"Respaldo generado: {archivo}"))
