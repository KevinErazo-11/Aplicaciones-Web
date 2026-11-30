from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.crm.models import CuentaDemo


def generar(*opciones):
    salida = StringIO()
    call_command("cuentas_demo", *opciones, stdout=salida)
    return salida.getvalue()


def claves_emitidas(texto):
    return {columnas[1]: columnas[2] for linea in texto.splitlines()
            if len(columnas := linea.split(" · ")) == 3 and columnas[2] not in ("activa", "desactivada")}


@pytest.mark.django_db
def test_cuentas_identidad_reintentos_colision_y_retiro():
    User = get_user_model()
    with pytest.raises(CommandError):
        generar()
    with override_settings(DEBUG=True):
        real = User.objects.create_user("demo.finanzas")
        with pytest.raises(CommandError):
            generar()
        assert not CuentaDemo.objects.exists() and User.objects.count() == 1
        real.username = "cuenta-real"
        real.save()
        claves = claves_emitidas(generar())
        assert len(claves) == len(set(claves.values())) == 5
        assert not claves_emitidas(generar())
        personal = User.objects.get(username="demo.inventario")
        assert personal.check_password(claves[personal.username])
        assert not personal.is_staff and not personal.is_superuser
        assert list(personal.groups.values_list("name", flat=True)) == ["Inventario"]
        renovadas = claves_emitidas(generar("--renovar-claves"))
        assert all(renovadas[n] != clave for n, clave in claves.items())
        browser = APIClient()
        assert browser.login(username=personal.username, password=renovadas[personal.username])
    generar("--desactivar")
    assert browser.get("/api/v1/auth/me/").status_code == 401
    assert not User.objects.filter(cuentademo__isnull=False,is_active=True).exists()
    assert User.objects.get(pk=real.pk).is_active
    with override_settings(DEBUG=True):
        assert not claves_emitidas(generar())
        assert len(claves_emitidas(generar("--renovar-claves"))) == 5


@pytest.mark.django_db
def test_acceso_unico_y_administracion(django_user_model):
    user = django_user_model.objects.create_user("coordinacion", password="clave-local-ensayo", is_staff=True)
    superuser = django_user_model.objects.create_superuser("administracion",password="clave-local-admin")
    web = APIClient()
    assert web.get("/").url == "/login"
    with override_settings(DEBUG=True, MD_FRONTEND_PORT=5210):
        assert web.get("/", HTTP_HOST="localhost:8000").url == "http://localhost:5210/login"
        assert web.get("/", HTTP_HOST="127.0.0.1:8000").url == "http://127.0.0.1:5210/login"
    assert web.get("/admin/").status_code == 302
    assert web.get("/admin/login/?next=https://example.invalid/").url == "/login?acceso=administracion"
    assert web.post("/admin/login/", {}).status_code == 405
    ruta = "/api/v1/auth/session/login/"
    creds = {"username":user.username, "password":"clave-local-ensayo", "acceso":"administracion"}
    assert web.post(ruta,creds,format="json").status_code == 403
    assert web.get("/api/v1/auth/me/").status_code == 401
    assert web.post(ruta,{**creds,"acceso":"trabajo"},format="json").data["puede_administrar"] is False
    assert web.get("/admin/auth/user/").status_code == 302
    admin = web.post(ruta,{"username":superuser.username, "password":"clave-local-admin", "acceso":"administracion"},format="json")
    assert admin.status_code == 200 and admin.data["puede_administrar"]
    assert web.get("/admin/auth/user/").status_code == 200
    assert web.post("/admin/logout/").url == "/login"
    assert web.get("/api/v1/auth/me/").status_code == 401


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_recorrido_con_cinco_perfiles():
    claves = claves_emitidas(generar())
    def sesion(perfil):
        web = APIClient()
        username = f"demo.{perfil}"
        assert web.login(username=username,password=claves[username])
        return web
    ventas, taller, bodega, caja, gerencia = map(sesion, ("comercial","produccion","inventario","finanzas","gerencia"))
    ordenes = "/api/v1/produccion/ordenes/"
    mayor = "/api/v1/finanzas/transacciones/"
    materias = "/api/v1/inventario/materias-primas/"
    def crear(web,ruta,datos):
        response = web.post(ruta,datos,format="json")
        assert response.status_code == 201, response.data
        return response.data["id"]
    cliente = crear(ventas,"/api/v1/crm/clientes/",{"tipo_identificacion":"PAS","numero_identificacion":"MUESTRA-01","razon_social":"Taller demo"})
    producto = crear(ventas,"/api/v1/crm/catalogo/",{"codigo":"DEMO-TEST","nombre":"Afiche","naturaleza":"PROD_FIS",
            "unidad_medida":"UND","precio_base_unitario":"25.00","tarifa_iva":"15.00"})
    orden = crear(ventas,ordenes,{"cliente":cliente})
    crear(ventas,"/api/v1/produccion/items/",{"orden":orden,"catalogo_item":producto,"cantidad":"2","precio_unitario_neto":"25.00","tarifa_iva":"15.00"})
    detalle = f"{ordenes}{orden}/"
    pf = crear(ventas,detalle+"proformas/",{"valida_hasta": timezone.localdate().isoformat()})
    assert ventas.get(f"{detalle}proformas/{pf}/pdf/").status_code == 200
    assert taller.get(detalle+"proformas/").status_code == 403
    def avanzar(web,accion):
        respuesta = web.post(detalle+"transicion/",{"accion":accion},format="json")
        assert respuesta.status_code == 200, respuesta.data
    avanzar(ventas,"confirmar_pedido")
    categoria = crear(caja,"/api/v1/finanzas/categorias/",{"tipo":"ING","codigo":"TALLER","nombre":"Pedidos"})
    crear(caja,mayor,{"tipo":"ING","categoria":categoria,"descripcion":"Pago del afiche","referencia":"TEST-COBRO",
          "monto_neto":"50","base_iva":"50","tarifa_iva_aplicada":"15","metodo_pago":"TRANSF",
          "fecha_emision":timezone.localdate().isoformat(),"orden":orden})
    for perfil in (ventas,bodega,taller):
        assert perfil.get(mayor).status_code == 403
    assert caja.get("/api/v1/finanzas/facturas-xml/").status_code == 200
    avanzar(taller,"iniciar_disenio")
    avanzar(taller,"pasar_a_produccion")
    materia = crear(bodega,materias,{"codigo":"TEST-PAP","nombre":"Papel","unidad_medida":"UND",
            "stock_actual":"10","stock_minimo":"2","costo_unitario":"0.5"})
    crear(taller,"/api/v1/inventario/consumos/",{"orden":orden,"materia_prima":materia,"cantidad":"2"})
    assert bodega.get(f"{materias}{materia}/").data["stock_actual"] == "8.0000"
    assert taller.post(f"{materias}{materia}/ajustar-stock/",{"cantidad":10,"motivo":"Ensayo"},format="json").status_code == 403
    avanzar(taller,"marcar_listo")
    avanzar(taller,"registrar_entrega")
    assert gerencia.get(detalle).data["estado"] == "ENTREGADO"
    assert gerencia.get("/api/v1/finanzas/dashboard/").status_code == 403
    assert caja.get("/api/v1/finanzas/dashboard/").data["finanzas"]["ingresos_brutos"] == "57.50"
    assert gerencia.get("/admin/auth/user/").status_code == 302
