from datetime import timedelta

from django.utils import timezone

from apps.crm.models import Proforma


def test_proforma_preserva_importes_condiciones_y_pdf(quoted_order):
    comercial, orden_id, linea_id = quoted_order
    base = f"/api/v1/produccion/ordenes/{orden_id}/proformas/"
    condiciones = {
        "valida_hasta": (timezone.localdate() + timedelta(days=15)).isoformat(),
        "forma_pago": "50% de anticipo y 50% contra entrega",
        "instalacion": "Incluye instalación",
        "observaciones": 'Medidas < 1 m & sustrato "blanco".',
    }

    emitida = comercial.post(base, condiciones, format="json")
    assert emitida.status_code == 201, emitida.data
    version = emitida.data
    assert version["version"] == 1
    ruta_pdf = base + f"{version['id']}/pdf/"
    descarga = comercial.get(ruta_pdf)
    assert descarga.status_code == 200
    assert descarga["Content-Type"] == "application/pdf"
    assert descarga["Content-Disposition"].startswith("attachment;")
    assert descarga["Cache-Control"] == "private, no-store"
    pdf = b"".join(descarga.streaming_content)
    assert pdf.startswith(b"%PDF-")

    repetida = comercial.post(base, condiciones, format="json")
    assert repetida.status_code == 200
    assert repetida.data["id"] == version["id"]

    editada = comercial.patch(
        f"/api/v1/produccion/items/{linea_id}/",
        {"precio_unitario_neto": "15.75", "tarifa_iva": "0.00"},
        format="json",
    )
    assert editada.status_code == 200, editada.data
    segunda = comercial.post(base, {**condiciones, "forma_pago": "Pago en una sola cuota"}, format="json")
    assert segunda.status_code == 201, segunda.data
    assert segunda.data["version"] == 2
    historial = comercial.get(base)
    assert [fila["version"] for fila in historial.data["results"]] == [2, 1]
    antigua, nueva = [Proforma.objects.get(pk=pk) for pk in [version["id"], segunda.data["id"]]]
    assert antigua.datos["iva_por_tasa"] == {"15.00": "3.75"}
    assert antigua.datos["total"] == "28.75"
    assert nueva.datos["iva_por_tasa"] == {"0.00": "0.00"}
    assert nueva.datos["total"] == "31.50"
    assert antigua.datos["condiciones"]["forma_pago"] == condiciones["forma_pago"]
    assert b"".join(comercial.get(ruta_pdf).streaming_content) == pdf


def test_proforma_limita_acceso_y_emision(quoted_order, client_for):
    comercial, orden_id, _ = quoted_order
    orden_url = f"/api/v1/produccion/ordenes/{orden_id}/"
    base = orden_url + "proformas/"
    hoy = timezone.localdate()
    datos = {"valida_hasta": hoy.isoformat()}
    previa = comercial.post(base, {"valida_hasta": (hoy - timedelta(days=1)).isoformat()}, format="json")
    assert previa.status_code == 400
    primera = comercial.post(base, datos, format="json")
    assert primera.status_code == 201, primera.data
    pdf_path = f"{primera.data['id']}/pdf/"

    produccion = client_for("Producción")
    assert produccion.get(orden_url).status_code == 200
    assert produccion.get(base).status_code == 403
    assert produccion.post(base, datos, format="json").status_code == 403
    assert produccion.get(base + pdf_path).status_code == 403

    orden = comercial.get(orden_url).data
    vacia = comercial.post("/api/v1/produccion/ordenes/", {"cliente": orden["cliente"]}, format="json")
    assert vacia.status_code == 201, vacia.data
    otra = f"/api/v1/produccion/ordenes/{vacia.data['id']}/proformas/"
    assert comercial.post(otra, datos, format="json").status_code == 400
    assert comercial.get(otra + pdf_path).status_code == 404

    confirmada = comercial.post(orden_url + "transicion/", {"accion": "confirmar_pedido"}, format="json")
    assert confirmada.status_code == 200, confirmada.data
    assert comercial.post(base, datos, format="json").status_code == 400
    assert comercial.get(base + pdf_path).status_code == 200
