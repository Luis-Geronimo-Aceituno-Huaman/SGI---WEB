from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.views import PasswordChangeView
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .auditoria import registrar
from .forms import LoginForm, UsuarioForm
from .models import PerfilAcceso, RegistroAuditoria
from .permisos import requiere
from .roles import DESCRIPCION_ROLES, MATRIZ, ROLES, rol_principal

User = get_user_model()


def iniciar_sesion(request):
    """Inicio de sesión con bloqueo tras intentos fallidos (HU-14)."""
    if request.user.is_authenticated:
        return redirect("core:inicio")
    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        nombre = form.cleaned_data["username"].strip()
        cuenta = User.objects.filter(username__iexact=nombre).first()
        perfil = PerfilAcceso.objects.get_or_create(usuario=cuenta)[0] if cuenta else None
        if perfil and perfil.bloqueado:
            minutos = int((perfil.bloqueado_hasta - timezone.now()).total_seconds() // 60) + 1
            registrar("login_fallido", f"Intento sobre cuenta bloqueada: {nombre}", "usuario", cuenta.pk, usuario=cuenta)
            form.add_error(None, f"La cuenta está bloqueada por intentos fallidos. Intente en {minutos} min o pida al administrador que la desbloquee.")
        else:
            user = authenticate(request, username=cuenta.username if cuenta else nombre, password=form.cleaned_data["password"])
            if user:
                if perfil:
                    perfil.intentos_fallidos = 0
                    perfil.bloqueado_hasta = None
                    perfil.save()
                login(request, user)
                destino = request.GET.get("next") or "/"
                if not url_has_allowed_host_and_scheme(destino, {request.get_host()}):
                    destino = "/"
                return redirect(destino)
            if perfil:
                perfil.intentos_fallidos += 1
                if perfil.intentos_fallidos >= settings.MAX_INTENTOS_FALLIDOS:
                    perfil.bloqueado_hasta = timezone.now() + timedelta(minutes=settings.MINUTOS_BLOQUEO)
                    perfil.intentos_fallidos = 0
                    registrar("bloqueo", f"Cuenta bloqueada por {settings.MAX_INTENTOS_FALLIDOS} intentos fallidos", "usuario", cuenta.pk, usuario=cuenta)
                perfil.save()
            registrar("login_fallido", f"Intento fallido para «{nombre[:60]}»", "usuario", cuenta.pk if cuenta else "")
            form.add_error(None, "Usuario o contraseña incorrectos.")
    return render(request, "seguridad/login.html", {"form": form})


@require_POST
def cerrar_sesion(request):
    logout(request)
    messages.info(request, "Sesión cerrada.")
    return redirect("seguridad:login")


class CambiarClave(PasswordChangeView):
    template_name = "seguridad/cambiar_clave.html"
    success_url = reverse_lazy("core:inicio")

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for f in form.fields.values():
            f.widget.attrs["class"] = "in"
        return form

    def form_valid(self, form):
        messages.success(self.request, "Contraseña actualizada.")
        return super().form_valid(form)


@requiere("usuarios")
def usuarios(request):
    q = request.GET.get("q", "").strip()
    qs = User.objects.prefetch_related("groups").order_by("username")
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q))
    filas = []
    for u in qs:
        p = PerfilAcceso.objects.filter(usuario=u).first()
        filas.append({"u": u, "rol": rol_principal(u), "bloqueado": bool(p and p.bloqueado)})
    matriz = []
    for modulo, acciones in MATRIZ.items():
        matriz.append({"modulo": modulo.replace("_", " ").capitalize(),
                       "celdas": [", ".join(a for a, rs in acciones.items() if r in rs) for r in ROLES]})
    return render(request, "seguridad/usuarios.html", {"filas": filas, "q": q, "roles": ROLES, "matriz": matriz,
                                                       "descripciones": DESCRIPCION_ROLES})


@requiere("usuarios", "editar")
def usuario_form(request, pk=None):
    u = get_object_or_404(User, pk=pk) if pk else None
    form = UsuarioForm(request.POST or None, instance=u)
    if request.method == "POST" and form.is_valid():
        nuevo = form.save()
        registrar("modificar" if u else "crear", f"{'Edición' if u else 'Creación'} de usuario {nuevo.username} con rol {form.cleaned_data['rol']}", "usuario", nuevo.pk)
        messages.success(request, "Usuario guardado.")
        return redirect("seguridad:usuarios")
    return render(request, "seguridad/usuario_form.html", {"form": form, "obj": u})


@require_POST
@requiere("usuarios", "editar")
def usuario_desbloquear(request, pk):
    u = get_object_or_404(User, pk=pk)
    PerfilAcceso.objects.update_or_create(usuario=u, defaults={"intentos_fallidos": 0, "bloqueado_hasta": None})
    registrar("modificar", f"Desbloqueo de la cuenta {u.username}", "usuario", u.pk)
    messages.success(request, f"Cuenta {u.username} desbloqueada.")
    return redirect("seguridad:usuarios")


@requiere("auditoria")
def auditoria(request):
    qs = RegistroAuditoria.objects.all()
    f = {k: request.GET.get(k, "").strip() for k in ("usuario", "accion", "entidad", "desde", "hasta")}
    if f["usuario"]:
        qs = qs.filter(usuario_texto__icontains=f["usuario"])
    if f["accion"]:
        qs = qs.filter(accion=f["accion"])
    if f["entidad"]:
        qs = qs.filter(entidad__icontains=f["entidad"])
    if f["desde"]:
        qs = qs.filter(fecha__date__gte=f["desde"])
    if f["hasta"]:
        qs = qs.filter(fecha__date__lte=f["hasta"])
    pagina = Paginator(qs, 40).get_page(request.GET.get("page"))
    return render(request, "seguridad/auditoria.html", {"pagina": pagina, "f": f, "acciones": RegistroAuditoria.ACCIONES})
