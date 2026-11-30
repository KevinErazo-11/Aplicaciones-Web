"""Genera dos años de operaciones ficticias a través de los modelos de negocio."""

from collections import Counter
from datetime import date, datetime, time, timedelta
from decimal import Decimal as D
from random import Random

from auditlog.context import disable_auditlog
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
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
    FacturaXML,
)
from apps.produccion.proformas import datos_proforma

PREFIJO = "SIM2-"
N_ORDENES = 720
SECTORES = ("Cafetería", "Hostería", "Academia", "Taller", "Panadería", "Textiles", "Imprenta", "Mercado")
NOMBRES = (
    "Arrayán",
    "Tierra Clara",
    "Mirador",
    "Savia",
    "Cedrón",
    "Quinde",
    "Trama",
    "Canela",
    "Azahar",
    "Bruma",
    "Ladera",
    "Cumbre",
    "Aguaclara",
    "Arcilla",
    "Juncal",
)
CIUDADES = ("Ibarra", "Otavalo", "Atuntaqui", "Cotacachi", "Pimampiro", "Urcuquí", "Quito")
# Nombre, unidad de venta, precio USD, insumo consumido, unidades de insumo por unidad de venta.
PRODUCTOS = (
    ("Rótulo de fachada", "UND", "178", 0, "1.7"),
    ("Vinilo para vitrina", "M2", "19.8", 1, "1.08"),
    ("Lona de campaña", "M2", "12.75", 2, "1.05"),
    ("Roll up con soporte", "UND", "66", 2, "1.7"),
    ("Tarjetas • lote de 250", "GLOB", "27", 3, "19"),
    ("Volantes • millar", "MIL", "62", 4, "260"),
    ("Afiche A3", "UND", "2.35", 4, "1"),
    ("Etiquetas • lote de 100", "GLOB", "12.9", 1, ".35"),
    ("Señalética interior", "UND", "17.85", 0, ".20"),
    ("Calendario de escritorio", "UND", "4.50", 3, "1.5"),
    ("Diseño de identidad", "GLOB", "195", None, "0"),
    ("Artes para redes", "GLOB", "76", None, "0"),
    ("Fotografía de producto", "HR", "32", None, "0"),
    ("Diseño editorial", "HR", "24", None, "0"),
    ("Letras corpóreas", "UND", "48", 5, ".32"),
    ("Gráfica de piso", "M2", "26", 6, "1.12"),
)
MATERIALES = (
    ("Panel de aluminio compuesto", "M2", "14.74", 48),
    ("Vinilo adhesivo mate", "M2", "4.385", 100),
    ("Lona frontlit 13 oz", "M2", "3.85", 120),
    ("Cartulina couché", "UND", ".185", 650),
    ("Papel couché A3", "UND", ".0875", 1800),
    ("Acrílico de 3 mm", "M2", "18.6", 30),
    ("Laminado antideslizante", "M2", "7.24", 48),
)
PASOS = ("confirmar_pedido", "iniciar_disenio", "pasar_a_produccion", "marcar_listo", "registrar_entrega")


def instante(dia, hora=10):
    return timezone.make_aware(datetime.combine(dia, time(hora)))


def dinero(valor):
    return D(valor).quantize(D(".01"))


def movimiento(ref, categoria, concepto, neto, iva, dia, actor, metodo="TRANSF", orden=None):
    return Transaccion.objects.create(
        referencia=PREFIJO + ref,
        tipo=categoria.tipo,
        categoria=categoria,
        descripcion=concepto,
        monto_neto=neto,
        base_iva=neto,
        tarifa_iva_aplicada=D(15),
        monto_iva=iva,
        fecha_emision=dia,
        registrado_por=actor,
        metodo_pago=metodo,
        orden=orden,
        cliente=orden.cliente if orden else None,
    )


def cargar(corte, actor):
    rng = Random(582601)
    inicio = corte - timedelta(days=729)
    clientes = []
    for i in range(120):
        num = f"{i+1:03}"
        clientes.append(
            Cliente.objects.create(
                tipo_identificacion="PAS",
                numero_identificacion=PREFIJO + num,
                razon_social=f"{SECTORES[i%8]} {NOMBRES[i//8]}",
                ciudad=rng.choices(CIUDADES, [5, 3, 2, 2, 1, 1, 2])[0],
                telefono_principal=f"09XX-XXX-{num}",
                correo_electronico=f"compras.{num}@example.invalid",
                direccion=f"Pasaje de muestra {i+1}, local {1+i%4}",
                creado_por=actor,
            )
        )
    catalogo = [
        CatalogoItem.objects.create(
            codigo=f"{PREFIJO}P{i:02}",
            nombre=nombre,
            unidad_medida=unidad,
            naturaleza="SVC_DIG" if mat is None else "PROD_FIS",
            precio_base_unitario=D(precio),
            tarifa_iva="15.00",
        )
        for i, (nombre, unidad, precio, mat, _) in enumerate(PRODUCTOS)
    ]
    materiales = [
        MateriaPrima.objects.create(
            codigo=f"{PREFIJO}M{i:02}",
            nombre=nombre,
            unidad_medida=unidad,
            stock_minimo=D(lote) / 4,
            costo_unitario=D(costo),
            proveedor=f"Distribuidora de muestra {i+1}",
        )
        for i, (nombre, unidad, costo, lote) in enumerate(MATERIALES)
    ]
    ventas, compras, operacion = [
        CategoriaFinanciera.objects.create(codigo=PREFIJO + codigo, nombre=nombre, tipo=tipo)
        for codigo, nombre, tipo in (
            ("VT", "Pedidos de publicidad", "ING"),
            ("MP", "Compra de materiales", "EGR"),
            ("OP", "Servicios del taller", "EGR"),
        )
    ]
    eventos = []
    pedidos = {}
    dias = [inicio + timedelta(days=i) for i in range(730)]
    pesos = [(1.55 if d.month in (9, 11, 12) else 1) * (0.32 if d.weekday() >= 5 else 1) for d in dias]
    fechas = sorted(rng.choices(dias, pesos, k=N_ORDENES - 8) + [corte - timedelta(days=i) for i in range(8)])
    frecuencia = [1 + (i % 13 == 0) * 5 + (i % 4 == 1) * 2 for i in range(len(clientes))]
    for indice, dia in enumerate(fechas, start=1):
        idx = rng.choices(range(120), frecuencia)[0]
        prioridad = rng.choices(["NORMAL", "URGENTE", "CRITICA"], [74, 22, 4])[0]
        plazo = rng.randint(5, 17) if prioridad == "NORMAL" else rng.randint(3, 8)
        cliente = clientes[idx]
        encargo = rng.choice(
            (
                "Campaña de temporada",
                "Apertura de local",
                "Renovación de marca",
                "Feria comercial",
                "Promoción de fin de mes",
                "Reposición de material",
            )
        )
        o = Orden.objects.create(
            numero_orden=f"{PREFIJO}{indice:04}",
            cliente=cliente,
            descripcion_general=encargo,
            fecha_compromiso=dia + timedelta(days=plazo),
            prioridad=prioridad,
            creado_por=actor,
        )
        # Diferentes sectores repiten familias de productos y cantidades con distintas frecuencias.
        grupos = (
            (4, 5, 7, 12),
            (0, 1, 8, 10),
            (2, 3, 5, 13),
            (0, 8, 14),
            (4, 7, 12),
            (1, 5, 11),
            (4, 5, 6),
            (2, 3, 9),
        )
        opciones = list(range(len(PRODUCTOS)))
        seleccion = []
        for linea in range(1, rng.choices([1, 2, 3, 4], [43, 36, 16, 5])[0] + 1):
            i = rng.choices(opciones, [5 if v in grupos[idx % 8] else 1 for v in opciones])[0]
            opciones.remove(i)
            item = catalogo[i]
            cant = D(
                rng.choice([5, 10, 20, 30, 50])
                if i in (6, 9)
                else rng.choices([1, 2, 3, 4, 6], [44, 26, 15, 10, 5])[0]
            )
            if item.unidad_medida == "M2":
                cant += D(rng.choice(["0", ".25", ".5", ".75"]))
            descuento = D(rng.choice([0, 3, 5, 8]) if cant >= 4 else 0)
            OrdenItem.objects.create(
                orden=o,
                catalogo_item=item,
                orden_linea=linea,
                cantidad=cant,
                precio_unitario_neto=item.precio_base_unitario,
                descuento_porcentaje=descuento,
                tarifa_iva=item.tarifa_iva,
            )
            seleccion.append((i, cant))
        o.recalcular_totales()
        Orden.objects.filter(pk=o.pk).update(creado_en=instante(dia), actualizado=instante(dia))
        condiciones = dict(
            plazo_entrega="",
            forma_pago="Anticipo del 50 % y saldo a la entrega.",
            instalacion="Según alcance del pedido.",
            observaciones="",
            disenos="Arte sujeto a aprobación.",
        )
        Proforma.objects.create(
            orden=o,
            version=1,
            emitida_en=dia,
            valida_hasta=dia + timedelta(days=15),
            datos=datos_proforma(o, o.items.select_related("catalogo_item"), condiciones),
            creada_por=actor,
        )
        pedidos[indice] = (
            o,
            seleccion,
            rng.choices(["EFEC", "TRANSF", "T_DEB", "T_CRED"], [13, 65, 13, 9])[0],
        )
        aceptar = (
            0.84
            - 0.12 * (float(o.total_orden) > 400)
            - 0.09 * (prioridad == "CRITICA")
            + 0.04 * (idx % 13 == 0)
        )
        acciones = PASOS if rng.random() < aceptar else ("cancelar",)
        transcurrido = rng.randint(0, 3)
        for etapa, accion in enumerate(acciones):
            transcurrido += [
                rng.randint(0, 2),
                rng.randint(0, 2),
                rng.randint(1, 3),
                rng.randint(1, 4) + len(seleccion) // 2,
                rng.randint(0, 2),
            ][etapa]
            cuando = dia + timedelta(days=transcurrido)
            if cuando <= corte:
                eventos.append((cuando, indice, etapa, accion))
    reposiciones = Counter()
    for dia, indice, etapa, accion in sorted(eventos):
        o, seleccion, metodo = pedidos[indice]
        o._usuario_activo = actor
        getattr(o, accion)()
        o.save(update_fields=["estado", "actualizado"])
        marca = instante(dia, 12 + etapa)
        HistorialEstadoOrden.objects.filter(orden=o, estado_nuevo=o.estado).update(timestamp=marca)
        Orden.objects.filter(pk=o.pk).update(actualizado=marca)
        if accion in ("iniciar_disenio", "registrar_entrega"):
            anticipo = dinero(o.subtotal_neto / 2)
            neto = anticipo if etapa == 1 else o.subtotal_neto - anticipo
            iva_anticipo = dinero(anticipo * D(".15"))
            iva = iva_anticipo if etapa == 1 else o.total_iva - iva_anticipo
            movimiento(
                f"{indice:04}-{etapa}",
                ventas,
                "Anticipo de pedido" if etapa == 1 else "Saldo de entrega",
                neto,
                iva,
                dia,
                actor,
                metodo,
                o,
            )
        if accion == "pasar_a_produccion":
            for i, cant in seleccion:
                _, _, _, j, factor = PRODUCTOS[i]
                if j is None:
                    continue
                materia = materiales[j]
                materia.refresh_from_db()
                uso = cant * D(factor)
                if materia.stock_actual - uso < materia.stock_minimo:
                    lote = D(MATERIALES[j][3]) + uso
                    reposiciones[j] += 1
                    saldo = materia.stock_actual + lote
                    ajuste = AjusteStock.objects.create(
                        materia_prima=materia,
                        cantidad=lote,
                        saldo_anterior=materia.stock_actual,
                        saldo_nuevo=saldo,
                        motivo="Recepción de material de muestra",
                        registrado_por=actor,
                    )
                    AjusteStock.objects.filter(pk=ajuste.pk).update(registrado_en=marca)
                    materia.stock_actual = saldo
                    materia.save(update_fields=["stock_actual"])
                    neto = dinero(lote * materia.costo_unitario)
                    movimiento(
                        f"MP{j}-{reposiciones[j]:04}",
                        compras,
                        materia.nombre,
                        neto,
                        dinero(neto * D(".15")),
                        dia,
                        actor,
                    )
                consumo = ConsumoMateriaPrima.objects.create(
                    orden=o, materia_prima=materia, cantidad=uso, registrado_por=actor
                )
                ConsumoMateriaPrima.objects.filter(pk=consumo.pk).update(registrado_en=marca)
    for dia in dias:
        if dia.day == 15:
            neto = dinero(rng.randint(185, 280))
            movimiento(
                f"OP-{dia:%Y%m}",
                operacion,
                "Servicios contratados del taller",
                neto,
                dinero(neto * D(".15")),
                dia,
                actor,
            )
    Cliente.objects.filter(creado_por=actor).update(creado_en=instante(inicio), actualizado=instante(inicio))
    CatalogoItem.objects.filter(codigo__startswith=PREFIJO).update(
        creado_en=instante(inicio), actualizado=instante(inicio)
    )
    # La fecha del registro simulado coincide con el día contable en Guayaquil.
    for tx in Transaccion.objects.filter(registrado_por=actor).only("id", "fecha_emision").iterator():
        Transaccion.objects.filter(pk=tx.pk).update(fecha_registro=instante(tx.fecha_emision, 18))


class Command(BaseCommand):
    help = "Agrega una muestra sintética de dos años a una base local vacía o de demostración."

    def add_arguments(self, parser):
        parser.add_argument("--corte", type=date.fromisoformat, help="Última fecha simulada (AAAA-MM-DD).")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG or connection.vendor != "postgresql":
            raise CommandError("La carga de demostración requiere PostgreSQL local en modo desarrollo.")
        corte = options["corte"] or timezone.localdate()
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s, %s)", [0x4D44, 1])
        if Orden.objects.filter(numero_orden__startswith=PREFIJO).count() == N_ORDENES:
            self.stdout.write("La muestra de 720 órdenes ya está instalada.")
            return
        bases = (
            (Cliente, "numero_identificacion"),
            (Orden, "numero_orden"),
            (MateriaPrima, "codigo"),
            (Transaccion, "referencia"),
            (CatalogoItem, "codigo"),
        )
        if FacturaXML.objects.exists() or any(
            modelo.objects.exclude(**{campo + "__startswith": "DEMO-MD-"}).exists() for modelo, campo in bases
        ):
            raise CommandError(
                "Hay registros fuera de la demo original. Usa una base local de demostración independiente."
            )
        if get_user_model().objects.filter(username="md-simulacion-v2").exists():
            raise CommandError("El identificador interno de esta muestra ya está en uso.")
        actor = get_user_model().objects.create_user(username="md-simulacion-v2", is_active=False)
        with disable_auditlog():
            cargar(corte, actor)
        self.stdout.write(self.style.SUCCESS(f"120 clientes y 720 órdenes simuladas hasta {corte}."))
