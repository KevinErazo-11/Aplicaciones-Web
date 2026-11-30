from decimal import Decimal
from django.utils import timezone
from apps.crm.models import Cliente, Orden, Transaccion, CategoriaFinanciera, MateriaPrima, ConsumoMateriaPrima
from apps.finanzas.analisis import resumir_trabajos, pagina_trabajos, agrupar_categorias


def test_resumen_y_paginas_de_1001_trabajos():
    rows = [dict(id=i, numero=f'MD-{i:05}', cliente='Cliente A', cobros=str(i), materiales='1.00',
                 diferencia=str(i-1), grupo='positiva' if i>1 else 'neutra', consumo_registrado=True)
            for i in range(1,1002)]
    summary = resumir_trabajos(rows)
    assert summary['total']==1001 and summary['positiva']==1000 and summary['neutra']==1
    assert Decimal(summary['cobros'])==Decimal('501501')
    assert Decimal(summary['materiales'])==1001
    assert Decimal(summary['diferencia'])==500500
    seen=[]
    for p in range(1,102):
        result=pagina_trabajos(rows,'','','-diferencia',p,10)
        assert result['count']==1001 and result['pages']==101
        assert len(result['results'])<=10
        seen.extend(r['id'] for r in result['results'])
    assert seen==list(range(1001,0,-1))
    assert pagina_trabajos(rows,'positiva','MD-01001','cobros',1,25)['count']==1
    assert pagina_trabajos(rows,'neutra','','',100,50)['page']==1


def test_agrupacion_conserva_importes_firmados():
    rows=[dict(categoria__nombre=str(i),categoria__codigo=str(i),total_flujo=Decimal(i)) for i in range(-3,6)]
    groups=agrupar_categorias(rows)
    assert len(groups)==6
    assert sum(Decimal(r['total']) for r in groups)==sum(r['total_flujo'] for r in rows)


def test_panel_y_detalle_con_datos(client_for):
    api=client_for('Finanzas')
    c=Cliente.objects.create(tipo_identificacion='PAS',numero_identificacion='PANEL-TEST',razon_social='Cliente prueba',direccion='Prueba')
    cat=CategoriaFinanciera.objects.create(codigo='PANEL-ING',nombre='Prueba',tipo='ING')
    orders=[Orden(numero_orden=f'PANEL-{i:04}',cliente=c) for i in range(1001)]
    Orden.objects.bulk_create(orders)
    today=timezone.localdate()
    Transaccion.objects.bulk_create([Transaccion(referencia=f'PANEL-{i:04}',tipo='ING',categoria=cat,orden=o,descripcion='Prueba',monto_neto=Decimal(i+1),monto_flujo_caja=Decimal(i+1),metodo_pago='TRANSF',fecha_emision=today) for i,o in enumerate(orders)])
    materia=MateriaPrima.objects.create(codigo='PANEL-MP',nombre='Prueba',unidad_medida='UND',costo_unitario=Decimal('10'))
    # Fixtures de lectura: bulk_create evita transiciones y ajustes de stock ajenos a este test.
    ConsumoMateriaPrima.objects.bulk_create([ConsumoMateriaPrima(orden=o,materia_prima=materia,cantidad=Decimal('1'),costo_unitario_momento=Decimal('10'),costo_total=Decimal('10')) for o in orders[:10]])
    params={'fecha_inicio':today.isoformat(),'fecha_fin':today.isoformat()}
    base='/api/v1/finanzas/'
    r=api.get(base+'dashboard/',params)
    assert r.status_code==200,r.data
    a=r.data['analisis']; summary=a['resumen_trabajos']
    assert summary['total']==1001 and summary['negativa']==9 and summary['neutra']==1 and summary['sin_consumo']==991
    assert Decimal(summary['cobros'])==501501 and Decimal(summary['materiales'])==100
    assert len(a['trabajos'])==5 and a['trabajos'][0]['numero']=='PANEL-0000'
    assert sum(summary[g] for g in ('positiva','negativa','neutra','sin_consumo'))==1001
    detail=api.get(base+'reportes/trabajos/',{**params,'ordering':'-cobros','page':101})
    assert detail.status_code==200,detail.data
    assert detail.data['count']==1001 and detail.data['results'][0]['numero']=='PANEL-0000'
    assert api.get(base+'reportes/trabajos/',{**params,'grupo':'negativa'}).data['count']==9
    assert api.get(base+'reportes/trabajos/',{**params,'ordering':'no_permitido'}).status_code==400
    assert api.get(base+'reportes/trabajos/',{**params,'page_size':1000}).status_code==400


def test_clientes_agrupados_y_sin_asociacion_no_se_mezclan():
    from apps.finanzas.analisis import resumir_clientes
    rows=[dict(cid=i,total=Decimal(100-i)) for i in range(1,8)]
    rows.append(dict(cid=None,total=Decimal('25')))
    total=sum(r['total'] for r in rows)
    data, validas, mayor, cinco=resumir_clientes(rows,{i:f'C{i}' for i in range(1,8)},total)
    assert validas and mayor is not None and cinco is not None
    assert [r['grupo'] for r in data]==['cliente']*5+['otros','sin_cliente']
    assert Decimal(data[-1]['total'])==25
    assert Decimal(data[-2]['total'])==187
    assert sum(Decimal(r['total']) for r in data)==total
    rows[-1]['total']=Decimal('-25')
    data, validas, mayor, cinco=resumir_clientes(rows,{i:f'C{i}' for i in range(1,8)},sum(r['total'] for r in rows))
    assert not validas and mayor is None and cinco is None
    assert Decimal(data[-1]['total'])==-25
    assert resumir_clientes([],{},Decimal(0))==([],False,None,None)


def test_alerta_cumplimiento_y_tendencia_sin_simulador(client_for):
    from datetime import timedelta
    from apps.crm.models import HistorialEstadoOrden, EstadoOrden
    api=client_for('Finanzas')
    today=timezone.localdate()
    c=Cliente.objects.create(tipo_identificacion='PAS',numero_identificacion='PANEL-PLAZOS',razon_social='Prueba',direccion='Prueba')
    orders=[Orden(numero_orden=f'PLAZO-{i}',cliente=c,estado=EstadoOrden.ENTREGADO,fecha_compromiso=today if i<2 else today-timedelta(days=1)) for i in range(5)]
    Orden.objects.bulk_create(orders)
    HistorialEstadoOrden.objects.bulk_create([HistorialEstadoOrden(orden=o,estado_anterior=EstadoOrden.LISTO_ENTREGA,estado_nuevo=EstadoOrden.ENTREGADO) for o in orders])
    response=api.get('/api/v1/finanzas/dashboard/',{'fecha_inicio':today.isoformat(),'fecha_fin':today.isoformat()})
    assert response.status_code==200,response.data
    a=response.data['analisis']
    assert a['operaciones']['evaluables']==5 and a['operaciones']['a_tiempo']==2
    assert any(r['titulo']=='Cumplimiento de entregas bajo' and r['nivel']=='alta' for r in a['alertas'])
    assert all(m['neto'] is None and m['cobros'] is None and m['egresos'] is None for m in a['tendencia'])
    assert a['proyeccion'] is None
