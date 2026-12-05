"""Cifrado de datos personales sensibles en la base de datos (RQ-12, Ley N.º 29733).

Se usa Fernet (AES-128 en modo CBC con HMAC), de la biblioteca de código abierto
«cryptography». La clave se deriva de la variable FIELD_ENCRYPTION_KEY.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.db import models

_PREFIJO = "enc$"


def _fernet():
    clave = hashlib.sha256(settings.FIELD_ENCRYPTION_KEY.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(clave))


def cifrar(texto):
    if texto in (None, ""):
        return texto
    return _PREFIJO + _fernet().encrypt(str(texto).encode()).decode()


def descifrar(valor):
    if not valor or not str(valor).startswith(_PREFIJO):
        return valor
    try:
        return _fernet().decrypt(valor[len(_PREFIJO):].encode()).decode()
    except InvalidToken:
        return "[no se pudo descifrar]"


class CampoCifrado(models.TextField):
    """Campo de texto que se guarda cifrado y se lee descifrado de forma transparente."""

    def from_db_value(self, value, expression, connection):
        return descifrar(value)

    def to_python(self, value):
        return descifrar(value) if isinstance(value, str) else value

    def value_to_string(self, obj):
        # En los respaldos JSON el dato viaja cifrado, no en texto plano
        return cifrar(self.value_from_object(obj))

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if value in (None, "") or str(value).startswith(_PREFIJO):
            return value
        return cifrar(value)
