from django.urls import reverse
from rest_framework.test import APIClient


def test_session_requires_csrf_and_logout_revokes_it(db, django_user_model):
    user = django_user_model.objects.create_user("usuario-prueba", password="ficticia-para-pruebas")
    browser = APIClient(enforce_csrf_checks=True)
    path = reverse("session-login")
    creds = {"username": user.username, "password": "ficticia-para-pruebas"}
    assert browser.post(path, creds, format="json").status_code == 403
    assert browser.get(reverse("auth-csrf")).status_code == 200
    token = browser.cookies["csrftoken"].value
    response = browser.post(path, creds, format="json", HTTP_X_CSRFTOKEN=token)
    assert response.status_code == 200, response.content
    assert response.cookies["sessionid"]["httponly"]
    assert browser.get(reverse("auth-profile")).status_code == 200
    new_token = browser.cookies["csrftoken"].value
    assert new_token != token
    assert browser.post(reverse("session-logout")).status_code == 403
    assert browser.post(reverse("session-logout"), HTTP_X_CSRFTOKEN=new_token).status_code == 204
    assert browser.get(reverse("auth-profile")).status_code == 401


def test_permissions_do_not_open_finance_to_commercial_users(client_for):
    anonymous = APIClient()
    assert anonymous.get("/api/v1/finanzas/transacciones/").status_code == 401
    comercial = client_for("Comercial")
    assert comercial.get("/api/v1/crm/clientes/").status_code == 200
    assert comercial.get("/api/v1/finanzas/transacciones/").status_code == 403
    assert comercial.get("/api/v1/finanzas/dashboard/").status_code == 403
    assert client_for().get("/api/v1/produccion/kanban/").status_code == 403


def test_partial_customer_update_and_deactivation(client_for):
    comercial = client_for("Comercial")
    base = "/api/v1/crm/clientes/"
    item = comercial.post(base, {
        "tipo_identificacion": "PAS", "numero_identificacion": "X-12345678912345",
        "razon_social": "Cliente ficticio", "direccion": "Dirección ficticia",
    }, format="json")
    assert item.status_code == 201, item.data
    path = f"{base}{item.data['id']}/"
    updated = comercial.patch(path, {"razon_social": "Nuevo nombre"}, format="json")
    assert updated.status_code == 200
    assert updated.data["direccion"] == "Dirección ficticia"
    assert comercial.patch(path, {"tipo_identificacion": "CED"}, format="json").status_code == 400
    assert comercial.delete(path).status_code == 200
    assert comercial.get(base).data["count"] == 0
    assert comercial.get(base, {"todos": "true"}).data["count"] == 1


def test_order_totals_history_permissions_and_state(quoted_order, client_for):
    comercial, order_id, line_id = quoted_order
    order_api = f"/api/v1/produccion/ordenes/{order_id}/"
    line_api = f"/api/v1/produccion/items/{line_id}/"
    assert comercial.get(order_api).data["total_orden"] == "28.75"
    updated = comercial.patch(line_api, {"cantidad": "3"}, format="json")
    assert updated.status_code == 200, updated.data
    assert comercial.get(order_api).data["total_orden"] == "43.12"
    assert comercial.delete(line_api).status_code == 204
    assert comercial.get(order_api).data["total_orden"] == "0.00"
    assert comercial.post(order_api + "transicion/", {"accion": "confirmar_pedido"}, format="json").status_code == 400
    payload = {key: updated.data[key] for key in ("orden", "catalogo_item", "cantidad", "precio_unitario_neto", "tarifa_iva")}
    new_line = comercial.post("/api/v1/produccion/items/", payload, format="json")
    assert new_line.status_code == 201, new_line.data
    production = client_for("Producción")
    assert production.patch(order_api, {"prioridad": "URGENTE"}, format="json").status_code == 403
    moved = production.post(order_api + "transicion/", {"accion": "confirmar_pedido", "notas": "Aceptada"}, format="json")
    assert moved.status_code == 200, moved.data
    assert moved.data["estado"] == "PENDIENTE_PAGO"
    assert moved.data["historial_estados"][0]["notas"] == "Aceptada"
    assert moved.data["historial_estados"][0]["cambiado_por_nombre"] == "Producción"
    assert comercial.patch(f"/api/v1/produccion/items/{new_line.data['id']}/", {"cantidad": "4"}, format="json").status_code == 400
    assert production.post(order_api + "transicion/", {"accion": "registrar_entrega"}, format="json").status_code == 409
    assert len(comercial.get(order_api + "historial/").data) == 1


def test_inventory_consumption_and_adjustment_are_atomic(quoted_order, client_for):
    comercial, order_id, _ = quoted_order
    inventory = client_for("Inventario")
    path = "/api/v1/inventario/materias-primas/"
    matter = inventory.post(path, {
        "codigo": "VIN-DEMO", "nombre": "Vinilo de prueba", "unidad_medida": "M2",
        "stock_actual": "4", "stock_minimo": "2.5", "costo_unitario": "2.5",
    }, format="json")
    assert matter.status_code == 201, matter.data
    detail = f"{path}{matter.data['id']}/"
    flows = "/api/v1/inventario/consumos/"
    selection = {"orden": order_id, "materia_prima": matter.data["id"], "cantidad": "2"}
    assert inventory.post(flows, selection, format="json").status_code == 400
    for action in ("confirmar_pedido", "iniciar_disenio", "pasar_a_produccion"):
        response = comercial.post(f"/api/v1/produccion/ordenes/{order_id}/transicion/", {"accion": action}, format="json")
        assert response.status_code == 200, response.data
    consumption = inventory.post(flows, selection, format="json")
    assert consumption.status_code == 201, consumption.data
    assert consumption.data["costo_total"] == "5.00"
    assert inventory.post(flows, {**selection, "cantidad": "3"}, format="json").status_code == 400
    assert inventory.post(flows, {**selection, "cantidad": "-1"}, format="json").status_code == 400
    assert inventory.patch(f"{flows}{consumption.data['id']}/", {"cantidad": "1"}, format="json").status_code == 403
    assert inventory.get(detail).data["stock_actual"] == "2.0000"
    assert inventory.get(path + "alertas/").data["total_alertas"] == 1
    assert inventory.patch(detail, {"stock_actual": "12"}, format="json").status_code == 400
    assert inventory.post(detail + "ajustar-stock/", {"cantidad": "-3", "motivo": "Inventario"}, format="json").status_code == 400
    adjust = inventory.post(detail + "ajustar-stock/", {"cantidad": "3", "motivo": "Inventario"}, format="json")
    assert adjust.status_code == 201, adjust.data
    assert inventory.get(detail + "ajustes/").data["results"][0]["saldo_nuevo"] == "5.0000"
