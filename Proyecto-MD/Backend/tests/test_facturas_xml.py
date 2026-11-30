from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from apps.crm.models import FacturaXML, Transaccion


RUC = "9999999999001"
RUTA = "/api/v1/finanzas/facturas-xml/"


def muestra(ambiente="1", estado="AUTORIZADO"):
    base = "15062026" + "01" + RUC + ambiente + "001002000000123" + "12345678" + "1"
    resta = 11 - sum(int(d) * ((i % 6) + 2) for i, d in enumerate(reversed(base))) % 11
    clave = base + str(0 if resta == 11 else 1 if resta == 10 else resta)
    documento = f"""<factura><infoTributaria><ambiente>{ambiente}</ambiente><codDoc>01</codDoc>
    <ruc>{RUC}</ruc><claveAcceso>{clave}</claveAcceso><razonSocial>Emisor simulado</razonSocial>
    <estab>001</estab><ptoEmi>002</ptoEmi><secuencial>000000123</secuencial></infoTributaria>
    <infoFactura><fechaEmision>15/06/2026</fechaEmision><identificacionComprador>TEST-123</identificacionComprador>
    <razonSocialComprador>Cliente simulado</razonSocialComprador><totalSinImpuestos>100.00</totalSinImpuestos>
    <importeTotal>112.00</importeTotal><totalConImpuestos><totalImpuesto><codigo>2</codigo><codigoPorcentaje>4</codigoPorcentaje>
    <baseImponible>80.00</baseImponible><valor>12.00</valor></totalImpuesto><totalImpuesto><codigo>2</codigo><codigoPorcentaje>0</codigoPorcentaje>
    <baseImponible>20.00</baseImponible><valor>0.00</valor></totalImpuesto></totalConImpuestos></infoFactura></factura>"""
    return f"<autorizacion><estado>{estado}</estado><numeroAutorizacion>{clave}</numeroAutorizacion><comprobante><![CDATA[{documento}]]></comprobante></autorizacion>".encode()


@override_settings(PROFORMA_EMISOR={"ruc": RUC})
def test_facturas_original_periodo_ambiente_y_permisos(client_for):
    financiero = client_for("Finanzas")
    comercial = client_for("Comercial")

    def enviar(cliente, contenido):
        return cliente.post(
            RUTA, {"archivo": SimpleUploadedFile("muestra.xml", contenido)}, format="multipart"
        )

    assert comercial.get(RUTA).status_code == 403
    assert enviar(comercial, muestra()).status_code == 403
    assert enviar(financiero, muestra(estado="NO AUTORIZADO")).status_code == 400
    assert enviar(financiero, muestra().replace(b"TEST-123", b"")).status_code == 400
    assert enviar(financiero, muestra()).status_code == 201
    assert enviar(financiero, muestra()).status_code == 200
    assert FacturaXML.objects.count() == 1 and not Transaccion.objects.exists()
    assert financiero.get(RUTA, {"mes": "2026-06"}).data["cantidad"] == 0
    p = {"mes": "2026-06", "ambiente": "1"}
    datos = financiero.get(RUTA, p).data
    assert datos["cantidad"] == 1 and datos["resumen"][0]["iva_total"] == 12
    url = RUTA + str(datos["recientes"][0]["id"]) + "/original/"
    assert financiero.get(url).content == muestra() and comercial.get(url).status_code == 403
    csv = b"".join(financiero.get(RUTA, {**p, "formato": "csv"}).streaming_content)
    assert b"001-002-000000123" in csv and b"80.00" in csv
    assert financiero.get("/api/v1/finanzas/dataset-demo/").status_code == 403
