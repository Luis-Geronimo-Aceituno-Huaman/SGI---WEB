from django.conf import settings
from django.db import models
from django.utils import timezone


class PerfilAcceso(models.Model):
    """Control de intentos fallidos y bloqueo de cuenta (HU-14)."""
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil_acceso")
    intentos_fallidos = models.PositiveSmallIntegerField(default=0)
    bloqueado_hasta = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "perfil de acceso"
        verbose_name_plural = "perfiles de acceso"

    @property
    def bloqueado(self):
        return bool(self.bloqueado_hasta and self.bloqueado_hasta > timezone.now())

    def __str__(self):
        return f"Acceso de {self.usuario}"


class RegistroAuditoria(models.Model):
    """Registro de auditoría de acciones clave (RQ-11, HU-16)."""
    ACCIONES = [
        ("login", "Inicio de sesión"), ("logout", "Cierre de sesión"), ("login_fallido", "Intento fallido"),
        ("bloqueo", "Cuenta bloqueada"), ("crear", "Creación"), ("modificar", "Modificación"),
        ("eliminar", "Eliminación"), ("cerrar_incidencia", "Cierre de incidencia"), ("exportar", "Exportación"),
        ("respaldo", "Respaldo"), ("ver_datos_personales", "Consulta de datos personales"),
    ]
    fecha = models.DateTimeField(default=timezone.now, db_index=True)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    usuario_texto = models.CharField("usuario", max_length=150, blank=True)
    accion = models.CharField(max_length=30, choices=ACCIONES, db_index=True)
    entidad = models.CharField(max_length=60, blank=True)
    objeto_id = models.CharField(max_length=40, blank=True)
    descripcion = models.CharField(max_length=300, blank=True)
    cambios = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-fecha"]
        verbose_name = "registro de auditoría"
        verbose_name_plural = "registro de auditoría"

    def __str__(self):
        return f"{self.fecha:%d/%m/%Y %H:%M} · {self.usuario_texto} · {self.get_accion_display()}"
