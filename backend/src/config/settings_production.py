"""Fail-closed settings for the single-origin HTTPS A3 deployment.

Load these with DJANGO_SETTINGS_MODULE=config.settings_production. The service
manager supplies environment variables; a developer's backend/.env is not read.
Nginx terminates TLS and sets the uWSGI HTTPS parameter on a private Unix socket.
"""

import ipaddress
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

from .settings import *  # noqa: F401,F403


def required(name):
    value = os.environ.get(name, "")
    if not value.strip():
        raise ImproperlyConfigured(f"{name} must be set for production.")
    return value


def absolute_directory(name):
    directory = Path(required(name))
    if not directory.is_absolute():
        raise ImproperlyConfigured(f"{name} must be an absolute path.")
    return directory


def valid_host(value):
    if value in {"localhost", "*"} or value.startswith("."):
        return False
    try:
        return not ipaddress.ip_address(value.strip("[]")).is_loopback
    except ValueError:
        return bool(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", value))


if os.getenv("DJANGO_DEBUG", "false").lower() != "false":
    raise ImproperlyConfigured("DJANGO_DEBUG must be false in production.")
DEBUG = False
SECRET_KEY = required("DJANGO_SECRET_KEY")
if (
    len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.startswith(("django-insecure-", "dev-only-", "replace-me"))
):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be a strong, independent production secret.")

MFA_ENCRYPTION_KEY = required("MFA_ENCRYPTION_KEY")
try:
    Fernet(MFA_ENCRYPTION_KEY.encode("ascii"))
except (ValueError, TypeError, UnicodeError) as exc:
    raise ImproperlyConfigured("MFA_ENCRYPTION_KEY must be a valid Fernet key.") from exc

ALLOWED_HOSTS = [host.strip() for host in required("DJANGO_ALLOWED_HOSTS").split(",")]
if not all(valid_host(host) for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must list exact public hostnames or IP addresses.")

CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in required("CSRF_TRUSTED_ORIGINS").split(",")]
for origin in CSRF_TRUSTED_ORIGINS:
    try:
        parsed = urlsplit(origin)
        port = parsed.port
    except ValueError as exc:
        raise ImproperlyConfigured("CSRF_TRUSTED_ORIGINS contains an invalid origin.") from exc
    if (
        parsed.scheme != "https"
        or parsed.hostname not in [host.strip("[]").lower() for host in ALLOWED_HOSTS]
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path
        or parsed.query
        or parsed.fragment
        or port not in (None, 443)
    ):
        raise ImproperlyConfigured("CSRF_TRUSTED_ORIGINS must contain HTTPS origins matching ALLOWED_HOSTS.")

# The supported deployment serves React and /api/v1 on the same origin.
# Leave cross-origin credentialed access closed, even if development .env values
# were accidentally copied into the service environment.
if os.getenv("CORS_ALLOWED_ORIGINS", "").strip():
    raise ImproperlyConfigured("CORS_ALLOWED_ORIGINS must be empty for the same-origin deployment.")
CORS_ALLOWED_ORIGINS = []
CORS_ALLOW_ALL_ORIGINS = False

if os.getenv("DATABASE_URL", "").strip():
    raise ImproperlyConfigured("Use explicit POSTGRES_* variables, not DATABASE_URL, in production.")
database_user = required("POSTGRES_USER")
if database_user.lower() in {"postgres", "root", "admin", "rdsadmin", "system"}:
    raise ImproperlyConfigured("POSTGRES_USER must be a dedicated application or migration role.")
database_host = required("POSTGRES_HOST")
local_database = database_host in {"localhost", "127.0.0.1", "::1"} or database_host.startswith("/")
sslmode = os.getenv("POSTGRES_SSLMODE", "disable" if local_database else "verify-full")
if sslmode not in {"disable", "require", "verify-ca", "verify-full"} or (not local_database and sslmode != "verify-full"):
    raise ImproperlyConfigured("Remote PostgreSQL connections require POSTGRES_SSLMODE=verify-full.")
database_options = {"sslmode": sslmode, "connect_timeout": 5}
if sslmode in {"verify-ca", "verify-full"}:
    database_options["sslrootcert"] = str(absolute_directory("POSTGRES_SSLROOTCERT"))
try:
    database_port = int(os.getenv("POSTGRES_PORT", "5432"))
except ValueError as exc:
    raise ImproperlyConfigured("POSTGRES_PORT must be a valid port number.") from exc
if not 1 <= database_port <= 65535:
    raise ImproperlyConfigured("POSTGRES_PORT must be a valid port number.")
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": required("POSTGRES_DB"),
    "USER": database_user,
    "PASSWORD": required("POSTGRES_PASSWORD"),
    "HOST": database_host,
    "PORT": str(database_port),
    "CONN_MAX_AGE": 60,
    "CONN_HEALTH_CHECKS": True,
    "OPTIONS": database_options,
}}
# SQL privileges are provisioned and verified by the deployment scripts. The
# role-name checks above cannot establish whether a role owns tables or has DDL.

STATIC_URL = "/static/"
STATIC_ROOT = absolute_directory("DJANGO_STATIC_ROOT")
MEDIA_ROOT = absolute_directory("DJANGO_MEDIA_ROOT")
if (
    STATIC_ROOT.resolve() == MEDIA_ROOT.resolve()
    or STATIC_ROOT.resolve() in MEDIA_ROOT.resolve().parents
    or MEDIA_ROOT.resolve() in STATIC_ROOT.resolve().parents
):
    raise ImproperlyConfigured("Static and uploaded media directories must be separate, non-nested paths.")
MEDIA_URL = "/media/"

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = True
# Nginx sets the actual WSGI scheme via its trusted HTTPS uWSGI parameter.
# Do not trust an arbitrary X-Forwarded-Proto HTTP header supplied by a client.
SECURE_PROXY_SSL_HEADER = None
SECURE_HSTS_SECONDS = 300
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Send operational logs to journald via the service's stderr; do not log request
# bodies, secrets, session cookies or submitted passwords.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}
