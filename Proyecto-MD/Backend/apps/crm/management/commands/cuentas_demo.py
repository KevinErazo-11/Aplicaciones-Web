from secrets import token_urlsafe

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from apps.crm.models import CuentaDemo


PERFILES = (
    ("gerencia", "Gerencia", "Valeria", "Demo"),
    ("comercial", "Comercial", "Daniel", "Demo"),
    ("produccion", "Producción", "Lucía", "Demo"),
    ("inventario", "Inventario", "Mateo", "Demo"),
    ("finanzas", "Finanzas", "Ana", "Demo"),
)


class Command(BaseCommand):
    help = "Prepara cinco cuentas ficticias de trabajo para practicar en la instalación local."

    def add_arguments(self, parser):
        grupo = parser.add_mutually_exclusive_group()
        grupo.add_argument("--renovar-claves", action="store_true", help="Reactiva las cuentas demo con claves nuevas.")
        grupo.add_argument("--desactivar", action="store_true", help="Desactiva las cuentas creadas por este comando.")

    def handle(self, *args, **options):
        retirar = options["desactivar"]
        renovar = options["renovar_claves"]
        if not retirar and not settings.DEBUG:
            raise CommandError("Las cuentas de práctica se crean únicamente en desarrollo.")
        filas = []
        User = get_user_model()
        with transaction.atomic():
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [0x4D44, 2])
            if retirar:
                cuentas = User.objects.select_for_update().filter(cuentademo__isnull=False, is_active=True)
                for usuario in cuentas:
                    usuario.is_active = False
                    usuario.set_unusable_password()
                    usuario.save(update_fields=["is_active", "password"])
                    filas.append(f"{usuario.username} · desactivada")
            else:
                call_command("setup_roles", stdout=self.stdout)
                for codigo, grupo, nombre, apellido in PERFILES:
                    username = f"demo.{codigo}"
                    cuenta = CuentaDemo.objects.filter(perfil=codigo).first()
                    if cuenta:
                        usuario = User.objects.select_for_update().get(pk=cuenta.usuario_id)
                        if usuario.username != username or usuario.is_staff or usuario.is_superuser:
                            raise CommandError(f"Revisa la cuenta asociada con {grupo} antes de renovar sus claves.")
                        if not renovar:
                            estado = "activa" if usuario.is_active else "desactivada"
                            filas.append(f"{grupo} · {username} · {estado}")
                            continue
                    else:
                        if User.objects.filter(username=username).exists():
                            raise CommandError(f"El usuario {username} ya existe fuera de la demo. No se hicieron cambios.")
                        usuario = User(username=username, first_name=nombre, last_name=apellido)
                    clave = token_urlsafe(18)
                    usuario.set_password(clave)
                    usuario.is_active = True
                    usuario.save()
                    if not cuenta:
                        CuentaDemo.objects.create(usuario=usuario, perfil=codigo)
                    usuario.user_permissions.clear()
                    usuario.groups.set([Group.objects.get(name=grupo)])
                    filas.append(f"{grupo} · {username} · {clave}")
        if filas:
            self.stdout.write("\n".join(filas))
        elif retirar:
            self.stdout.write("No hay cuentas de práctica activas.")
