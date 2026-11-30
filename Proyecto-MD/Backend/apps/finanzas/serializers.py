# ==============================================================================
# MD Marketing & Diseño — apps/finanzas/serializers.py
# ==============================================================================

from decimal import Decimal
from rest_framework import serializers
from apps.crm.models import Transaccion, CategoriaFinanciera


class CategoriaFinancieraSerializer(serializers.ModelSerializer):
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model  = CategoriaFinanciera
        fields = "__all__"


class TransaccionSerializer(serializers.ModelSerializer):
    tipo_display        = serializers.CharField(source="get_tipo_display",        read_only=True)
    metodo_pago_display = serializers.CharField(source="get_metodo_pago_display", read_only=True)
    categoria_nombre    = serializers.CharField(source="categoria.nombre",        read_only=True)
    cliente_nombre      = serializers.CharField(source="cliente.razon_social",    read_only=True)
    orden_numero        = serializers.CharField(source="orden.numero_orden",      read_only=True)

    class Meta:
        model   = Transaccion
        fields  = "__all__"
        read_only_fields = [
            "monto_flujo_caja", "fecha_registro", "anulada", "transaccion_origen", "registrado_por",
        ]

    def validate(self, data):
        if data["referencia"].upper().startswith("ANUL-"):
            raise serializers.ValidationError({"referencia": "El prefijo ANUL- está reservado."})
        categoria = data["categoria"]
        if not categoria.activa or categoria.tipo != data["tipo"]:
            raise serializers.ValidationError({"categoria": "Selecciona una categoría activa del mismo tipo."})
        neto = data["monto_neto"]
        base = data.get("base_iva", Decimal(0))
        tarifa = data.get("tarifa_iva_aplicada", Decimal(0))
        ret_fuente = data.get("retencion_fuente", Decimal(0))
        ret_iva = data.get("retencion_iva", Decimal(0))
        if neto <= 0 or not 0 <= base <= neto or not 0 <= tarifa <= 100:
            raise serializers.ValidationError("El neto, la base y la tarifa de IVA deben ser coherentes.")
        calculado = (base * tarifa / Decimal(100)).quantize(Decimal("0.01"))
        if "monto_iva" in data and data["monto_iva"] != calculado:
            raise serializers.ValidationError({"monto_iva": f"El IVA calculado es {calculado}."})
        if not 0 <= ret_fuente <= neto or not 0 <= ret_iva <= calculado:
            raise serializers.ValidationError("Las retenciones no pueden superar su importe base.")
        if neto + calculado - ret_fuente - ret_iva >= Decimal("1000000000000"):
            raise serializers.ValidationError("El flujo de caja excede el límite permitido.")
        orden, cliente = data.get("orden"), data.get("cliente")
        if orden and cliente and orden.cliente_id != cliente.pk:
            raise serializers.ValidationError({"cliente": "El cliente no corresponde a la orden."})
        if orden:
            data["cliente"] = orden.cliente
        data["monto_iva"] = calculado
        return data
