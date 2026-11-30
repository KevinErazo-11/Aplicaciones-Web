# ==============================================================================
# MD Marketing & Diseño — settings/development.py
# Sobreescribe settings/base.py para el entorno de desarrollo local.
# Activar con: DJANGO_SETTINGS_MODULE=settings.development
# ==============================================================================

from .base import *  # noqa: F401, F403

# ── Modo debug activado ────────────────────────────────────────────────────────
DEBUG = True

# En desarrollo, aceptar cualquier host
ALLOWED_HOSTS = [*ALLOWED_HOSTS, "web"]

# ── CORS: permitir el servidor de desarrollo de React ─────────────────────────
CORS_ALLOW_ALL_ORIGINS = False

# ── Base de datos local (puede ser SQLite para pruebas rápidas) ───────────────
# Para mantener PostgreSQL en desarrollo, usar docker-compose.
# Descomentar las siguientes líneas para usar SQLite sin Docker:
#
# DATABASES = {
#     "default": {
#         "ENGINE": "django.db.backends.sqlite3",
#         "NAME": BASE_DIR / "db.sqlite3",
#     }
# }

# ── Herramientas de debug adicionales ─────────────────────────────────────────
INSTALLED_APPS += [  # noqa: F405
    "django_extensions",
]

MIDDLEWARE += [  # noqa: F405
    "config.portal.CanonicalizarAdminLocal",
]

INTERNAL_IPS = ["127.0.0.1", "::1"]

# ── Email: mostrar en consola en vez de enviar ────────────────────────────────
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# ── Logging más detallado en desarrollo ───────────────────────────────────────
LOGGING["loggers"]["django.db.backends"]["level"] = "WARNING"
# Muestra cada query SQL ejecutada — útil para detectar N+1 queries

# ── DRF: habilitar Browsable API en desarrollo ────────────────────────────────
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] += [  # noqa: F405
    "rest_framework.renderers.BrowsableAPIRenderer",
]


