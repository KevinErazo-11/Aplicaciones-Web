"""Puntos de entrada del portal público y del sitio administrativo."""
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.admin import AdminSite
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.http import HttpResponseNotAllowed, HttpResponseRedirect
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


SECCIONES_ADMIN = {
    "usuarios": {
        "key": "usuarios",
        "titulo": "Usuarios y permisos",
        "descripcion": "Gestiona cuentas, roles y accesos del equipo.",
        "icono": "people",
        "prioridad": 10,
    },
    "configuracion": {
        "key": "configuracion",
        "titulo": "Configuración del negocio",
        "descripcion": "Mantén catálogos, insumos y parámetros base de la operación.",
        "icono": "tune",
        "prioridad": 20,
    },
    "auditoria": {
        "key": "auditoria",
        "titulo": "Auditoría y trazabilidad",
        "descripcion": "Consulta cambios, responsables e historial operativo.",
        "icono": "history",
        "prioridad": 30,
    },
    "registros": {
        "key": "registros",
        "titulo": "Registros internos",
        "descripcion": "Revisa órdenes, movimientos y consumos sin alterar los flujos del portal.",
        "icono": "folder",
        "prioridad": 40,
    },
    "seguridad": {
        "key": "seguridad",
        "titulo": "Seguridad y mantenimiento",
        "descripcion": "Supervisa sesiones, tokens y herramientas administrativas reservadas.",
        "icono": "shield",
        "prioridad": 50,
    },
    "otros": {
        "key": "otros",
        "titulo": "Otros módulos",
        "descripcion": "Accesos adicionales disponibles para el superusuario.",
        "icono": "apps",
        "prioridad": 60,
    },
}


MODELOS_POR_SECCION = {
    ("auth", "user"): "usuarios",
    ("auth", "group"): "usuarios",
    ("crm", "cliente"): "configuracion",
    ("crm", "catalogoitem"): "configuracion",
    ("crm", "categoriafinanciera"): "configuracion",
    ("crm", "materiaprima"): "configuracion",
    ("crm", "historialestadoorden"): "auditoria",
    ("auditlog", "logentry"): "auditoria",
    ("crm", "orden"): "registros",
    ("crm", "ordenitem"): "registros",
    ("crm", "transaccion"): "registros",
    ("crm", "consumomateriaprima"): "registros",
    ("token_blacklist", "blacklistedtoken"): "seguridad",
    ("token_blacklist", "outstandingtoken"): "seguridad",
}


def puede_administrar(usuario):
    return usuario.is_active and usuario.is_staff and usuario.is_superuser


def direccion_portal(request, ruta):
    if not settings.DEBUG:
        return ruta
    host = urlsplit("//" + request.get_host()).hostname
    # Los destinos son internos. En desarrollo conservamos el host local de la cookie.
    host = "127.0.0.1" if host == "127.0.0.1" else "localhost"
    return f"http://{host}:{settings.MD_FRONTEND_PORT}{ruta}"


@require_safe
@never_cache
def entrada(request):
    return HttpResponseRedirect(direccion_portal(request, "/login"))


class AdminMD(AdminSite):
    site_header = "MD · Administración"
    site_title = "Administración MD"
    index_title = "Administración"
    enable_nav_sidebar = False
    index_template = "admin/index.html"
    app_index_template = "admin/app_index.html"

    def has_permission(self, request):
        return puede_administrar(request.user)

    def _resolver_seccion(self, app, modelo):
        app_label = (app.get("app_label") or "").lower()
        object_name = (modelo.get("object_name") or modelo.get("name") or "").replace(" ", "").lower()
        return MODELOS_POR_SECCION.get((app_label, object_name), "otros")

    def _construir_secciones(self, app_list):
        buckets = {key: {**meta, "items": []} for key, meta in SECCIONES_ADMIN.items()}
        for app in app_list:
            for modelo in app.get("models", []):
                key = self._resolver_seccion(app, modelo)
                buckets[key]["items"].append(
                    {
                        "app_label": app.get("app_label"),
                        "app_name": app.get("name"),
                        "name": modelo.get("name"),
                        "object_name": modelo.get("object_name"),
                        "admin_url": modelo.get("admin_url"),
                        "add_url": modelo.get("add_url"),
                        "view_only": modelo.get("view_only", False),
                        "perms": modelo.get("perms", {}),
                    }
                )
        secciones = [bucket for bucket in buckets.values() if bucket["items"]]
        for section in secciones:
            section["items"].sort(key=lambda item: item["name"])
        return sorted(secciones, key=lambda section: section["prioridad"])

    def each_context(self, request):
        context = super().each_context(request)
        context["md_portal_url"] = direccion_portal(request, "/")
        if not self.has_permission(request):
            return context
        prefix = f"{self.name}:"
        home = reverse(prefix + "index")
        match = request.resolver_match
        route = match.url_name if match else ""
        selected = request.GET.get("seccion", "") if route == "index" else ""
        sections = self._construir_secciones(context["available_apps"])
        active = selected if selected in ("auditoria", "seguridad", "configuracion", "registros", "otros") else "general"
        if route.startswith("auth_user_"):
            active = "usuarios"
        elif route.startswith("auth_group_"):
            active = "roles"
        elif route != "index":
            for section in sections:
                if any(route.startswith(f'{item["app_label"]}_{item["object_name"].lower()}_') for item in section["items"]):
                    active = section["key"]
                    break
        tabs = [
            ("general", "General", home),
            ("usuarios", "Usuarios", reverse(prefix + "auth_user_changelist")),
            ("roles", "Roles y permisos", reverse(prefix + "auth_group_changelist")),
            ("auditoria", "Auditoría", home + "?seccion=auditoria"),
            ("seguridad", "Seguridad", home + "?seccion=seguridad"),
            ("configuracion", "Configuración", home + "?seccion=configuracion"),
            ("registros", "Registros", home + "?seccion=registros"),
            ("otros", "Mantenimiento", home + "?seccion=otros"),
        ]
        context.update(md_admin_tabs=[dict(key=k, label=l, url=u, active=k == active) for k,l,u in tabs],
                       md_admin_sections=sections, md_admin_active=active)
        if route in ("index", "auth_user_changelist") and active in ("general", "usuarios"):
            context["md_user_counts"] = get_user_model().objects.aggregate(
                total=Count("pk"), activos=Count("pk", filter=Q(is_active=True)),
                inactivos=Count("pk", filter=Q(is_active=False)),
                administradores=Count("pk", filter=Q(is_active=True, is_staff=True, is_superuser=True)))
        return context

    def index(self, request, extra_context=None):
        selected = request.GET.get("seccion", "")
        # Only fixed section keys are accepted. No user-supplied template names.
        if selected not in ("auditoria", "seguridad", "configuracion", "registros", "otros"):
            selected = ""
        context = {"md_section_key": selected}
        if not selected:
            context["md_recent_actions"] = list(LogEntry.objects.select_related("user", "content_type").order_by("-action_time", "-pk")[:8])
        context.update(extra_context or {})
        return super().index(request, extra_context=context)

    @method_decorator(never_cache)
    def login(self, request, extra_context=None):
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        ruta = "/admin/" if self.has_permission(request) else "/login?acceso=administracion"
        return HttpResponseRedirect(direccion_portal(request, ruta))


class CanonicalizarAdminLocal:
    """Los enlaces antiguos del Admin abren la misma dirección que el portal."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in ("GET", "HEAD") and (
            request.path == "/admin" or request.path.startswith("/admin/")
        ):
            host = urlsplit("//" + request.get_host())
            if host.hostname in ("localhost", "127.0.0.1") and host.port != settings.MD_FRONTEND_PORT:
                return HttpResponseRedirect(direccion_portal(request, request.get_full_path()))
        return self.get_response(request)
