"""Alertas automáticas, avisos de vencimiento y notificaciones (RQ-10, HU-02, HU-07, HU-09)."""
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from seguridad import roles as R
from seguridad.roles import puede

from .models import Notificacion


def usuarios_con_rol(*nombres):
    User = get_user_model()
    return User.objects.filter(is_active=True, groups__name__in=nombres).distinct()


def notificar(usuarios, mensaje, enlace="", nivel="info"):
    for u in usuarios:
        if not u:
            continue
        Notificacion.objects.create(usuario=u, mensaje=mensaje[:250], enlace=enlace, nivel=nivel)
        if u.email and settings.EMAIL_HOST:
            try:
                send_mail("SGI · " + mensaje[:70], mensaje, settings.DEFAULT_FROM_EMAIL, [u.email], fail_silently=True)
            except Exception:  # el correo es opcional: la notificación interna ya quedó registrada
                pass


def procesar_alertas():
    """Marca y notifica las incidencias sin atención a las 24 h (alerta) y a las 40 h (escalamiento)."""
    from incidencias.models import Incidencia
    ahora = timezone.now()
    h_alerta = timedelta(hours=settings.HORAS_ALERTA_INCIDENCIA)
    h_escala = timedelta(hours=settings.HORAS_ESCALAMIENTO_INCIDENCIA)
    alertas = escalamientos = 0
    pendientes = Incidencia.objects.filter(estado__in=Incidencia.SIN_ATENCION)
    for inc in pendientes.filter(registrada_en__lte=ahora - h_alerta, alertada_en__isnull=True):
        inc.alertada_en = ahora
        inc.save(update_fields=["alertada_en"])
        url = reverse("incidencias:detalle", args=[inc.pk])
        notificar(list(usuarios_con_rol(R.JEFE_OP)) + [inc.responsable],
                  f"Alerta: {inc.codigo} ({inc.cliente}) lleva más de {settings.HORAS_ALERTA_INCIDENCIA} h sin atención.", url, "alerta")
        alertas += 1
    for inc in pendientes.filter(registrada_en__lte=ahora - h_escala, escalada_en__isnull=True):
        inc.escalada_en = ahora
        inc.save(update_fields=["escalada_en"])
        url = reverse("incidencias:detalle", args=[inc.pk])
        notificar(list(usuarios_con_rol(R.JEFE_OP, R.GERENCIA)),
                  f"Escalamiento: {inc.codigo} ({inc.cliente}) supera {settings.HORAS_ESCALAMIENTO_INCIDENCIA} h sin atención.", url, "urgente")
        escalamientos += 1
    return alertas, escalamientos


def alertas_para(user):
    """Lista de alertas vigentes que el usuario puede ver según su rol."""
    from clientes.models import Contrato
    from incidencias.models import Incidencia
    from personal.models import DocumentoTrabajador
    hoy = date.today()
    limite = hoy + timedelta(days=settings.DIAS_AVISO_VENCIMIENTO)
    salida = []
    if puede(user, "incidencias"):
        for inc in Incidencia.objects.filter(estado__in=Incidencia.SIN_ATENCION).select_related("cliente"):
            n = inc.nivel_alerta
            if n:
                salida.append({"nivel": "urgente" if n == "escalada" else "alerta",
                               "etiqueta": "Escalada" if n == "escalada" else "Sin atención",
                               "texto": f"{inc.codigo} · {inc.cliente} · {inc.horas_sin_atencion:.0f} h sin atención",
                               "enlace": reverse("incidencias:detalle", args=[inc.pk])})
    if puede(user, "contratos"):
        for c in Contrato.objects.filter(estado="vigente", fecha_fin__lte=limite).select_related("cliente"):
            vencido = c.fecha_fin < hoy
            salida.append({"nivel": "urgente" if vencido else "alerta", "etiqueta": "Vencido" if vencido else "Por vencer",
                           "texto": f"Contrato {c.codigo} · {c.cliente} · " + ("venció" if vencido else "vence") + f" el {c.fecha_fin:%d/%m/%Y}",
                           "enlace": reverse("clientes:detalle", args=[c.cliente_id])})
    if puede(user, "datos_personales"):
        for d in DocumentoTrabajador.objects.filter(fecha_vencimiento__lte=limite, trabajador__estado="activo").select_related("trabajador"):
            vencido = d.fecha_vencimiento < hoy
            salida.append({"nivel": "urgente" if vencido else "alerta", "etiqueta": "Vencido" if vencido else "Por vencer",
                           "texto": f"{d.get_tipo_display()} · {d.trabajador.nombre_completo} · {d.fecha_vencimiento:%d/%m/%Y}",
                           "enlace": reverse("personal:detalle", args=[d.trabajador_id])})
    orden = {"urgente": 0, "alerta": 1, "info": 2}
    return sorted(salida, key=lambda a: orden[a["nivel"]])
