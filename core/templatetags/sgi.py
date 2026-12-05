from django import template
from django.utils.html import format_html

register = template.Library()

COLORES = {
    # servicios
    "programado": "celeste", "en_curso": "ambar", "completado": "verde", "cancelado": "gris",
    # incidencias
    "registrada": "celeste", "asignada": "celeste", "en_atencion": "ambar", "atendida": "ambar", "cerrada": "verde",
    # prioridades
    "alta": "rojo", "media": "ambar", "baja": "gris",
    # situaciones
    "Vigente": "verde", "Por vencer": "ambar", "Vencido": "rojo", "Resuelto": "gris", "Sin vencimiento": "gris",
    "activo": "verde", "inactivo": "gris", "cesado": "gris",
    "alerta": "ambar", "escalada": "rojo", "urgente": "rojo", "info": "celeste",
}


@register.simple_tag
def insignia(valor, texto=None):
    return format_html('<span class="b {}">{}</span>', COLORES.get(str(valor), "gris"), texto or valor)


@register.filter
def horas(valor):
    if valor is None or valor == "":
        return "—"
    return f"{valor:.1f} h".replace(".", ",")


@register.filter
def pct(valor):
    if valor is None:
        return "—"
    return f"{valor:.1f} %".replace(".", ",")


@register.filter
def soles(valor):
    try:
        return "S/ " + f"{float(valor):,.2f}".replace(",", " ").replace(".", ",")
    except (TypeError, ValueError):
        return "—"


@register.filter
def campo_tipo(campo):
    return campo.field.widget.__class__.__name__


@register.filter
def nombre(usuario, vacio="—"):
    """Nombre visible de un usuario; tolera valores vacíos."""
    if not usuario:
        return vacio
    return usuario.get_full_name() or usuario.username
