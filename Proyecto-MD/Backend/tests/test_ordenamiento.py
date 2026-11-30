from decimal import Decimal

from apps.crm.models import CatalogoItem, Cliente


def test_clientes_ciudad_preferida_antes_de_paginar(client_for):
    api = client_for("Comercial")
    for i in range(25):
        Cliente.objects.create(tipo_identificacion="PAS", numero_identificacion=f"ORD-{i:03}", razon_social=f"Cliente {i:03}", ciudad="Ibarra" if i >= 22 else "Atuntaqui")
    url = "/api/v1/crm/clientes/"
    params = {"ordering": "ciudad_preferida,ciudad,id", "ciudad_primero": "ibarra"}
    first = api.get(url, params)
    assert first.status_code == 200, first.data
    assert first.data["count"] == 25
    assert [r["ciudad"] for r in first.data["results"][:3]] == ["Ibarra"] * 3
    second = api.get(url, {**params, "page": 2})
    assert second.status_code == 200
    assert not ({r["id"] for r in first.data["results"]} & {r["id"] for r in second.data["results"]})
    search = api.get(url, {"search": "Ibarra", "ordering": "-creado_en,id"})
    assert search.status_code == 200 and search.data["count"] == 3


def test_catalogo_precios_y_iva_numericos(client_for):
    api = client_for("Comercial")
    for i, (price, tax) in enumerate([(2, "15.00"), (100, "0.00"), (10, "5.00")]):
        CatalogoItem.objects.create(codigo=f"ORD-{i}", nombre=f"Item {i}", naturaleza="PROD_FIS", unidad_medida="UND", precio_base_unitario=Decimal(price), tarifa_iva=tax)
    url = "/api/v1/crm/catalogo/"
    for ordering, expected in [("precio_base_unitario,id", [2, 10, 100]), ("-precio_base_unitario,id", [100, 10, 2])]:
        response = api.get(url, {"ordering": ordering})
        assert response.status_code == 200, response.data
        assert [Decimal(r["precio_base_unitario"]) for r in response.data["results"]] == expected
    response = api.get(url, {"ordering": "iva_numerico,id"})
    assert response.status_code == 200, response.data
    assert [Decimal(r["tarifa_iva"]) for r in response.data["results"]] == [0, 5, 15]
