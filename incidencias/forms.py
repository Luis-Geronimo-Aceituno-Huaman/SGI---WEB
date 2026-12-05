from datetime import timedelta

from django import forms
from django.utils import timezone
from django.contrib.auth import get_user_model

from core.forms import EstiloMixin
from servicios.models import Servicio

from .models import Incidencia


def responsables():
    return get_user_model().objects.filter(is_active=True, groups__name__in=["Supervisor", "Jefe de operaciones", "Administrador"]).distinct()


class IncidenciaForm(EstiloMixin, forms.ModelForm):
    responsable = forms.ModelChoiceField(queryset=None, required=False, label="Responsable (opcional)")

    class Meta:
        model = Incidencia
        fields = ["cliente", "servicio", "tipo", "prioridad", "descripcion"]

    def __init__(self, *args, puede_asignar=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = self.fields["cliente"].queryset.filter(estado="activo")
        hoy = timezone.localdate()
        self.fields["servicio"].queryset = (Servicio.objects.select_related("cliente")
                                            .filter(fecha__range=(hoy - timedelta(days=60), hoy + timedelta(days=30))).order_by("-fecha"))
        self.fields["servicio"].required = False
        if puede_asignar:
            self.fields["responsable"].queryset = responsables()
        else:
            del self.fields["responsable"]

    def clean(self):
        d = super().clean()
        s, c = d.get("servicio"), d.get("cliente")
        if s and c and s.cliente_id != c.id:
            self.add_error("servicio", "El servicio no corresponde al cliente seleccionado.")
        return d


class AsignarForm(EstiloMixin, forms.Form):
    responsable = forms.ModelChoiceField(queryset=None, label="Responsable")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["responsable"].queryset = responsables()


class SeguimientoForm(EstiloMixin, forms.Form):
    accion = forms.CharField(label="Acción realizada", max_length=300, widget=forms.Textarea(attrs={"rows": 2}))


class AtenderForm(EstiloMixin, forms.Form):
    solucion = forms.CharField(label="Solución aplicada", widget=forms.Textarea(attrs={"rows": 3}))
