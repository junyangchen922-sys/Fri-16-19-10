"""Validate the deployment exercise against real Django APIs in an isolated DB.

From the repository root, with backend test dependencies installed:
  TEST_DATABASE_ENGINE=sqlite python -m pytest -c backend/pytest.ini \
      deploy/tests/test_exercise_django.py

This checks workflow compatibility, not Nginx, real TLS or cloud permissions.
The external ISBN provider is mocked here; exercise.py calls it on deployment.
"""
import json
from pathlib import Path
import sys

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APIClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import exercise
from verify import Reply
from accounts.models import User, UserProfile
from marketplace.models import Category


@pytest.mark.django_db
def test_business_exercise_matches_real_apis(monkeypatch, tmp_path):
    accounts = [{"username": f"probe_{i}", "password": "PrivateFixturePassword123!"} for i in range(5)]
    moderator = {"username": "probe_moderator", "password": "PrivateFixtureModerator123!"}
    for credential in accounts + [moderator]:
        user = User.objects.create_user(credential["username"], credential["username"] + "@example.invalid", credential["password"])
        UserProfile.objects.create(user=user, display_name=credential["username"])
    call_command("set_content_moderator", moderator["username"])
    Category.objects.create(category_name="Books")

    class LocalSession(exercise.Session):
        def __init__(self, base, timeout):
            super().__init__(base, timeout)
            self.local = APIClient(enforce_csrf_checks=True)

        def csrf_headers(self):
            return {"X-CSRFToken": self.local.cookies["csrftoken"].value, "Origin": self.base, "Referer": self.base + "/"}

        def request(self, path, *, method="GET", data=None, headers=None):
            if path.startswith("/media/"):
                image = tmp_path / path.removeprefix("/media/")
                return Reply(200, {"Content-Type": "image/png"}, image.read_bytes(), 1)
            headers = {"HTTP_" + key.upper().replace("-", "_"): value for key, value in (headers or {}).items()}
            response = self.local.generic(method, path, data=json.dumps(data) if data is not None else b"", content_type="application/json", secure=True, **headers)
            return Reply(response.status_code, response.headers, response.content, 1)

        def upload(self, filename, content, mime):
            headers = {"HTTP_" + key.upper().replace("-", "_"): value for key, value in self.csrf_headers().items()}
            response = self.local.post("/api/v1/uploads", {"file": SimpleUploadedFile(filename, content, mime)}, format="multipart", secure=True, **headers)
            return Reply(response.status_code, response.headers, response.content, 1)

    monkeypatch.setattr(exercise, "Session", LocalSession)
    monkeypatch.setattr("marketplace.views.lookup_book", lambda isbn: ({"isbn": isbn, "title": "Mocked ISBN fixture"}, False))
    with override_settings(ALLOWED_HOSTS=["testserver"], CSRF_TRUSTED_ORIGINS=["https://testserver"], MEDIA_ROOT=tmp_path):
        report = exercise.Exercise("https://testserver", accounts, moderator, 5).run()
    assert report["business_scope_passed"], {"stopped_at": report.get("stopped_at"), "last_checks": report["checks"][-5:]}
    assert not report["full_a3_compliance_verified"]
    assert len(report["created"]["orders"]) == 3
    assert len(report["created"]["listings"]) == 4
    assert len(report["deleted_test_listing_ids"]) == 1
    serialized = json.dumps(report)
    assert all(credential["password"] not in serialized for credential in accounts + [moderator])
