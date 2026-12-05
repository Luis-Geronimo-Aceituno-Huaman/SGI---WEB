import threading

from django.shortcuts import redirect
from django.urls import reverse

_local = threading.local()


def usuario_actual():
    return getattr(_local, "usuario", None)


def ip_actual():
    return getattr(_local, "ip", None)


class UsuarioActualMiddleware:
    """Guarda el usuario y la IP de la petición para el registro de auditoría."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _local.usuario = request.user if request.user.is_authenticated else None
        fwd = request.META.get("HTTP_X_FORWARDED_FOR")
        _local.ip = fwd.split(",")[0].strip() if fwd else request.META.get("REMOTE_ADDR")
        try:
            return self.get_response(request)
        finally:
            _local.usuario = None
            _local.ip = None


class LoginRequeridoMiddleware:
    """Toda la plataforma exige sesión iniciada, salvo el inicio de sesión y los estáticos."""
    LIBRES = ("/static/", "/admin/", "/salud/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        login_url = reverse("seguridad:login")
        if not request.user.is_authenticated and request.path != login_url and not request.path.startswith(self.LIBRES):
            return redirect(f"{login_url}?next={request.path}")
        return self.get_response(request)
