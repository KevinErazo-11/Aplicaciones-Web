from rest_framework.permissions import DjangoModelPermissions


class ModelAccess(DjangoModelPermissions):
    perms_map = {**DjangoModelPermissions.perms_map,
                 "GET": ["%(app_label)s.view_%(model_name)s"],
                 "HEAD": ["%(app_label)s.view_%(model_name)s"]}

    def has_permission(self, request, view):
        permission = getattr(view, "action_permissions", {}).get(getattr(view, "action", None))
        if permission:
            return bool(request.user and request.user.is_authenticated and request.user.has_perm(permission))
        return super().has_permission(request, view)


def acceso_financiero(user):
    return bool(user and user.is_authenticated and user.is_active and (
        user.is_superuser or user.groups.filter(name="Finanzas").exists()))


class FinancialAccess(ModelAccess):
    """El grupo Gerencia y los permisos heredados no habilitan el libro mayor."""
    def has_permission(self, request, view):
        return acceso_financiero(request.user) and super().has_permission(request, view)
