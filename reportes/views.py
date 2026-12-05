import csv
import io

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from seguridad.auditoria import registrar
from seguridad.permisos import requiere

from .indicadores import reporte_mensual

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def _mes(request):
    hoy = timezone.localdate()
    try:
        anio, mes = map(int, request.GET.get("mes", "").split("-"))
        assert 1 <= mes <= 12 and 2000 < anio < 2100
    except (ValueError, AssertionError):
        anio, mes = hoy.year, hoy.month
    return anio, mes


@requiere("reportes")
def mensual(request):
    """Reporte mensual operativo y comercial generado desde los registros (HU-10)."""
    anio, mes = _mes(request)
    r = reporte_mensual(anio, mes)
    return render(request, "reportes/mensual.html", {"r": r, "titulo_mes": f"{MESES[mes - 1].capitalize()} de {anio}",
                                                     "valor_mes": f"{anio}-{mes:02d}"})


def _filas(r):
    o, c = r["operativo"], r["comercial"]
    resumen = [
        ("Servicios programados en el mes", o["servicios"]), ("Servicios completados", o["completados"]),
        ("Servicios cancelados", o["cancelados"]), ("Supervisiones registradas", o["supervisiones"]),
        ("Supervisiones conformes (%)", o["pct_conformes"]), ("Incidencias registradas", o["incidencias_registradas"]),
        ("Incidencias abiertas", o["incidencias_abiertas"]), ("Incidencias cerradas en el mes", o["cierre"]["cerradas"]),
        (f"Cerradas en ≤ {r['meta_cierre']} h (%)", o["cierre"]["pct_meta"]), ("Tiempo promedio de cierre (h)", o["cierre"]["promedio_horas"]),
        ("Clientes activos", c["clientes_activos"]), ("Contratos vigentes en el mes", c["contratos_vigentes"]),
        ("Facturación mensual de contratos vigentes (S/)", float(c["facturacion_mensual"])),
    ]
    por_cliente = [(x["cliente"], x["servicios"], x["completados"], x["incidencias"], x["pct_meta"], float(x["facturacion"])) for x in c["por_cliente"]]
    return resumen, por_cliente


@requiere("reportes")
def exportar(request, formato):
    """Exporta el reporte a Excel o CSV con las mismas cifras de la pantalla (HU-12)."""
    anio, mes = _mes(request)
    r = reporte_mensual(anio, mes)
    resumen, por_cliente = _filas(r)
    nombre = f"sgi_reporte_{anio}_{mes:02d}"
    registrar("exportar", f"Exportación del reporte mensual {mes:02d}/{anio} en {formato.upper()}")
    if formato == "csv":
        buf = io.StringIO()
        buf.write("﻿")
        w = csv.writer(buf)
        w.writerow([f"Reporte mensual {MESES[mes - 1]} {anio}"])
        w.writerow(["Indicador", "Valor"])
        w.writerows(resumen)
        w.writerow([])
        w.writerow(["Cliente", "Servicios", "Completados", "Incidencias", "% cierre en meta", "Facturación mensual (S/)"])
        w.writerows(por_cliente)
        resp = HttpResponse(buf.getvalue().encode("utf-8"), content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{nombre}.csv"'
        return resp
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"
    negrita, fondo = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
    ws.append([f"Reporte mensual · {MESES[mes - 1].capitalize()} de {anio}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(["Indicador", "Valor"])
    for cell in ws[3]:
        cell.font, cell.fill = negrita, fondo
    for fila in resumen:
        ws.append(list(fila))
    ws.column_dimensions["A"].width = 48
    ws.column_dimensions["B"].width = 16
    ws2 = wb.create_sheet("Por cliente")
    ws2.append(["Cliente", "Servicios", "Completados", "Incidencias", "% cierre en meta", "Facturación mensual (S/)"])
    for cell in ws2[1]:
        cell.font, cell.fill = negrita, fondo
        cell.alignment = Alignment(wrap_text=True)
    for fila in por_cliente:
        ws2.append(list(fila))
    for col, ancho in zip("ABCDEF", (36, 12, 13, 13, 16, 22)):
        ws2.column_dimensions[col].width = ancho
    out = io.BytesIO()
    wb.save(out)
    resp = HttpResponse(out.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="{nombre}.xlsx"'
    return resp
