from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "Crea o actualiza los grupos estándar de la aplicación."

    def add_arguments(self, parser):
        parser.add_argument("--sync", action="store_true", help="Reemplaza permisos de grupos existentes.")

    @transaction.atomic
    def handle(self, *args, **options):
        roles = {
            "Comercial": {
                "cliente": ("view", "add", "change", "delete"),
                "catalogoitem": ("view", "add", "change", "delete"),
                "orden": ("view", "add", "change", "transicionar"),
                "ordenitem": ("view", "add", "change", "delete"),
            },
            "Producción": {
                "orden": ("view", "transicionar"),
                "catalogoitem": ("view",),
                "ordenitem": ("view",),
                "materiaprima": ("view",),
                "consumomateriaprima": ("view", "add"),
            },
            "Inventario": {
                "orden": ("view",),
                "materiaprima": ("view", "add", "change"),
                "consumomateriaprima": ("view", "add"),
            },
            "Finanzas": {
                "cliente": ("view",),
                "orden": ("view",),
                "transaccion": ("view", "add", "change"),
                "categoriafinanciera": ("view", "add", "change"),
            },
        }
        # Gerencia conserva permisos operativos, no financieros.
        gerencia = {}
        for nombre, modelos in roles.items():
            if nombre == "Finanzas":
                continue
            for modelo, acciones in modelos.items():
                gerencia.setdefault(modelo, set()).update(acciones)
        roles["Gerencia"] = gerencia
        for name, models in roles.items():
            codenames = [f"{action}_{model}" for model, actions in models.items() for action in actions]
            permissions = Permission.objects.filter(content_type__app_label="crm", codename__in=codenames)
            group, created = Group.objects.get_or_create(name=name)
            if created or options["sync"]:
                group.permissions.set(permissions)
            if name == "Gerencia":
                # Elimina únicamente permisos financieros heredados de versiones anteriores.
                group.permissions.remove(*Permission.objects.filter(
                    content_type__app_label="crm",
                    content_type__model__in=["transaccion", "categoriafinanciera", "facturaxml"],
                ))
            self.stdout.write(self.style.SUCCESS(name))
