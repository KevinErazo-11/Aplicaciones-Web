from datetime import date
from decimal import Decimal
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from django.conf import settings
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import KeepTogether, LongTable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


TINTA = colors.HexColor("#222222")
GRIS = colors.HexColor("#5A5551")
BORDE = colors.HexColor("#DED8D2")
FONDO = colors.HexColor("#F7F4F1")
ROJO = colors.HexColor("#C53619")
MARGEN = 43
REGULAR = "VeraSans"
NEGRITA = "VeraSans-Bold"
FUENTES = Path(reportlab.__file__).with_name("fonts")
pdfmetrics.registerFont(TTFont(REGULAR, str(FUENTES / "Vera.ttf")))
pdfmetrics.registerFont(TTFont(NEGRITA, str(FUENTES / "VeraBd.ttf")))
pdfmetrics.registerFontFamily(REGULAR, normal=REGULAR, bold=NEGRITA)

TEXTO = ParagraphStyle("Texto", fontName=REGULAR, fontSize=9, leading=13, textColor=TINTA)
PEQUENO = ParagraphStyle("Detalle", parent=TEXTO, fontSize=8, leading=11, textColor=GRIS)
TITULO = ParagraphStyle("Sección", parent=TEXTO, fontName=NEGRITA, fontSize=10)
DERECHA = ParagraphStyle("Importe", parent=TEXTO, alignment=TA_RIGHT)
TABLA = ParagraphStyle("Cabecera", parent=TEXTO, fontName=NEGRITA, fontSize=8, textColor=colors.white)
TABLA_DERECHA = ParagraphStyle("Cabecera derecha", parent=TABLA, alignment=TA_RIGHT)
TOTAL = ParagraphStyle("Total", parent=DERECHA, fontName=NEGRITA, fontSize=11, textColor=colors.white)


def numero(valor, decimales=2, min_decimales=None):
    entero, fraccion = f"{Decimal(valor):,.{decimales}f}".split(".")
    if min_decimales is not None:
        fraccion = fraccion.rstrip("0").ljust(min_decimales, "0")
    return entero.replace(",", ".") + ("," + fraccion if fraccion else "")


def texto_seguro(valor):
    return escape(str(valor)).replace("\n", "<br/>")


def texto(valor, estilo=TEXTO):
    return Paragraph(texto_seguro(valor), estilo)


def fecha(valor):
    return (date.fromisoformat(valor) if isinstance(valor, str) else valor).strftime("%d/%m/%Y")


def tabla_items(lineas, ancho):
    encabezados = ["Cant.", "Descripción", "P. unitario", "Dto.", "IVA", "Subtotal"]
    filas = [[texto(celda, TABLA if i == 1 else TABLA_DERECHA) for i, celda in enumerate(encabezados)]]
    for linea in lineas:
        especificacion = linea["unidad"]
        if linea["dimensiones"]:
            ancho_item, alto = (numero(dimension, 4, min_decimales=0) for dimension in linea["dimensiones"])
            especificacion += f" · {ancho_item} × {alto} m"
        descripcion = [texto(linea["nombre"], TITULO)]
        if linea["descripcion"] and linea["descripcion"] != linea["nombre"]:
            descripcion.append(texto(linea["descripcion"]))
        descripcion.append(texto(especificacion, PEQUENO))
        filas.append([
            texto(numero(linea["cantidad"], 4, min_decimales=0), DERECHA),
            descripcion,
            texto(numero(linea["precio_unitario"], 4, min_decimales=2), DERECHA),
            texto(numero(linea["descuento"], min_decimales=0) + "%", DERECHA),
            texto(numero(linea["iva"], min_decimales=0) + "%", DERECHA),
            texto(numero(linea["subtotal"]), DERECHA),
        ])
    anchos = [46, ancho - 280, 80, 44, 40, 70]
    return LongTable(filas, colWidths=anchos, repeatRows=1, splitInRow=1, style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TINTA),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FONDO]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LINEBELOW", (0, 1), (-1, -1), 0.35, BORDE),
    ]))


def tabla_totales(datos):
    filas = [[texto("Subtotal sin IVA", DERECHA), texto(numero(datos["subtotal"]), DERECHA)]]
    for tasa, monto in sorted(datos["iva_por_tasa"].items(), key=lambda par: Decimal(par[0])):
        filas.append([texto(f"IVA {numero(tasa, min_decimales=0)}%", DERECHA), texto(numero(monto), DERECHA)])
    filas.append([texto("TOTAL USD", TOTAL), texto("$ " + numero(datos["total"]), TOTAL)])
    tabla = Table(filas, colWidths=[124, 93], hAlign="RIGHT", style=TableStyle([
        ("BACKGROUND", (0, 0), (-1, -2), FONDO),
        ("BACKGROUND", (0, -1), (-1, -1), ROJO),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return KeepTogether([Spacer(1, 10), tabla])


def texto_emisor(emisor):
    detalle = [texto(emisor["nombre"], TITULO)]
    lineas = [
        f"RUC {emisor['ruc']}" if emisor["ruc"] else "",
        emisor["direccion"],
        emisor["ciudad"],
        emisor["telefono"],
        emisor["correo"],
    ]
    detalle.extend(texto(linea, PEQUENO) for linea in lineas if linea)
    return detalle


def texto_cliente(cliente):
    detalle = [texto(cliente["nombre"], TITULO)]
    lugar = ", ".join(valor for valor in (cliente["direccion"], cliente["ciudad"]) if valor)
    lineas = [f"{cliente['tipo_identificacion']} {cliente['identificacion']}", lugar, cliente["telefono"]]
    detalle.extend(texto(linea, PEQUENO) for linea in lineas if linea)
    return detalle


@lru_cache(maxsize=1)
def logo_proforma(ruta):
    if not ruta.is_file():
        return None
    with Image.open(ruta) as imagen:
        imagen.thumbnail((300, 300), Image.Resampling.LANCZOS)
        marca = ImageReader(imagen.convert("RGB"))
        marca.getRGBData()
    return marca


def renderizar_proforma(proforma):
    datos = proforma.datos
    if datos.get("plantilla") == "MD-EDF-1":
        from .plantilla_md import generar_documento
        return generar_documento(proforma)
    referencia = f"{datos['numero_orden']} · Versión {proforma.version}"
    salida = BytesIO()
    documento = SimpleDocTemplate(
        salida, pagesize=A4, leftMargin=MARGEN, rightMargin=MARGEN, topMargin=105, bottomMargin=54,
        title=f"Proforma {referencia}", author=datos["emisor"]["nombre"], invariant=1,
    )
    logo = logo_proforma(settings.BASE_DIR / "static" / "md-admin" / "logo.png")

    def marco(pagina, _):
        ancho, alto = A4
        pagina.setFillColor(TINTA)
        pagina.rect(0, alto - 7, ancho, 7, fill=1, stroke=0)
        pagina.setFillColor(ROJO)
        pagina.rect(MARGEN, alto - 7, 53, 7, fill=1, stroke=0)
        if logo is not None:
            pagina.drawImage(logo, MARGEN, alto - 83, width=49, height=49)
        pagina.setFillColor(TINTA)
        pagina.setFont(NEGRITA, 27)
        pagina.drawRightString(ancho - MARGEN, alto - 55, "Proforma")
        pagina.setFont(REGULAR, 10)
        pagina.setFillColor(GRIS)
        pagina.drawRightString(ancho - MARGEN, alto - 74, referencia)
        pagina.setStrokeColor(BORDE)
        pagina.line(MARGEN, 42, ancho - MARGEN, 42)
        pagina.setFont(REGULAR, 8)
        pagina.drawString(MARGEN, 28, "Documento de cotización para el cliente")
        pagina.drawRightString(ancho - MARGEN, 28, f"Página {pagina.getPageNumber()}")

    datos_partes = Table(
        [[
            [texto("Emisor", PEQUENO), *texto_emisor(datos["emisor"])],
            [texto("Cliente", PEQUENO), *texto_cliente(datos["cliente"])],
        ]],
        colWidths=[documento.width * 0.47, documento.width * 0.53],
        splitInRow=1,
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), FONDO),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]),
    )
    vigencia = f"Emisión {fecha(proforma.emitida_en)}    ·    Vigente hasta {fecha(proforma.valida_hasta)}"
    contenido = [
        datos_partes, Spacer(1, 10), texto(vigencia, PEQUENO), Spacer(1, 14),
        tabla_items(datos["lineas"], documento.width), tabla_totales(datos),
        Spacer(1, 18), texto("Condiciones comerciales", TITULO), Spacer(1, 5),
    ]
    condiciones = datos["condiciones"]
    plazo = condiciones["plazo_entrega"]
    if not plazo and datos["fecha_entrega"]:
        plazo = fecha(datos["fecha_entrega"])
    for etiqueta, valor in (
        ("Entrega", plazo or "Por acordar"),
        ("Forma de pago", condiciones["forma_pago"] or "Por acordar"),
        ("Instalación", condiciones["instalacion"]),
        ("Observaciones", condiciones["observaciones"]),
    ):
        if valor:
            contenido.append(Paragraph(f"<b>{etiqueta}</b> · {texto_seguro(valor)}", TEXTO))
            contenido.append(Spacer(1, 3))
    documento.build(contenido, onFirstPage=marco, onLaterPages=marco)
    salida.seek(0)
    return salida
