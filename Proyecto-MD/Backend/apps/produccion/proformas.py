from decimal import Decimal

from django.conf import settings


def datos_proforma(orden, items, condiciones):
    cliente = orden.cliente
    lineas = []
    iva_por_tasa = {}
    for item in items:
        catalogo = item.catalogo_item
        tasa = item.tarifa_iva
        dimensiones = []
        if catalogo.requiere_dimensiones and item.ancho_m and item.alto_m:
            dimensiones = [str(item.ancho_m), str(item.alto_m)]
        lineas.append({
            "nombre": catalogo.nombre,
            "descripcion": item.descripcion_personalizada,
            "unidad": catalogo.get_unidad_medida_display(),
            "dimensiones": dimensiones,
            "cantidad": str(item.cantidad),
            "precio_unitario": str(item.precio_unitario_neto),
            "descuento": str(item.descuento_porcentaje),
            "subtotal": str(item.monto_neto),
            "iva": tasa,
        })
        iva_por_tasa[tasa] = iva_por_tasa.get(tasa, Decimal(0)) + item.monto_iva

    return {
        "plantilla": "MD-EDF-1",
        "numero_orden": orden.numero_orden,
        "emisor": settings.PROFORMA_EMISOR.copy(),
        "cliente": {
            "nombre": cliente.razon_social,
            "tipo_identificacion": cliente.get_tipo_identificacion_display(),
            "identificacion": cliente.numero_identificacion,
            "direccion": cliente.direccion,
            "ciudad": cliente.ciudad,
            "telefono": cliente.telefono_principal,
        },
        "lineas": lineas,
        "subtotal": str(orden.subtotal_neto),
        "iva_por_tasa": {tasa: str(monto) for tasa, monto in iva_por_tasa.items()},
        "total": str(orden.total_orden),
        "fecha_entrega": orden.fecha_compromiso.isoformat() if orden.fecha_compromiso else None,
        "condiciones": condiciones,
    }
