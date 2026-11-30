# ==============================================================================
# MD Marketing & Diseño — apps/inventario/views.py
# ==============================================================================

from decimal import Decimal
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import viewsets, filters, status
from rest_framework.exceptions import ValidationError
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.crm.permissions import ModelAccess
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import F

from apps.crm.models import MateriaPrima, ConsumoMateriaPrima, AjusteStock
from .serializers import MateriaPrimaSerializer, ConsumoMateriaPrimaSerializer, AjusteStockSerializer


class MateriaPrimaViewSet(viewsets.ModelViewSet):
    """
    CRUD de materias primas e insumos de producción.

    GET /api/v1/inventario/materias-primas/           → lista completa
    GET /api/v1/inventario/materias-primas/alertas/   → items bajo stock mínimo
    """
    queryset           = MateriaPrima.objects.all()
    serializer_class   = MateriaPrimaSerializer
    permission_classes = [ModelAccess]
    filter_backends    = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields   = ["activo", "unidad_medida"]
    search_fields      = ["nombre", "codigo", "proveedor"]
    ordering_fields    = ["codigo", "nombre", "unidad_medida", "stock_actual", "stock_minimo", "costo_unitario", "proveedor", "activo", "id"]
    ordering           = ["nombre", "id"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("todos") != "true":
            qs = qs.filter(activo=True)
        return qs

    @action(detail=False, methods=["get"], url_path="alertas")
    def alertas(self, request):
        """
        Retorna todos los insumos cuyo stock_actual <= stock_minimo.
        Usado para el panel de alertas del dashboard.
        """
        criticos = MateriaPrima.objects.filter(
            activo=True,
            stock_actual__lte=F("stock_minimo"),
        ).order_by("nombre")

        serializer = self.get_serializer(criticos, many=True)
        return Response({
            "total_alertas": criticos.count(),
            "items": serializer.data,
        })

    action_permissions = {"ajustar_stock": "crm.change_materiaprima"}

    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    @action(detail=True, methods=["post"], url_path="ajustar-stock")
    @transaction.atomic
    def ajustar_stock(self, request, pk=None):
        materia = MateriaPrima.objects.select_for_update().get(pk=self.get_object().pk)
        serializer = AjusteStockSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cantidad = serializer.validated_data["cantidad"]
        nuevo = materia.stock_actual + cantidad
        if not materia.activo:
            raise ValidationError("El insumo está inactivo.")
        if cantidad == 0 or not Decimal("0") <= nuevo < Decimal("100000000"):
            raise ValidationError({"cantidad": "El ajuste debe ser distinto de cero y dejar un saldo válido."})
        ajuste = serializer.save(
            materia_prima=materia, saldo_anterior=materia.stock_actual,
            saldo_nuevo=nuevo, registrado_por=request.user,
        )
        materia.stock_actual = nuevo
        materia.save(update_fields=["stock_actual"])
        return Response(AjusteStockSerializer(ajuste).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path="ajustes")
    def ajustes(self, request, pk=None):
        queryset = self.get_object().ajustes.all()
        orden = request.query_params.get("ordering", "-registrado_en")
        campos = {"registrado_en", "cantidad", "saldo_anterior", "saldo_nuevo", "motivo", "registrado_por__username", "id"}
        criterios = [c for c in orden.split(",") if c.lstrip("-") in campos and c in (c.lstrip("-"), "-" + c.lstrip("-"))]
        queryset = queryset.order_by(*(criterios or ["-registrado_en"]), "pk")
        page = self.paginate_queryset(queryset)
        return self.get_paginated_response(AjusteStockSerializer(page, many=True).data)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        MateriaPrima.objects.select_for_update().get(pk=self.get_object().pk)
        return super().update(request, *args, **kwargs)


class ConsumoMateriaPrimaViewSet(viewsets.ModelViewSet):
    """
    Registro de consumo de insumos por orden de producción.
    Al crear un consumo, el stock se descuenta automáticamente (via save()).
    """
    queryset = (
        ConsumoMateriaPrima.objects
        .select_related("orden", "materia_prima", "registrado_por")
        .order_by("-registrado_en", "id")
    )
    serializer_class   = ConsumoMateriaPrimaSerializer
    permission_classes = [ModelAccess]
    filter_backends    = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields   = ["orden", "materia_prima"]
    ordering_fields    = ["orden__numero_orden", "materia_prima__nombre", "cantidad", "costo_total", "costo_unitario_momento", "registrado_en", "registrado_por__username", "id"]

    http_method_names = ["get", "post", "head", "options"]

    def perform_create(self, serializer):
        try:
            serializer.save(registrado_por=self.request.user)
        except DjangoValidationError as exc:
            raise ValidationError(getattr(exc, "message_dict", exc.messages)) from exc
