from datetime import datetime

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from clientes.models import Cliente, Contrato
from core.archivos import AdjuntoMixin
from personal.models import Trabajador


class Servicio(models.Model):
    TIPOS = [("limpieza", "Limpieza"), ("mantenimiento", "Mantenimiento"), ("conserjeria", "Conserjería"),
             ("jardineria", "Jardinería"), ("apoyo", "Apoyo administrativo"), ("otro", "Otro")]
    ESTADOS = [("programado", "Programado"), ("en_curso", "En curso"), ("completado", "Completado"), ("cancelado", "Cancelado")]
    codigo = models.CharField("código", max_length=12, unique=True, editable=False)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT, related_name="servicios")
    contrato = models.ForeignKey(Contrato, null=True, blank=True, on_delete=models.SET_NULL, related_name="servicios")
    tipo = models.CharField(max_length=20, choices=TIPOS)
    descripcion = models.CharField("descripción", max_length=250, blank=True)
    lugar = models.CharField("lugar o sede", max_length=200)
    fecha = models.DateField()
    hora_inicio = models.TimeField("hora de inicio")
    hora_fin = models.TimeField("hora de fin")
    supervisor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="servicios_supervisados")
    estado = models.CharField(max_length=12, choices=ESTADOS, default="programado")
    creado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha", "hora_inicio"]
        verbose_name = "servicio"

    def __str__(self):
        return f"{self.codigo} · {self.cliente} · {self.fecha:%d/%m/%Y}"

    def clean(self):
        if self.hora_inicio and self.hora_fin and self.hora_fin <= self.hora_inicio:
            raise ValidationError({"hora_fin": "La hora de fin debe ser posterior a la de inicio."})
        if self.contrato_id and self.cliente_id and self.contrato.cliente_id != self.cliente_id:
            raise ValidationError({"contrato": "El contrato no pertenece al cliente seleccionado."})

    def save(self, *args, **kwargs):
        if not self.codigo:
            ultimo = Servicio.objects.order_by("-id").values_list("id", flat=True).first() or 0
            self.codigo = f"SRV-{ultimo + 1:05d}"
        super().save(*args, **kwargs)

    def cambiar_estado(self, nuevo, usuario, comentario=""):
        """Cambia el estado y registra fecha y usuario del cambio (HU-05)."""
        anterior = self.estado
        if anterior == nuevo:
            return
        self.estado = nuevo
        self.save(update_fields=["estado"])
        HistorialEstado.objects.create(servicio=self, estado_anterior=anterior, estado_nuevo=nuevo,
                                       usuario=usuario, comentario=comentario)

    @property
    def inicio(self):
        return timezone.make_aware(datetime.combine(self.fecha, self.hora_inicio))


class HistorialEstado(models.Model):
    servicio = models.ForeignKey(Servicio, on_delete=models.CASCADE, related_name="historial")
    estado_anterior = models.CharField(max_length=12)
    estado_nuevo = models.CharField(max_length=12)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    fecha = models.DateTimeField(default=timezone.now)
    comentario = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "cambio de estado"
        verbose_name_plural = "historial de estados"

    def etiqueta(self, valor):
        return dict(Servicio.ESTADOS).get(valor, valor)


class Asignacion(models.Model):
    servicio = models.ForeignKey(Servicio, on_delete=models.CASCADE, related_name="asignaciones")
    trabajador = models.ForeignKey(Trabajador, on_delete=models.PROTECT, related_name="asignaciones")
    funcion = models.CharField("función en el servicio", max_length=80, blank=True)
    asignado_por = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("servicio", "trabajador")]
        verbose_name = "asignación"
        verbose_name_plural = "asignaciones"

    def __str__(self):
        return f"{self.trabajador} → {self.servicio.codigo}"

    def clean(self):
        """Impide asignar a un trabajador a dos servicios que se cruzan en el horario (HU-04)."""
        if not (self.servicio_id and self.trabajador_id):
            return
        if self.trabajador.estado != "activo":
            raise ValidationError("El trabajador no está activo.")
        s = self.servicio
        cruces = (Asignacion.objects.filter(trabajador_id=self.trabajador_id, servicio__fecha=s.fecha,
                                            servicio__hora_inicio__lt=s.hora_fin, servicio__hora_fin__gt=s.hora_inicio)
                  .exclude(servicio__estado="cancelado").exclude(pk=self.pk).exclude(servicio_id=s.pk))
        if cruces.exists():
            otro = cruces.first().servicio
            raise ValidationError(f"{self.trabajador.nombre_completo} ya está asignado a {otro.codigo} "
                                  f"({otro.hora_inicio:%H:%M}–{otro.hora_fin:%H:%M}) en el mismo horario.")


class Supervision(AdjuntoMixin):
    """Registro de la supervisión en campo con lista de verificación y foto (HU-06)."""
    servicio = models.ForeignKey(Servicio, on_delete=models.CASCADE, related_name="supervisiones")
    supervisor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="supervisiones")
    fecha = models.DateTimeField(default=timezone.now)
    asistencia_completa = models.BooleanField("asistencia completa del personal", default=True)
    epp_correcto = models.BooleanField("uniforme y equipo de protección", default=True)
    protocolo_cumplido = models.BooleanField("áreas atendidas según protocolo", default=True)
    insumos_completos = models.BooleanField("insumos completos", default=True)
    calificacion = models.PositiveSmallIntegerField("calificación general (1 a 5)", default=5)
    observacion = models.TextField("observación", blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "supervisión"
        verbose_name_plural = "supervisiones"

    def __str__(self):
        return f"Supervisión de {self.servicio.codigo} · {self.fecha:%d/%m/%Y %H:%M}"

    @property
    def conforme(self):
        return all([self.asistencia_completa, self.epp_correcto, self.protocolo_cumplido, self.insumos_completos])
