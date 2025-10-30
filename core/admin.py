from django.contrib import admin
from django.core.exceptions import ValidationError
from django.contrib import messages
from django import forms
from .models import Pedido, Producto

# --- Formulario Personalizado para Pedido ---

class PedidoForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        # Captura la request para poder usar django.contrib.messages
        self.request = kwargs.pop('request', None)
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        productos = cleaned_data.get('productos', [])
        cliente = cleaned_data.get('cliente')

        if not productos or not cliente:
            # Deja que otros validadores se encarguen si faltan datos esenciales
            return cleaned_data 

        # Calcula el total basado en los productos seleccionados
        total = sum(p.precio for p in productos)
        self._total_calculado = total  # Guardamos el total para usarlo en save()

        # Validación de saldo
        if cliente.saldo < total:
            raise ValidationError(
                f"Saldo insuficiente. El cliente tiene ${cliente.saldo:.2f} y el pedido cuesta ${total:.2f}."
            )
        
        return cleaned_data

    def save(self, commit=True):
        # Guarda la instancia sin hacer commit para asignar el total
        instance = super().save(commit=False)
        instance.total = getattr(self, '_total_calculado', 0)
        
        if commit:
            instance.save()
            self.save_m2m()
            
            # Lógica de descuento de saldo
            cliente = instance.cliente
            cliente.saldo -= instance.total
            cliente.save()

            # Muestra un mensaje de éxito en el Admin
            if self.request:
                messages.success(self.request, 
                    f"Pedido creado. Se descontaron ${instance.total:.2f} del saldo del cliente."
                )

        return instance

# --- Admin Personalizado para Pedido ---

class PedidoAdmin(admin.ModelAdmin):
    form = PedidoForm
    exclude = ('total',)
    filter_horizontal = ('productos',)

    def get_form(self, request, obj=None, **kwargs):
        # Inyecta el objeto request en el formulario
        form_class = super().get_form(request, obj, **kwargs)
        
        class FormWithRequest(form_class):
            def __new__(cls, *args, **kw):
                kw['request'] = request
                return form_class(*args, **kw)
        
        return FormWithRequest

    def save_related(self, request, form, formsets, change):
        # Esta función ya no es estrictamente necesaria para la lógica de saldo/total,
        # pero la dejamos para que Django guarde las relaciones ManyToMany (save_m2m).
        super().save_related(request, form, formsets, change)

# --- Registro en el sitio de administración ---

admin.site.register(Pedido, PedidoAdmin)
