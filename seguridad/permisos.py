from functools import wraps

from django.contrib import messages
from django.core.exceptions import PermissionDenied

from .roles import puede


def requiere(modulo, accion="ver"):
    """Decorador de vistas: rechaza el acceso si el rol del usuario no lo permite."""
    def deco(vista):
        @wraps(vista)
        def envuelta(request, *args, **kwargs):
            if not puede(request.user, modulo, accion):
                raise PermissionDenied("Su rol no tiene acceso a esta sección.")
            return vista(request, *args, **kwargs)
        return envuelta
    return deco


class RequiereMixin:
    modulo = None
    accion = "ver"

    def dispatch(self, request, *args, **kwargs):
        if not puede(request.user, self.modulo, self.accion):
            raise PermissionDenied("Su rol no tiene acceso a esta sección.")
        return super().dispatch(request, *args, **kwargs)
