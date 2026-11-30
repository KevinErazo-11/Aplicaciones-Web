import pytest
from django.urls import reverse

@pytest.mark.django_db
def test_consola_recuentos_y_directorio(client, django_user_model):
    root = django_user_model.objects.create_superuser('root-consola', password='local-test')
    django_user_model.objects.create_user('activo-consola')
    django_user_model.objects.create_user('inactivo-consola', is_active=False)
    client.force_login(root)
    for route in ('admin:index', 'admin:auth_user_changelist'):
        response = client.get(reverse(route))
        assert response.status_code == 200
        assert response.context['md_user_counts'] == {'total': 3, 'activos': 2, 'inactivos': 1, 'administradores': 1}
        assert b'Navegaci' in response.content and b'md-metrics' in response.content
        assert not response.context['is_nav_sidebar_enabled']
    response = client.get(reverse('admin:auth_user_changelist'), {'q': 'activo-consola', 'is_active__exact': '0'})
    assert response.context['cl'].result_count == 1
    assert response.context['cl'].result_list[0].username == 'inactivo-consola'

@pytest.mark.django_db
def test_consola_enlaces_y_acceso(client, django_user_model):
    root = django_user_model.objects.create_superuser('root-secciones', password='local-test')
    client.force_login(root)
    for key in ('auditoria', 'seguridad', 'configuracion', 'registros', 'otros'):
        response = client.get(reverse('admin:index'), {'seccion': key})
        assert response.status_code == 200 and response.context['md_section_key'] == key
        assert b'md-table' in response.content
    assert b'/api/v1/finanzas/dataset-demo/' in response.content
    worker = django_user_model.objects.create_user('staff-consola', is_staff=True)
    client.force_login(worker)
    for url in (reverse('admin:index'), reverse('admin:auth_user_changelist')):
        assert client.get(url).status_code in (302, 403)
