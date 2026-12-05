from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"
    verbose_name = "Núcleo"

    def ready(self):
        # Modelos cuyos cambios quedan en el registro de auditoría (RQ-11, HU-16)
        from clientes.models import Cliente, Contacto, Contrato
        from incidencias.models import Incidencia
        from personal.models import DocumentoTrabajador, Trabajador
        from seguridad.auditoria import auditar_modelo
        from servicios.models import Asignacion, Servicio
        for m in (Cliente, Contacto, Contrato, Trabajador, DocumentoTrabajador, Servicio, Asignacion, Incidencia):
            auditar_modelo(m)
