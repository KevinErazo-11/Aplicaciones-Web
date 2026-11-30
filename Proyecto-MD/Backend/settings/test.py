import os

os.environ.setdefault("DJANGO_SECRET_KEY", "django-insecure-only-for-local-automated-tests")
os.environ.setdefault("POSTGRES_DB", "md_test")
os.environ.setdefault("POSTGRES_USER", "md_test")
os.environ.setdefault("POSTGRES_PASSWORD", "only-for-local-automated-tests")

from .base import *  # noqa: F401, F403, E402

if not os.environ.get("MD_TEST_POSTGRES"):
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]


# Archivos estaticos sin manifiesto durante las pruebas.
STORAGES = {
    **STORAGES,
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
