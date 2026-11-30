"""Formularios administrativos de identidad; no sustituyen las reglas de la API."""
from django import forms
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm
from django.contrib.auth.models import Group, Permission, User
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

ROLES = ('Comercial', 'Producción', 'Inventario', 'Finanzas', 'Gerencia')
INTERNAS = ('md-datos-demo', 'md-simulacion-v2')
# Máximo configurable según setup_roles; no se crean capacidades nuevas aquí.
BASE = {
    'Comercial': {'cliente': 'view add change delete', 'catalogoitem': 'view add change delete',
                  'orden': 'view add change transicionar', 'ordenitem': 'view add change delete'},
    'Producción': {'orden': 'view transicionar', 'catalogoitem': 'view', 'ordenitem': 'view',
                   'materiaprima': 'view', 'consumomateriaprima': 'view add'},
    'Inventario': {'orden': 'view', 'materiaprima': 'view add change', 'consumomateriaprima': 'view add'},
    'Finanzas': {'cliente': 'view', 'orden': 'view', 'transaccion': 'view add change',
                 'categoriafinanciera': 'view add change'},
}
BASE['Gerencia'] = {model: ' '.join(sorted({action for role in ('Comercial', 'Producción', 'Inventario')
    for action in BASE[role].get(model, '').split()})) for model in
    ('cliente', 'catalogoitem', 'orden', 'ordenitem', 'materiaprima', 'consumomateriaprima')}
MODELOS = (('cliente', 'Clientes'), ('catalogoitem', 'Catálogo'), ('orden', 'Órdenes de trabajo'),
           ('ordenitem', 'Ítems de órdenes'), ('materiaprima', 'Materias primas'),
           ('consumomateriaprima', 'Consumos de material'), ('transaccion', 'Transacciones financieras'),
           ('categoriafinanciera', 'Categorías financieras'))
ACCIONES = (('view', 'Consultar'), ('add', 'Crear'), ('change', 'Modificar'), ('delete', 'Eliminar'), ('transicionar', 'Cambiar estado'))


def permisos_editables(rol):
    codes = [f'{a}_{m}' for m, acciones in BASE.get(rol, {}).items() for a in acciones.split()]
    return Permission.objects.filter(content_type__app_label='crm', codename__in=codes)


class MatrizPermisos(forms.CheckboxSelectMultiple):
    template_name = 'admin/md_widgets/matriz_permisos.html'

    def render(self, name, value, attrs=None, renderer=None):
        return mark_safe(render_to_string(self.template_name, self.get_context(name, value, attrs)))

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        widget = context['widget']
        options = {str(option['value']): option for _, items, _ in widget['optgroups'] for option in items}
        rows = []
        for model, label in MODELOS:
            cells = []
            for action, title in ACCIONES:
                perm = self.editables.get(f'{action}_{model}')
                option = options.get(str(perm.pk)) if perm else None
                cells.append({'opcion': option, 'label': f'{title}: {label}'})
            rows.append({'label': label, 'cells': cells})
        widget['rows'] = rows
        widget['columns'] = [label for _, label in ACCIONES]
        widget['extras'] = [{'value': str(p.pk), 'label': f'{p.content_type.app_label}.{p.codename}'} for p in self.extras]
        return context


class GrupoForm(forms.ModelForm):
    confirmar = forms.BooleanField(label='Confirmo el cambio de permisos de este rol', required=False,
        help_text='Afecta a todas las cuentas asignadas al grupo.')

    class Meta:
        model = Group
        fields = ('name', 'permissions')
        widgets = {'permissions': MatrizPermisos()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'name' not in self.fields or 'permissions' not in self.fields:
            return
        self.fields['name'].disabled = True
        self.fields['name'].label = 'Rol oficial'
        allowed = permisos_editables(self.instance.name)
        self.editables = {p.pk for p in allowed}
        self.previos = set(self.instance.permissions.values_list('pk', flat=True)) if self.instance.pk else set()
        self.extras = self.previos - self.editables
        field = self.fields['permissions']
        field.label = 'Permisos operativos'
        field.help_text = 'Guiones: permiso fuera del alcance de este rol. Las reglas del servidor y los estados de las órdenes siguen aplicándose.'
        field.queryset = Permission.objects.filter(Q(pk__in=self.editables) | Q(pk__in=self.extras)).select_related('content_type')
        widget = getattr(field.widget, 'widget', field.widget)
        if not isinstance(widget, MatrizPermisos):
            raise TypeError('Componente de permisos inesperado.')
        widget.editables = {p.codename: p for p in allowed}
        widget.extras = list(field.queryset.filter(pk__in=self.extras))

    def clean(self):
        data = super().clean()
        if self.instance.name not in ROLES:
            raise forms.ValidationError('Los grupos no oficiales se consultan en modo de solo lectura.')
        if 'permissions' in data:
            nuevos = {p.pk for p in data['permissions']}
            if nuevos - self.editables != self.extras:
                self.add_error('permissions', 'Los permisos heredados deben conservarse sin cambios.')
            if nuevos != self.previos and not data.get('confirmar'):
                self.add_error('confirmar', 'Confirma el cambio antes de guardar.')
        return data


class UsuarioCambioForm(UserChangeForm):
    confirmar = forms.BooleanField(label='Confirmo los cambios de acceso', required=False,
        help_text='Necesario al cambiar el estado de la cuenta o sus roles.')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if 'groups' in self.fields:
            self.fields['groups'].queryset = Group.objects.filter(Q(name__in=ROLES) | Q(user=self.instance)).distinct().order_by('name')
            self.fields['groups'].label = 'Roles asignados'
            self.fields['groups'].help_text = 'Los permisos de varios roles se acumulan. Finanzas habilita el acceso financiero reservado.'
            self.fields['groups'].widget = forms.CheckboxSelectMultiple(choices=self.fields['groups'].choices)

    def clean_username(self):
        username = self.cleaned_data['username']
        if username in INTERNAS and username != self.instance.username:
            raise forms.ValidationError('Nombre reservado para procesos internos.')
        return username

    def clean(self):
        data = super().clean()
        if {'groups', 'is_active'} & set(self.changed_data) and not data.get('confirmar'):
            self.add_error('confirmar', 'Confirma los cambios de acceso antes de guardar.')
        if data.get('is_active') and not self.instance.is_active and not self.instance.has_usable_password():
            self.add_error('is_active', 'Establece primero una contraseña utilizable para esta cuenta.')
        return data


class UsuarioAltaForm(UserAdmin.add_form):
    groups = forms.ModelMultipleChoiceField(queryset=Group.objects.none(), required=True,
        label='Rol del trabajador', widget=forms.CheckboxSelectMultiple,
        help_text='Selecciona los roles necesarios. Los permisos de varios roles se acumulan.')

    class Meta(UserAdmin.add_form.Meta):
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'groups')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['groups'].queryset = Group.objects.filter(name__in=ROLES).order_by('name')

    def clean_username(self):
        username = super().clean_username()
        if username in INTERNAS:
            raise forms.ValidationError('Nombre reservado para procesos internos.')
        return username
