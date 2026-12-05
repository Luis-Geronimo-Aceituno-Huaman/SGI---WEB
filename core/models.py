from django.conf import settings
from django.db import models
from django.utils import timezone


class Notificacion(models.Model):
    """Aviso dentro de la plataforma (asignaciones, alertas y escalamientos)."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notificaciones")
    mensaje = models.CharField(max_length=250)
    enlace = models.CharField(max_length=200, blank=True)
    nivel = models.CharField(max_length=10, default="info", choices=[("info", "Información"), ("alerta", "Alerta"), ("urgente", "Urgente")])
    creada = models.DateTimeField(default=timezone.now)
    leida = models.BooleanField(default=False)

    class Meta:
        ordering = ["-creada"]
        verbose_name = "notificación"
        verbose_name_plural = "notificaciones"

    def __str__(self):
        return self.mensaje
