from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from seguridad.permisos import requiere
from seguridad.roles import puede

from .forms import ClienteForm, ContactoForm, ContratoForm
from .models import Cliente, Contacto, Contrato


@requiere("clientes")
def lista(request):
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "activo")
    qs = Cliente.objects.annotate(n_contratos=Count("contratos", distinct=True), n_servicios=Count("servicios", distinct=True)).order_by("razon_social")
    if q:
        qs = qs.filter(Q(razon_social__icontains=q) | Q(ruc__icontains=q) | Q(distrito__icontains=q))
    if estado:
        qs = qs.filter(estado=estado)
    pagina = Paginator(qs, 25).get_page(request.GET.get("page"))
    return render(request, "clientes/lista.html", {"pagina": pagina, "q": q, "estado": estado,
                                                   "puede_editar": puede(request.user, "clientes", "editar")})


@requiere("clientes")
def detalle(request, pk):
    c = get_object_or_404(Cliente, pk=pk)
    return render(request, "clientes/detalle.html", {
        "c": c, "contactos": c.contactos.all(), "contratos": c.contratos.all() if puede(request.user, "contratos") else None,
        "servicios": c.servicios.select_related("supervisor")[:10], "incidencias": c.incidencias.all()[:10],
        "puede_editar": puede(request.user, "clientes", "editar"), "contacto_form": ContactoForm(),
        "puede_incidencia": puede(request.user, "incidencias", "registrar"),
    })


@requiere("clientes", "editar")
def form(request, pk=None):
    c = get_object_or_404(Cliente, pk=pk) if pk else None
    f = ClienteForm(request.POST or None, instance=c)
    if request.method == "POST" and f.is_valid():
        c = f.save()
        messages.success(request, "Cliente guardado.")
        return redirect("clientes:detalle", pk=c.pk)
    return render(request, "form.html", {"form": f, "titulo": "Editar cliente" if c else "Nuevo cliente",
                                         "volver": c and f"/clientes/{c.pk}/" or "/clientes/"})


@require_POST
@requiere("clientes", "editar")
def contacto_agregar(request, pk):
    c = get_object_or_404(Cliente, pk=pk)
    f = ContactoForm(request.POST)
    if f.is_valid():
        contacto = f.save(commit=False)
        contacto.cliente = c
        contacto.save()
        messages.success(request, "Contacto agregado.")
    else:
        messages.error(request, "Revise los datos del contacto.")
    return redirect("clientes:detalle", pk=pk)


@require_POST
@requiere("clientes", "editar")
def contacto_eliminar(request, pk):
    contacto = get_object_or_404(Contacto, pk=pk)
    cliente = contacto.cliente_id
    contacto.delete()
    messages.success(request, "Contacto eliminado.")
    return redirect("clientes:detalle", pk=cliente)


@requiere("contratos")
def contratos(request):
    situacion = request.GET.get("situacion", "")
    q = request.GET.get("q", "").strip()
    qs = Contrato.objects.select_related("cliente")
    if q:
        qs = qs.filter(Q(codigo__icontains=q) | Q(cliente__razon_social__icontains=q))
    filas = [c for c in qs if not situacion or c.situacion == situacion]
    return render(request, "clientes/contratos.html", {"filas": filas, "situacion": situacion, "q": q,
                                                       "puede_editar": puede(request.user, "contratos", "editar")})


@requiere("contratos", "editar")
def contrato_form(request, pk=None):
    c = get_object_or_404(Contrato, pk=pk) if pk else None
    inicial = {"cliente": request.GET.get("cliente")} if not c else None
    f = ContratoForm(request.POST or None, instance=c, initial=inicial)
    if request.method == "POST" and f.is_valid():
        c = f.save()
        messages.success(request, "Contrato guardado.")
        return redirect("clientes:detalle", pk=c.cliente_id)
    return render(request, "form.html", {"form": f, "titulo": "Editar contrato" if c else "Nuevo contrato", "volver": "/clientes/contratos/"})
