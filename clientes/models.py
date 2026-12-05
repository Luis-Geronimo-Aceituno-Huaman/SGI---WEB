from datetime import date

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

ruc_valido = RegexValidator(r"^(10|15|17|20)\d{9}$", "El RUC debe tener 11 dígitos y empezar con 10, 15, 17 o 20.")


class Cliente(models.Model):
    ESTADOS = [("activo", "Activo"), ("inactivo", "Inactivo")]
    razon_social = models.CharField("razón social", max_length=200)
    ruc = models.CharField("RUC", max_length=11, unique=True, validators=[ruc_valido],
                           error_messages={"unique": "Ya existe un cliente registrado con este RUC."})
    rubro = models.CharField(max_length=100, blank=True)
    direccion = models.CharField("dirección", max_length=250, blank=True)
    distrito = models.CharField(max_length=80, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    email = models.EmailField("correo", blank=True)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="activo")
    notas = models.TextField(blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["razon_social"]
        verbose_name = "cliente"

    def __str__(self):
        return self.razon_social


class Contacto(models.Model):
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="contactos")
    nombre = models.CharField(max_length=150)
    cargo = models.CharField(max_length=100, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    email = models.EmailField("correo", blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "contacto"

    def __str__(self):
        return f"{self.nombre} ({self.cliente})"


class Contrato(models.Model):
    ESTADOS = [("vigente", "Vigente"), ("resuelto", "Resuelto")]
    cliente = models.ForeignKey(Cliente, on_delete=models.CASCADE, related_name="contratos")
    codigo = models.CharField("código", max_length=30, unique=True)
    descripcion = models.CharField("objeto del contrato", max_length=250)
    fecha_inicio = models.DateField("fecha de inicio")
    fecha_fin = models.DateField("fecha de fin")
    monto_mensual = models.DecimalField("monto mensual (S/)", max_digits=12, decimal_places=2, default=0)
    estado = models.CharField(max_length=10, choices=ESTADOS, default="vigente")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["fecha_fin"]
        verbose_name = "contrato"

    def __str__(self):
        return f"{self.codigo} · {self.cliente}"

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError({"fecha_fin": "La fecha de fin no puede ser anterior a la de inicio."})

    @property
    def dias_para_vencer(self):
        return (self.fecha_fin - date.today()).days

    @property
    def situacion(self):
        if self.estado == "resuelto":
            return "Resuelto"
        d = self.dias_para_vencer
        if d < 0:
            return "Vencido"
        if d <= settings.DIAS_AVISO_VENCIMIENTO:
            return "Por vencer"
        return "Vigente"
