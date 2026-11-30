# ==============================================================================
# MD Marketing & Diseño — apps/inventario/serializers.py
# ==============================================================================

from decimal import Decimal
from rest_framework import serializers
from apps.crm.models import MateriaPrima, ConsumoMateriaPrima, AjusteStock


class MateriaPrimaSerializer(serializers.ModelSerializer):
    alerta_stock          = serializers.BooleanField(read_only=True)
    unidad_medida_display = serializers.CharField(
        source="get_unidad_medida_display", read_only=True
    )

    stock_actual = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal(0), required=False)
    stock_minimo = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal(0), required=False)
    costo_unitario = serializers.DecimalField(max_digits=12, decimal_places=4, min_value=Decimal(0))

    def validate(self, data):
        if self.instance and "stock_actual" in data and data["stock_actual"] != self.instance.stock_actual:
            raise serializers.ValidationError({"stock_actual": "Registra un ajuste para modificar el stock."})
        return data

    class Meta:
        model  = MateriaPrima
        fields = "__all__"


class ConsumoMateriaPrimaSerializer(serializers.ModelSerializer):
    materia_prima_nombre = serializers.CharField(
        source="materia_prima.nombre", read_only=True
    )
    orden_numero = serializers.CharField(
        source="orden.numero_orden", read_only=True
    )

    class Meta:
        model   = ConsumoMateriaPrima
        fields  = "__all__"
        read_only_fields = [
            "costo_total", "costo_unitario_momento", "registrado_en", "registrado_por",
        ]


class AjusteStockSerializer(serializers.ModelSerializer):
    class Meta:
        model = AjusteStock
        fields = "__all__"
        read_only_fields = ["materia_prima", "saldo_anterior", "saldo_nuevo", "registrado_por", "registrado_en"]