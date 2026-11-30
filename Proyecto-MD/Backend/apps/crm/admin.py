# ==============================================================================
# MD Marketing & Diseño — apps/crm/admin.py
# ==============================================================================

from os import getenv

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.admin.sites import NotRegistered
from django.contrib.auth.admin import GroupAdmin as DjangoGroupAdmin, UserAdmin as DjangoUserAdmin
from django.contrib.auth.models import Group, User
from django.utils.html import format_html, format_html_join
from django.core.exceptions import PermissionDenied
from django.contrib.admin.utils import unquote
from django.db.models import Q, Count
from django.urls import reverse
from .admin_identidades import INTERNAS, ROLES, GrupoForm, UsuarioAltaForm, UsuarioCambioForm
from .models import (
    Cliente,
    CatalogoItem,
    Orden,
    OrdenItem,
    HistorialEstadoOrden,
    Transaccion,
    CategoriaFinanciera,
    MateriaPrima,
    ConsumoMateriaPrima,
)


if settings.DEBUG:
    frontend_port = getenv("MD_FRONTEND_PORT") or "5173"
    admin.site.site_url = f"http://localhost:{frontend_port}/"


# ── HELPERS ───────────────────────────────────────────────────────────────────

def _badge(texto, tone="muted"):
    colores = {
        "muted": ("#efe9e4", "#5b4d46"),
        "success": ("#dff3e8", "#0f6f4a"),
        "warning": ("#fff0dd", "#9a5417"),
        "danger": ("#fde5e2", "#9f2911"),
        "brand": ("#fff0ea", "#a6351d"),
        "info": ("#eaf3ff", "#215a9d"),
        "violet": ("#efeafe", "#5d35a0"),
    }
    bg, fg = colores.get(tone, colores["muted"])
    return format_html(
        '<span style="display:inline-flex;align-items:center;padding:3px 8px;border-radius:999px;'
        'background:{};color:{};font-size:11px;font-weight:650;line-height:1.2">{}</span>',
        bg,
        fg,
        texto,
    )


def desactivar_activos(modeladmin, request, queryset):
    actualizados = queryset.update(activo=False)
    modeladmin.message_user(request, f"Se marcaron {actualizados} registro(s) como inactivos.", messages.SUCCESS)


def activar_activos(modeladmin, request, queryset):
    actualizados = queryset.update(activo=True)
    modeladmin.message_user(request, f"Se marcaron {actualizados} registro(s) como activos.", messages.SUCCESS)


desactivar_activos.short_description = "Desactivar seleccionados"
activar_activos.short_description = "Activar seleccionados"


def desactivar_activas(modeladmin, request, queryset):
    actualizados = queryset.update(activa=False)
    modeladmin.message_user(request, f"Se marcaron {actualizados} registro(s) como inactivos.", messages.SUCCESS)


def activar_activas(modeladmin, request, queryset):
    actualizados = queryset.update(activa=True)
    modeladmin.message_user(request, f"Se marcaron {actualizados} registro(s) como activos.", messages.SUCCESS)


desactivar_activas.short_description = "Desactivar seleccionadas"
activar_activas.short_description = "Activar seleccionadas"


# ── AUTENTICACIÓN Y ROLES ─────────────────────────────────────────────────────

try:
    admin.site.unregister(User)
except NotRegistered:
    pass

try:
    admin.site.unregister(Group)
except NotRegistered:
    pass


class TipoCuentaFilter(admin.SimpleListFilter):
    title = "tipo de cuenta"
    parameter_name = "tipo"

    def lookups(self, request, model_admin):
        return (("trabajador", "Trabajadores"), ("demo", "Cuentas de práctica"),
                ("admin", "Administradores"), ("interna", "Cuentas internas"))

    def queryset(self, request, queryset):
        internas = Q(username__in=INTERNAS)
        demo = Q(cuentademo__isnull=False) & ~internas
        admin_q = Q(is_superuser=True) & ~internas
        if self.value() == "interna": return queryset.filter(internas)
        if self.value() == "demo": return queryset.filter(demo & ~admin_q)
        if self.value() == "admin": return queryset.filter(admin_q)
        if self.value() == "trabajador": return queryset.exclude(internas | demo | admin_q)
        return queryset


@admin.register(User)
class UsuarioAdmin(DjangoUserAdmin):
    form = UsuarioCambioForm
    add_form = UsuarioAltaForm
    list_display = ["username", "nombre_completo", "tipo_cuenta", "roles_asignados", "estado_cuenta", "last_login", "gestionar"]
    list_per_page = 25
    list_filter = (TipoCuentaFilter, "is_active", "groups")
    search_fields = ["username", "first_name", "last_name", "email"]
    search_help_text = "Busca por usuario, nombre o correo."
    ordering = ["username"]
    actions = None
    filter_horizontal = ()
    readonly_fields = ("last_login", "date_joined", "tipo_cuenta", "privilegios", "permisos_directos")
    fieldsets = (
        ("Identidad", {"fields": ("username", "first_name", "last_name", "email", "tipo_cuenta", "password")}),
        ("Acceso al sistema", {"fields": ("is_active", "groups", "confirmar", "privilegios", "permisos_directos")}),
        ("Información de registro", {"fields": ("last_login", "date_joined"), "classes": ("collapse",)}),
    )
    add_fieldsets = (("Nueva cuenta de trabajador", {"classes": ("wide",), "fields": (
        "username", "first_name", "last_name", "email", "groups", "usable_password", "password1", "password2")}),)

    @admin.display(description="Nombre")
    def nombre_completo(self, obj):
        return obj.get_full_name() or "—"

    @admin.display(description="Tipo de cuenta")
    def tipo_cuenta(self, obj):
        if obj.username in INTERNAS: return "Interna"
        if obj.is_superuser: return "Superusuario"
        if hasattr(obj, "cuentademo"): return "Práctica"
        return "Trabajador"

    @admin.display(description="Estado", ordering="is_active")
    def estado_cuenta(self, obj):
        return format_html('<span class="md-account-state {}">{}</span>',
                           'active' if obj.is_active else 'inactive', 'Activa' if obj.is_active else 'Inactiva')

    @admin.display(description="Roles asignados")
    def roles_asignados(self, obj):
        return ", ".join(group.name for group in obj.groups.all()) or "—"

    @admin.display(description="Privilegios administrativos")
    def privilegios(self, obj):
        return "Superusuario" if obj.is_superuser else ("Staff (sin acceso a Administración MD)" if obj.is_staff else "Sin privilegios administrativos")

    @admin.display(description="Permisos individuales existentes")
    def permisos_directos(self, obj):
        permisos = obj.user_permissions.select_related('content_type').all()
        if not permisos: return "Ninguno"
        return format_html('<div>Solo lectura; requieren revisión técnica.<ul>{}</ul></div>',
            format_html_join('', '<li>{}.{}</li>', ((p.content_type.app_label,p.codename) for p in permisos)))

    @admin.display(description="Acciones")
    def gestionar(self, obj):
        return format_html('<a href="{}">{}</a>', reverse('admin:auth_user_change', args=[obj.pk]),
                           'Consultar' if obj.username in INTERNAS else 'Gestionar')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('cuentademo').prefetch_related("groups")

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return (obj is None or obj.username not in INTERNAS) and super().has_change_permission(request, obj)

    def user_change_password(self, request, id, form_url=''):
        obj = self.get_object(request, unquote(id))
        if obj is not None and obj.username in INTERNAS:
            raise PermissionDenied
        return super().user_change_password(request, id, form_url)

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        if obj is not None and hasattr(obj, "cuentademo"):
            return (*fields, "username")
        return fields

    def get_fieldsets(self, request, obj=None):
        if obj is not None and obj.username in INTERNAS:
            return (("Cuenta interna protegida", {"fields": ("username", "tipo_cuenta", "is_active", "last_login", "date_joined")}),)
        if obj is not None and obj.is_superuser:
            # Los privilegios de administrador no se gestionan como roles de trabajador.
            return (self.fieldsets[0], ("Acceso protegido", {"fields": ("privilegios", "permisos_directos")}), self.fieldsets[2])
        return super().get_fieldsets(request, obj)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.is_staff = False
            obj.is_superuser = False
        super().save_model(request, obj, form, change)


@admin.register(Group)
class GrupoAdmin(DjangoGroupAdmin):
    form = GrupoForm
    filter_horizontal = ()
    fields = ('name', 'permissions', 'confirmar')
    list_display = ('name', 'usuarios_asignados', 'cantidad_permisos', 'alcance')
    search_fields = ['name']
    ordering = ['name']
    list_per_page = 25
    actions = None

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(md_users=Count('user', distinct=True), md_perms=Count('permissions', distinct=True))

    @admin.display(description='Cuentas asignadas', ordering='md_users')
    def usuarios_asignados(self, obj): return obj.md_users

    @admin.display(description='Permisos asignados', ordering='md_perms')
    def cantidad_permisos(self, obj): return obj.md_perms

    @admin.display(description='Alcance')
    def alcance(self, obj): return 'Rol oficial' if obj.name in ROLES else 'Grupo no oficial · consulta'

    def has_add_permission(self, request): return False
    def has_delete_permission(self, request, obj=None): return False
    def has_change_permission(self, request, obj=None):
        return (obj is None or obj.name in ROLES) and super().has_change_permission(request, obj)

    def get_fields(self, request, obj=None):
        if obj is not None and obj.name not in ROLES:
            return ('name', 'permissions')
        return super().get_fields(request, obj)


# ── CLIENTE ───────────────────────────────────────────────────────────────────

@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = [
        "razon_social",
        "numero_identificacion",
        "tipo_identificacion",
        "telefono_principal",
        "ciudad",
        "activo",
    ]
    list_filter = ["activo", "tipo_identificacion", "ciudad"]
    search_fields = ["razon_social", "numero_identificacion", "correo_electronico"]
    ordering = ["razon_social"]
    readonly_fields = ["creado_en", "actualizado", "creado_por"]
    actions = [activar_activos, desactivar_activos]
    fieldsets = (
        ("Identificación fiscal", {"fields": ("tipo_identificacion", "numero_identificacion")}),
        (
            "Datos comerciales",
            {
                "fields": (
                    "razon_social",
                    "nombre_comercial",
                    "correo_electronico",
                    "telefono_principal",
                    "telefono_secundario",
                    "direccion",
                    "ciudad",
                )
            },
        ),
        ("Configuración fiscal", {"fields": ("aplica_retencion_fuente", "porcentaje_retencion_fuente")}),
        (
            "Control",
            {"fields": ("activo", "creado_por", "creado_en", "actualizado"), "classes": ("collapse",)},
        ),
    )

    def has_delete_permission(self, request, obj=None):
        return False


# ── CATÁLOGO ──────────────────────────────────────────────────────────────────

@admin.register(CatalogoItem)
class CatalogoItemAdmin(admin.ModelAdmin):
    list_display = [
        "codigo",
        "nombre",
        "naturaleza",
        "unidad_medida",
        "precio_base_unitario",
        "tarifa_iva",
        "requiere_dimensiones",
        "activo",
    ]
    list_filter = ["naturaleza", "activo", "tarifa_iva", "unidad_medida"]
    search_fields = ["codigo", "nombre", "descripcion"]
    ordering = ["naturaleza", "nombre"]
    readonly_fields = ["creado_en", "actualizado"]
    actions = [activar_activos, desactivar_activos]

    def has_delete_permission(self, request, obj=None):
        return False


# ── ORDEN ─────────────────────────────────────────────────────────────────────

class OrdenItemInline(admin.TabularInline):
    model = OrdenItem
    extra = 0
    fields = [
        "catalogo_item",
        "descripcion_personalizada",
        "cantidad",
        "ancho_m",
        "alto_m",
        "precio_unitario_neto",
        "descuento_porcentaje",
        "tarifa_iva",
        "monto_neto",
        "monto_iva",
        "monto_total",
    ]
    readonly_fields = [
        "catalogo_item",
        "descripcion_personalizada",
        "cantidad",
        "ancho_m",
        "alto_m",
        "precio_unitario_neto",
        "descuento_porcentaje",
        "tarifa_iva",
        "monto_neto",
        "monto_iva",
        "monto_total",
    ]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class HistorialEstadoInline(admin.TabularInline):
    model = HistorialEstadoOrden
    extra = 0
    readonly_fields = ["estado_anterior", "estado_nuevo", "cambiado_por", "timestamp", "notas"]
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Orden)
class OrdenAdmin(admin.ModelAdmin):
    list_display = [
        "numero_orden",
        "cliente",
        "estado_badge",
        "prioridad",
        "total_orden",
        "fecha_compromiso",
        "asignado_a",
    ]
    list_filter = ["estado", "prioridad", "asignado_a"]
    search_fields = ["numero_orden", "cliente__razon_social", "descripcion_general"]
    readonly_fields = [
        "numero_orden",
        "estado",
        "cliente",
        "prioridad",
        "descripcion_general",
        "fecha_compromiso",
        "asignado_a",
        "subtotal_neto",
        "total_iva",
        "total_orden",
        "creado_en",
        "actualizado",
    ]
    inlines = [OrdenItemInline, HistorialEstadoInline]
    ordering = ["-creado_en"]
    fieldsets = (
        ("Identificación", {"fields": ("numero_orden", "cliente", "prioridad", "estado", "asignado_a")}),
        ("Detalles", {"fields": ("descripcion_general", "fecha_compromiso")}),
        ("Totales calculados", {"fields": ("subtotal_neto", "total_iva", "total_orden"), "classes": ("collapse",)}),
        ("Auditoría", {"fields": ("creado_en", "actualizado"), "classes": ("collapse",)}),
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Estado")
    def estado_badge(self, obj):
        tonos = {
            "COTIZADO": "muted",
            "PENDIENTE_PAGO": "warning",
            "EN_DISENIO": "info",
            "EN_PRODUCCION": "violet",
            "LISTO_ENTREGA": "brand",
            "ENTREGADO": "success",
            "CANCELADO": "danger",
        }
        return _badge(obj.get_estado_display(), tonos.get(obj.estado, "muted"))


@admin.register(HistorialEstadoOrden)
class HistorialEstadoOrdenAdmin(admin.ModelAdmin):
    list_display = ["orden", "estado_anterior", "estado_nuevo", "cambiado_por", "timestamp"]
    list_filter = ["estado_nuevo"]
    readonly_fields = ["orden", "estado_anterior", "estado_nuevo", "cambiado_por", "timestamp", "notas"]
    ordering = ["-timestamp"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ── FINANZAS ──────────────────────────────────────────────────────────────────

@admin.register(CategoriaFinanciera)
class CategoriaFinancieraAdmin(admin.ModelAdmin):
    list_display = ["codigo", "nombre", "tipo", "activa"]
    list_filter = ["tipo", "activa"]
    search_fields = ["codigo", "nombre"]
    actions = [activar_activas, desactivar_activas]

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Transaccion)
class TransaccionAdmin(admin.ModelAdmin):
    list_display = [
        "referencia",
        "tipo_badge",
        "categoria",
        "cliente_corto",
        "monto_neto",
        "monto_iva",
        "monto_flujo_caja",
        "metodo_pago",
        "fecha_emision",
        "anulada",
    ]
    list_filter = ["tipo", "anulada", "metodo_pago", "categoria"]
    search_fields = ["referencia", "descripcion", "cliente__razon_social"]
    readonly_fields = [
        "referencia",
        "tipo",
        "categoria",
        "descripcion",
        "orden",
        "cliente",
        "monto_neto",
        "base_iva",
        "tarifa_iva_aplicada",
        "monto_iva",
        "retencion_fuente",
        "retencion_iva",
        "monto_flujo_caja",
        "metodo_pago",
        "fecha_emision",
        "anulada",
        "transaccion_origen",
        "fecha_registro",
    ]
    ordering = ["-fecha_emision"]
    fieldsets = (
        ("Identificación", {"fields": ("referencia", "tipo", "categoria", "descripcion")}),
        ("Relaciones", {"fields": ("orden", "cliente")}),
        (
            "Desglose fiscal",
            {
                "fields": (
                    "monto_neto",
                    "base_iva",
                    "tarifa_iva_aplicada",
                    "monto_iva",
                    "retencion_fuente",
                    "retencion_iva",
                    "monto_flujo_caja",
                )
            },
        ),
        ("Pago", {"fields": ("metodo_pago", "fecha_emision")}),
        ("Estado", {"fields": ("anulada", "transaccion_origen", "fecha_registro"), "classes": ("collapse",)}),
    )

    @admin.display(description="Tipo")
    def tipo_badge(self, obj):
        return _badge(obj.get_tipo_display(), "success" if obj.tipo == "ING" else "danger")

    @admin.display(description="Cliente")
    def cliente_corto(self, obj):
        if obj.cliente:
            nombre = obj.cliente.razon_social
            return nombre[:25] + "…" if len(nombre) > 25 else nombre
        return "—"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# ── INVENTARIO ────────────────────────────────────────────────────────────────

@admin.register(MateriaPrima)
class MateriaPrimaAdmin(admin.ModelAdmin):
    readonly_fields = ["stock_actual"]
    list_display = [
        "nombre",
        "unidad_medida",
        "stock_actual",
        "stock_minimo",
        "costo_unitario",
        "alerta_stock_badge",
        "activo",
    ]
    list_filter = ["activo", "unidad_medida"]
    search_fields = ["nombre", "codigo", "proveedor"]
    actions = [activar_activos, desactivar_activos]

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Stock")
    def alerta_stock_badge(self, obj):
        if obj.alerta_stock:
            return _badge("Bajo mínimo", "danger")
        return _badge("OK", "success")


@admin.register(ConsumoMateriaPrima)
class ConsumoMateriaPrimaAdmin(admin.ModelAdmin):
    list_display = ["orden", "materia_prima", "cantidad", "costo_unitario_momento", "costo_total", "registrado_en"]
    list_filter = ["materia_prima"]
    readonly_fields = ["orden", "materia_prima", "cantidad", "costo_unitario_momento", "costo_total", "registrado_en"]
    search_fields = ["orden__numero_orden", "materia_prima__nombre"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
