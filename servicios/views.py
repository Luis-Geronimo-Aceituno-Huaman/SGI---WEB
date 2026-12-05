from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from clientes.models import Cliente
from core.alertas import notificar, usuarios_con_rol
from incidencias.models import Incidencia
from seguridad import roles as R
from seguridad.permisos import requiere
from seguridad.roles import puede

from .forms import AsignacionForm, ServicioForm, SupervisionForm
from .models import Asignacion, Servicio, Supervision


@requiere("servicios")
def lista(request):
    hoy = timezone.localdate()
    f = {k: request.GET.get(k, "") for k in ("desde", "hasta", "estado", "cliente", "q")}
    if not any(f.values()):
        f["desde"], f["hasta"] = str(hoy), str(hoy + timedelta(days=7))
    qs = Servicio.objects.select_related("cliente", "supervisor").prefetch_related("asignaciones")
    if f["desde"]:
        qs = qs.filter(fecha__gte=f["desde"])
    if f["hasta"]:
        qs = qs.filter(fecha__lte=f["hasta"])
    if f["estado"]:
        qs = qs.filter(estado=f["estado"])
    if f["cliente"]:
        qs = qs.filter(cliente_id=f["cliente"])
    if f["q"]:
        qs = qs.filter(codigo__icontains=f["q"]) | qs.filter(lugar__icontains=f["q"])
    qs = qs.order_by("fecha", "hora_inicio")
    pagina = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(request, "servicios/lista.html", {"pagina": pagina, "f": f, "estados": Servicio.ESTADOS,
                                                    "clientes": Cliente.objects.filter(estado="activo"),
                                                    "puede_editar": puede(request.user, "servicios", "editar")})


@requiere("servicios")
def detalle(request, pk):
    s = get_object_or_404(Servicio.objects.select_related("cliente", "contrato", "supervisor"), pk=pk)
    return render(request, "servicios/detalle.html", {
        "s": s, "asignaciones": s.asignaciones.select_related("trabajador"), "historial": s.historial.select_related("usuario"),
        "supervisiones": s.supervisiones.select_related("supervisor"), "incidencias": s.incidencias.all(),
        "puede_editar": puede(request.user, "servicios", "editar"),
        "puede_supervisar": puede(request.user, "supervision", "editar"),
        "asig_form": AsignacionForm(), "estados": Servicio.ESTADOS,
    })


@requiere("servicios", "editar")
def form(request, pk=None):
    s = get_object_or_404(Servicio, pk=pk) if pk else None
    inicial = None
    if not s:
        inicial = {"fecha": request.GET.get("fecha") or timezone.localdate(), "cliente": request.GET.get("cliente")}
    f = ServicioForm(request.POST or None, instance=s, initial=inicial)
    if request.method == "POST" and f.is_valid():
        nuevo = f.save(commit=False)
        if not s:
            nuevo.creado_por = request.user
        nuevo.save()
        messages.success(request, f"Servicio {nuevo.codigo} guardado.")
        return redirect("servicios:detalle", pk=nuevo.pk)
    return render(request, "form.html", {"form": f, "titulo": "Editar servicio" if s else "Programar servicio",
                                         "volver": s and f"/servicios/{s.pk}/" or "/servicios/"})


@require_POST
@requiere("servicios", "editar")
def cambiar_estado(request, pk):
    s = get_object_or_404(Servicio, pk=pk)
    nuevo = request.POST.get("estado")
    if nuevo in dict(Servicio.ESTADOS):
        s.cambiar_estado(nuevo, request.user, request.POST.get("comentario", "")[:200])
        messages.success(request, f"Estado actualizado a «{s.get_estado_display()}».")
    return redirect("servicios:detalle", pk=pk)


@require_POST
@requiere("servicios", "editar")
def asignar(request, pk):
    s = get_object_or_404(Servicio, pk=pk)
    f = AsignacionForm(request.POST)
    if f.is_valid():
        a = Asignacion(servicio=s, trabajador=f.cleaned_data["trabajador"], funcion=f.cleaned_data["funcion"], asignado_por=request.user)
        try:
            a.full_clean()
            a.save()
            messages.success(request, f"{a.trabajador.nombre_completo} asignado al servicio.")
            if a.trabajador.usuario:
                notificar([a.trabajador.usuario], f"Fue asignado al servicio {s.codigo} ({s.cliente}) el {s.fecha:%d/%m/%Y} a las {s.hora_inicio:%H:%M}.",
                          f"/servicios/mis-servicios/")
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
    return redirect("servicios:detalle", pk=pk)


@require_POST
@requiere("servicios", "editar")
def quitar_asignacion(request, pk):
    a = get_object_or_404(Asignacion, pk=pk)
    servicio = a.servicio_id
    a.delete()
    messages.success(request, "Asignación retirada.")
    return redirect("servicios:detalle", pk=servicio)


@requiere("supervision", "editar")
def supervisar(request, pk):
    """Registro de la supervisión en campo, pensado para el teléfono (HU-06)."""
    s = get_object_or_404(Servicio.objects.select_related("cliente"), pk=pk)
    f = SupervisionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and f.is_valid():
        sup = f.save(commit=False)
        sup.servicio = s
        sup.supervisor = request.user
        try:
            if f.cleaned_data.get("foto"):
                sup.guardar_archivo(f.cleaned_data["foto"], solo_imagen=True)
            sup.save()
        except ValidationError as e:
            f.add_error("foto", e.messages[0])
        else:
            if s.estado == "programado":
                s.cambiar_estado("en_curso", request.user, "Supervisión registrada en campo")
            if f.cleaned_data.get("crear_incidencia"):
                inc = Incidencia.objects.create(cliente=s.cliente, servicio=s, tipo=f.cleaned_data.get("tipo_incidencia") or "otro",
                                                prioridad="media", descripcion=sup.observacion, registrada_por=request.user)
                notificar(usuarios_con_rol(R.JEFE_OP), f"Nueva incidencia {inc.codigo} en {s.cliente} desde una supervisión.",
                          f"/incidencias/{inc.pk}/")
                messages.success(request, f"Supervisión guardada e incidencia {inc.codigo} registrada.")
            else:
                messages.success(request, "Supervisión guardada.")
            return redirect("servicios:detalle", pk=pk)
    return render(request, "servicios/supervisar.html", {"s": s, "form": f})


@requiere("supervision")
def foto_supervision(request, pk):
    sup = get_object_or_404(Supervision, pk=pk)
    if not sup.tiene_archivo:
        return redirect("servicios:detalle", pk=sup.servicio_id)
    resp = HttpResponse(bytes(sup.archivo_datos), content_type=sup.archivo_tipo)
    resp["Cache-Control"] = "private, max-age=3600"
    return resp


@requiere("mis_servicios")
def mis_servicios(request):
    t = getattr(request.user, "trabajador", None)
    if t is None:
        return render(request, "servicios/mis_servicios.html", {"sin_ficha": True})
    hoy = timezone.localdate()
    proximos = Servicio.objects.filter(asignaciones__trabajador=t, fecha__gte=hoy).exclude(estado="cancelado").select_related("cliente").order_by("fecha", "hora_inicio")[:30]
    pasados = Servicio.objects.filter(asignaciones__trabajador=t, fecha__lt=hoy).select_related("cliente").order_by("-fecha")[:10]
    return render(request, "servicios/mis_servicios.html", {"t": t, "proximos": proximos, "pasados": pasados})
