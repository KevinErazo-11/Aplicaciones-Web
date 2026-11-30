# ==============================================================================
# MD Marketing & Diseño — apps/finanzas/views.py
# ==============================================================================

import logging
from datetime import date
from uuid import uuid4
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework import viewsets, filters, status
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.crm.permissions import FinancialAccess
from django_filters.rest_framework import DjangoFilterBackend

from apps.crm.models import Transaccion, CategoriaFinanciera, Orden, EstadoOrden
from apps.finanzas.reportes import (
    calcular_utilidad_neta,
    calcular_balance_iva,
    egresos_por_categoria,
    tendencia_mensual,
    conteo_ordenes_por_estado,
)
from .analisis import analizar, resultados_trabajos, pagina_trabajos, dinero
from .serializers import TransaccionSerializer, CategoriaFinancieraSerializer

logger = logging.getLogger("apps")


def _parsear_fechas(request):
    """Extrae fecha_inicio y fecha_fin del query string. Defecto: mes actual."""
    hoy        = timezone.localdate()
    primer_dia = hoy.replace(day=1)
    try:
        fecha_inicio = date.fromisoformat(
            request.query_params.get("fecha_inicio", primer_dia.isoformat())
        )
        fecha_fin = date.fromisoformat(
            request.query_params.get("fecha_fin", hoy.isoformat())
        )
    except ValueError:
        raise ValueError("Formato inválido. Use YYYY-MM-DD.")
    if fecha_inicio > fecha_fin:
        raise ValueError("fecha_inicio no puede ser mayor que fecha_fin.")
    return fecha_inicio, fecha_fin


class CategoriaFinancieraViewSet(viewsets.ModelViewSet):
    queryset           = CategoriaFinanciera.objects.all()
    serializer_class   = CategoriaFinancieraSerializer
    permission_classes = [FinancialAccess]
    filter_backends    = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields   = ["tipo", "activa"]
    search_fields      = ["codigo", "nombre"]


class TransaccionViewSet(viewsets.ModelViewSet):
    """
    Libro Mayor — CRUD de ingresos y egresos.
    DELETE implementa contra-asiento (no borra físicamente).
    """
    queryset = (
        Transaccion.objects
        .select_related("categoria", "orden", "cliente", "registrado_por")
        .order_by("-fecha_emision", "-fecha_registro", "id")
    )
    serializer_class   = TransaccionSerializer
    permission_classes = [FinancialAccess]
    filter_backends    = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields   = ["tipo", "anulada", "metodo_pago", "categoria", "cliente"]
    search_fields      = ["referencia", "descripcion", "cliente__razon_social"]
    ordering_fields    = ["referencia", "tipo", "categoria__nombre", "monto_flujo_caja", "fecha_emision", "fecha_registro", "metodo_pago", "cliente__razon_social", "orden__numero_orden", "monto_neto", "monto_iva", "base_iva", "tarifa_iva_aplicada", "retencion_fuente", "retencion_iva", "anulada", "registrado_por__username", "descripcion", "id"]

    http_method_names = ["get", "post", "delete", "head", "options"]

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                serializer.save(registrado_por=self.request.user)
        except DjangoValidationError as exc:
            raise ValidationError(getattr(exc, "message_dict", exc.messages)) from exc
        except IntegrityError as exc:
            raise ValidationError({"referencia": "La referencia ya está registrada."}) from exc

    action_permissions = {"destroy": "crm.change_transaccion"}

    def destroy(self, request, *args, **kwargs):
        """Anula la transacción con un contra-asiento. No DELETE físico."""
        with transaction.atomic():
            original = get_object_or_404(Transaccion.objects.select_for_update(), pk=kwargs["pk"])
            self.check_object_permissions(request, original)
            if original.anulada or original.transaccion_origen_id:
                raise ValidationError("Solo se puede anular una transacción original vigente.")
            original.anulada = True
            original.save(update_fields=["anulada"])

            Transaccion.objects.create(
                referencia          = f"ANUL-{original.pk}-{uuid4().hex[:12]}",
                tipo                = original.tipo,
                categoria           = original.categoria,
                descripcion         = f"ANULACIÓN de {original.referencia}: {original.descripcion}",
                orden               = original.orden,
                cliente             = original.cliente,
                monto_neto          = -original.monto_neto,
                base_iva            = -original.base_iva,
                tarifa_iva_aplicada = original.tarifa_iva_aplicada,
                monto_iva           = -original.monto_iva,
                retencion_fuente    = -original.retencion_fuente,
                retencion_iva       = -original.retencion_iva,
                metodo_pago         = original.metodo_pago,
                fecha_emision       = timezone.localdate(),
                registrado_por      = request.user,
                transaccion_origen  = original,
            )

        logger.info(f"Transacción {original.referencia} anulada por {request.user.username}")
        return Response(
            {"detail": f"Transacción {original.referencia} anulada con contra-asiento."},
            status=status.HTTP_200_OK,
        )


class ReporteUtilidadView(APIView):
    """
    GET /api/v1/finanzas/reportes/utilidad/
    Parámetros opcionales: fecha_inicio, fecha_fin (YYYY-MM-DD)
    """
    permission_classes = [FinancialAccess]

    queryset = Transaccion.objects.all()

    def get(self, request):
        try:
            fi, ff = _parsear_fechas(request)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)

        r = calcular_utilidad_neta(fi, ff)
        return Response({
            "periodo":           {"inicio": fi, "fin": ff},
            "ingresos_brutos":   str(r["ingresos_brutos"]),
            "egresos_totales":   str(r["egresos_totales"]),
            "utilidad_neta":     str(r["utilidad_neta"]),
            "margen_porcentaje": r["margen_porcentaje"],
        })


class ReporteIVAView(APIView):
    """
    GET /api/v1/finanzas/reportes/iva/
    Balance técnico IVA para la declaración SRI (Form. 104).
    """
    permission_classes = [FinancialAccess]

    queryset = Transaccion.objects.all()

    def get(self, request):
        try:
            fi, ff = _parsear_fechas(request)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)

        r = calcular_balance_iva(fi, ff)
        return Response({
            "periodo":                       {"inicio": fi, "fin": ff},
            "iva_ventas":                    str(r["iva_ventas"]),
            "iva_compras":                   str(r["iva_compras"]),
            "retenciones_iva_recibidas":     str(r["retenciones_iva_recibidas"]),
            "retenciones_fuente_recibidas":  str(r["retenciones_fuente_recibidas"]),
            "saldo_iva":                     str(r["saldo_iva"]),
            "a_pagar_sri":                   r["a_pagar_sri"],
        })


class ReporteTendenciaView(APIView):
    """
    GET /api/v1/finanzas/reportes/tendencia/?anio=2024
    Serie mensual de ingresos, egresos y utilidad.
    """
    permission_classes = [FinancialAccess]

    queryset = Transaccion.objects.all()

    def get(self, request):
        try:
            anio = int(request.query_params.get("anio", timezone.localdate().year))
            date(anio, 1, 1)
        except (ValueError, OverflowError):
            return Response({"detail": "Indica un año válido."}, status=400)
        datos = tendencia_mensual(anio)
        return Response({
            "anio":  anio,
            "meses": [
                {
                    "mes":      row["mes"].strftime("%Y-%m"),
                    "ingresos": str(row["ingresos"]),
                    "egresos":  str(row["egresos"]),
                    "utilidad": str(row["utilidad"]),
                }
                for row in datos
            ],
        })


class ReporteEgresosView(APIView):
    """
    GET /api/v1/finanzas/reportes/egresos/
    Egresos agrupados por categoría, ordenados de mayor a menor.
    """
    permission_classes = [FinancialAccess]

    queryset = Transaccion.objects.all()

    def get(self, request):
        try:
            fi, ff = _parsear_fechas(request)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)

        datos = egresos_por_categoria(fi, ff)
        return Response({
            "periodo":    {"inicio": fi, "fin": ff},
            "categorias": [
                {
                    "codigo":      row["categoria__codigo"],
                    "nombre":      row["categoria__nombre"],
                    "total_neto":  str(row["total_neto"]),
                    "total_flujo": str(row["total_flujo"]),
                }
                for row in datos
            ],
        })


class DashboardResumenView(APIView):
    """
    GET /api/v1/finanzas/dashboard/
    KPIs del período solicitado. Por defecto, se usa el mes actual.
    """
    permission_classes = [FinancialAccess]

    queryset = Transaccion.objects.all()

    def get(self, request):
        hoy        = timezone.localdate()
        primer_dia = hoy.replace(day=1)

        try:
            inicio, fin = _parsear_fechas(request)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        utilidad = calcular_utilidad_neta(inicio, fin)
        iva = calcular_balance_iva(inicio, fin)
        ordenes = conteo_ordenes_por_estado() if request.user.has_perm("crm.view_orden") else {}

        agenda = []
        if request.user.has_perm("crm.view_orden"):
            agenda = list(Orden.objects.filter(estado__in=[EstadoOrden.PENDIENTE_PAGO, EstadoOrden.EN_DISEÑO,
                EstadoOrden.EN_PRODUCCION, EstadoOrden.LISTO_ENTREGA], fecha_compromiso__isnull=False)
                .order_by("fecha_compromiso", "pk").values("id","numero_orden","fecha_compromiso","estado",
                    "cliente__razon_social")[:4])
        return Response({
            "entregas": agenda,
            "dataset_disponible": request.user.is_superuser and Orden.objects.filter(
                creado_por__username="md-simulacion-v2", numero_orden__startswith="SIM2-").exists(),
            "mes_actual": {"inicio": primer_dia, "fin": hoy},
            "periodo": {"inicio": inicio, "fin": fin},
            "finanzas": {
                "ingresos_brutos":   dinero(utilidad["ingresos_brutos"]),
                "egresos_totales":   dinero(utilidad["egresos_totales"]),
                "utilidad_neta":     dinero(utilidad["utilidad_neta"]),
                "margen_porcentaje": utilidad["margen_porcentaje"],
                "saldo_iva":         dinero(iva["saldo_iva"]),
                "a_pagar_sri":       iva["a_pagar_sri"],
            },
            "produccion": ordenes,
            "analisis": analizar(inicio, fin),
        })

class ReporteTrabajosView(APIView):
    permission_classes = [FinancialAccess]
    queryset = Transaccion.objects.all()

    def get(self, request):
        try:
            inicio, fin = _parsear_fechas(request)
            page = int(request.query_params.get('page','1'))
            size = int(request.query_params.get('page_size','10'))
            grupo = request.query_params.get('grupo','')
            search = request.query_params.get('search','').strip()
            ordering = request.query_params.get('ordering','')
            if page < 1 or size not in (10,25,50) or len(search)>200:
                raise ValueError('Paginación o búsqueda inválida.')
            if grupo not in ('','positiva','negativa','neutra','sin_consumo'):
                raise ValueError('Grupo inválido.')
            if ordering not in ('','numero','-numero','cliente','-cliente','cobros','-cobros','materiales','-materiales','diferencia','-diferencia'):
                raise ValueError('Ordenamiento inválido.')
        except ValueError as exc:
            return Response({'detail':str(exc)},status=400)
        return Response(pagina_trabajos(resultados_trabajos(inicio,fin),grupo,search,ordering,page,size))
