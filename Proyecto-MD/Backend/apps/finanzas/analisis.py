"""Indicadores gerenciales de registros existentes, sin escrituras."""
from datetime import timedelta
from calendar import monthrange
from collections import Counter
from decimal import Decimal
from django.db.models import Max, Sum, F
from django.db.models.functions import Coalesce
from django.utils import timezone
from apps.crm.models import (Cliente, Orden, EstadoOrden, Transaccion, TipoMovimiento,
                             MateriaPrima, ConsumoMateriaPrima, HistorialEstadoOrden)
from .reportes import calcular_utilidad_neta, egresos_por_categoria

ZERO = Decimal('0')

def dinero(n):
    return str((n or ZERO).quantize(Decimal('0.01')))

def cambio(actual, anterior):
    return round(float((actual-anterior)/anterior*100), 1) if anterior > 0 else None

def analizar(inicio, fin):
    hoy = timezone.localdate()
    dias = (fin-inicio).days + 1
    anterior_fin = inicio-timedelta(days=1) if inicio.toordinal() > 1 else None
    anterior_inicio = anterior_fin-timedelta(days=dias-1) if anterior_fin and anterior_fin.toordinal() >= dias else None
    actual = calcular_utilidad_neta(inicio, fin)
    previo = calcular_utilidad_neta(anterior_inicio, anterior_fin) if anterior_inicio else None
    cobros, gastos, neto = (actual[k] for k in ('ingresos_brutos','egresos_totales','utilidad_neta'))
    qs = Transaccion.objects.filter(fecha_emision__range=(inicio,fin))
    movimientos = qs.count()
    prev_count = Transaccion.objects.filter(fecha_emision__range=(anterior_inicio, anterior_fin)).count() if previo else 0
    comparacion = {k: cambio(actual[k],previo[k]) if prev_count and movimientos else None for k in actual if k != 'margen_porcentaje'}
    margen = round(float(neto/cobros*100),2) if cobros > 0 else None
    alertas = []
    def alerta(nivel,titulo,detalle,accion,destino):
        alertas.append(dict(nivel=nivel,titulo=titulo,detalle=detalle,accion=accion,destino=destino))
    if not movimientos:
        diagnostico = 'Información insuficiente'; explicacion = 'No hay movimientos registrados en este período. Revisa el registro antes de sacar conclusiones.'
    elif neto < 0:
        diagnostico = 'Déficit de flujo registrado'; explicacion = 'Los egresos registrados superan los cobros. Revisa disponibilidad de caja, compromisos y cobros pendientes; este indicador no es el saldo bancario.'
        alerta('alta','Flujo negativo',f'El déficit registrado es de USD {dinero(-neto)}.','Revisar cobros y egresos.','/transacciones')
    elif neto == 0:
        diagnostico = 'Flujo sin excedente'; explicacion = 'Los cobros y egresos registrados se compensan. No hay excedente registrado para absorber gastos adicionales.'
    else:
        diagnostico = 'Flujo registrado positivo'; explicacion = 'Los cobros registrados superan los egresos. Es una señal favorable del período, pero no demuestra utilidad contable ni solvencia.'
    if comparacion['egresos_totales'] is not None and comparacion['egresos_totales'] >= 15:
        alerta('media','Aumento de egresos',f'Los egresos aumentaron {comparacion["egresos_totales"]}% frente al período anterior (umbral 15%).','Comparar categorías con el período anterior y distinguir compras extraordinarias de gastos recurrentes.','/transacciones')
    if comparacion['ingresos_brutos'] is not None and comparacion['ingresos_brutos'] <= -15:
        alerta('media','Descenso de cobros',f'Los cobros disminuyeron {abs(comparacion["ingresos_brutos"])}% (umbral 15%).','Revisar los cobros registrados, los pedidos y los pagos pendientes de confirmar.','/transacciones')
    ci, ce = comparacion['ingresos_brutos'], comparacion['egresos_totales']
    if ci is not None and ce is not None and movimientos:
        if ci > ce and ci > 0:
            explicacion += ' Los cobros crecieron más que los egresos respecto al intervalo anterior de igual duración.'
        elif ce > ci and ce > 0:
            if neto > 0:
                diagnostico = 'Flujo positivo, con presión de egresos'
            explicacion += ' Los egresos aumentaron proporcionalmente más que los cobros; distingue compras extraordinarias de gastos recurrentes y verifica que todos los costos estén registrados.'
    ingresos = qs.filter(tipo=TipoMovimiento.INGRESO)
    clientes = list(ingresos.annotate(cid=Coalesce('cliente_id','orden__cliente_id')).values('cid').annotate(total=Sum('monto_flujo_caja')).order_by('-total','cid'))
    nombres = dict(Cliente.objects.filter(pk__in=[r['cid'] for r in clientes if r['cid']]).values_list('pk','razon_social'))
    top, participaciones_validas, concentracion, concentracion_cinco = resumir_clientes(clientes, nombres, cobros)
    if concentracion is not None and concentracion>=35:
        alerta('media','Concentración de cobros',f'El mayor cliente identificado representa {concentracion}% de los cobros netos registrados (umbral 35%).','Revisar la continuidad de los principales clientes y diversificar la cartera.','/clientes')
    activos=Orden.objects.exclude(estado__in=[EstadoOrden.ENTREGADO,EstadoOrden.CANCELADO,EstadoOrden.COTIZADO])
    vencidas=activos.filter(fecha_compromiso__lt=hoy).count()
    pendientes=activos.filter(estado=EstadoOrden.PENDIENTE_PAGO).count()
    stock=MateriaPrima.objects.filter(activo=True,stock_actual__lte=F('stock_minimo')).count()
    if vencidas: alerta('media','Entregas vencidas',f'{vencidas} órdenes activas superaron su fecha de compromiso al día de hoy.','Priorizar los pedidos vencidos, confirmar nuevos plazos y revisar la carga de cada etapa.','/kanban')
    if pendientes: alerta('info','Pedidos pendientes de pago',f'{pendientes} órdenes esperan confirmación de pago al día de hoy; no equivale a una deuda conciliada.','Verificar la confirmación del pago con Finanzas antes de continuar el pedido.','/ordenes')
    if stock: alerta('media','Inventario bajo',f'{stock} insumos están en o por debajo del mínimo al día de hoy.','Confirmar existencias, demanda de pedidos activos y plazo de reposición.','/inventario')
    cohort=Orden.objects.filter(creado_en__date__range=(inicio,fin))
    cantidad=cohort.count(); convertidas=cohort.exclude(estado__in=[EstadoOrden.COTIZADO,EstadoOrden.CANCELADO]).count()
    entregadas=HistorialEstadoOrden.objects.filter(estado_nuevo=EstadoOrden.ENTREGADO,orden__estado=EstadoOrden.ENTREGADO,timestamp__date__range=(inicio,fin)).values('orden_id').annotate(ultima=Max('timestamp')).order_by('orden_id')
    # Fecha de la última entrega del período, sin contar dos veces una orden corregida.
    compromisos=dict(Orden.objects.filter(pk__in=[r['orden_id'] for r in entregadas]).values_list('pk','fecha_compromiso'))
    evaluables=[r for r in entregadas if compromisos.get(r['orden_id'])]
    a_tiempo=sum(timezone.localtime(r['ultima']).date()<=compromisos[r['orden_id']] for r in evaluables)
    cumplimiento = round(100*a_tiempo/len(evaluables),1) if evaluables else None
    # Umbral de gestión orientativo, no norma sectorial; evitar alerta por muestra mínima.
    if len(evaluables)>=5 and 100*a_tiempo < 80*len(evaluables):
        alerta('alta' if 100*a_tiempo < 60*len(evaluables) else 'media', 'Cumplimiento de entregas bajo',
               f'{len(evaluables)-a_tiempo} de {len(evaluables)} entregas evaluables fuera de plazo ({cumplimiento}% a tiempo; objetivo orientativo 80%).',
               'Revisar fechas comprometidas, capacidad y etapas de los trabajos retrasados.', '/ordenes')
    nuevos=Cliente.objects.filter(creado_en__date__range=(inicio,fin)).count()
    recurrentes=Orden.objects.filter(creado_en__date__range=(inicio,fin),cliente__ordenes__creado_en__date__lt=inicio).values('cliente_id').distinct().count()
    nuevos_prev = Cliente.objects.filter(creado_en__date__range=(anterior_inicio,anterior_fin)).count() if anterior_inicio else None
    recurrentes_prev = Orden.objects.filter(creado_en__date__range=(anterior_inicio,anterior_fin),cliente__ordenes__creado_en__date__lt=anterior_inicio).values('cliente_id').distinct().count() if anterior_inicio else None
    categorias = list(egresos_por_categoria(inicio,fin))
    trabajos = resultados_trabajos(inicio, fin)
    resumen_trabajos = resumir_trabajos(trabajos)
    if resumen_trabajos['negativa']:
        alerta('media', 'Trabajos con diferencia negativa',
               f"{resumen_trabajos['negativa']} trabajos con materiales registrados presentan cobros inferiores a esos costos en el período.",
               'Revisar pagos, desfases de fechas y costos; no implica pérdida contable.', 'trabajos')
    if resumen_trabajos['sin_consumo']:
        alerta('info', 'Trabajos sin consumo registrado',
               f"{resumen_trabajos['sin_consumo']} trabajos no tienen consumos en el intervalo; pueden ser servicios o consumos de otro período.",
               'Comprobar el registro de costos cuando corresponda.', 'trabajos')
    alertas.sort(key=lambda r: {'alta': 0, 'media': 1, 'info': 2}[r['nivel']])
    return dict(movimientos=movimientos,diagnostico=diagnostico,explicacion=explicacion,comparacion=comparacion,margen=margen,
        anterior=dict(inicio=anterior_inicio,fin=anterior_fin,movimientos=prev_count) if previo else None,
        categorias=agrupar_categorias(categorias), categorias_participaciones=gastos>0 and all(r['total_flujo']>=0 for r in categorias) and sum((r['total_flujo'] for r in categorias),ZERO)==gastos,
        clientes=top,clientes_participaciones=participaciones_validas,concentracion=concentracion,concentracion_cinco=concentracion_cinco,nuevos=nuevos,recurrentes=recurrentes,nuevos_prev=nuevos_prev,recurrentes_prev=recurrentes_prev,
        operaciones=dict(vencidas=vencidas,pendientes=pendientes,stock=stock,cohorte=cantidad,convertidas=convertidas,canceladas=cohort.filter(estado=EstadoOrden.CANCELADO).count(),entregadas=len(entregadas),evaluables=len(evaluables),a_tiempo=a_tiempo),
        trabajos=[r for r in trabajos if r['grupo']=='negativa'][:5],total_trabajos=len(trabajos),resumen_trabajos=resumen_trabajos,alertas=alertas,proyeccion=None, tendencia=tendencia_reciente(fin,hoy))


def resumir_clientes(rows, nombres, cobros):
    # Participaciones solo cuando son proporciones válidas del total neto.
    identificados = sorted((r for r in rows if r['cid'] is not None), key=lambda r:(-r['total'],r['cid']))
    top = [dict(id=r['cid'],nombre=nombres[r['cid']],total=dinero(r['total']),grupo='cliente') for r in identificados[:5]]
    if len(identificados)>5:
        top.append(dict(id=None,nombre='Otros clientes',total=dinero(sum((r['total'] for r in identificados[5:]),ZERO)),grupo='otros'))
    sin = [r for r in rows if r['cid'] is None]
    if sin:
        top.append(dict(id=None,nombre='Sin cliente asociado',total=dinero(sum((r['total'] for r in sin),ZERO)),grupo='sin_cliente'))
    validas = cobros>0 and all(r['total']>=0 for r in rows) and sum((r['total'] for r in rows),ZERO)==cobros
    mayor = round(float(identificados[0]['total']/cobros*100),1) if validas and identificados else None
    cinco = round(float(sum((r['total'] for r in identificados[:5]),ZERO)/cobros*100),1) if validas and identificados else None
    return top, validas, mayor, cinco


def agrupar_categorias(rows):
    # Priorizar por magnitud, conservar el total firmado (incluye contra-asientos).
    rows = sorted(rows, key=lambda r: (-abs(r['total_flujo']), r['categoria__codigo']))
    result = [dict(nombre=r['categoria__nombre'], total=dinero(r['total_flujo'])) for r in rows[:5]]
    if len(rows) > 5:
        result.append(dict(nombre='Otras categorías', total=dinero(sum((r['total_flujo'] for r in rows[5:]), ZERO))))
    return result


def resultados_trabajos(inicio, fin):
    # Dos agregaciones independientes: evita multiplicar cobros por consumos.
    fields = ('orden_id','orden__numero_orden','orden__cliente__razon_social')
    cobros = (Transaccion.objects.filter(tipo=TipoMovimiento.INGRESO, orden_id__isnull=False,
                fecha_emision__range=(inicio,fin)).order_by().values(*fields).annotate(total=Sum('monto_flujo_caja')))
    consumos = (ConsumoMateriaPrima.objects.filter(registrado_en__date__range=(inicio,fin))
                .order_by().values(*fields).annotate(total=Sum('costo_total')))
    rows = {}
    for fuente, campo in ((cobros,'cobros'),(consumos,'materiales')):
        for r in fuente:
            t = rows.setdefault(r['orden_id'], dict(id=r['orden_id'],numero=r['orden__numero_orden'],
                 cliente=r['orden__cliente__razon_social'],cobros=ZERO,materiales=ZERO,consumo_registrado=False))
            t[campo] = r['total'] or ZERO
            if campo == 'materiales': t['consumo_registrado'] = True
    for t in rows.values():
        d = t['cobros']-t['materiales']
        t['grupo'] = 'sin_consumo' if not t['consumo_registrado'] else 'positiva' if d>0 else 'negativa' if d<0 else 'neutra'
        t.update(cobros=dinero(t['cobros']),materiales=dinero(t['materiales']),diferencia=dinero(d))
    return sorted(rows.values(),key=lambda r:(Decimal(r['diferencia']),r['id']))


def resumir_trabajos(rows):
    counts = Counter(r['grupo'] for r in rows)
    cobros = sum((Decimal(r['cobros']) for r in rows), ZERO)
    materiales = sum((Decimal(r['materiales']) for r in rows), ZERO)
    return dict(total=len(rows),cobros=dinero(cobros),materiales=dinero(materiales),diferencia=dinero(cobros-materiales),
                **{g:counts[g] for g in ('positiva','negativa','neutra','sin_consumo')})


def pagina_trabajos(rows, grupo, search, ordering, page, size):
    if grupo: rows = [r for r in rows if r['grupo']==grupo]
    if search:
        term = search.casefold()
        rows = [r for r in rows if term in r['numero'].casefold() or term in r['cliente'].casefold()]
    field = ordering.lstrip('-') or 'diferencia'
    def value(r):
        return Decimal(r[field]) if field in ('cobros','materiales','diferencia') else r[field].casefold()
    # Desempate determinista; el ordenamiento precede al corte de página.
    rows = sorted(rows,key=lambda r:r['id'])
    rows.sort(key=value,reverse=ordering.startswith('-'))
    count = len(rows)
    pages = max(1,(count+size-1)//size)
    page = min(page,pages)
    return dict(count=count,page=page,pages=pages,results=rows[(page-1)*size:page*size])


def tendencia_reciente(fin,hoy):
    corte = min(fin,hoy)
    cursor = corte.replace(day=1)
    meses = []
    for _ in range(6):
        cierre = cursor.replace(day=monthrange(cursor.year,cursor.month)[1])
        hasta = min(cierre,corte)
        tiene = Transaccion.objects.filter(fecha_emision__range=(cursor,hasta)).exists()
        r = calcular_utilidad_neta(cursor,hasta) if tiene else None
        meses.insert(0,dict(mes=cursor.isoformat(),hasta=hasta.isoformat(),parcial=hasta<cierre,
                            neto=dinero(r['utilidad_neta']) if r else None,
                            cobros=dinero(r['ingresos_brutos']) if r else None,
                            egresos=dinero(r['egresos_totales']) if r else None))
        if cursor.toordinal()==1: break
        cursor=(cursor-timedelta(days=1)).replace(day=1)
    return meses
