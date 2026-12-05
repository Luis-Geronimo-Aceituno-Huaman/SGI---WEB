from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password

from core.forms import EstiloMixin

from .roles import ROLES


class LoginForm(EstiloMixin, forms.Form):
    username = forms.CharField(label="Usuario", max_length=150)
    password = forms.CharField(label="Contraseña", widget=forms.PasswordInput)


class UsuarioForm(EstiloMixin, forms.ModelForm):
    rol = forms.ChoiceField(label="Rol", choices=[(r, r) for r in ROLES])
    password1 = forms.CharField(label="Contraseña", widget=forms.PasswordInput, required=False,
                                help_text="Mínimo 10 caracteres. Déjela en blanco para no cambiarla.")
    password2 = forms.CharField(label="Repita la contraseña", widget=forms.PasswordInput, required=False)

    class Meta:
        model = get_user_model()
        fields = ["username", "first_name", "last_name", "email", "is_active"]
        labels = {"username": "Usuario", "first_name": "Nombres", "last_name": "Apellidos", "email": "Correo", "is_active": "Activo"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            g = self.instance.groups.values_list("name", flat=True).first()
            if g:
                self.fields["rol"].initial = g
        else:
            self.fields["password1"].required = True
            self.fields["password2"].required = True
            self.fields["password1"].help_text = "Mínimo 10 caracteres; no use datos personales ni contraseñas comunes."

    def clean(self):
        datos = super().clean()
        p1, p2 = datos.get("password1"), datos.get("password2")
        if p1 or p2:
            if p1 != p2:
                self.add_error("password2", "Las contraseñas no coinciden.")
            else:
                try:
                    validate_password(p1, self.instance)
                except forms.ValidationError as e:
                    self.add_error("password1", e)
        return datos

    def save(self, commit=True):
        u = super().save(commit=False)
        if self.cleaned_data.get("password1"):
            u.set_password(self.cleaned_data["password1"])
        u.save()
        grupo, _ = Group.objects.get_or_create(name=self.cleaned_data["rol"])
        u.groups.set([grupo])
        return u
