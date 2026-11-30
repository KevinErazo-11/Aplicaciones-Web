import pytest
from django.contrib.auth.models import Permission
from rest_framework.test import APIClient

BASE = '/api/v1/finanzas/'
RUTAS = ['dashboard/', 'transacciones/', 'categorias/', 'reportes/utilidad/',
         'reportes/trabajos/', 'reportes/iva/', 'reportes/tendencia/', 'reportes/egresos/',
         'facturas-xml/', 'facturas-xml/?formato=csv', 'facturas-xml/1/original/', 'dataset-demo/']

@pytest.mark.django_db
@pytest.mark.parametrize('rol', ['Gerencia','Comercial','Producción','Inventario',None])
def test_rechaza_finanzas_incluso_con_permisos_heredados(client_for, rol):
    api = client_for(rol)
    user = api.handler._force_user
    user.user_permissions.add(*Permission.objects.filter(content_type__app_label='crm',codename__in=['view_transaccion','add_transaccion','view_categoriafinanciera']))
    for ruta in RUTAS:
        response = api.get(BASE+ruta)
        assert response.status_code == 403, ruta
        assert 'no-store' in response['Cache-Control']
    assert api.post(BASE+'transacciones/', {}, format='json').status_code == 403
    assert 'crm.view_transaccion' not in api.get('/api/v1/auth/me/').data['permissions']

@pytest.mark.django_db
def test_finanzas_y_superusuario(client_for, django_user_model):
    finanzas=client_for('Finanzas')
    admin=APIClient(); admin.force_authenticate(django_user_model.objects.create_superuser('admin-finanzas',password='prueba-local'))
    for api in (finanzas,admin):
        r=api.get(BASE+'dashboard/')
        assert r.status_code == 200, r.data
        assert r.data['analisis']['movimientos'] == 0
        assert r.data['analisis']['margen'] is None
        assert r.data['analisis']['proyeccion'] is None
        assert 'no-store' in r['Cache-Control']
        assert api.get(BASE+'facturas-xml/?formato=csv').status_code == 200
        detalle = api.get(BASE+'reportes/trabajos/')
        assert detalle.status_code == 200 and detalle.data['count'] == 0
        assert 'no-store' in detalle['Cache-Control']
    assert finanzas.get(BASE+'dataset-demo/').status_code == 403
    assert admin.get(BASE+'dataset-demo/').status_code == 400  # Sin datos SIM2.

@pytest.mark.django_db
def test_descarga_demo_solo_visible_en_admin(client, django_user_model):
    user=django_user_model.objects.create_superuser('admin-panel-demo',password='prueba-local')
    client.force_login(user)
    response=client.get('/admin/')
    assert response.status_code==200
    assert b'/api/v1/finanzas/dataset-demo/' in response.content
    user=django_user_model.objects.create_user('staff-panel-demo',password='prueba-local',is_staff=True)
    client.force_login(user)
    response=client.get('/admin/')
    assert response.status_code in (302,403)
    assert b'/api/v1/finanzas/dataset-demo/' not in response.content
