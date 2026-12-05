from django import forms


class EstiloMixin:
    """Aplica el estilo de la plataforma a todos los campos del formulario."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre, campo in self.fields.items():
            w = campo.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs.setdefault("class", "chk")
                continue
            if isinstance(w, forms.DateInput):
                w.input_type = "date"
                w.format = "%Y-%m-%d"
            if isinstance(w, forms.TimeInput):
                w.input_type = "time"
                w.format = "%H:%M"
            if isinstance(w, forms.Textarea):
                w.attrs.setdefault("rows", 3)
            w.attrs["class"] = (w.attrs.get("class", "") + " in").strip()
