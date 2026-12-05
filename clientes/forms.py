from django import forms

from core.forms import EstiloMixin

from .models import Cliente, Contacto, Contrato


class ClienteForm(EstiloMixin, forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ["razon_social", "ruc", "rubro", "direccion", "distrito", "telefono", "email", "estado", "notas"]


class ContactoForm(EstiloMixin, forms.ModelForm):
    class Meta:
        model = Contacto
        fields = ["nombre", "cargo", "telefono", "email"]


class ContratoForm(EstiloMixin, forms.ModelForm):
    class Meta:
        model = Contrato
        fields = ["cliente", "codigo", "descripcion", "fecha_inicio", "fecha_fin", "monto_mensual", "estado"]
        widgets = {"fecha_inicio": forms.DateInput(), "fecha_fin": forms.DateInput()}
