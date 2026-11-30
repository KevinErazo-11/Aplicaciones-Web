from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, connections

from apps.crm.models import Cliente, ConsumoMateriaPrima, EstadoOrden, MateriaPrima, Orden


@pytest.mark.django_db(transaction=True)
def test_parallel_orders_and_consumption_use_postgres_locks():
    if connection.vendor != "postgresql":
        pytest.skip("Esta comprobación requiere los bloqueos de PostgreSQL.")

    actor = get_user_model().objects.create_user("actor-de-prueba")
    customer = Cliente.objects.create(
        tipo_identificacion="PAS", numero_identificacion="DEMO-PAR", razon_social="Cliente ficticio",
    )
    material = MateriaPrima.objects.create(
        codigo="PAR", nombre="Prueba", unidad_medida="UND", stock_actual=Decimal("3"), costo_unitario=Decimal("1"),
    )

    def create_order(_):
        try:
            return Orden.objects.create(cliente_id=customer.pk, estado=EstadoOrden.EN_PRODUCCION)
        finally:
            connections.close_all()

    def consume(order):
        try:
            ConsumoMateriaPrima.objects.create(
                orden=order, materia_prima_id=material.pk, cantidad=Decimal("2"), registrado_por_id=actor.pk,
            )
            return True
        except ValidationError as exc:
            assert "cantidad" in exc.message_dict, exc
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        orders = list(pool.map(create_order, range(2)))
        results = list(pool.map(consume, orders))

    assert orders[0].numero_orden != orders[1].numero_orden
    assert sorted(results) == [False, True]
    material.refresh_from_db()
    assert material.stock_actual == Decimal("1")
    assert ConsumoMateriaPrima.objects.count() == 1
