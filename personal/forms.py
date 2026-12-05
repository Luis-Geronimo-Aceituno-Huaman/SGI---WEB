from django import forms
from django.contrib.auth import get_user_model

from core.forms import EstiloMixin

from .models import DocumentoTrabajador, Trabajador


class TrabajadorForm(EstiloMixin, forms.ModelForm):
    class Meta:
        model = Trabajador
        fields = ["codigo", "nombres", "apellidos", "cargo", "estado", "fecha_ingreso", "usuario",
                  "dni", "telefono", "direccion", "fecha_nacimiento", "contacto_emergencia"]
        widgets = {"fecha_ingreso": forms.DateInput(), "dni": forms.TextInput(), "telefono": forms.TextInput(),
                   "direccion": forms.TextInput(), "fecha_nacimiento": forms.TextInput(), "contacto_emergencia": forms.TextInput()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["usuario"].queryset = get_user_model().objects.filter(groups__name="Operativo")
        self.fields["usuario"].required = False

    def clean_dni(self):
        dni = (self.cleaned_data.get("dni") or "").strip()
        if dni and not (dni.isdigit() and len(dni) == 8):
            raise forms.ValidationError("El DNI debe tener 8 dígitos.")
        return dni


class DocumentoForm(EstiloMixin, forms.ModelForm):
    archivo = forms.FileField(label="Archivo (PDF o imagen, máx. 5 MB)", required=False)

    class Meta:
        model = DocumentoTrabajador
        fields = ["tipo", "descripcion", "fecha_emision", "fecha_vencimiento"]
        widgets = {"fecha_emision": forms.DateInput(), "fecha_vencimiento": forms.DateInput()}
