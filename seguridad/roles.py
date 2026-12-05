"""Roles y matriz de accesos con mínimo privilegio (RQ-06, HU-13, HU-18).

Cada usuario pertenece a un grupo de Django con el nombre del rol. La matriz indica,
para cada módulo, qué roles pueden ver y cuáles pueden modificar. Es el único lugar
donde se definen los permisos, de modo que cambiar un acceso es cambiar esta tabla.
"""
ADMIN = "Administrador"
GERENCIA = "Gerencia"
JEFE_OP = "Jefe de operaciones"
SUPERVISOR = "Supervisor"
COMERCIAL = "Comercial"
RRHH = "Recursos Humanos"
OPERATIVO = "Operativo"

ROLES = [ADMIN, GERENCIA, JEFE_OP, SUPERVISOR, COMERCIAL, RRHH, OPERATIVO]

DESCRIPCION_ROLES = {
    ADMIN: "Administra usuarios, respaldos y exportaciones; accede a todos los módulos.",
    GERENCIA: "Consulta el tablero, los reportes y el registro de auditoría (patrocinadora y Gerencia General).",
    JEFE_OP: "Gestiona servicios e incidencias, recibe alertas y escalamientos.",
    SUPERVISOR: "Programa servicios, asigna personal, registra supervisiones e incidencias.",
    COMERCIAL: "Gestiona clientes y contratos; consulta reportes comerciales.",
    RRHH: "Gestiona las fichas, los datos personales y los documentos del personal.",
    OPERATIVO: "Consulta sus servicios asignados y registra incidencias.",
}

TODOS = set(ROLES)
MATRIZ = {
    "tablero": {"ver": TODOS - {OPERATIVO}},
    "clientes": {"ver": {ADMIN, GERENCIA, COMERCIAL, JEFE_OP, SUPERVISOR}, "editar": {ADMIN, COMERCIAL}},
    "contratos": {"ver": {ADMIN, GERENCIA, COMERCIAL, JEFE_OP}, "editar": {ADMIN, COMERCIAL}},
    "personal": {"ver": {ADMIN, GERENCIA, RRHH, JEFE_OP, SUPERVISOR}, "editar": {ADMIN, RRHH}},
    "datos_personales": {"ver": {ADMIN, RRHH}, "editar": {ADMIN, RRHH}},
    "servicios": {"ver": {ADMIN, GERENCIA, JEFE_OP, SUPERVISOR, COMERCIAL}, "editar": {ADMIN, JEFE_OP, SUPERVISOR}},
    "supervision": {"ver": {ADMIN, GERENCIA, JEFE_OP, SUPERVISOR}, "editar": {ADMIN, JEFE_OP, SUPERVISOR}},
    "mis_servicios": {"ver": {OPERATIVO}},
    "incidencias": {"ver": TODOS - {RRHH}, "registrar": TODOS - {RRHH, GERENCIA}, "gestionar": {ADMIN, JEFE_OP, SUPERVISOR}},
    "reportes": {"ver": {ADMIN, GERENCIA, JEFE_OP, COMERCIAL}},
    "auditoria": {"ver": {ADMIN, GERENCIA}},
    "usuarios": {"ver": {ADMIN}, "editar": {ADMIN}},
    "exportacion": {"ver": {ADMIN}},
}


def roles_de(user):
    if not user or not user.is_authenticated:
        return set()
    if user.is_superuser:
        return {ADMIN}
    if not hasattr(user, "_roles_cache"):
        user._roles_cache = set(user.groups.values_list("name", flat=True))
    return user._roles_cache


def puede(user, modulo, accion="ver"):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    permitidos = MATRIZ.get(modulo, {}).get(accion, set())
    return bool(roles_de(user) & permitidos)


def rol_principal(user):
    r = roles_de(user)
    for nombre in ROLES:
        if nombre in r:
            return nombre
    return "Sin rol"
