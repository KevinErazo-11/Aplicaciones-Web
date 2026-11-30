import pytest
from django.contrib.auth.models import Group, User
from django.contrib.admin.sites import site


@pytest.mark.django_db
def test_inicio_admin_profesional_visible_para_superusuario(client, django_user_model):
    user = django_user_model.objects.create_superuser("admin-ui", password="prueba-local")
    client.force_login(user)
    response = client.get("/admin/")
    assert response.status_code == 200
    assert b"Configuraci" in response.content
    assert b"Datos de muestra" in response.content
    assert b"/api/v1/finanzas/dataset-demo/" in response.content


@pytest.mark.django_db
def test_bloqueo_de_borrado_directo_en_usuarios_y_grupos(admin_client):
    assert site._registry[User].has_delete_permission(None) is False
    assert site._registry[Group].has_delete_permission(None) is False
