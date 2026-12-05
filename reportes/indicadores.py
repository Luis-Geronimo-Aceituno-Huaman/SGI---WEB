"""Cálculo de indicadores del tablero y del reporte mensual (RQ-05, HU-10, HU-11).

Todas las cifras se calculan directamente desde los registros, por lo que coinciden
con lo que muestran los módulos.
"""
import calendar
from datetime import date, datetime, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.utils import timezone

from clientes.models import Cliente, Contrato
from incidencias.models import Incidencia
from personal.models import Trabajador
from servicios.models import Servicio, Supervision


def _pct(a, b):
    return round(100 * a / b, 1) if b else None


def resumen_incidencias(qs_cerradas):
    cerradas = list(qs_cerradas)
    n = len(cerradas)
    en_meta = sum(1 for i in cerradas if i.cerrada_en_meta)
    prom = round(sum(i.tiempo_cierre_horas for i in cerradas) / n, 1) if n else None
    return {"cerradas": n, "en_meta": en_meta, "pct_meta": _pct(en_meta, n), "promedio_horas": prom}


def indicadores_tablero():
    hoy = timezone.localdate()
    inicio_semana = hoy - timedelta(days=hoy.weekday())
    fin_semana = inicio_semana + timedelta(days=6)
    hace30 = timezone.now() - timedelta(days=30)
    User = get_user_model()

    serv_semana = Servicio.objects.filter(fecha__range=(inicio_semana, fin_semana))
    por_estado = {k: 0 for k, _ in Servicio.ESTADOS}
    for fila in serv_semana.values("estado").annotate(n=Count("id")):
        por_estado[fila["estado"]] = fila["n"]

    cierre = resumen_incidencias(Incidencia.objects.filter(estado="cerrada", cerrada_en__gte=hace30))
    abiertas = Incidencia.objects.filter(estado__in=Incidencia.ABIERTAS)
    en_alerta = sum(1 for i in abiertas.filter(estado__in=Incidencia.SIN_ATENCION) if i.nivel_alerta)

    semanas = []
    for k in range(7, -1, -1):
        ini = inicio_semana - timedelta(weeks=k)
        fin = ini + timedelta(days=7)
        n = Incidencia.objects.filter(registrada_en__date__gte=ini, registrada_en__date__lt=fin).count()
        semanas.append({"etiqueta": ini.strftime("%d/%m"), "valor": n})
    maximo = max([s["valor"] for s in semanas] + [1])
    for s in semanas:
        s["alto"] = round(100 * s["valor"] / maximo)

    sup_semana = Supervision.objects.filter(fecha__date__range=(inicio_semana, fin_semana))
    conformes = sum(1 for s in sup_semana if s.conforme)

    return {
        "semana": (inicio_semana, fin_semana),
        "servicios_semana": serv_semana.count(),
        "servicios_hoy": Servicio.objects.filter(fecha=hoy).exclude(estado="cancelado").count(),
        "servicios_por_estado": [(dict(Servicio.ESTADOS)[k], v, k) for k, v in por_estado.items()],
        "cierre": cierre,
        "meta_cierre": settings.HORAS_META_CIERRE,
        "incidencias_abiertas": abiertas.count(),
        "incidencias_en_alerta": en_alerta,
        "contratos_por_vencer": Contrato.objects.filter(estado="vigente", fecha_fin__gte=hoy,
                                                        fecha_fin__lte=hoy + timedelta(days=settings.DIAS_AVISO_VENCIMIENTO)).count(),
        "usuarios_activos": User.objects.filter(is_active=True, last_login__gte=timezone.now() - timedelta(days=7)).count(),
        "incidencias_por_semana": semanas,
        "supervisiones_semana": sup_semana.count(),
        "pct_supervisiones_conformes": _pct(conformes, sup_semana.count()),
        "clientes_activos": Cliente.objects.filter(estado="activo").count(),
        "trabajadores_activos": Trabajador.objects.filter(estado="activo").count(),
    }


def rango_mes(anio, mes):
    ini = date(anio, mes, 1)
    fin = date(anio, mes, calendar.monthrange(anio, mes)[1])
    tz = timezone.get_current_timezone()
    return ini, fin, timezone.make_aware(datetime.combine(ini, datetime.min.time()), tz), \
        timezone.make_aware(datetime.combine(fin + timedelta(days=1), datetime.min.time()), tz)


def reporte_mensual(anio, mes):
    ini, fin, dt_ini, dt_fin = rango_mes(anio, mes)
    servicios = Servicio.objects.filter(fecha__range=(ini, fin)).select_related("cliente")
    estados = dict(Servicio.ESTADOS)
    tipos = dict(Servicio.TIPOS)
    por_estado = [(estados[f["estado"]], f["n"]) for f in servicios.values("estado").annotate(n=Count("id")).order_by("estado")]
    por_tipo = [(tipos[f["tipo"]], f["n"]) for f in servicios.values("tipo").annotate(n=Count("id")).order_by("-n")]

    incid = Incidencia.objects.filter(registrada_en__gte=dt_ini, registrada_en__lt=dt_fin).select_related("cliente")
    cerradas_mes = Incidencia.objects.filter(estado="cerrada", cerrada_en__gte=dt_ini, cerrada_en__lt=dt_fin)
    tipos_inc = dict(Incidencia.TIPOS)
    inc_por_tipo = [(tipos_inc[f["tipo"]], f["n"]) for f in incid.values("tipo").annotate(n=Count("id")).order_by("-n")]

    sups = Supervision.objects.filter(fecha__gte=dt_ini, fecha__lt=dt_fin)
    n_sup = sups.count()
    conformes = sum(1 for s in sups if s.conforme)

    por_cliente = []
    for c in Cliente.objects.filter(estado="activo").order_by("razon_social"):
        s = servicios.filter(cliente=c)
        i = incid.filter(cliente=c)
        cerr = resumen_incidencias(cerradas_mes.filter(cliente=c))
        monto = c.contratos.filter(estado="vigente", fecha_inicio__lte=fin, fecha_fin__gte=ini).aggregate(t=Sum("monto_mensual"))["t"] or 0
        if s.exists() or i.exists() or monto:
            por_cliente.append({"cliente": c.razon_social, "servicios": s.count(),
                                "completados": s.filter(estado="completado").count(), "incidencias": i.count(),
                                "pct_meta": cerr["pct_meta"], "facturacion": monto})

    hoy = date.today()
    return {
        "anio": anio, "mes": mes, "inicio": ini, "fin": fin,
        "operativo": {
            "servicios": servicios.count(), "completados": servicios.filter(estado="completado").count(),
            "cancelados": servicios.filter(estado="cancelado").count(),
            "por_estado": por_estado, "por_tipo": por_tipo,
            "supervisiones": n_sup, "pct_conformes": _pct(conformes, n_sup),
            "incidencias_registradas": incid.count(), "incidencias_abiertas": incid.filter(estado__in=Incidencia.ABIERTAS).count(),
            "inc_por_tipo": inc_por_tipo, "cierre": resumen_incidencias(cerradas_mes),
        },
        "comercial": {
            "clientes_activos": Cliente.objects.filter(estado="activo").count(),
            "contratos_vigentes": Contrato.objects.filter(estado="vigente", fecha_inicio__lte=fin, fecha_fin__gte=ini).count(),
            "facturacion_mensual": Contrato.objects.filter(estado="vigente", fecha_inicio__lte=fin, fecha_fin__gte=ini)
                                   .aggregate(t=Sum("monto_mensual"))["t"] or 0,
            "por_vencer": Contrato.objects.filter(estado="vigente", fecha_fin__gte=hoy,
                                                  fecha_fin__lte=hoy + timedelta(days=settings.DIAS_AVISO_VENCIMIENTO)).select_related("cliente"),
            "por_cliente": por_cliente,
        },
        "meta_cierre": settings.HORAS_META_CIERRE,
    }
