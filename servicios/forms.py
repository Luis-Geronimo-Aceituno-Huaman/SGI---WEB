from django import forms
from django.contrib.auth import get_user_model

from core.forms import EstiloMixin
from incidencias.models import Incidencia
from personal.models import Trabajador

from .models import Servicio, Supervision


class ServicioForm(EstiloMixin, forms.ModelForm):
    class Meta:
        model = Servicio
        fields = ["cliente", "contrato", "tipo", "descripcion", "lugar", "fecha", "hora_inicio", "hora_fin", "supervisor"]
        widgets = {"fecha": forms.DateInput(), "hora_inicio": forms.TimeInput(), "hora_fin": forms.TimeInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supervisor"].queryset = get_user_model().objects.filter(
            is_active=True, groups__name__in=["Supervisor", "Jefe de operaciones"]).distinct()
        self.fields["cliente"].queryset = self.fields["cliente"].queryset.filter(estado="activo")
        self.fields["contrato"].queryset = self.fields["contrato"].queryset.filter(estado="vigente").select_related("cliente")


class AsignacionForm(EstiloMixin, forms.Form):
    trabajador = forms.ModelChoiceField(queryset=Trabajador.objects.filter(estado="activo"), label="Trabajador")
    funcion = forms.CharField(label="Función en el servicio", max_length=80, required=False)


class SupervisionForm(EstiloMixin, forms.ModelForm):
    foto = forms.ImageField(label="Foto de evidencia (máx. 5 MB)", required=False,
                            widget=forms.ClearableFileInput(attrs={"accept": "image/*", "capture": "environment"}))
    crear_incidencia = forms.BooleanField(label="Registrar una incidencia a partir de la observación", required=False)
    tipo_incidencia = forms.ChoiceField(label="Tipo de incidencia", choices=Incidencia.TIPOS, required=False)

    class Meta:
        model = Supervision
        fields = ["asistencia_completa", "epp_correcto", "protocolo_cumplido", "insumos_completos", "calificacion", "observacion"]
        widgets = {"calificacion": forms.Select(choices=[(i, str(i)) for i in range(5, 0, -1)])}

    def clean(self):
        d = super().clean()
        if d.get("crear_incidencia") and not d.get("observacion"):
            self.add_error("observacion", "Describa la observación para registrar la incidencia.")
        return d
