from django.conf import settings
from django.db import models
from django.utils import timezone

from clientes.models import Cliente
from servicios.models import Servicio


class Incidencia(models.Model):
    TIPOS = [("insumo", "Insumo faltante"), ("equipo", "Equipo averiado"), ("reclamo", "Reclamo del cliente"),
             ("ausencia", "Ausencia de personal"), ("seguridad", "Accidente o seguridad"), ("otro", "Otro")]
    PRIORIDADES = [("baja", "Baja"), ("media", "Media"), ("alta", "Alta")]
    ESTADOS = [("registrada", "Registrada"), ("asignada", "Asignada"), ("en_atencion", "En atención"),
               ("atendida", "Atendida"), ("cerrada", "Cerrada")]
    ABIERTAS = ("registrada", "asignada", "en_atencion", "atendida")
    SIN_ATENCION = ("registrada", "asignada")

    codigo = models.CharField("código", max_length=12, unique=True, editable=False)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="incidencias")
    servicio = models.ForeignKey(Servicio, null=True, blank=True, on_delete=models.SET_NULL, related_name="incidencias")
    tipo = models.CharField(max_length=12, choices=TIPOS)
    prioridad = models.CharField(max_length=6, choices=PRIORIDADES, default="media")
    descripcion = models.TextField("descripción")
    estado = models.CharField(max_length=12, choices=ESTADOS, default="registrada", db_index=True)
    registrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="incidencias_registradas")
    registrada_en = models.DateTimeField("registrada", default=timezone.now)
    responsable = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="incidencias_asignadas")
    asignada_en = models.DateTimeField(null=True, blank=True)
    atencion_iniciada_en = models.DateTimeField("inicio de la atención", null=True, blank=True)
    solucion = models.TextField("solución", blank=True)
    atendida_en = models.DateTimeField(null=True, blank=True)
    cerrada_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cerrada_en = models.DateTimeField(null=True, blank=True)
    alertada_en = models.DateTimeField("alerta de 24 h", null=True, blank=True)
    escalada_en = models.DateTimeField("escalamiento de 40 h", null=True, blank=True)

    class Meta:
        ordering = ["-registrada_en"]
        verbose_name = "incidencia"

    def __str__(self):
        return f"{self.codigo} · {self.cliente}"

    def save(self, *args, **kwargs):
        if not self.codigo:
            ultimo = Incidencia.objects.order_by("-id").values_list("id", flat=True).first() or 0
            self.codigo = f"INC-{ultimo + 1:05d}"
        super().save(*args, **kwargs)

    @property
    def abierta(self):
        return self.estado in self.ABIERTAS

    @property
    def horas_abierta(self):
        fin = self.cerrada_en or timezone.now()
        return (fin - self.registrada_en).total_seconds() / 3600

    @property
    def horas_sin_atencion(self):
        if self.estado not in self.SIN_ATENCION:
            return 0
        return (timezone.now() - self.registrada_en).total_seconds() / 3600

    @property
    def tiempo_cierre_horas(self):
        if not self.cerrada_en:
            return None
        return round((self.cerrada_en - self.registrada_en).total_seconds() / 3600, 1)

    @property
    def cerrada_en_meta(self):
        t = self.tiempo_cierre_horas
        return t is not None and t <= settings.HORAS_META_CIERRE

    @property
    def nivel_alerta(self):
        h = self.horas_sin_atencion
        if h >= settings.HORAS_ESCALAMIENTO_INCIDENCIA:
            return "escalada"
        if h >= settings.HORAS_ALERTA_INCIDENCIA:
            return "alerta"
        return ""


class Seguimiento(models.Model):
    incidencia = models.ForeignKey(Incidencia, on_delete=models.CASCADE, related_name="seguimientos")
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    fecha = models.DateTimeField(default=timezone.now)
    accion = models.CharField("acción", max_length=300)

    class Meta:
        ordering = ["fecha"]
        verbose_name = "seguimiento"
