"""Registro local de facturas ecuatorianas, remitidas en su sobre de autorización."""

import csv
import re
from calendar import monthrange
from datetime import date, datetime
from decimal import Decimal

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException
from django.conf import settings
from django.core.exceptions import ValidationError as ModelError
from django.db.models import Sum
from django.http import FileResponse, HttpResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.pagination import PageNumberPagination
from rest_framework.views import APIView

from apps.crm.models import FacturaXML, Orden, Transaccion
from apps.crm.permissions import FinancialAccess
from .dataset import ACTOR, celda, exportar

LIMITE = 2 * 1024 * 1024


def nodo(valor):
    try:
        return ElementTree.fromstring(valor, forbid_dtd=True)
    except (ElementTree.ParseError, DefusedXmlException, ValueError, LookupError) as exc:
        raise ValidationError("El XML no se pudo leer.") from exc


def requerido(xml, ruta):
    s = (xml.findtext(ruta) or "").strip()
    if not s:
        raise ValidationError(f"El XML no contiene {ruta}.")
    return s


def importe(xml, ruta):
    s = requerido(xml, ruta)
    if not re.fullmatch(r"[0-9]{1,14}(\.[0-9]{1,2})?", s):
        raise ValidationError(f"Importe inválido en {ruta}.")
    return Decimal(s)


def leer_factura(contenido):
    sobre = nodo(contenido)
    if sobre.tag != "autorizacion" or requerido(sobre, "estado") != "AUTORIZADO":
        raise ValidationError("Selecciona una factura XML dentro de su sobre de autorización.")
    clave = requerido(sobre, "numeroAutorizacion")
    factura = nodo(requerido(sobre, "comprobante"))
    if factura.tag != "factura" or requerido(factura, "infoTributaria/codDoc") != "01":
        raise ValidationError("Este registro admite facturas electrónicas (01).")
    if not re.fullmatch(r"[0-9]{49}", clave) or requerido(factura, "infoTributaria/claveAcceso") != clave:
        raise ValidationError("La clave del comprobante y el número de autorización deben coincidir.")
    suma = sum(int(n) * (2 + i % 6) for i, n in enumerate(reversed(clave[:-1])))
    residuo = 11 - suma % 11
    verificador = {11: 0, 10: 1}.get(residuo, residuo)
    if int(clave[-1]) != verificador:
        raise ValidationError("El dígito verificador de la clave es incorrecto.")
    emisor = requerido(factura, "infoTributaria/ruc")
    comprador = requerido(factura, "infoFactura/identificacionComprador")
    ambiente = requerido(factura, "infoTributaria/ambiente")
    if ambiente not in ("1", "2"):
        raise ValidationError("Ambiente de comprobante desconocido.")
    if (amb := sobre.findtext("ambiente")) and amb.strip().upper() not in (
        ambiente,
        "PRUEBAS" if ambiente == "1" else "PRODUCCIÓN",
        "PRUEBAS" if ambiente == "1" else "PRODUCCION",
    ):
        raise ValidationError("Los ambientes del sobre y de la factura difieren.")
    partes = [requerido(factura, "infoTributaria/" + s) for s in ("estab", "ptoEmi", "secuencial")]
    try:
        emision = datetime.strptime(requerido(factura, "infoFactura/fechaEmision"), "%d/%m/%Y").date()
    except ValueError as exc:
        raise ValidationError("Fecha de emisión inválida.") from exc
    if not re.fullmatch(r"[0-9]{3}-[0-9]{3}-[0-9]{9}", "-".join(partes)) or clave[:39] != emision.strftime(
        "%d%m%Y"
    ) + "01" + emisor + ambiente + "".join(partes):
        raise ValidationError("La fecha, el emisor, el ambiente o la serie difieren de la clave.")
    propio = settings.PROFORMA_EMISOR["ruc"]
    if propio not in (emisor, comprador):
        raise ValidationError("El RUC configurado para MD debe ser el emisor o el comprador.")
    venta = propio == emisor
    impuestos = []
    for t in factura.findall("infoFactura/totalConImpuestos/totalImpuesto"):
        impuestos.append(
            dict(
                codigo=requerido(t, "codigo"),
                tarifa_codigo=requerido(t, "codigoPorcentaje"),
                base=str(importe(t, "baseImponible")),
                valor=str(importe(t, "valor")),
            )
        )
    if not impuestos:
        raise ValidationError("La factura no contiene totales de impuestos.")
    return dict(
        clave=clave,
        serie="-".join(partes),
        ambiente=ambiente,
        sentido="VENTA" if venta else "COMPRA",
        emision=emision,
        ruc_emisor=emisor,
        identificacion_comprador=comprador,
        razon_contraparte=requerido(
            factura, "infoFactura/razonSocialComprador" if venta else "infoTributaria/razonSocial"
        ),
        subtotal=importe(factura, "infoFactura/totalSinImpuestos"),
        total=importe(factura, "infoFactura/importeTotal"),
        impuestos=impuestos,
        iva=sum((Decimal(t["valor"]) for t in impuestos if t["codigo"] == "2"), Decimal(0)),
    )


def seleccion(request):
    mes = request.query_params.get("mes", timezone.localdate().strftime("%Y-%m"))
    try:
        inicio = date.fromisoformat(mes + "-01")
        fin = inicio.replace(day=monthrange(inicio.year, inicio.month)[1])
    except ValueError as exc:
        raise ValidationError("Selecciona un mes válido.") from exc
    ambiente = request.query_params.get("ambiente", "2")
    if ambiente not in ("1", "2"):
        raise ValidationError("Elige pruebas o producción.")
    return FacturaXML.objects.filter(emision__range=(inicio, fin), ambiente=ambiente), mes


class RegistroFiscal(APIView):
    permission_classes = [FinancialAccess]
    queryset = Transaccion.objects.all()

    def get(self, request):
        qs, mes = seleccion(request)
        campos = {"serie", "razon_contraparte", "sentido", "emision", "total", "subtotal", "iva", "registrado_en", "ruc_emisor", "identificacion_comprador", "id"}
        orden = request.query_params.get("ordering", "-emision,-id")
        criterios = [c for c in orden.split(",") if c.lstrip("-") in campos and c in (c.lstrip("-"), "-" + c.lstrip("-"))]
        qs = qs.order_by(*(criterios or ["-emision", "-id"]), "pk")
        if request.query_params.get("formato") == "csv":

            class Salida:
                def write(self, texto):
                    return texto

            def filas():
                w = csv.writer(Salida())
                yield "\ufeff" + w.writerow(
                    [
                        "emision",
                        "sentido",
                        "ambiente",
                        "serie",
                        "clave",
                        "ruc_emisor",
                        "comprador",
                        "contraparte",
                        "subtotal_factura_usd",
                        "iva_factura_usd",
                        "total_factura_usd",
                        "impuestos_json",
                    ]
                )
                for valores in qs.values_list(
                    "emision",
                    "sentido",
                    "ambiente",
                    "serie",
                    "clave",
                    "ruc_emisor",
                    "identificacion_comprador",
                    "razon_contraparte",
                    "subtotal",
                    "iva",
                    "total",
                    "impuestos",
                ).iterator(chunk_size=200):
                    yield w.writerow(map(celda, valores))

            return StreamingHttpResponse(
                filas(),
                content_type="text/csv; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="MD-facturas-{mes}.csv"'},
            )
        agrupados = list(
            qs.values("sentido").order_by("sentido").annotate(iva_total=Sum("iva"), importe=Sum("total"))
        )
        paginador = PageNumberPagination()
        paginador.page_size = 10
        filas = paginador.paginate_queryset(qs.values("id", "serie", "sentido", "razon_contraparte", "emision", "total"), request, view=self)
        return Response(
            {
                "cantidad": paginador.page.paginator.count,
                "count": paginador.page.paginator.count,
                "next": paginador.get_next_link(),
                "previous": paginador.get_previous_link(),
                "resumen": agrupados,
                "recientes": list(filas),
            }
        )

    def post(self, request):
        xml = request.FILES.get("archivo")
        if not xml or xml.size > LIMITE or xml.size == 0:
            raise ValidationError("Selecciona un XML de hasta 2 MB.")
        contenido = xml.read(LIMITE + 1)
        campos = leer_factura(contenido)
        factura = FacturaXML(**campos, original=contenido, registrado_por=request.user)
        try:
            factura.full_clean(validate_unique=False)
        except ModelError as exc:
            raise ValidationError(exc.message_dict) from exc
        obj, nuevo = FacturaXML.objects.get_or_create(
            clave=campos.pop("clave"),
            defaults={**campos, "original": contenido, "registrado_por": request.user},
        )
        if not nuevo and bytes(obj.original) != contenido:
            raise ValidationError("Ya existe un XML con esta clave. Revisa el original archivado.")
        return Response(
            {
                "creada": nuevo,
                "serie": obj.serie,
                "mes": obj.emision.strftime("%Y-%m"),
                "ambiente": obj.ambiente,
            },
            status=201 if nuevo else 200,
        )


class OriginalFiscal(APIView):
    permission_classes = [FinancialAccess]
    queryset = Transaccion.objects.all()

    def get(self, request, pk):
        obj = get_object_or_404(FacturaXML, pk=pk)
        return HttpResponse(
            bytes(obj.original),
            content_type="application/xml",
            headers={
                "Content-Disposition": f'attachment; filename="{obj.clave}.xml"',
                "Cache-Control": "private, no-store",
            },
        )


class DatasetDemo(APIView):
    def get(self, request):
        if not request.user.is_superuser:
            raise PermissionDenied()
        if not Orden.objects.filter(creado_por__username=ACTOR, numero_orden__startswith="SIM2-").exists():
            raise ValidationError("Carga la demo ampliada para exportarla.")
        return FileResponse(
            exportar(),
            as_attachment=True,
            filename="MD-Dataset-Sintetico.zip",
            content_type="application/zip",
        )
