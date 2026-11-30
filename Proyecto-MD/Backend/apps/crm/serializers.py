# ==============================================================================
# MD Marketing & Diseño — apps/crm/serializers.py
# ==============================================================================

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from .models import Cliente, CatalogoItem, TipoIdentificacion, validar_identificacion_cliente


class ClienteListSerializer(serializers.ModelSerializer):
    """Serializer ligero para listas — solo campos esenciales."""

    class Meta:
        model  = Cliente
        fields = [
            "id", "tipo_identificacion", "numero_identificacion",
            "razon_social", "nombre_comercial", "telefono_principal",
            "ciudad", "activo", "creado_en", "actualizado",
        ]


class ClienteSerializer(serializers.ModelSerializer):
    """Serializer completo para crear/editar/ver detalle."""

    class Meta:
        model  = Cliente
        fields = "__all__"
        read_only_fields = ["creado_en", "actualizado", "creado_por"]

    def validate(self, data):
        previous = self.instance
        if previous is None or {"tipo_identificacion", "numero_identificacion"} & data.keys():
            tipo = data.get("tipo_identificacion", getattr(previous, "tipo_identificacion", TipoIdentificacion.CEDULA))
            numero = data.get("numero_identificacion", getattr(previous, "numero_identificacion", ""))
            try:
                validar_identificacion_cliente(tipo, numero)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"numero_identificacion": exc.messages}) from exc

        aplica = data.get("aplica_retencion_fuente", getattr(previous, "aplica_retencion_fuente", False))
        porcentaje = data.get("porcentaje_retencion_fuente", getattr(previous, "porcentaje_retencion_fuente", 0))
        if not 0 <= porcentaje <= 100 or (aplica and not porcentaje):
            raise serializers.ValidationError({"porcentaje_retencion_fuente": "Indica un porcentaje válido de 0 a 100."})
        return data

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["creado_por"] = request.user
        return super().create(validated_data)


class CatalogoItemSerializer(serializers.ModelSerializer):

    naturaleza_display    = serializers.CharField(source="get_naturaleza_display",    read_only=True)
    unidad_medida_display = serializers.CharField(source="get_unidad_medida_display", read_only=True)
    tarifa_iva_display    = serializers.CharField(source="get_tarifa_iva_display",    read_only=True)

    class Meta:
        model  = CatalogoItem
        fields = "__all__"
        read_only_fields = ["creado_en", "actualizado"]

    def validate_precio_base_unitario(self, value):
        if value < 0:
            raise serializers.ValidationError("El precio debe ser mayor o igual a cero.")
        return value
