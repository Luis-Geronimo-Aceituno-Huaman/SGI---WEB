import gzip
import tempfile
import time
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Restaura un respaldo generado por la plataforma (.json.gz). Reemplaza los datos actuales."

    def add_arguments(self, parser):
        parser.add_argument("archivo")
        parser.add_argument("--si", action="store_true", help="Confirma que desea reemplazar los datos actuales")

    def handle(self, *args, **o):
        ruta = Path(o["archivo"])
        if not ruta.exists():
            raise CommandError(f"No existe {ruta}")
        if not o["si"]:
            raise CommandError("La restauración reemplaza los datos actuales. Repita el comando con --si para confirmar.")
        inicio = time.time()
        datos = gzip.decompress(ruta.read_bytes()) if ruta.suffix == ".gz" else ruta.read_bytes()
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
            tmp.write(datos)
        with transaction.atomic():
            call_command("flush", "--no-input")
            call_command("loaddata", tmp.name)
        Path(tmp.name).unlink(missing_ok=True)
        self.stdout.write(self.style.SUCCESS(f"Respaldo restaurado en {time.time() - inicio:.1f} s."))
