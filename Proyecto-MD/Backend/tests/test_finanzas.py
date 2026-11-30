from decimal import Decimal
from django.utils import timezone


def test_posted_transaction_is_immutable_and_reversed_once(client_for):
    finance = client_for("Finanzas")
    category = finance.post("/api/v1/finanzas/categorias/", {
        "codigo": "DEMO-ING", "nombre": "Ingreso de prueba", "tipo": "ING",
    }, format="json")
    assert category.status_code == 201, category.data
    today = timezone.localdate().isoformat()
    path = "/api/v1/finanzas/transacciones/"
    payload = {
        "referencia": "REG-" + "1" * 46, "tipo": "ING", "categoria": category.data["id"],
        "descripcion": "Ingreso de prueba", "monto_neto": "100.00", "base_iva": "100",
        "tarifa_iva_aplicada": "15", "metodo_pago": "TRANSF", "fecha_emision": today,
    }
    assert finance.post(path, {**payload, "retencion_iva": "16"}, format="json").status_code == 400
    response = finance.post(path, payload, format="json")
    assert response.status_code == 201, response.data
    assert response.data["monto_iva"] == "15.00"
    assert response.data["monto_flujo_caja"] == "115.00"
    origin = f"{path}{response.data['id']}/"
    assert finance.patch(origin, {"monto_neto": "1"}, format="json").status_code == 405
    assert finance.delete(origin).status_code == 200
    assert finance.delete(origin).status_code == 400
    rows = finance.get(path).data["results"]
    counter = next(row for row in rows if row["transaccion_origen"])
    assert counter["monto_flujo_caja"] == "-115.00"
    assert finance.delete(f"{path}{counter['id']}/").status_code == 400
    report = finance.get("/api/v1/finanzas/reportes/utilidad/", {"fecha_inicio": today, "fecha_fin": today})
    assert report.status_code == 200, report.data
    assert Decimal(report.data["ingresos_brutos"]) == 0
    taxes = finance.get("/api/v1/finanzas/reportes/iva/", {"fecha_inicio": today, "fecha_fin": today})
    assert taxes.status_code == 200, taxes.data
    assert Decimal(taxes.data["iva_ventas"]) == 0


def test_dashboard_reconciles_date_range_and_rejects_invalid_dates(client_for):
    finance = client_for("Finanzas")
    category = finance.post("/api/v1/finanzas/categorias/", {
        "codigo": "PERIODO-ING", "nombre": "Ingreso de prueba", "tipo": "ING",
    }, format="json")
    assert category.status_code == 201
    path = "/api/v1/finanzas/transacciones/"
    payload = {
        "tipo": "ING", "categoria": category.data["id"], "descripcion": "Movimiento de prueba",
        "monto_neto": "100.00", "metodo_pago": "TRANSF",
    }
    for reference, day in (("FEB-01", "2025-02-08"), ("MAR-01", "2025-03-08")):
        response = finance.post(path, {**payload, "referencia": reference, "fecha_emision": day}, format="json")
        assert response.status_code == 201, response.data
    dashboard = "/api/v1/finanzas/dashboard/"
    february = {"fecha_inicio": "2025-02-01", "fecha_fin": "2025-02-28"}
    summary = finance.get(dashboard, february)
    assert summary.status_code == 200, summary.data
    assert summary.json()["periodo"] == {"inicio": "2025-02-01", "fin": "2025-02-28"}
    assert Decimal(summary.data["finanzas"]["ingresos_brutos"]) == Decimal("100.00")
    assert finance.get(dashboard, {"fecha_inicio": "2025-03-08", "fecha_fin": "2025-02-08"}).status_code == 400
    assert finance.get("/api/v1/finanzas/reportes/tendencia/", {"anio": "inválido"}).status_code == 400
