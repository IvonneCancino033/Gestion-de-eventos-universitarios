from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from .models.evento import Evento
from django.db.models import Q

class EventoForm(forms.ModelForm):
    class Meta:
        model = Evento
        fields = [
            'nombre', 
            'categoria', 
            'descripcion', 
            'fecha_inicio', 
            'fecha_fin', 
            'lugar', 
            'cupo_maximo'
        ]
        
        widgets = {
            'fecha_inicio': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control', 'required': True},format='%Y-%m-%dT%H:%M'),
            'fecha_fin': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control', 'required': True}, format='%Y-%m-%dT%H:%M'),
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'required': True}),
            'descripcion': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'required': True}),
            'lugar': forms.Select(attrs={'class': 'form-select', 'required': True}),
            'cupo_maximo': forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'step': 1, 'required': True}),
            'categoria': forms.Select(attrs={'class': 'form-select', 'required': True}),
        }

    def clean_cupo_maximo(self):
        cupo = self.cleaned_data.get('cupo_maximo')
        if cupo is None or cupo <= 0:
            raise ValidationError("El cupo máximo debe ser un número entero mayor a 0.")

        # al editar, el cupo no puede quedar menor que los inscritos activos
        if self.instance.pk:
            inscritos = self.instance.inscripciones.filter(estado='ACTIVA').count()
            if cupo < inscritos:
                raise ValidationError(
                    f"Ya hay {inscritos} inscritos activos, el cupo no puede ser menor a {inscritos}."
                )
        return cupo

    
    def clean(self):
        cleaned_data = super().clean()
        fecha_inicio = cleaned_data.get('fecha_inicio')
        fecha_fin = cleaned_data.get('fecha_fin')
        lugar = cleaned_data.get('lugar')

        if fecha_inicio and fecha_fin:
            # no se pueden crear eventos en fechas u horas que ya pasaron
            # (al editar solo se revisa si se cambio la fecha de inicio)
            if (not self.instance.pk or 'fecha_inicio' in self.changed_data) and fecha_inicio < timezone.now():
                raise ValidationError({
                    'fecha_inicio': "La fecha y hora de inicio no puede estar en el pasado."
                })

            # Validar que la fecha de fin sea posterior a la de inicio
            if fecha_inicio >= fecha_fin:
                raise ValidationError({
                    'fecha_fin': "La fecha y hora de fin debe ser posterior a la de inicio."
                })

            # Validar cruces de horarios en el mismo lugar físico
            if lugar:
                conflictos = Evento.objects.filter(
                    lugar=lugar,
                    fecha_inicio__lt=fecha_fin,
                    fecha_fin__gt=fecha_inicio
                ).exclude(estado='CANCELADO') # Ignoramos los cancelados

                # Si estamos editando el evento, nos excluimos a nosotros mismos de la busqueda
                if self.instance and self.instance.pk:
                    conflictos = conflictos.exclude(pk=self.instance.pk)

                if conflictos.exists():
                    raise ValidationError(
                        "Ya existe otro evento activo programado en este mismo recinto (lugar) y con el mismo horario seleccionado."
                    )

        return cleaned_data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['fecha_inicio'].input_formats = ['%Y-%m-%dT%H:%M', '%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M']
        self.fields['fecha_fin'].input_formats = ['%Y-%m-%dT%H:%M', '%d/%m/%Y %H:%M', '%Y-%m-%d %H:%M']
        # solo lugares activos (y el actual, si se edita un evento cuyo lugar se desactivo)
        self.fields['lugar'].queryset = Lugar.objects.filter(
            Q(estado=True) | Q(pk=self.instance.lugar_id)
        )
        self.fields['lugar'].empty_label = 'Selecciona un lugar'

        # solo categorias activas (y la actual, si se edita un evento cuya categoria se desactivo)
        self.fields['categoria'].queryset = Categoria.objects.filter(
            Q(estado=True) | Q(pk=self.instance.categoria_id)
        )
        self.fields['categoria'].empty_label = 'Selecciona una categoría' 
    
        for nombre_campo, campo in self.fields.items():
            campo.required = True
 
    def is_valid(self):
        valido = super().is_valid()
        # marca en rojo el borde de los campos que tienen error
        for campo in self.errors:
            if campo in self.fields:
                self.fields[campo].widget.attrs['class'] += ' is-invalid'
        return valido   
    
from .models import Categoria, Evento, Lugar


class BuscarEventoForm(forms.Form):
  

    nombre = forms.CharField(
        label="Nombre",
        required=False,
        max_length=150,
        widget=forms.TextInput(
            attrs={"class": "form-control", "placeholder": "Ej: Torneo de fútbol"}
        ),
    )
    categoria = forms.ModelChoiceField(
        label="Categoría",
        queryset=Categoria.objects.filter(estado=True),
        required=False,
        empty_label="Todas",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    fecha = forms.DateField(
        label="Fecha",
        required=False,
        widget=forms.DateInput(
            attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"
        ),
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos")] + Evento.ESTADOS,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, es_admin=False, **kwargs):
        super().__init__(*args, **kwargs)
        # solo el administrador puede filtrar los eventos finalizados
        if es_admin:
            self.fields["estado"].choices = [("", "Todos")] + Evento.ESTADOS + [("FINALIZADO", "Finalizado")]

# HU-06 formulario para crear y modificar lugares
class LugarForm(forms.ModelForm):
    class Meta:
        model = Lugar
        fields = ['nombre']
        labels = {'nombre': 'Nombre del lugar'}
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Sala 201'}),
        }

    # rechazar un lugar con un nombre ya existente
    def clean_nombre(self):
        nombre = ' '.join(self.cleaned_data['nombre'].split())  # quita espacios de sobra
        repetido = Lugar.objects.filter(nombre__iexact=nombre)
        if self.instance.pk:  # si estamos editando, no compararse consigo mismo
            repetido = repetido.exclude(pk=self.instance.pk)
        if repetido.exists():
            raise forms.ValidationError('Ya existe un lugar con ese nombre.')
        return nombre

# Issue #92: filtros de la página Mis eventos
class MisEventosFiltroForm(forms.Form):
    nombre = forms.CharField(
        label="Nombre",
        required=False,
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Ej: Torneo de fútbol"}),
    )
    # todas las categorías y lugares, también los desactivados, porque los eventos antiguos pueden tenerlos
    categoria = forms.ModelChoiceField(
        label="Categoría",
        queryset=Categoria.objects.all(),
        required=False,
        empty_label="Todas",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    lugar = forms.ModelChoiceField(
        label="Lugar",
        queryset=Lugar.objects.all(),
        required=False,
        empty_label="Todos",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    # el organizador sí puede filtrar sus eventos finalizados
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todos")] + Evento.ESTADOS + [("FINALIZADO", "Finalizado")],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    desde = forms.DateField(
        label="Desde",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
    )
    hasta = forms.DateField(
        label="Hasta",
        required=False,
        widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
    )

    # la fecha desde no puede ser mayor que la fecha hasta
    def clean(self):
        datos = super().clean()
        desde = datos.get("desde")
        hasta = datos.get("hasta")
        if desde and hasta and desde > hasta:
            self.add_error("hasta", "La fecha hasta debe ser igual o posterior a la fecha desde.")
        return datos