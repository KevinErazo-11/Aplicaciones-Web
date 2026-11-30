import pytest
from django.contrib.auth.models import Group
from django.core.management import call_command
from rest_framework.test import APIClient


@pytest.fixture
def client_for(db, django_user_model):
    call_command("setup_roles", verbosity=0)

    def create(role=None):
        username = role or "sem-grupo"
        user = django_user_model.objects.create_user(username, password="ficticia-para-pruebas")
        if role:
            user.groups.add(Group.objects.get(name=role))
        client = APIClient()
        client.force_authenticate(user)
        return client

    return create


@pytest.fixture
def quoted_order(client_for):
    comercial = client_for("Comercial")
    customer = comercial.post("/api/v1/crm/clientes/", {
        "tipo_identificacion": "PAS", "numero_identificacion": "DEMO-TEST",
        "razon_social": "Estudio de prueba", "direccion": "Dirección ficticia",
    }, format="json")
    assert customer.status_code == 201, customer.data
    catalog = comercial.post("/api/v1/crm/catalogo/", {
        "codigo": "SERV-TEST", "nombre": "Impresión de prueba", "naturaleza": "PROD_FIS",
        "unidad_medida": "UND", "precio_base_unitario": "12.50", "tarifa_iva": "15.00",
    }, format="json")
    assert catalog.status_code == 201, catalog.data
    order = comercial.post("/api/v1/produccion/ordenes/", {
        "cliente": customer.data["id"], "estado": "ENTREGADO",
    }, format="json")
    assert order.status_code == 201, order.data
    assert order.data["estado"] == "COTIZADO"
    line = comercial.post("/api/v1/produccion/items/", {
        "orden": order.data["id"], "catalogo_item": catalog.data["id"],
        "cantidad": "2", "precio_unitario_neto": "12.50", "tarifa_iva": "15.00",
    }, format="json")
    assert line.status_code == 201, line.data
    return comercial, order.data["id"], line.data["id"]
