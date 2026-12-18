"""Formularios de validación sintáctica para el Nivel de Presentación (PC 1)."""

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone


def _limpiar_texto_obligatorio(valor: str, mensaje: str) -> str:
    texto = (valor or '').strip()
    if not texto:
        raise ValidationError(mensaje)
    return texto


class DeporteForm(forms.Form):
    """Formulario de entrada para crear y editar Deportes."""

    nombre = forms.CharField(
        label='Nombre del Deporte',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el nombre del deporte',
        }),
    )
    descripcion = forms.CharField(
        label='Descripción',
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Ingrese una descripción del deporte (opcional)',
        }),
    )

    def clean_nombre(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('nombre'),
            'El nombre del deporte no puede estar vacío.',
        )


class ParticipanteForm(forms.Form):
    """Formulario de entrada para crear y editar Participantes."""

    nombre = forms.CharField(
        label='Nombre',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el nombre',
        }),
    )
    apellido = forms.CharField(
        label='Apellido',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el apellido',
        }),
    )
    email = forms.EmailField(
        label='Email',
        max_length=254,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'ejemplo@correo.com',
        }),
    )
    telefono = forms.CharField(
        label='Teléfono',
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el teléfono (opcional)',
        }),
    )

    def clean_nombre(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('nombre'),
            'El nombre no puede estar vacío.',
        )

    def clean_apellido(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('apellido'),
            'El apellido no puede estar vacío.',
        )

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if not email:
            raise ValidationError('El email no puede estar vacío.')
        return email

    def clean_telefono(self):
        telefono = (self.cleaned_data.get('telefono') or '').strip()
        return telefono or None


class EventoForm(forms.Form):
    """Formulario de entrada para crear y editar Eventos."""

    nombre = forms.CharField(
        label='Nombre del Evento',
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el nombre del evento',
        }),
    )
    deporte_id = forms.ChoiceField(
        label='Deporte',
        choices=(),
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    fecha = forms.DateTimeField(
        label='Fecha y Hora',
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(
            format='%Y-%m-%dT%H:%M',
            attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            },
        ),
    )
    lugar = forms.CharField(
        label='Lugar',
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el lugar del evento',
        }),
    )
    descripcion = forms.CharField(
        label='Descripción',
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Ingrese una descripción del evento (opcional)',
        }),
    )

    def __init__(self, *args, deportes=None, **kwargs):
        super().__init__(*args, **kwargs)
        opciones = [('', '---------')]
        for deporte in deportes or []:
            opciones.append((str(deporte['id']), deporte['nombre']))
        self.fields['deporte_id'].choices = opciones

    def clean_nombre(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('nombre'),
            'El nombre del evento no puede estar vacío.',
        )

    def clean_lugar(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('lugar'),
            'El lugar del evento no puede estar vacío.',
        )

    def clean_deporte_id(self):
        valor = self.cleaned_data.get('deporte_id')
        try:
            return int(valor)
        except (TypeError, ValueError) as exc:
            raise ValidationError('Seleccione un deporte válido.') from exc

    def clean_fecha(self):
        fecha = self.cleaned_data.get('fecha')
        if fecha and fecha < timezone.now():
            raise ValidationError('No se pueden programar eventos en el pasado.')
        return fecha


class InscripcionForm(forms.Form):
    """Formulario para inscribir un participante en un evento."""

    participante_id = forms.ChoiceField(
        label='Participante',
        choices=(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    numero_inscripcion = forms.CharField(
        label='Número de Inscripción (opcional)',
        required=False,
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ej. INS-001',
        }),
    )

    def __init__(self, *args, participantes=None, **kwargs):
        super().__init__(*args, **kwargs)
        opciones = [('', 'Seleccione un participante...')]
        for participante in participantes or []:
            etiqueta = f"{participante['nombre']} {participante['apellido']} ({participante['email']})"
            opciones.append((str(participante['id']), etiqueta))
        self.fields['participante_id'].choices = opciones

    def clean_participante_id(self):
        valor = self.cleaned_data.get('participante_id')
        try:
            return int(valor)
        except (TypeError, ValueError) as exc:
            raise ValidationError('Seleccione un participante válido.') from exc

    def clean_numero_inscripcion(self):
        numero = (self.cleaned_data.get('numero_inscripcion') or '').strip()
        return numero or None


class EquipoForm(forms.Form):
    """Formulario de entrada para crear y editar Equipos."""

    nombre = forms.CharField(
        label='Nombre del Equipo',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese el nombre del equipo',
        }),
    )
    deporte_id = forms.ChoiceField(
        label='Deporte',
        choices=(),
        widget=forms.Select(attrs={'class': 'form-control'}),
    )
    ciudad = forms.CharField(
        label='Ciudad',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ingrese la ciudad',
        }),
    )
    fecha_fundacion = forms.DateField(
        label='Fecha de Fundación',
        required=False,
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(
            format='%Y-%m-%d',
            attrs={
                'class': 'form-control',
                'type': 'date',
            },
        ),
    )

    def __init__(self, *args, deportes=None, **kwargs):
        super().__init__(*args, **kwargs)
        opciones = [('', '---------')]
        for deporte in deportes or []:
            opciones.append((str(deporte['id']), deporte['nombre']))
        self.fields['deporte_id'].choices = opciones

    def clean_nombre(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('nombre'),
            'El nombre del equipo no puede estar vacío.',
        )

    def clean_ciudad(self):
        return _limpiar_texto_obligatorio(
            self.cleaned_data.get('ciudad'),
            'La ciudad del equipo no puede estar vacía.',
        )

    def clean_deporte_id(self):
        valor = self.cleaned_data.get('deporte_id')
        try:
            return int(valor)
        except (TypeError, ValueError) as exc:
            raise ValidationError('Seleccione un deporte válido.') from exc

    def clean_fecha_fundacion(self):
        fecha = self.cleaned_data.get('fecha_fundacion')
        if fecha and fecha > timezone.localdate():
            raise ValidationError('La fecha de fundación no puede estar en el futuro.')
        return fecha
