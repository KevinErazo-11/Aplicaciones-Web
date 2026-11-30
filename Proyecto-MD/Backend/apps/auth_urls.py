from django.contrib.auth import authenticate, login, logout
from config.portal import puede_administrar
from apps.crm.permissions import acceso_financiero
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.urls import path
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView


def user_data(user):
    finanzas = acceso_financiero(user)
    return {
        "id": user.pk,
        "username": user.username,
        "puede_administrar": puede_administrar(user),
        "grupos": sorted(user.groups.values_list("name", flat=True)),
        "permissions": sorted(p for p in user.get_all_permissions() if p.startswith("crm.") and (finanzas or not p.endswith(("_transaccion", "_categoriafinanciera", "_facturaxml")))),
    }


@never_cache
@api_view(["GET"])
def profile(request):
    return Response(user_data(request.user))


@never_cache
def csrf_token(request):
    get_token(request)
    return JsonResponse({"detail": "Cookie CSRF emitida."})


class LoginRateThrottle(ScopedRateThrottle):
    def allow_request(self, request, view):
        view.throttle_scope = "login"
        return super().allow_request(request, view)


@never_cache
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginRateThrottle])
@csrf_protect
def session_login(request):
    username, password = request.data.get("username"), request.data.get("password")
    if not isinstance(username, str) or not isinstance(password, str):
        return Response({"detail": "Indica usuario y contraseña."}, status=400)
    acceso = request.data.get("acceso", "trabajo")
    if acceso not in ("trabajo", "administracion"):
        return Response({"detail": "Selecciona un tipo de acceso válido."}, status=400)
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response({"detail": "Usuario o contraseña incorrectos."}, status=401)
    if acceso == "administracion" and not puede_administrar(user):
        return Response({"detail": "Tu cuenta está habilitada para el portal de trabajo."}, status=403)
    login(request, user)
    return Response(user_data(user))


@never_cache
@api_view(["POST"])
@permission_classes([AllowAny])
@csrf_protect
def session_logout(request):
    logout(request)
    return Response(status=204)


urlpatterns = [
    path("me/", profile, name="auth-profile"),
    path("csrf/", csrf_token, name="auth-csrf"),
    path("session/login/", session_login, name="session-login"),
    path("session/logout/", session_logout, name="session-logout"),
    path("token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("token/blacklist/", TokenBlacklistView.as_view(), name="token_blacklist"),
]
