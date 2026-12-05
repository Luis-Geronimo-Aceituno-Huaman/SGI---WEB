from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from clientes.models import Cliente
from core.alertas import notificar, procesar_alertas, usuarios_con_rol
from seguridad import roles as R
from seguridad.auditoria import registrar
from seguridad.permisos import requiere
from seguridad.roles import puede, roles_de

from .forms import AsignarForm, AtenderForm, IncidenciaForm, SeguimientoForm
from .models import Incidencia, Seguimiento


def _visibles(user):
    qs = Incidencia.objects.select_related("cliente", "responsable", "servicio")
    if roles_de(user) == {R.OPERATIVO}:
        qs = qs.filter(Q(registrada_por=user) | Q(responsable=user))
    return qs


@requiere("incidencias")
def lista(request):
    procesar_alertas()
    f = {k: request.GET.get(k, "") for k in ("estado", "prioridad", "cliente", "q", "vista")}
    qs = _visibles(request.user)
    if f["vista"] == "abiertas" or (not any(f.values())):
        qs = qs.filter(estado__in=Incidencia.ABIERTAS)
        f["vista"] = f["vista"] or "abiertas"
    if f["estado"]:
        qs = qs.filter(estado=f["estado"])
    if f["prioridad"]:
        qs = qs.filter(prioridad=f["prioridad"])
    if f["cliente"]:
        qs = qs.filter(cliente_id=f["cliente"])
    if f["q"]:
        qs = qs.filter(Q(codigo__icontains=f["q"]) | Q(descripcion__icontains=f["q"]))
    filas = list(qs[:500])
    if f["vista"] == "alerta":
        filas = [i for i in filas if i.nivel_alerta]
    pagina = Paginator(filas, 30).get_page(request.GET.get("page"))
    return render(request, "incidencias/lista.html", {
        "pagina": pagina, "f": f, "estados": Incidencia.ESTADOS, "prioridades": Incidencia.PRIORIDADES,
        "clientes": Cliente.objects.filter(estado="activo"), "puede_registrar": puede(request.user, "incidencias", "registrar")})


@requiere("incidencias", "registrar")
def nueva(request):
    gestiona = puede(request.user, "incidencias", "gestionar")
    inicial = {"cliente": request.GET.get("cliente"), "servicio": request.GET.get("servicio")}
    form = IncidenciaForm(request.POST or None, initial=inicial, puede_asignar=gestiona)
    if request.method == "POST" and form.is_valid():
        inc = form.save(commit=False)
        inc.registrada_por = request.user
        resp = form.cleaned_data.get("responsable") if gestiona else None
        if resp:
            inc.responsable, inc.estado, inc.asignada_en = resp, "asignada", timezone.now()
        inc.save()
        url = f"/incidencias/{inc.pk}/"
        notificar(usuarios_con_rol(R.JEFE_OP), f"Nueva incidencia {inc.codigo} ({inc.get_prioridad_display()}) en {inc.cliente}.", url,
                  "alerta" if inc.prioridad == "alta" else "info")
        if resp:
            notificar([resp], f"Se le asignó la incidencia {inc.codigo} en {inc.cliente}.", url, "alerta")
        messages.success(request, f"Incidencia {inc.codigo} registrada.")
        return redirect("incidencias:detalle", pk=inc.pk)
    return render(request, "form.html", {"form": form, "titulo": "Registrar incidencia", "volver": "/incidencias/"})


@requiere("incidencias")
def detalle(request, pk):
    inc = get_object_or_404(_visibles(request.user), pk=pk)
    gestiona = puede(request.user, "incidencias", "gestionar")
    es_responsable = inc.responsable_id == request.user.id
    return render(request, "incidencias/detalle.html", {
        "inc": inc, "seguimientos": inc.seguimientos.select_related("usuario"), "gestiona": gestiona,
        "puede_atender": gestiona or es_responsable, "asignar_form": AsignarForm(initial={"responsable": inc.responsable_id}),
        "seg_form": SeguimientoForm(), "atender_form": AtenderForm(),
    })


def _seg(inc, user, texto):
    Seguimiento.objects.create(incidencia=inc, usuario=user, accion=texto[:300])


@require_POST
@requiere("incidencias", "gestionar")
def asignar(request, pk):
    inc = get_object_or_404(Incidencia, pk=pk)
    form = AsignarForm(request.POST)
    if form.is_valid() and inc.abierta:
        r = form.cleaned_data["responsable"]
        inc.responsable, inc.asignada_en = r, timezone.now()
        if inc.estado == "registrada":
            inc.estado = "asignada"
        inc.save()
        _seg(inc, request.user, f"Asignada a {r.get_full_name() or r.username}")
        notificar([r], f"Se le asignó la incidencia {inc.codigo} en {inc.cliente}.", f"/incidencias/{inc.pk}/", "alerta")
        messages.success(request, "Responsable asignado y notificado.")
    return redirect("incidencias:detalle", pk=pk)


def _puede_atender(request, inc):
    if not (puede(request.user, "incidencias", "gestionar") or inc.responsable_id == request.user.id):
        raise PermissionDenied("Solo el responsable o un supervisor puede atender la incidencia.")


@require_POST
def iniciar(request, pk):
    inc = get_object_or_404(Incidencia, pk=pk)
    _puede_atender(request, inc)
    if inc.estado in Incidencia.SIN_ATENCION:
        inc.estado, inc.atencion_iniciada_en = "en_atencion", timezone.now()
        if not inc.responsable:
            inc.responsable, inc.asignada_en = request.user, timezone.now()
        inc.save()
        _seg(inc, request.user, "Inicio de la atención")
        messages.success(request, "Atención iniciada.")
    return redirect("incidencias:detalle", pk=pk)


@require_POST
def seguimiento(request, pk):
    inc = get_object_or_404(Incidencia, pk=pk)
    _puede_atender(request, inc)
    form = SeguimientoForm(request.POST)
    if form.is_valid():
        _seg(inc, request.user, form.cleaned_data["accion"])
        messages.success(request, "Seguimiento registrado.")
    return redirect("incidencias:detalle", pk=pk)


@require_POST
def atender(request, pk):
    inc = get_object_or_404(Incidencia, pk=pk)
    _puede_atender(request, inc)
    form = AtenderForm(request.POST)
    if form.is_valid() and inc.estado in ("asignada", "en_atencion", "registrada"):
        ahora = timezone.now()
        inc.atencion_iniciada_en = inc.atencion_iniciada_en or ahora
        inc.solucion, inc.atendida_en, inc.estado = form.cleaned_data["solucion"], ahora, "atendida"
        inc.save()
        _seg(inc, request.user, "Atendida: " + inc.solucion)
        notificar(usuarios_con_rol(R.SUPERVISOR, R.JEFE_OP), f"La incidencia {inc.codigo} fue atendida y espera la validación del cierre.",
                  f"/incidencias/{inc.pk}/")
        messages.success(request, "Incidencia marcada como atendida; falta la validación del cierre.")
    return redirect("incidencias:detalle", pk=pk)


@require_POST
@requiere("incidencias", "gestionar")
def cerrar(request, pk):
    """El supervisor valida el cierre y el sistema calcula el tiempo de cierre (HU-08)."""
    inc = get_object_or_404(Incidencia, pk=pk)
    if inc.estado == "atendida":
        inc.estado, inc.cerrada_en, inc.cerrada_por = "cerrada", timezone.now(), request.user
        inc.save()
        _seg(inc, request.user, f"Cierre validado. Tiempo de cierre: {inc.tiempo_cierre_horas} h")
        registrar("cerrar_incidencia", f"Cierre de {inc.codigo} en {inc.tiempo_cierre_horas} h", "incidencia", inc.pk)
        messages.success(request, f"Incidencia cerrada en {inc.tiempo_cierre_horas} h.")
    return redirect("incidencias:detalle", pk=pk)


@require_POST
@requiere("incidencias", "gestionar")
def reabrir(request, pk):
    inc = get_object_or_404(Incidencia, pk=pk)
    if inc.estado == "atendida":
        inc.estado = "en_atencion"
        inc.save()
        _seg(inc, request.user, "Cierre observado: se reabre la atención. " + request.POST.get("motivo", "")[:200])
        if inc.responsable:
            notificar([inc.responsable], f"El cierre de {inc.codigo} fue observado; continúe la atención.", f"/incidencias/{inc.pk}/", "alerta")
        messages.info(request, "La incidencia volvió a «En atención».")
    return redirect("incidencias:detalle", pk=pk)
