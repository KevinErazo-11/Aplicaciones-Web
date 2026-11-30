"""Exportación relacional de la cohorte SIM2 y matriz de cotizaciones."""

import csv
import json
from contextlib import contextmanager
from decimal import Decimal
from io import TextIOWrapper
from tempfile import SpooledTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from django.db import connection, transaction
from django.utils import timezone
from apps.crm.models import (
    AjusteStock,
    CatalogoItem,
    CategoriaFinanciera,
    Cliente,
    ConsumoMateriaPrima,
    HistorialEstadoOrden,
    MateriaPrima,
    Orden,
    OrdenItem,
    Proforma,
    Transaccion,
)

PREFIJO = "SIM2-"
ACTOR = "md-simulacion-v2"


def celda(valor):
    if isinstance(valor, (dict, list)):
        return json.dumps(valor, ensure_ascii=False, sort_keys=True)
    if hasattr(valor, "isoformat"):
        return valor.isoformat()
    if isinstance(valor, str) and valor.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + valor
    return valor


@contextmanager
def escribir_csv(archivo, nombre, campos):
    with archivo.open(nombre + ".csv", "w") as crudo, TextIOWrapper(crudo, "utf-8-sig", newline="") as salida:
        writer = csv.writer(salida)
        writer.writerow(campos)
        yield writer


def tablas():
    # Los registros de otras cohortes, usuarios y credenciales quedan fuera de la exportación.
    orden = {"orden__creado_por__username": ACTOR, "orden__numero_orden__startswith": PREFIJO}
    return (
        ("clientes", Cliente, {"creado_por__username": ACTOR, "numero_identificacion__startswith": PREFIJO}),
        ("catalogo", CatalogoItem, {"codigo__startswith": PREFIJO}),
        ("materiales", MateriaPrima, {"codigo__startswith": PREFIJO}),
        ("categorias", CategoriaFinanciera, {"codigo__startswith": PREFIJO}),
        ("ordenes", Orden, {"creado_por__username": ACTOR, "numero_orden__startswith": PREFIJO}),
        ("lineas", OrdenItem, orden),
        ("estados", HistorialEstadoOrden, orden),
        ("consumos", ConsumoMateriaPrima, orden),
        ("ajustes", AjusteStock, {"materia_prima__codigo__startswith": PREFIJO}),
        (
            "transacciones",
            Transaccion,
            {"registrado_por__username": ACTOR, "referencia__startswith": PREFIJO},
        ),
        ("proformas", Proforma, {**orden, "creada_por__username": ACTOR}),
    )


def matriz(archivo):
    campos = (
        "orden_id",
        "cliente_id",
        "fecha_cotizacion",
        "ciudad",
        "sector",
        "plazo_dias",
        "n_lineas",
        "subtotal_cotizado_usd",
        "descuento_max_pct",
        "fecha_decision",
        "aceptada",
        "fecha_entrega_real",
        "dias_hasta_entrega",
        "entrega_tardia",
    )
    eventos = {}
    for orden_id, estado, marca in (
        HistorialEstadoOrden.objects.filter(
            orden__creado_por__username=ACTOR, orden__numero_orden__startswith=PREFIJO
        )
        .order_by("timestamp", "pk")
        .values_list("orden_id", "estado_nuevo", "timestamp")
    ):
        eventos.setdefault(orden_id, {}).setdefault(estado, timezone.localdate(marca))
    with escribir_csv(archivo, "ml_cotizaciones", campos) as w:
        for p in (
            Proforma.objects.filter(
                version=1, creada_por__username=ACTOR, orden__numero_orden__startswith=PREFIJO
            )
            .select_related("orden")
            .order_by("emitida_en", "orden_id")
            .iterator(chunk_size=300)
        ):
            d = p.datos
            fecha = p.emitida_en
            compromiso = (
                timezone.datetime.fromisoformat(d["fecha_entrega"]).date() if d["fecha_entrega"] else None
            )
            estados = eventos.get(p.orden_id, {})
            confirmo = estados.get("PENDIENTE_PAGO")
            decision = confirmo or estados.get("CANCELADO")
            entrega = estados.get("ENTREGADO")
            w.writerow(
                [
                    p.orden_id,
                    p.orden.cliente_id,
                    fecha,
                    d["cliente"]["ciudad"],
                    d["cliente"]["nombre"].split()[0],
                    (compromiso - fecha).days if compromiso else None,
                    len(d["lineas"]),
                    d["subtotal"],
                    max(Decimal(i["descuento"]) for i in d["lineas"]),
                    decision,
                    int(bool(confirmo)) if decision else None,
                    entrega,
                    (entrega - fecha).days if entrega else None,
                    int(entrega > compromiso) if entrega and compromiso else None,
                ]
            )


GUIA = """Marketing & Diseño | Muestra sintética de operaciones en Ecuador
Moneda USD. CSV UTF-8 con BOM, coma entre columnas, punto decimal, fechas ISO 8601.
El prefijo SIM2 identifica esta cohorte. Los comercios, identificaciones y movimientos son ficticios.
Los teléfonos de clientes están enmascarados y los correos usan un dominio de prueba.
Los datos públicos del emisor en las instantáneas de proforma provienen del membrete de la empresa.
Cada tabla tiene una clave id. *_id apunta al id de la tabla relacionada: orden → ordenes,
catalogo_item → catalogo, cliente → clientes, materia_prima → materiales, categoria → categorias.
Los campos de cuentas internas se omiten. Las proformas contienen la cotización en datos (JSON).
Las cantidades por área se expresan en m². Los costos unitarios admiten fracciones de centavo.
Los importes de caja incluyen IVA y restan retenciones. Un anticipo y su saldo son dos cobros.
Las ventas simuladas son movimientos de caja; carecen de autorización tributaria.

ml_cotizaciones: una fila por primera proforma. orden_id y cliente_id son llaves, no predictores.
Entradas disponibles al cotizar: fecha_cotizacion, ciudad, sector, plazo_dias (días prometidos),
n_lineas, subtotal_cotizado_usd sin IVA y descuento_max_pct. Los valores vienen de la versión 1.
Resultados: aceptada = 1 si se confirmó, 0 si se canceló antes de confirmar, vacío si sigue pendiente.
entrega_tardia = 1 si la entrega ocurrió después del compromiso, 0 si llegó a tiempo; vacío si está abierta
o cancelada. dias_hasta_entrega mide días calendario. fecha_decision y fecha_entrega_real documentan
cuándo estuvo disponible cada etiqueta. Separe por fecha de cotización y use únicamente etiquetas
conocidas antes del corte de entrenamiento. Excluya los cinco campos de resultado de las entradas.
Puede comparar regresión logística, Random Forest o XGBoost para aceptación o retrasos, o segmentar
clientes por frecuencia e importe históricos. Ningún modelo ha sido entrenado. Una buena puntuación
en estos datos mide la simulación. Para evaluar políticas por refuerzo se necesitaría definir decisiones,
recompensas y un entorno de evaluación. Esta muestra no registra decisiones alternativas.
"""


def exportar():
    salida = SpooledTemporaryFile(max_size=2 * 1024 * 1024)
    try:
        with transaction.atomic(), ZipFile(salida, "w", compression=ZIP_DEFLATED) as archivo:
            if connection.vendor == "postgresql" and not connection.savepoint_ids:
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            for nombre, modelo, filtro in tablas():
                campos = [
                    f.attname
                    for f in modelo._meta.fields
                    if f.name
                    not in ("registrado_por", "creado_por", "creada_por", "asignado_a", "cambiado_por")
                ]
                with escribir_csv(archivo, nombre, campos) as w:
                    for fila in (
                        modelo.objects.filter(**filtro)
                        .order_by("pk")
                        .values_list(*campos)
                        .iterator(chunk_size=300)
                    ):
                        w.writerow([celda(v) for v in fila])
            matriz(archivo)
            archivo.writestr("LEEME.txt", GUIA)
        salida.seek(0)
        return salida
    except BaseException:
        salida.close()
        raise
