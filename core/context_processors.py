from django.urls import reverse

from seguridad.roles import puede, rol_principal

MENU = [
    ("Tablero", "core:tablero", "tablero", "▦"),
    ("Mis servicios", "servicios:mis_servicios", "mis_servicios", "▤"),
    ("Clientes", "clientes:lista", "clientes", "◫"),
    ("Contratos", "clientes:contratos", "contratos", "▭"),
    ("Personal", "personal:lista", "personal", "◉"),
    ("Servicios", "servicios:lista", "servicios", "▤"),
    ("Incidencias", "incidencias:lista", "incidencias", "⚑"),
    ("Reportes", "reportes:mensual", "reportes", "▥"),
    ("Auditoría", "seguridad:auditoria", "auditoria", "◷"),
    ("Usuarios", "seguridad:usuarios", "usuarios", "⚙"),
    ("Exportación y respaldo", "core:exportacion", "exportacion", "⇩"),
]


def navegacion(request):
    u = request.user
    if not u.is_authenticated:
        return {}
    items = []
    for nombre, url, modulo, icono in MENU:
        if puede(u, modulo):
            ruta = reverse(url)
            items.append({"nombre": nombre, "url": ruta, "icono": icono,
                          "activo": request.path.startswith(ruta) if ruta != "/" else request.path == "/"})
    return {
        "menu": items,
        "rol_usuario": rol_principal(u),
        "notificaciones_pendientes": u.notificaciones.filter(leida=False).count(),
    }
