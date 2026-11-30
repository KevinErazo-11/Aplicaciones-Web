"""Proforma comercial MD, con las proporciones del impreso A4 de Ibarra."""

from decimal import Decimal
from io import BytesIO
from textwrap import wrap

from django.conf import settings
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from .proforma_pdf import NEGRITA, REGULAR, fecha, numero

ESCALA = A4[1] / 1000
RECURSOS = settings.BASE_DIR / "static" / "proformas"
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
CIERRE = (
    "Nos hacemos presentes a ud(s) mediante la proforma requerida esperando que el contenido "
    "de la misma sea de su utilidad, satisfaciendo sus necesidades y expectativas. "
    "Ponemos nuestro servicio a su entera disposición."
)


def renglones(valor, ancho, fuente, tam):
    resultado = []
    for parrafo in str(valor or "").splitlines():
        # Una referencia sin espacios también debe caber en la celda.
        palabras = []
        for palabra in parrafo.split():
            if stringWidth(palabra, fuente, tam) <= ancho:
                palabras.append(palabra)
            else:
                limite = max(1, int(len(palabra) * ancho / stringWidth(palabra, fuente, tam)) - 1)
                partes = wrap(palabra, limite, break_on_hyphens=False)
                while limite > 1 and any(stringWidth(p, fuente, tam) > ancho for p in partes):
                    limite -= 1
                    partes = wrap(palabra, limite, break_on_hyphens=False)
                palabras.extend(partes)
        resultado.extend(simpleSplit(" ".join(palabras), fuente, tam, ancho))
    return resultado or [""]


def generar_documento(proforma):
    datos = proforma.datos
    salida = BytesIO()
    c = Canvas(salida, pagesize=A4, invariant=1)
    c.setTitle(f"Proforma {datos['numero_orden']} · V{proforma.version}")
    c.setAuthor(datos["emisor"]["nombre"])
    tinta = HexColor("#231f20")
    gris = HexColor("#646263")
    cliente = datos["cliente"]

    def rotulo(x, y, valor, tam=11, fuente=REGULAR, align="left", ancho=None):
        if ancho and valor:
            tam = min(tam, tam * ancho / max(1, stringWidth(valor, fuente, tam)))
        c.setFillColor(tinta)
        c.setFont(fuente, tam)
        {"left": c.drawString, "center": c.drawCentredString, "right": c.drawRightString}[align](
            x, 1000 - y, valor
        )

    def inicio():
        c.scale(ESCALA, ESCALA)
        c.setStrokeColor(tinta)
        c.setLineWidth(0.8)
        c.drawImage(str(RECURSOS / "marca.png"), 77, 835, 164, 109)
        c.drawImage(str(RECURSOS / "servicios.png"), 60, 793, 606, 36)
        e = datos["emisor"]
        celulares = e["celulares"].split("/") if e["celulares"] else []
        contacto = [f"Dir.: {e['direccion']}", f"Telf.: {e['telefono']}"]
        contacto += [("Cel.: " if i == 0 else "") + s.strip() for i, s in enumerate(celulares)]
        contacto += [f"E-mail: {e['correo']}", e["ciudad"].upper().replace(", ", " - ")]
        paso = min(16.5, 85 / max(1, len(contacto) - 1))
        for i, linea in enumerate(contacto):
            rotulo(354, 77 + i * paso, linea, 10, align="center", ancho=222)
        rotulo(575, 94, f"RUC: {e['ruc']}", 13, align="center", ancho=176)
        c.setFillColor(gris)
        c.rect(486, 863, 179, 29, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.roundRect(532, 861, 87, 33, 16, fill=1, stroke=0)
        rotulo(575, 128, "PROFORMA", 12, align="center")
        for i, (etiqueta, valor) in enumerate(
            [
                ("Cliente:", cliente["nombre"]),
                ("Dirección:", ", ".join(filter(None, (cliente["direccion"], cliente["ciudad"])))),
                (
                    "R.U.C:" if cliente["tipo_identificacion"] == "RUC" else "Identificación:",
                    cliente["identificacion"],
                ),
                ("Teléfono:", cliente["telefono"]),
            ]
        ):
            y = 225 + i * 22.5
            rotulo(70, y + 15, etiqueta, 11, NEGRITA, ancho=83)
            c.setFillColor(HexColor("#bebcbd"))
            c.rect(157, 1000 - y - 20, 331, 20, fill=1, stroke=0)
            rotulo(165, y + 15, valor, 11, ancho=315)
        rotulo(509, 239, "Fecha:", 12, NEGRITA)
        c.setFillColor(HexColor("#bebcbd"))
        c.rect(506, 733, 159, 20, fill=1, stroke=0)
        f = proforma.emitida_en
        rotulo(585, 262, f"{f.day} - {MESES[f.month-1]} - {f.year}", 11, align="center")
        rotulo(506, 290, f"{datos['numero_orden']} · V{proforma.version}", 9, ancho=159)
        c.setFillColor(gris)
        c.rect(0, 0, A4[0] / ESCALA, 24, fill=1, stroke=0)
        rotulo(664, 958, f"USD  ·  Página {c.getPageNumber()}", 8, align="right")
        return 333

    def celda_fila(y, alto, valores, cabecera=False):
        xs = [61, 142, 477, 573, 665]
        for i, lineas in enumerate(valores):
            x, derecha = xs[i : i + 2]
            c.rect(x, 1000 - y - alto, derecha - x, alto)
            tam = 11 if cabecera else 10.5
            for n, linea in enumerate(lineas):
                alineacion = "center" if cabecera or i < 2 else "right"
                pos = (x + derecha) / 2 if alineacion == "center" else derecha - 8
                rotulo(
                    pos,
                    y + (alto - 13 * len(lineas)) / 2 + 10 + n * 13,
                    linea,
                    tam,
                    NEGRITA if cabecera else REGULAR,
                    alineacion,
                    derecha - x - 10,
                )
        return y + alto

    def tabla(y):
        return celda_fila(y, 25, [[s] for s in ("CANT.", "DESCRIPCIÓN", "P. UNITARIO", "TOTAL")], True)

    y = tabla(inicio())
    for item in datos["lineas"]:
        desc = [item["nombre"]]
        if item["descripcion"] and item["descripcion"] != item["nombre"]:
            desc.append(item["descripcion"])
        if item["dimensiones"]:
            desc.append(" × ".join(numero(x, 4, 0) for x in item["dimensiones"]) + " m")
        if Decimal(item["descuento"]):
            desc.append(f"Descuento {numero(item['descuento'], 2, 0)} %")
        if len(datos["iva_por_tasa"]) > 1:
            desc.append(f"IVA {numero(item['iva'], 2, 0)} %")
        lineas = renglones(" · ".join(desc), 320, REGULAR, 10.5)
        primera_parte = True
        while lineas:
            if y + 27 > 875:
                c.showPage()
                y = tabla(inicio())
            caben = max(1, int((875 - y - 10) // 13))
            bloque, lineas = lineas[:caben], lineas[caben:]
            altura = max(27, len(bloque) * 13 + 10)
            y = celda_fila(
                y,
                altura,
                [
                    [numero(item["cantidad"], 4, 0)] if primera_parte else [],
                    bloque,
                    [numero(item["precio_unitario"], 4, 2)] if primera_parte else [],
                    [numero(item["subtotal"])] if primera_parte else [],
                ],
            )
            primera_parte = False
    while y + 26 < 574:
        y = celda_fila(y, 26, [[], [], [], []])
    resumen = [("SUBTOTAL", datos["subtotal"])]
    resumen += [(f"IVA {numero(tasa, 2, 0)} %", valor) for tasa, valor in datos["iva_por_tasa"].items()]
    resumen += [("TOTAL", datos["total"])]
    if y + len(resumen) * 39 + 12 > 880:
        c.showPage()
        y = inicio()
    y = max(y + 10, 583)
    for titulo, valor in resumen:
        c.roundRect(477, 1000 - y - 33, 100, 33, 9)
        rotulo(527, y + 21, titulo, 12, align="center")
        rotulo(648, y + 21, numero(valor), 12, align="right", ancho=80)
        c.line(581, 1000 - y - 33, 665, 1000 - y - 33)
        y += 39
    cond = datos["condiciones"]
    entrega = cond["plazo_entrega"] or (
        fecha(datos["fecha_entrega"]) if datos["fecha_entrega"] else "A convenir"
    )
    campos = [
        ("Diseños", cond.get("disenos", "")),
        ("Tiempo de entrega", entrega),
        ("Instalación", cond["instalacion"]),
        ("Forma de pago", cond["forma_pago"]),
        ("Observaciones", cond["observaciones"]),
    ]
    lineas = []
    for etiqueta, valor in campos:
        lineas.extend((s, True) for s in renglones(f"{etiqueta}: {valor}", 257, REGULAR, 9))
    lineas.extend((s, False) for s in renglones(CIERRE, 257, REGULAR, 8))
    alto = max(176, 24 + 16 * len(lineas))
    y = max(723, y + 12)
    if y + alto > 921:
        c.showPage()
        y = inicio()
        # El espacio de ilustración queda disponible para términos extensos.
        if y + alto > 910:
            lineas = [
                (s, True)
                for etiqueta, valor in campos
                for s in renglones(f"{etiqueta}: {valor}", 585, REGULAR, 9)
            ]
            lineas.extend((s, False) for s in renglones(CIERRE, 585, REGULAR, 8))
            x = 61
            alto = max(176, 24 + 16 * len(lineas))
        else:
            x = 397
    else:
        x = 397
    while lineas:
        inferior = 875 if x == 61 else 922
        caben = max(1, int((inferior - y - 24) // 16))
        bloque, lineas = lineas[:caben], lineas[caben:]
        alto = max(176, 24 + 16 * len(bloque))
        c.roundRect(x, 1000 - y - alto, 674 - x, alto, 9)
        for i, (linea, subrayada) in enumerate(bloque):
            base = y + 21 + i * 16
            rotulo(x + 7, base, linea, 9 if subrayada else 8)
            if subrayada:
                c.setLineWidth(0.4)
                c.line(x + 7, 1000 - base - 3, 664, 1000 - base - 3)
        if lineas:
            c.showPage()
            y = inicio()
    c.setFillColor(tinta)
    c.rect(60, 92, 60, 20, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont(NEGRITA, 9)
    c.drawString(70, 98, "NOTA:")
    rotulo(71, 920, "A PARTIR DE LA PRESENTE FECHA DE SUSCRIPCIÓN", 9)
    dias = (proforma.valida_hasta - proforma.emitida_en).days
    rotulo(71, 936, f"VÁLIDA HASTA EL {fecha(proforma.valida_hasta)} ({dias} DÍAS).", 9)
    c.save()
    salida.seek(0)
    return salida
