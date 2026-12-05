from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from seguridad.auditoria import registrar
from seguridad.permisos import requiere
from seguridad.roles import puede

from .forms import DocumentoForm, TrabajadorForm
from .models import DocumentoTrabajador, Trabajador


@requiere("personal")
def lista(request):
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "activo")
    qs = Trabajador.objects.all()
    if q:
        qs = qs.filter(Q(nombres__icontains=q) | Q(apellidos__icontains=q) | Q(codigo__icontains=q) | Q(cargo__icontains=q))
    if estado:
        qs = qs.filter(estado=estado)
    pagina = Paginator(qs, 30).get_page(request.GET.get("page"))
    return render(request, "personal/lista.html", {"pagina": pagina, "q": q, "estado": estado,
                                                   "puede_editar": puede(request.user, "personal", "editar")})


@requiere("personal")
def detalle(request, pk):
    t = get_object_or_404(Trabajador, pk=pk)
    ve_datos = puede(request.user, "datos_personales")
    if ve_datos:
        registrar("ver_datos_personales", f"Consulta de la ficha de {t}", "trabajador", t.pk)
    asignaciones = t.asignaciones.select_related("servicio__cliente").order_by("-servicio__fecha")[:15]
    return render(request, "personal/detalle.html", {
        "t": t, "ve_datos": ve_datos, "documentos": t.documentos.all() if ve_datos else None,
        "asignaciones": asignaciones, "puede_editar": puede(request.user, "personal", "editar"),
        "doc_form": DocumentoForm() if ve_datos else None,
    })


@requiere("personal", "editar")
def form(request, pk=None):
    t = get_object_or_404(Trabajador, pk=pk) if pk else None
    f = TrabajadorForm(request.POST or None, instance=t)
    if request.method == "POST" and f.is_valid():
        t = f.save()
        messages.success(request, "Trabajador guardado.")
        return redirect("personal:detalle", pk=t.pk)
    return render(request, "form.html", {"form": f, "titulo": "Editar trabajador" if t else "Nuevo trabajador",
                                         "volver": t and f"/personal/{t.pk}/" or "/personal/",
                                         "aviso": "Los datos personales (DNI, teléfono, dirección, fecha de nacimiento y contacto de emergencia) "
                                                  "se guardan cifrados y solo los ven Recursos Humanos y el Administrador (Ley N.º 29733)."})


@require_POST
@requiere("datos_personales", "editar")
def documento_agregar(request, pk):
    t = get_object_or_404(Trabajador, pk=pk)
    f = DocumentoForm(request.POST, request.FILES)
    if f.is_valid():
        d = f.save(commit=False)
        d.trabajador = t
        try:
            if request.FILES.get("archivo"):
                d.guardar_archivo(request.FILES["archivo"])
            d.save()
            messages.success(request, "Documento registrado.")
        except ValidationError as e:
            messages.error(request, e.messages[0])
    else:
        messages.error(request, "Revise los datos del documento.")
    return redirect("personal:detalle", pk=pk)


@requiere("datos_personales")
def documento_archivo(request, pk):
    d = get_object_or_404(DocumentoTrabajador, pk=pk)
    if not d.tiene_archivo:
        return redirect("personal:detalle", pk=d.trabajador_id)
    registrar("ver_datos_personales", f"Descarga del documento {d}", "documento", d.pk)
    resp = HttpResponse(bytes(d.archivo_datos), content_type=d.archivo_tipo)
    resp["Content-Disposition"] = f'inline; filename="{d.archivo_nombre}"'
    resp["Cache-Control"] = "no-store"
    return resp


@require_POST
@requiere("datos_personales", "editar")
def documento_eliminar(request, pk):
    d = get_object_or_404(DocumentoTrabajador, pk=pk)
    t = d.trabajador_id
    d.delete()
    messages.success(request, "Documento eliminado.")
    return redirect("personal:detalle", pk=t)
