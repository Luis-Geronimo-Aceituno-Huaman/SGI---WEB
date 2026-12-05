import csv
import gzip
import io
import zipfile

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from seguridad.auditoria import registrar
from seguridad.permisos import requiere
from seguridad.roles import puede, rol_principal

from .alertas import alertas_para, procesar_alertas
from .models import Notificacion


def inicio(request):
    if puede(request.user, "tablero"):
        return redirect("core:tablero")
    return redirect("servicios:mis_servicios")


@requiere("tablero")
def tablero(request):
    from reportes.indicadores import indicadores_tablero
    procesar_alertas()
    alertas = alertas_para(request.user)
    return render(request, "core/tablero.html", {"ind": indicadores_tablero(), "alertas": alertas[:8], "total_alertas": len(alertas),
                                                "puede_registrar": puede(request.user, "incidencias", "registrar")})


def alertas(request):
    procesar_alertas()
    return render(request, "core/alertas.html", {"alertas": alertas_para(request.user)})


def notificaciones(request):
    qs = request.user.notificaciones.all()[:100]
    return render(request, "core/notificaciones.html", {"notificaciones": qs})


def notificacion_abrir(request, pk):
    n = get_object_or_404(Notificacion, pk=pk, usuario=request.user)
    n.leida = True
    n.save(update_fields=["leida"])
    return redirect(n.enlace or "core:notificaciones")


@require_POST
def notificaciones_leidas(request):
    request.user.notificaciones.filter(leida=False).update(leida=True)
    return redirect("core:notificaciones")


@requiere("exportacion")
def exportacion(request):
    return render(request, "core/exportacion.html")


def _csv(nombre, cabecera, filas):
    buf = io.StringIO()
    buf.write("﻿")
    w = csv.writer(buf)
    w.writerow(cabecera)
    for f in filas:
        w.writerow(["" if v is None else v for v in f])
    return nombre, buf.getvalue().encode("utf-8")


@requiere("exportacion")
def exportar_todo(request):
    """Exportación completa de los datos de la empresa en formato abierto (HU-17, RQ-14)."""
    from clientes.models import Cliente, Contacto, Contrato
    from incidencias.models import Incidencia, Seguimiento
    from personal.models import DocumentoTrabajador, Trabajador
    from seguridad.models import RegistroAuditoria
    from servicios.models import Asignacion, HistorialEstado, Servicio, Supervision
    User = get_user_model()
    archivos = [
        _csv("clientes.csv", ["id", "razon_social", "ruc", "rubro", "direccion", "distrito", "telefono", "email", "estado", "notas"],
             Cliente.objects.values_list("id", "razon_social", "ruc", "rubro", "direccion", "distrito", "telefono", "email", "estado", "notas")),
        _csv("contactos.csv", ["id", "cliente_id", "nombre", "cargo", "telefono", "email"],
             Contacto.objects.values_list("id", "cliente_id", "nombre", "cargo", "telefono", "email")),
        _csv("contratos.csv", ["id", "cliente_id", "codigo", "descripcion", "fecha_inicio", "fecha_fin", "monto_mensual", "estado"],
             Contrato.objects.values_list("id", "cliente_id", "codigo", "descripcion", "fecha_inicio", "fecha_fin", "monto_mensual", "estado")),
        _csv("trabajadores.csv", ["id", "codigo", "nombres", "apellidos", "cargo", "estado", "fecha_ingreso", "dni", "telefono", "direccion", "fecha_nacimiento", "contacto_emergencia"],
             [(t.id, t.codigo, t.nombres, t.apellidos, t.cargo, t.estado, t.fecha_ingreso, t.dni, t.telefono, t.direccion, t.fecha_nacimiento, t.contacto_emergencia) for t in Trabajador.objects.all()]),
        _csv("documentos_personal.csv", ["id", "trabajador_id", "tipo", "descripcion", "fecha_emision", "fecha_vencimiento", "archivo"],
             DocumentoTrabajador.objects.values_list("id", "trabajador_id", "tipo", "descripcion", "fecha_emision", "fecha_vencimiento", "archivo_nombre")),
        _csv("servicios.csv", ["id", "codigo", "cliente_id", "contrato_id", "tipo", "descripcion", "lugar", "fecha", "hora_inicio", "hora_fin", "supervisor", "estado"],
             [(s.id, s.codigo, s.cliente_id, s.contrato_id, s.tipo, s.descripcion, s.lugar, s.fecha, s.hora_inicio, s.hora_fin, s.supervisor.username if s.supervisor else "", s.estado) for s in Servicio.objects.select_related("supervisor")]),
        _csv("asignaciones.csv", ["id", "servicio_id", "trabajador_id", "funcion"], Asignacion.objects.values_list("id", "servicio_id", "trabajador_id", "funcion")),
        _csv("historial_estados.csv", ["id", "servicio_id", "estado_anterior", "estado_nuevo", "usuario_id", "fecha", "comentario"],
             HistorialEstado.objects.values_list("id", "servicio_id", "estado_anterior", "estado_nuevo", "usuario_id", "fecha", "comentario")),
        _csv("supervisiones.csv", ["id", "servicio_id", "supervisor_id", "fecha", "asistencia_completa", "epp_correcto", "protocolo_cumplido", "insumos_completos", "calificacion", "observacion", "foto"],
             Supervision.objects.values_list("id", "servicio_id", "supervisor_id", "fecha", "asistencia_completa", "epp_correcto", "protocolo_cumplido", "insumos_completos", "calificacion", "observacion", "archivo_nombre")),
        _csv("incidencias.csv", ["id", "codigo", "cliente_id", "servicio_id", "tipo", "prioridad", "descripcion", "estado", "registrada_en", "responsable_id", "asignada_en", "atencion_iniciada_en", "solucion", "atendida_en", "cerrada_en", "tiempo_cierre_horas", "alertada_en", "escalada_en"],
             [(i.id, i.codigo, i.cliente_id, i.servicio_id, i.tipo, i.prioridad, i.descripcion, i.estado, i.registrada_en, i.responsable_id, i.asignada_en, i.atencion_iniciada_en, i.solucion, i.atendida_en, i.cerrada_en, i.tiempo_cierre_horas, i.alertada_en, i.escalada_en) for i in Incidencia.objects.all()]),
        _csv("seguimientos.csv", ["id", "incidencia_id", "usuario_id", "fecha", "accion"], Seguimiento.objects.values_list("id", "incidencia_id", "usuario_id", "fecha", "accion")),
        _csv("usuarios.csv", ["id", "usuario", "nombres", "apellidos", "correo", "rol", "activo", "ultimo_ingreso"],
             [(u.id, u.username, u.first_name, u.last_name, u.email, rol_principal(u), u.is_active, u.last_login) for u in User.objects.all()]),
        _csv("auditoria.csv", ["fecha", "usuario", "accion", "entidad", "objeto_id", "descripcion", "cambios", "ip"],
             RegistroAuditoria.objects.values_list("fecha", "usuario_texto", "accion", "entidad", "objeto_id", "descripcion", "cambios", "ip")),
    ]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in archivos:
            z.writestr(nombre, datos)
        for d in DocumentoTrabajador.objects.exclude(archivo_datos=None):
            z.writestr(f"archivos/documentos/{d.id}_{d.archivo_nombre}", bytes(d.archivo_datos))
        for s in Supervision.objects.exclude(archivo_datos=None):
            z.writestr(f"archivos/supervisiones/{s.id}_{s.archivo_nombre}", bytes(s.archivo_datos))
        z.writestr("LEAME.txt", "Exportación completa de la plataforma SGI.\nCada archivo CSV corresponde a una tabla; "
                   "las columnas *_id relacionan las tablas entre sí. Los archivos adjuntos están en la carpeta «archivos».\n"
                   "Contiene datos personales protegidos por la Ley N.º 29733: guárdelo en un lugar seguro.\n")
    registrar("exportar", "Exportación completa de datos (CSV)")
    nombre = f"sgi_exportacion_{timezone.localtime():%Y%m%d_%H%M}.zip"
    resp = HttpResponse(buf.getvalue(), content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return resp


@requiere("exportacion")
def descargar_respaldo(request):
    """Respaldo completo de la base de datos en JSON comprimido (HU-15)."""
    buf = io.StringIO()
    call_command("dumpdata", "--natural-foreign", "--natural-primary", "--exclude=contenttypes", "--exclude=auth.permission",
                 "--exclude=sessions", "--exclude=admin.logentry", stdout=buf)
    datos = gzip.compress(buf.getvalue().encode("utf-8"))
    registrar("respaldo", "Descarga manual del respaldo completo")
    nombre = f"sgi_respaldo_{timezone.localtime():%Y%m%d_%H%M}.json.gz"
    resp = HttpResponse(datos, content_type="application/gzip")
    resp["Content-Disposition"] = f'attachment; filename="{nombre}"'
    return resp


def salud(request):
    return JsonResponse({"estado": "ok", "hora": timezone.now().isoformat()})


def error_403(request, exception=None):
    return render(request, "403.html", status=403)


def error_404(request, exception=None):
    return render(request, "404.html", status=404)


def error_500(request):
    return render(request, "500.html", status=500)
