"""Funciones y señales del registro de auditoría."""
from django.contrib.auth.signals import user_logged_in, user_logged_out
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from django.forms.models import model_to_dict

from .middleware import ip_actual, usuario_actual
from .models import RegistroAuditoria

# Campos que nunca se copian al registro (datos personales cifrados y archivos)
CAMPOS_OCULTOS = {"dni", "telefono", "direccion", "contacto_emergencia", "fecha_nacimiento", "archivo_datos", "password"}


def registrar(accion, descripcion="", entidad="", objeto_id="", cambios=None, usuario=None, ip=None):
    u = usuario or usuario_actual()
    RegistroAuditoria.objects.create(
        usuario=u if (u and u.is_authenticated) else None,
        usuario_texto=(u.get_username() if (u and u.is_authenticated) else (str(u) if u else "sistema")),
        accion=accion, entidad=entidad, objeto_id=str(objeto_id or ""),
        descripcion=descripcion[:300], cambios=cambios or {}, ip=ip or ip_actual(),
    )


def _foto(instance):
    datos = model_to_dict(instance)
    return {k: (str(v) if v is not None else "") for k, v in datos.items() if k not in CAMPOS_OCULTOS}


def auditar_modelo(modelo):
    """Registra creación, modificación (con valor anterior y nuevo) y eliminación."""
    nombre = modelo._meta.verbose_name

    @receiver(pre_save, sender=modelo, weak=False)
    def _antes(sender, instance, **kw):
        if instance.pk:
            previo = sender.objects.filter(pk=instance.pk).first()
            instance._auditoria_previo = _foto(previo) if previo else None
        else:
            instance._auditoria_previo = None

    @receiver(post_save, sender=modelo, weak=False)
    def _despues(sender, instance, created, **kw):
        actual = _foto(instance)
        if created:
            registrar("crear", f"Se creó {nombre}: {instance}", nombre, instance.pk)
            return
        previo = getattr(instance, "_auditoria_previo", None) or {}
        cambios = {k: {"antes": previo.get(k, ""), "despues": v} for k, v in actual.items() if previo.get(k, "") != v}
        sensibles = [c for c in CAMPOS_OCULTOS if c in [f.name for f in sender._meta.fields]]
        if cambios:
            registrar("modificar", f"Se modificó {nombre}: {instance}", nombre, instance.pk, cambios)
        elif sensibles:
            registrar("modificar", f"Se guardó {nombre}: {instance} (sin cambios visibles o solo datos protegidos)", nombre, instance.pk)

    @receiver(post_delete, sender=modelo, weak=False)
    def _borrado(sender, instance, **kw):
        registrar("eliminar", f"Se eliminó {nombre}: {instance}", nombre, instance.pk)


@receiver(user_logged_in)
def _login(sender, request, user, **kw):
    registrar("login", "Inicio de sesión correcto", "usuario", user.pk, usuario=user)


@receiver(user_logged_out)
def _logout(sender, request, user, **kw):
    if user:
        registrar("logout", "Cierre de sesión", "usuario", user.pk, usuario=user)
