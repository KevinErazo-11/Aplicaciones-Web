# ==============================================================================
# MD Marketing & Diseño — apps/produccion/serializers.py
# ==============================================================================

from decimal import Decimal
from rest_framework import serializers
from apps.crm.models import (
    Orden, OrdenItem, HistorialEstadoOrden, EstadoOrden, Proforma,
)


class OrdenItemSerializer(serializers.ModelSerializer):
    catalogo_item_nombre = serializers.CharField(source="catalogo_item.nombre", read_only=True)
    catalogo_item_codigo = serializers.CharField(source="catalogo_item.codigo", read_only=True)

    class Meta:
        model  = OrdenItem
        fields = [
            "id", "orden", "catalogo_item", "catalogo_item_nombre",
            "catalogo_item_codigo", "descripcion_personalizada",
            "cantidad", "ancho_m", "alto_m",
            "precio_unitario_neto", "descuento_porcentaje", "tarifa_iva",
            "monto_neto", "monto_iva", "monto_total",
            "orden_linea", "notas",
        ]
        read_only_fields = ["monto_neto", "monto_iva", "monto_total"]


    def validate(self, data):
        instance = self.instance

        def value(field, default=None):
            return data.get(field, getattr(instance, field, default))

        if instance and value("orden") != instance.orden:
            raise serializers.ValidationError({"orden": "La orden de una línea no puede cambiar."})
        item = value("catalogo_item")
        if not item.activo and (instance is None or instance.catalogo_item_id != item.pk):
            raise serializers.ValidationError({"catalogo_item": "El producto o servicio está inactivo."})
        if value("cantidad", 1) <= 0 or value("precio_unitario_neto", 0) < 0:
            raise serializers.ValidationError("Indica una cantidad positiva y un precio no negativo.")
        if not (0 <= value("descuento_porcentaje", 0) <= 100):
            raise serializers.ValidationError({"descuento_porcentaje": "Debe estar entre 0 y 100."})
        ancho, alto = value("ancho_m"), value("alto_m")
        if item.requiere_dimensiones and (not ancho or not alto or ancho <= 0 or alto <= 0):
            raise serializers.ValidationError("Indica ancho y alto positivos para este ítem.")
        calculo = OrdenItem(**{field: value(field, default) for field, default in {
            "catalogo_item": item, "cantidad": Decimal("1"), "ancho_m": None, "alto_m": None,
            "precio_unitario_neto": Decimal("0"), "descuento_porcentaje": Decimal("0"),
            "tarifa_iva": item.tarifa_iva,
        }.items()})
        if max(calculo.calcular_montos()) >= Decimal("1000000000000"):
            raise serializers.ValidationError("Los montos de la línea exceden el límite permitido.")
        return data


class HistorialEstadoSerializer(serializers.ModelSerializer):
    cambiado_por_nombre = serializers.SerializerMethodField()
    duracion_minutos     = serializers.SerializerMethodField()

    class Meta:
        model  = HistorialEstadoOrden
        fields = [
            "id", "estado_anterior", "estado_nuevo",
            "cambiado_por", "cambiado_por_nombre",
            "timestamp", "notas", "duracion_minutos",
        ]
        read_only_fields = fields

    def get_cambiado_por_nombre(self, obj):
        return (obj.cambiado_por.get_full_name() or obj.cambiado_por.username) if obj.cambiado_por else None

    def get_duracion_minutos(self, obj):
        anterior = (
            HistorialEstadoOrden.objects
            .filter(orden=obj.orden, timestamp__lt=obj.timestamp)
            .order_by("-timestamp")
            .first()
        )
        if anterior:
            delta = obj.timestamp - anterior.timestamp
            return round(delta.total_seconds() / 60, 1)
        return None


CORRECCIONES = {
    EstadoOrden.PENDIENTE_PAGO: ("volver_a_cotizado", "Volver a cotizado"),
    EstadoOrden.EN_DISEÑO: ("volver_a_pendiente", "Volver a pendiente de pago"),
    EstadoOrden.EN_PRODUCCION: ("volver_a_disenio", "Volver a diseño"),
    EstadoOrden.LISTO_ENTREGA: ("volver_a_produccion", "Volver a producción"),
    EstadoOrden.ENTREGADO: ("volver_a_listo", "Volver a listo para entrega"),
}
ACCIONES_CORRECCION = {accion for accion, _ in CORRECCIONES.values()}


def revision_estado(obj):
    if hasattr(obj, "revision_estado"):
        return obj.revision_estado
    return obj.historial_estados.order_by("-timestamp", "-pk").values_list("pk", flat=True).first()


class OrdenListSerializer(serializers.ModelSerializer):
    """Versión ligera para la lista del Kanban — mínimos campos."""
    cliente_nombre = serializers.CharField(source="cliente.razon_social",         read_only=True)
    cliente_ruc    = serializers.CharField(source="cliente.numero_identificacion", read_only=True)
    estado_display = serializers.CharField(source="get_estado_display",            read_only=True)
    dias_en_estado = serializers.SerializerMethodField()
    revision_estado = serializers.SerializerMethodField()

    class Meta:
        model  = Orden
        fields = [
            "id", "numero_orden", "cliente", "cliente_nombre", "cliente_ruc",
            "estado", "estado_display", "prioridad", "total_orden",
            "fecha_compromiso", "creado_en", "dias_en_estado", "revision_estado",
        ]

    def get_revision_estado(self, obj):
        return revision_estado(obj)

    def get_dias_en_estado(self, obj):
        from django.utils import timezone
        ultimo = obj.ultima_transicion
        if ultimo:
            return (timezone.now() - ultimo).days
        return 0


class OrdenSerializer(serializers.ModelSerializer):
    """Serializer completo: ítems, historial y transiciones disponibles."""
    items                    = OrdenItemSerializer(many=True, read_only=True)
    historial_estados        = HistorialEstadoSerializer(many=True, read_only=True)
    cliente_nombre           = serializers.CharField(source="cliente.razon_social", read_only=True)
    estado_display           = serializers.CharField(source="get_estado_display",   read_only=True)
    transiciones_disponibles = serializers.SerializerMethodField()
    revision_estado = serializers.SerializerMethodField()

    class Meta:
        model  = Orden
        fields = [
            "id", "numero_orden", "cliente", "cliente_nombre",
            "estado", "estado_display", "prioridad", "descripcion_general",
            "fecha_compromiso", "asignado_a",
            "subtotal_neto", "total_iva", "total_orden",
            "items", "historial_estados",
            "transiciones_disponibles", "revision_estado",
            "creado_en", "actualizado",
        ]
        read_only_fields = [
            "numero_orden", "estado", "subtotal_neto", "total_iva",
            "total_orden", "creado_en", "actualizado",
        ]

    def validate_cliente(self, cliente):
        if not cliente.activo and (self.instance is None or self.instance.cliente_id != cliente.pk):
            raise serializers.ValidationError("El cliente está inactivo.")
        return cliente

    def get_revision_estado(self, obj):
        return revision_estado(obj)

    def get_transiciones_disponibles(self, obj):
        MAPA = {
            EstadoOrden.COTIZADO:       [{"accion": "confirmar_pedido",   "label": "Confirmar Pedido",           "color": "blue"}],
            EstadoOrden.PENDIENTE_PAGO: [{"accion": "iniciar_disenio",    "label": "Pago Recibido → Diseño",     "color": "green"}],
            EstadoOrden.EN_DISEÑO:      [{"accion": "pasar_a_produccion", "label": "Aprobar Diseño → Producción","color": "orange"}],
            EstadoOrden.EN_PRODUCCION:  [{"accion": "marcar_listo",       "label": "Marcar como Listo",          "color": "teal"}],
            EstadoOrden.LISTO_ENTREGA:  [{"accion": "registrar_entrega",  "label": "Registrar Entrega",          "color": "green"}],
            EstadoOrden.ENTREGADO:      [],
            EstadoOrden.CANCELADO:      [],
        }
        transiciones = list(MAPA.get(obj.estado, []))
        if obj.estado in [EstadoOrden.COTIZADO, EstadoOrden.PENDIENTE_PAGO, EstadoOrden.EN_DISEÑO]:
            transiciones.append({"accion": "cancelar", "label": "Cancelar Orden", "color": "red"})
        if obj.estado in CORRECCIONES:
            accion, label = CORRECCIONES[obj.estado]
            transiciones.append({"accion": accion, "label": label, "color": "orange"})
        return transiciones


class TransicionSerializer(serializers.Serializer):
    """Payload del endpoint POST /ordenes/{id}/transicion/"""
    accion = serializers.ChoiceField(choices=[
        "confirmar_pedido", "iniciar_disenio", "pasar_a_produccion",
        "marcar_listo", "registrar_entrega", "cancelar", *sorted(ACCIONES_CORRECCION),
    ])
    notas = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
    revision_estado = serializers.IntegerField(required=False, allow_null=True, min_value=1)

    def validate(self, data):
        if data["accion"] in ACCIONES_CORRECCION:
            if not data["notas"].strip():
                raise serializers.ValidationError({"notas": "Indica el motivo de la corrección."})
            if "revision_estado" not in data:
                raise serializers.ValidationError("Actualiza la orden antes de corregir el estado.")
        return data


class CondicionesProformaSerializer(serializers.Serializer):
    disenos = serializers.CharField(max_length=180, allow_blank=True, default="")
    valida_hasta = serializers.DateField()
    plazo_entrega = serializers.CharField(max_length=180, allow_blank=True, default="")
    forma_pago = serializers.CharField(max_length=300, allow_blank=True, default="")
    instalacion = serializers.CharField(max_length=180, allow_blank=True, default="")
    observaciones = serializers.CharField(max_length=800, allow_blank=True, default="")

    def validate_valida_hasta(self, fecha):
        if fecha < self.context["hoy"]:
            raise serializers.ValidationError("La fecha de vigencia debe ser de hoy en adelante.")
        return fecha


class ProformaSerializer(serializers.ModelSerializer):
    condiciones = serializers.JSONField(source="datos.condiciones", read_only=True)

    class Meta:
        model = Proforma
        fields = ["id", "version", "emitida_en", "valida_hasta", "condiciones"]
        read_only_fields = fields
