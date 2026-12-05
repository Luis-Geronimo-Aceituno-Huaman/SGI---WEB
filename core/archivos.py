"""Archivos adjuntos (fotos de supervisión y documentos del personal).

Los archivos se guardan dentro de la base de datos para que formen parte de los
respaldos y no se pierdan al redesplegar. Las imágenes se reducen a un máximo de
1600 px para ahorrar espacio.
"""
import io

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from PIL import Image, UnidentifiedImageError

TIPOS_PERMITIDOS = {"image/jpeg", "image/png", "image/webp", "application/pdf"}


def procesar_archivo(archivo, solo_imagen=False):
    """Valida tamaño y tipo; devuelve (nombre, tipo, bytes)."""
    limite = settings.MAX_ARCHIVO_MB * 1024 * 1024
    if archivo.size > limite:
        raise ValidationError(f"El archivo supera el máximo de {settings.MAX_ARCHIVO_MB} MB.")
    tipo = getattr(archivo, "content_type", "") or ""
    datos = archivo.read()
    if tipo == "application/pdf" and not solo_imagen:
        if not datos.startswith(b"%PDF"):
            raise ValidationError("El archivo no es un PDF válido.")
        return archivo.name, tipo, datos
    try:
        img = Image.open(io.BytesIO(datos))
        img.verify()
        img = Image.open(io.BytesIO(datos))
    except (UnidentifiedImageError, OSError):
        raise ValidationError("Solo se aceptan imágenes (JPG, PNG, WEBP)" + ("" if solo_imagen else " o PDF") + ".")
    img = img.convert("RGB")
    img.thumbnail((1600, 1600))
    salida = io.BytesIO()
    img.save(salida, format="JPEG", quality=82, optimize=True)
    nombre = archivo.name.rsplit(".", 1)[0] + ".jpg"
    return nombre, "image/jpeg", salida.getvalue()


class AdjuntoMixin(models.Model):
    archivo_nombre = models.CharField("nombre del archivo", max_length=200, blank=True)
    archivo_tipo = models.CharField("tipo de archivo", max_length=60, blank=True)
    archivo_datos = models.BinaryField("contenido", blank=True, null=True, editable=False)

    class Meta:
        abstract = True

    @property
    def tiene_archivo(self):
        return bool(self.archivo_datos)

    def guardar_archivo(self, archivo, solo_imagen=False):
        self.archivo_nombre, self.archivo_tipo, self.archivo_datos = procesar_archivo(archivo, solo_imagen)
