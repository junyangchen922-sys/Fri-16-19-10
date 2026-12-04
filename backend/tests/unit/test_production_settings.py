"""Production startup and HTTP boundary checks; never connect to a database."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


BACKEND_ROOT = Path(__file__).resolve().parents[2]
TEST_SECRET = "a3-test-only-strong-secret-" + "0123456789abcdef" * 4
TEST_FERNET_KEY = "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY="


@pytest.fixture
def production_env(tmp_path):
    # Start an independent process so the test runner's already-imported
    # settings and the developer's backend/.env cannot make this test pass.
    env = {
        key: value for key, value in os.environ.items()
        if not key.startswith(("DJANGO_", "POSTGRES_", "CORS_", "CSRF_", "MFA_"))
        and key not in {"DATABASE_URL", "PYTHONPATH"}
    }
    env.update({
        "PYTHONPATH": str(BACKEND_ROOT / "src"),
        "DJANGO_SETTINGS_MODULE": "config.settings_production",
        "DJANGO_DEBUG": "false",
        "DJANGO_SECRET_KEY": TEST_SECRET,
        "MFA_ENCRYPTION_KEY": TEST_FERNET_KEY,
        "DJANGO_ALLOWED_HOSTS": "market.example.test",
        "CSRF_TRUSTED_ORIGINS": "https://market.example.test",
        "POSTGRES_DB": "secondstory_test_configuration_only",
        "POSTGRES_USER": "secondstory_app",
        "POSTGRES_PASSWORD": "test-value-no-database-is-contacted",
        "POSTGRES_HOST": "127.0.0.1",
        "DJANGO_STATIC_ROOT": str(tmp_path / "static"),
        "DJANGO_MEDIA_ROOT": str(tmp_path / "media"),
    })
    return env


def run_configuration(env, statement="print('configured')"):
    return subprocess.run(
        [sys.executable, "-c", "import django; django.setup(); " + statement],
        env=env,
        cwd=BACKEND_ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


@pytest.mark.parametrize("missing", [
    "DJANGO_SECRET_KEY", "MFA_ENCRYPTION_KEY", "DJANGO_ALLOWED_HOSTS",
    "CSRF_TRUSTED_ORIGINS", "POSTGRES_USER", "POSTGRES_PASSWORD",
    "POSTGRES_DB", "POSTGRES_HOST", "DJANGO_STATIC_ROOT", "DJANGO_MEDIA_ROOT",
])
def test_missing_production_configuration_cannot_fall_back_to_developer_env(production_env, missing):
    del production_env[missing]
    result = run_configuration(production_env)
    assert result.returncode != 0
    assert f"{missing} must be set" in result.stderr


@pytest.mark.parametrize(("name", "value", "message"), [
    ("DJANGO_DEBUG", "true", "DJANGO_DEBUG must be false"),
    ("DJANGO_SECRET_KEY", "dev-only-change-me", "strong, independent production secret"),
    ("MFA_ENCRYPTION_KEY", "not-a-fernet-key", "valid Fernet key"),
    ("DJANGO_ALLOWED_HOSTS", "*", "exact public hostnames"),
    ("DJANGO_ALLOWED_HOSTS", ".example.test", "exact public hostnames"),
    ("DJANGO_ALLOWED_HOSTS", "127.0.0.1", "exact public hostnames"),
    ("CSRF_TRUSTED_ORIGINS", "http://market.example.test", "HTTPS origins matching ALLOWED_HOSTS"),
    ("CSRF_TRUSTED_ORIGINS", "https://unrelated.example.test", "HTTPS origins matching ALLOWED_HOSTS"),
    ("CSRF_TRUSTED_ORIGINS", "https://market.example.test/path", "HTTPS origins matching ALLOWED_HOSTS"),
    ("CORS_ALLOWED_ORIGINS", "http://localhost:5173", "CORS_ALLOWED_ORIGINS must be empty"),
    ("POSTGRES_USER", "postgres", "dedicated application or migration role"),
    ("DATABASE_URL", "postgres://ignored.invalid/db", "not DATABASE_URL"),
    ("POSTGRES_PORT", "not-a-number", "valid port number"),
    ("DJANGO_STATIC_ROOT", "relative/static", "absolute path"),
])
def test_unsafe_production_configuration_is_rejected(production_env, name, value, message):
    production_env[name] = value
    result = run_configuration(production_env)
    assert result.returncode != 0
    assert message in result.stderr


def test_uploads_cannot_share_or_nest_under_static_directory(production_env):
    production_env["DJANGO_MEDIA_ROOT"] = str(Path(production_env["DJANGO_STATIC_ROOT"]) / "uploads")
    result = run_configuration(production_env)
    assert result.returncode != 0
    assert "separate, non-nested paths" in result.stderr


def test_remote_postgres_requires_verified_tls(production_env):
    production_env.update(POSTGRES_HOST="db.example.test", POSTGRES_SSLMODE="disable")
    result = run_configuration(production_env)
    assert result.returncode != 0
    assert "require POSTGRES_SSLMODE=verify-full" in result.stderr


def test_remote_postgres_cannot_omit_ca_file(production_env):
    production_env["POSTGRES_HOST"] = "db.example.test"
    result = run_configuration(production_env)
    assert result.returncode != 0
    assert "POSTGRES_SSLROOTCERT must be set" in result.stderr


def test_https_csrf_endpoint_has_secure_cookie_and_security_headers(production_env):
    result = run_configuration(production_env, """
from django.test import Client
import json
response = Client().get('/api/v1/auth/csrf', secure=True, HTTP_HOST='market.example.test')
print(json.dumps({
    'status': response.status_code,
    'token': bool(response.json().get('csrfToken')),
    'secure_cookie': bool(response.cookies['csrftoken']['secure']),
    'hsts': response.headers.get('Strict-Transport-Security'),
    'nosniff': response.headers.get('X-Content-Type-Options'),
    'frame_options': response.headers.get('X-Frame-Options'),
}))
""")
    assert result.returncode == 0, result.stderr
    data = json.loads(result.stdout)
    assert data["status"] == 200
    assert data["token"] and data["secure_cookie"]
    assert data["hsts"].startswith("max-age=300")
    assert data["nosniff"] == "nosniff"
    assert data["frame_options"] == "DENY"


def test_client_cannot_spoof_https_with_forwarded_proto_header(production_env):
    result = run_configuration(production_env, """
from django.test import Client
import json
response = Client().get('/api/v1/auth/csrf', HTTP_HOST='market.example.test', HTTP_X_FORWARDED_PROTO='https')
print(json.dumps({'status': response.status_code, 'location': response.headers.get('Location')}))
""")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "status": 301,
        "location": "https://market.example.test/api/v1/auth/csrf",
    }


def test_untrusted_host_is_rejected_in_production(production_env):
    result = run_configuration(production_env, """
from django.test import Client
response = Client().get('/api/v1/auth/csrf', secure=True, HTTP_HOST='attacker.example.test')
print(response.status_code)
""")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "400"


def test_production_rejects_cross_origin_login_before_database_access(production_env):
    result = run_configuration(production_env, """
from django.test import Client
client = Client(enforce_csrf_checks=True)
response = client.get('/api/v1/auth/csrf', secure=True, HTTP_HOST='market.example.test')
response = client.post('/api/v1/auth/login', {}, secure=True,
    HTTP_HOST='market.example.test', HTTP_ORIGIN='https://attacker.example.test',
    HTTP_X_CSRFTOKEN=response.json()['csrfToken'])
print(response.status_code)
""")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "403"
