from decimal import Decimal
from django.utils import timezone
from apps.crm.models import MateriaPrima, ConsumoMateriaPrima


def test_correct_order_with_audit_and_stale_protection(quoted_order, client_for):
    comercial, order_id, line_id = quoted_order
    path = f"/api/v1/produccion/ordenes/{order_id}/"
    def move(action, **fields):
        return comercial.post(path + "transicion/", {"accion": action, **fields}, format="json")
    first = move("confirmar_pedido")
    assert first.status_code == 200, first.data
    revision = first.data["revision_estado"]
    assert revision is not None
    assert any(t["accion"] == "volver_a_cotizado" for t in first.data["transiciones_disponibles"])
    board = comercial.get("/api/v1/produccion/kanban/").data
    card = next(o for c in board["columnas"] for o in c["ordenes"] if o["id"] == order_id)
    assert card["revision_estado"] == revision
    assert move("volver_a_cotizado", revision_estado=revision, notas=" ").status_code == 400
    assert move("volver_a_cotizado", notas="Error").status_code == 400
    denied = client_for("Inventario").post(path + "transicion/", {
        "accion": "volver_a_cotizado", "revision_estado": revision, "notas": "Error",
    }, format="json")
    assert denied.status_code == 403
    result = move("volver_a_cotizado", revision_estado=revision, notas="Orden equivocada")
    assert result.status_code == 200, result.data
    assert result.data["estado"] == "COTIZADO"
    assert result.data["total_orden"] == first.data["total_orden"]
    assert result.data["items"][0]["id"] == line_id
    assert [h["estado_nuevo"] for h in result.data["historial_estados"]] == ["PENDIENTE_PAGO", "COTIZADO"]
    assert result.data["historial_estados"][-1]["notas"] == "Corrección de estado: Orden equivocada"
    assert result.data["historial_estados"][-1]["cambiado_por_nombre"] == "Comercial"
    again = move("confirmar_pedido")
    assert again.status_code == 200
    assert move("volver_a_cotizado", revision_estado=revision, notas="Error").status_code == 409
    assert comercial.get(path).data["estado"] == "PENDIENTE_PAGO"


def test_reverse_delivery_and_protect_materials(quoted_order, client_for):
    comercial, order_id, _ = quoted_order
    path = f"/api/v1/produccion/ordenes/{order_id}/"
    def move(action, **fields):
        return comercial.post(path + "transicion/", {"accion": action, **fields}, format="json")
    for action in ("confirmar_pedido", "iniciar_disenio", "pasar_a_produccion"):
        result = move(action)
        assert result.status_code == 200, result.data
    material = MateriaPrima.objects.create(codigo="COR-MAT", nombre="Material ficticio", unidad_medida="UND", stock_actual=Decimal("5"), costo_unitario=Decimal("1"))
    produccion = client_for("Producción")
    consumo = produccion.post(
        "/api/v1/inventario/consumos/",
        {
            "orden": order_id,
            "materia_prima": material.pk,
            "cantidad": "2",
        },
        format="json",
    )
    assert consumo.status_code == 201, consumo.data
    assert move("volver_a_disenio", revision_estado=result.data["revision_estado"], notas="Error").status_code == 400
    assert comercial.get(path).data["estado"] == "EN_PRODUCCION"
    assert move("marcar_listo").status_code == 200
    delivered = move("registrar_entrega")
    assert delivered.status_code == 200
    assert delivered.data["estado"] == "ENTREGADO"
    result = move("volver_a_listo", revision_estado=delivered.data["revision_estado"], notas="Entrega equivocada")
    assert result.status_code == 200, result.data
    assert result.data["estado"] == "LISTO_ENTREGA"
    result = move("volver_a_produccion", revision_estado=result.data["revision_estado"], notas="Falta terminar")
    assert result.status_code == 200, result.data
    assert result.data["estado"] == "EN_PRODUCCION"
    material.refresh_from_db()
    assert material.stock_actual == Decimal("3")
    assert ConsumoMateriaPrima.objects.filter(orden_id=order_id).count() == 1


def test_financial_records_prevent_return_to_quote(quoted_order, client_for):
    comercial, order_id, _ = quoted_order
    path = f"/api/v1/produccion/ordenes/{order_id}/"
    first = comercial.post(path + "transicion/", {"accion": "confirmar_pedido"}, format="json")
    assert first.status_code == 200
    finance = client_for("Finanzas")
    cat = finance.post("/api/v1/finanzas/categorias/", {"codigo": "COR-ING", "nombre": "Ingreso ficticio", "tipo": "ING"}, format="json")
    assert cat.status_code == 201, cat.data
    money = finance.post("/api/v1/finanzas/transacciones/", {
        "referencia": "COR-001", "tipo": "ING", "categoria": cat.data["id"], "orden": order_id,
        "descripcion": "Pago ficticio", "monto_neto": "20.00", "metodo_pago": "TRANSF", "fecha_emision": timezone.localdate().isoformat(),
    }, format="json")
    assert money.status_code == 201, money.data
    result = comercial.post(path + "transicion/", {"accion": "volver_a_cotizado", "revision_estado": first.data["revision_estado"], "notas": "Error"}, format="json")
    assert result.status_code == 400, result.data
    assert comercial.get(path).data["estado"] == "PENDIENTE_PAGO"
    assert finance.get(f"/api/v1/finanzas/transacciones/{money.data['id']}/").status_code == 200
