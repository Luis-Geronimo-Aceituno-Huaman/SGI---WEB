from django.apps import AppConfig


class SeguridadConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "seguridad"
    verbose_name = "Seguridad y accesos"

    def ready(self):
        from . import auditoria  # noqa: F401  (conecta las señales de sesión)
