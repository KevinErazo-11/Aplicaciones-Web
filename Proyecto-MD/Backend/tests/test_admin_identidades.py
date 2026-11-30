import pytest
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.urls import reverse


@pytest.fixture
def roles_admin(admin_client):
    call_command('setup_roles')
    return admin_client


@pytest.mark.django_db
def test_matriz_roles_confirmacion_y_limites(roles_admin):
    grupo = Group.objects.get(name='Comercial')
    url = reverse('admin:auth_group_change', args=[grupo.pk])
    response = roles_admin.get(url)
    assert response.status_code == 200
    assert b'md-permission-matrix' in response.content
    assert b'Consultar: Clientes' in response.content
    previos = set(grupo.permissions.values_list('pk', flat=True))
    quitar = Permission.objects.get(content_type__app_label='crm', codename='delete_cliente').pk
    nuevos = previos - {quitar}
    datos = {'name': 'Finanzas', 'permissions': list(nuevos), '_save': '1'}
    assert roles_admin.post(url, datos).status_code == 200
    assert set(grupo.permissions.values_list('pk', flat=True)) == previos
    financiero = Permission.objects.get(content_type__app_label='crm', codename='view_transaccion').pk
    assert roles_admin.post(url, {**datos, 'permissions': list(nuevos | {financiero}), 'confirmar': 'on'}).status_code == 200
    assert set(grupo.permissions.values_list('pk', flat=True)) == previos
    assert roles_admin.post(url, {**datos, 'confirmar': 'on'}).status_code == 302
    grupo.refresh_from_db()
    assert grupo.name == 'Comercial'
    assert set(grupo.permissions.values_list('pk', flat=True)) == nuevos


@pytest.mark.django_db
def test_permisos_heredados_no_desaparecen(roles_admin):
    grupo = Group.objects.get(name='Comercial')
    extra = Permission.objects.get(content_type__app_label='auth', codename='view_group')
    grupo.permissions.add(extra)
    url = reverse('admin:auth_group_change', args=[grupo.pk])
    assert b'Permisos heredados conservados' in roles_admin.get(url).content
    ids = set(grupo.permissions.values_list('pk', flat=True))
    response = roles_admin.post(url, {'name': grupo.name, 'permissions': list(ids - {extra.pk}), 'confirmar': 'on', '_save': '1'})
    assert response.status_code == 200
    assert grupo.permissions.filter(pk=extra.pk).exists()


@pytest.mark.django_db
def test_alta_y_cambio_de_acceso(roles_admin, django_user_model):
    rol = Group.objects.get(name='Comercial')
    alta = reverse('admin:auth_user_add')
    assert roles_admin.get(alta).status_code == 200
    response = roles_admin.post(alta, {'username': 'trabajador-prueba', 'first_name': 'Prueba', 'last_name': 'Local',
        'email': 'prueba@example.com', 'groups': [rol.pk], 'usable_password': 'true',
        'password1': 'Prueba-local-9876!', 'password2': 'Prueba-local-9876!', 'is_superuser': 'on', 'is_staff': 'on', '_save': '1'})
    assert response.status_code == 302, response.context['adminform'].form.errors if response.status_code == 200 else response.status_code
    user = django_user_model.objects.get(username='trabajador-prueba')
    assert not user.is_superuser and not user.is_staff and user.groups.filter(pk=rol.pk).exists()
    url = reverse('admin:auth_user_change', args=[user.pk])
    datos = {'username': user.username, 'first_name': user.first_name, 'last_name': user.last_name,
             'email': user.email, 'groups': [rol.pk], '_save': '1'}
    assert roles_admin.post(url, datos).status_code == 200
    user.refresh_from_db()
    assert user.is_active
    assert roles_admin.post(url, {**datos, 'confirmar': 'on'}).status_code == 302
    user.refresh_from_db()
    assert not user.is_active


@pytest.mark.django_db
def test_cuentas_internas_y_superusuario_protegidos(roles_admin, django_user_model, admin_user):
    interno = django_user_model.objects.create_user('md-simulacion-v2', is_active=False)
    url = reverse('admin:auth_user_change', args=[interno.pk])
    assert roles_admin.get(url).status_code == 200
    assert roles_admin.post(url, {'username': interno.username, 'is_active': 'on'}).status_code == 403
    assert roles_admin.get(reverse('admin:auth_user_password_change', args=[interno.pk])).status_code == 403
    interno.refresh_from_db()
    assert not interno.is_active
    custom = Group.objects.create(name='Grupo antiguo')
    assert roles_admin.get(reverse('admin:auth_group_change', args=[custom.pk])).status_code == 200
    assert roles_admin.post(reverse('admin:auth_group_change', args=[custom.pk]), {'name': 'Finanzas'}).status_code == 403
    assert roles_admin.get(reverse('admin:auth_group_add')).status_code == 403
    response = roles_admin.get(reverse('admin:auth_user_change', args=[admin_user.pk]))
    assert response.status_code == 200
    assert 'is_active' not in response.context['adminform'].form.fields
    assert 'is_superuser' not in response.context['adminform'].form.fields
