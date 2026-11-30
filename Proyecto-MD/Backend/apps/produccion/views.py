# ==============================================================================
# MD Marketing & Diseño — apps/produccion/views.py
# ==============================================================================

import logging
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Case, OuterRef, Subquery, Value, When
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework import viewsets, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.crm.permissions import ModelAccess
from django_filters.rest_framework import DjangoFilterBackend
from django_fsm import TransitionNotAllowed

from apps.crm.models import Orden, OrdenItem, EstadoOrden, HistorialEstadoOrden, Proforma
from .consumers import notificar_kanban
from .proforma_pdf import renderizar_proforma
from .proformas import datos_proforma
from .serializers import (
    OrdenSerializer, OrdenListSerializer,
    OrdenItemSerializer, TransicionSerializer,
    HistorialEstadoSerializer, CondicionesProformaSerializer, ProformaSerializer,
    ACCIONES_CORRECCION, CORRECCIONES, revision_estado,
)

logger = logging.getLogger("apps")

def con_ultima_transicion(queryset):
    ultima = HistorialEstadoOrden.objects.filter(orden_id=OuterRef("pk")).order_by("-timestamp", "-pk")
    return queryset.annotate(ultima_transicion=Subquery(ultima.values("timestamp")[:1]),
                             revision_estado=Subquery(ultima.values("pk")[:1]))


class OrdenViewSet(viewsets.ModelViewSet):
    """
    CRUD completo de Órdenes + transición FSM.

    GET    /api/v1/produccion/ordenes/                    → lista paginada
    POST   /api/v1/produccion/ordenes/                    → crear orden
    GET    /api/v1/produccion/ordenes/{id}/               → detalle completo
    PATCH  /api/v1/produccion/ordenes/{id}/               → editar
    POST   /api/v1/produccion/ordenes/{id}/transicion/    → cambiar estado
    GET    /api/v1/produccion/ordenes/{id}/historial/     → historial de estados
    """

    queryset = (
        Orden.objects
        .select_related("cliente", "asignado_a", "creado_por")
        .prefetch_related("items__catalogo_item", "historial_estados__cambiado_por")
        .order_by("-creado_en")
    )
    permission_classes = [ModelAccess]
    filter_backends    = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields   = ["estado", "prioridad", "cliente", "asignado_a"]
    search_fields      = ["numero_orden", "cliente__razon_social", "descripcion_general"]
    ordering_fields    = ["numero_orden", "cliente__razon_social", "cliente__ciudad", "estado", "prioridad", "rango_prioridad", "fecha_compromiso", "total_orden", "subtotal_neto", "total_iva", "creado_en", "actualizado", "asignado_a__username", "creado_por__username", "ultima_transicion", "id"]

    ordering = ["-creado_en", "id"]

    def get_queryset(self):
        if self.action == "list":
            return con_ultima_transicion(Orden.objects.select_related("cliente")).annotate(
                rango_prioridad=Case(When(prioridad="CRITICA", then=Value(2)), When(prioridad="URGENTE", then=Value(1)), default=Value(0))
            )
        if self.action in {"proformas", "proforma_pdf"}:
            return Orden.objects.all()
        return super().get_queryset()

    def get_serializer_class(self):
        if self.action == "list":
            return OrdenListSerializer
        return OrdenSerializer

    def perform_create(self, serializer):
        serializer.save(creado_por=self.request.user)
        transaction.on_commit(notificar_kanban)

    http_method_names = ["get", "post", "put", "patch", "head", "options"]
    action_permissions = {
        "transicion": "crm.transicionar_orden",
        "proformas": "crm.change_orden",
        "emitir_proforma": "crm.change_orden",
        "proforma_pdf": "crm.change_orden",
    }

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        orden = self.get_object()
        bloqueada = Orden.objects.select_for_update().get(pk=orden.pk)
        if bloqueada.estado != EstadoOrden.COTIZADO:
            raise ValidationError("La orden solo se puede editar durante la cotización.")
        response = super().update(request, *args, **kwargs)
        transaction.on_commit(notificar_kanban)
        return response

    @action(detail=True, methods=["post"], url_path="transicion")
    def transicion(self, request, pk=None):
        """
        Ejecuta una transición FSM sobre la orden.

        Body: { "accion": "confirmar_pedido", "notas": "..." }
        Retorna: la orden actualizada con el nuevo estado.
        Errores: 400 si la acción es inválida, 409 si la transición no está permitida.
        """
        serializer = TransicionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        accion = serializer.validated_data["accion"]

        with transaction.atomic():
            orden = get_object_or_404(Orden.objects.select_for_update(), pk=pk)
            self.check_object_permissions(request, orden)
            if accion == "confirmar_pedido" and not orden.items.exists():
                raise ValidationError("Agrega al menos una línea antes de confirmar el pedido.")
            notas = serializer.validated_data["notas"]
            if accion in ACCIONES_CORRECCION:
                esperada = CORRECCIONES.get(orden.estado)
                if (not esperada or esperada[0] != accion or
                        serializer.validated_data["revision_estado"] != revision_estado(orden)):
                    return Response({"detail": "La orden cambió. Actualiza el tablero y revisa su estado antes de corregirla."},
                                    status=status.HTTP_409_CONFLICT)
                if accion in {"volver_a_cotizado", "volver_a_pendiente", "volver_a_disenio"} and orden.consumos.exists():
                    raise ValidationError("Hay consumos de materiales registrados. Solicita una revisión de inventario; no se ha cambiado la orden.")
                if accion in {"volver_a_cotizado", "volver_a_pendiente"} and orden.transacciones.exists():
                    raise ValidationError("Hay movimientos financieros asociados. Solicita una revisión de Finanzas; no se ha cambiado la orden.")
                notas = "Corrección de estado: " + notas
            orden._usuario_activo = request.user
            orden._notas_transicion = notas
            try:
                getattr(orden, accion)()
            except TransitionNotAllowed:
                return Response(
                    {"detail": f"Acción {accion} no disponible en {orden.get_estado_display()}."},
                    status=status.HTTP_409_CONFLICT,
                )
            orden.save(update_fields=["estado", "actualizado"])
            datos = OrdenSerializer(orden, context={"request": request}).data
            transaction.on_commit(notificar_kanban)

        logger.info("Orden %s: %s por usuario %s", orden.numero_orden, accion, request.user.pk)
        return Response(datos)

    @action(detail=True, methods=["get"], url_path="historial")
    def historial(self, request, pk=None):
        """Retorna el historial completo de transiciones de estado."""
        orden     = self.get_object()
        historial = (
            orden.historial_estados
            .select_related("cambiado_por")
            .order_by("timestamp")
        )
        return Response(HistorialEstadoSerializer(historial, many=True).data)

    @action(detail=True, methods=["get"], url_path="proformas")
    def proformas(self, request, pk=None):
        pagina = self.paginate_queryset(self.get_object().proformas.all())
        return self.get_paginated_response(ProformaSerializer(pagina, many=True).data)

    @proformas.mapping.post
    @transaction.atomic
    def emitir_proforma(self, request, pk=None):
        orden = get_object_or_404(Orden.objects.select_for_update(), pk=pk)
        self.check_object_permissions(request, orden)
        if orden.estado != EstadoOrden.COTIZADO:
            raise ValidationError("Solo se puede emitir una proforma mientras la orden está cotizada.")
        items = list(orden.items.select_related("catalogo_item"))
        if not items:
            raise ValidationError("Agrega al menos un ítem a la cotización antes de emitir la proforma.")

        hoy = timezone.localdate()
        condiciones = CondicionesProformaSerializer(data=request.data, context={"hoy": hoy})
        condiciones.is_valid(raise_exception=True)
        datos_condiciones = condiciones.validated_data.copy()
        valida_hasta = datos_condiciones.pop("valida_hasta")
        datos = datos_proforma(orden, items, datos_condiciones)
        anterior = orden.proformas.first()
        if anterior and anterior.valida_hasta == valida_hasta and anterior.datos == datos:
            return Response(ProformaSerializer(anterior).data)
        proforma = Proforma.objects.create(
            orden=orden,
            version=anterior.version + 1 if anterior else 1,
            emitida_en=hoy,
            valida_hasta=valida_hasta,
            datos=datos,
            creada_por=request.user,
        )
        return Response(ProformaSerializer(proforma).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], url_path=r"proformas/(?P<proforma_id>[0-9]+)/pdf")
    def proforma_pdf(self, request, pk=None, proforma_id=None):
        orden = self.get_object()
        proforma = get_object_or_404(orden.proformas, pk=proforma_id)
        respuesta = FileResponse(
            renderizar_proforma(proforma), content_type="application/pdf", as_attachment=True,
            filename=f"Proforma-{proforma.datos['numero_orden']}-v{proforma.version:02d}.pdf",
        )
        respuesta["Cache-Control"] = "private, no-store"
        return respuesta


class KanbanView(APIView):
    """
    Datos del tablero Kanban — una sola petición para toda la UI.

    GET /api/v1/produccion/kanban/

    Retorna las órdenes activas agrupadas por estado,
    con conteo por columna para los headers del tablero.
    """
    permission_classes = [ModelAccess]

    queryset = Orden.objects.all()

    def get(self, request):
        estados_activos = [
            EstadoOrden.COTIZADO, EstadoOrden.PENDIENTE_PAGO, EstadoOrden.EN_DISEÑO,
            EstadoOrden.EN_PRODUCCION, EstadoOrden.LISTO_ENTREGA,
        ]
        ordenes = con_ultima_transicion(
            Orden.objects.filter(estado__in=estados_activos).select_related("cliente")
            .order_by(
                Case(When(prioridad="CRITICA", then=Value(0)), When(prioridad="URGENTE", then=Value(1)), default=Value(2)),
                "fecha_compromiso", "pk",
            )
        )
        grupos = {estado: [] for estado in estados_activos}
        for orden in ordenes:
            grupos[orden.estado].append(orden)
        columnas = [
            {
                "estado": estado,
                "label": estado.label,
                "total": len(grupos[estado]),
                "ordenes": OrdenListSerializer(grupos[estado], many=True).data,
            }
            for estado in estados_activos
        ]

        return Response({
            "columnas":      columnas,
            "total_activas": len(ordenes),
        })


class OrdenItemViewSet(viewsets.ModelViewSet):
    """CRUD de líneas de orden individuales."""
    queryset           = OrdenItem.objects.select_related("orden", "catalogo_item")
    serializer_class   = OrdenItemSerializer
    permission_classes = [ModelAccess]
    filter_backends    = [DjangoFilterBackend]
    filterset_fields   = ["orden", "catalogo_item"]

    def perform_create(self, serializer):
        self._guardar_linea(serializer)

    def perform_update(self, serializer):
        self._guardar_linea(serializer)

    def _guardar_linea(self, serializer):
        try:
            with transaction.atomic():
                serializer.save()
                transaction.on_commit(notificar_kanban)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        except IntegrityError as exc:
            raise ValidationError({"orden_linea": "Este número de línea ya se está usando."}) from exc

    def perform_destroy(self, instance):
        try:
            instance.delete()
            transaction.on_commit(notificar_kanban)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
