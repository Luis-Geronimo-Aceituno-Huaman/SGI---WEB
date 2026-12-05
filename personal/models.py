from datetime import date

from django.conf import settings
from django.db import models

from core.archivos import AdjuntoMixin
from core.cifrado import CampoCifrado


class Trabajador(models.Model):
    ESTADOS = [("activo", "Activo"), ("cesado", "Cesado")]
    codigo = models.CharField("código", max_length=12, unique=True)
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    cargo = models.CharField(max_length=80)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="activo")
    fecha_ingreso = models.DateField("fecha de ingreso", null=True, blank=True)
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="trabajador", help_text="Solo si el trabajador usa la plataforma (rol Operativo).")
    # Datos personales: cifrados en la base y visibles solo para RR. HH. y Administrador (RQ-12, HU-18)
    dni = CampoCifrado("DNI", blank=True)
    telefono = CampoCifrado("teléfono", blank=True)
    direccion = CampoCifrado("dirección", blank=True)
    fecha_nacimiento = CampoCifrado("fecha de nacimiento", blank=True, help_text="Formato dd/mm/aaaa")
    contacto_emergencia = CampoCifrado("contacto de emergencia", blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["apellidos", "nombres"]
        verbose_name = "trabajador"
        verbose_name_plural = "trabajadores"

    def __str__(self):
        return f"{self.apellidos}, {self.nombres}"

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}"


class DocumentoTrabajador(AdjuntoMixin):
    TIPOS = [("salud", "Certificado de salud"), ("antecedentes", "Certificado de antecedentes"),
             ("contrato", "Contrato laboral"), ("sst", "Capacitación en seguridad y salud"), ("otro", "Otro")]
    trabajador = models.ForeignKey(Trabajador, on_delete=models.CASCADE, related_name="documentos")
    tipo = models.CharField(max_length=20, choices=TIPOS)
    descripcion = models.CharField("descripción", max_length=200, blank=True)
    fecha_emision = models.DateField("fecha de emisión", null=True, blank=True)
    fecha_vencimiento = models.DateField("fecha de vencimiento", null=True, blank=True)
    registrado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_vencimiento"]
        verbose_name = "documento del trabajador"
        verbose_name_plural = "documentos del personal"

    def __str__(self):
        return f"{self.get_tipo_display()} · {self.trabajador}"

    @property
    def dias_para_vencer(self):
        return (self.fecha_vencimiento - date.today()).days if self.fecha_vencimiento else None

    @property
    def situacion(self):
        d = self.dias_para_vencer
        if d is None:
            return "Sin vencimiento"
        if d < 0:
            return "Vencido"
        if d <= settings.DIAS_AVISO_VENCIMIENTO:
            return "Por vencer"
        return "Vigente"
