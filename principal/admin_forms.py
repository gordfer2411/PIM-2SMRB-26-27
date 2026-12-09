from decimal import Decimal

from django import forms
from django.contrib.auth import get_user_model

from .models import Campo, Partido, Reserva

User = get_user_model()


class UserManagementForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('first_name', 'last_name', 'is_active')
        labels = {
            'first_name': 'Nombre',
            'last_name': 'Apellidos',
            'is_active': 'Cuenta activa',
        }


class CampoForm(forms.ModelForm):
    precio_hora = forms.DecimalField(
        max_digits=8,
        decimal_places=2,
        min_value=Decimal('0.00'),
        label='Precio por hora (€)',
    )

    class Meta:
        model = Campo
        fields = ('nombre', 'direccion', 'precio_hora')
        labels = {
            'nombre': 'Nombre',
            'direccion': 'Dirección',
        }


class PartidoForm(forms.ModelForm):
    creador_id = forms.IntegerField(
        min_value=1,
        label='ID del usuario creador',
    )
    reserva = forms.ModelChoiceField(
        queryset=Reserva.objects.order_by('fecha_inicio'),
        label='Reserva',
        empty_label='Selecciona una reserva',
    )
    max_jugadores = forms.IntegerField(
        min_value=1,
        label='Número máximo de jugadores',
    )

    class Meta:
        model = Partido
        fields = ('reserva', 'creador_id', 'max_jugadores', 'descripcion')
        labels = {
            'descripcion': 'Descripción',
        }

    def clean_creador_id(self):
        creator_id = self.cleaned_data['creador_id']
        if self.instance.pk and creator_id == self.instance.creador_id:
            return creator_id
        if not User.objects.filter(pk=creator_id).exists():
            raise forms.ValidationError('Selecciona el ID de un usuario existente.')
        return creator_id

