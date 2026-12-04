"""Rubric security boundaries, using real session cookies and database counters."""
import time
from datetime import timedelta
from unittest.mock import patch

import pyotp
from django.contrib.auth.hashers import check_password
from django.test import TestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import AuthAttempt, MFADevice, User
from accounts.security import decrypt_secret
from tests.factories import make_user

BASE = "/api/v1/auth"
PASSWORD = "Password123!"


def post(client, path, data=None, **extra):
    return client.post(BASE + path, data or {}, format="json", **extra)


def sign_in(client, username="alice", password=PASSWORD):
    return post(client, "/login", {"username": username, "password": password})


class PasswordPolicyTests(TestCase):
    def test_registration_rejects_weak_passwords_server_side(self):
        for password in ["short", "alllowercase", "ALLUPPERCASE1", "NoNumbersHere", "123456789", "Password1", "Newbie2026"]:
            with self.subTest(password=password):
                response = post(APIClient(), "/register", {"username": "newbie", "email": "newbie@example.com", "password": password, "password_confirmation": password})
                self.assertEqual(response.status_code, 400)
                self.assertIn("password", response.data)
        self.assertFalse(User.objects.exists())

    def test_registration_accepts_mixed_case_or_punctuation_with_letters_and_digits(self):
        for index, password in enumerate(["Otter42x", "otter42!", "OTTER42+", "河流漫步42！a"]):
            with self.subTest(password=password):
                response = post(APIClient(), "/register", {
                    "username": f"member{index}", "email": f"member{index}@example.com",
                    "password": password, "password_confirmation": password,
                })
                self.assertEqual(response.status_code, 201, response.data)

    def test_spaces_and_emoji_do_not_replace_punctuation_or_letters_and_digits(self):
        for password in ["otter42 ", "otter42😊", "otter!!!", "OTTER42X", "1234567!"]:
            with self.subTest(password=password):
                response = post(APIClient(), "/register", {
                    "username": "newmember", "email": "newmember@example.com",
                    "password": password, "password_confirmation": password,
                })
                self.assertEqual(response.status_code, 400)
                self.assertIn("password", response.data)

    def test_password_change_accepts_punctuation_instead_of_mixed_case(self):
        user = make_user()
        client = APIClient()
        client.force_login(user)
        response = post(client, "/password", {
            "current_password": PASSWORD, "new_password": "otter42!",
            "new_password_confirmation": "otter42!",
        })
        self.assertEqual(response.status_code, 200, response.data)
        user.refresh_from_db()
        self.assertTrue(user.check_password("otter42!"))

    def test_registration_and_login_preserve_password_whitespace(self):
        client = APIClient()
        password = "  Otter42!Novel  "
        self.assertEqual(post(client, "/register", {"username": "alice", "email": "alice@example.com", "password": password, "password_confirmation": password}).status_code, 201)
        self.assertEqual(sign_in(client, password=password).status_code, 200)
        self.assertEqual(sign_in(APIClient(), password=password.strip()).status_code, 400)

    def test_password_change_uses_same_complexity_rules(self):
        user = make_user()
        client = APIClient()
        client.force_login(user)
        response = post(client, "/password", {"current_password": PASSWORD, "new_password": "onlylowercase", "new_password_confirmation": "onlylowercase"})
        self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        self.assertTrue(user.check_password(PASSWORD))


class FailureLimitTests(TestCase):
    def setUp(self):
        self.user = make_user()

    def test_username_email_case_and_different_ips_share_account_lock(self):
        for index in range(5):
            response = sign_in(APIClient(), username=" ALICE@example.com " if index % 2 else " alice ", password="wrong")
        self.assertEqual(response.status_code, 429)
        self.assertGreater(int(response["Retry-After"]), 0)
        response = post(APIClient(), "/login", {"username": "Alice", "password": PASSWORD}, REMOTE_ADDR="192.0.2.40")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(APIClient().get(BASE + "/me").status_code, 401)

    def test_lock_expires_and_correct_password_resets_account_failures(self):
        for _ in range(5):
            sign_in(APIClient(), password="wrong")
        AuthAttempt.objects.filter(locked_until__isnull=False).update(locked_until=timezone.now() - timedelta(seconds=1))
        self.assertEqual(sign_in(APIClient()).status_code, 200)
        for _ in range(4):
            self.assertEqual(sign_in(APIClient(), password="wrong").status_code, 400)
        self.assertEqual(sign_in(APIClient()).status_code, 200)
        self.assertEqual(sign_in(APIClient(), password="wrong").status_code, 400)

    @override_settings(AUTH_IP_FAILURE_LIMIT=3)
    def test_unknown_accounts_are_ip_limited_and_forwarded_header_cannot_reset_it(self):
        for index in range(3):
            response = post(APIClient(), "/login", {"username": f"missing-{index}", "password": "wrong"}, HTTP_X_FORWARDED_FOR=f"192.0.2.{index}")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(sign_in(APIClient()).status_code, 429)

    def test_numeric_username_coercion_shares_account_limit(self):
        make_user("12345")
        for _ in range(5):
            response = post(APIClient(), "/login", {"username": 12345, "password": "wrong"})
        self.assertEqual(response.status_code, 429)
        self.assertEqual(sign_in(APIClient(), username="12345").status_code, 429)

    def test_admin_password_entry_uses_the_same_account_limit(self):
        for _ in range(4):
            self.assertEqual(APIClient().post("/admin/login/", {"username": "alice", "password": "wrong"}).status_code, 200)
        self.assertEqual(sign_in(APIClient(), password="wrong").status_code, 429)
        self.assertEqual(APIClient().post("/admin/login/", {"username": "alice", "password": PASSWORD}).status_code, 429)

    def test_correct_password_does_not_clear_source_ip_failures(self):
        sign_in(APIClient(), username="missing", password="wrong")
        before = sum(AuthAttempt.objects.values_list("failures", flat=True))
        sign_in(APIClient())
        self.assertEqual(sum(AuthAttempt.objects.values_list("failures", flat=True)), before)


class AnonymousCsrfTests(TestCase):
    def test_all_public_auth_writes_reject_missing_csrf_and_accept_bootstrap(self):
        make_user()
        client = APIClient(enforce_csrf_checks=True)
        for path in ["/register", "/login", "/login/mfa"]:
            with self.subTest(path=path):
                self.assertEqual(post(client, path).status_code, 403)
        token = client.get(BASE + "/csrf").data["csrfToken"]
        self.assertEqual(post(client, "/login", {"username": "alice", "password": PASSWORD}, HTTP_X_CSRFTOKEN=token).status_code, 200)
        # Login rotates CSRF; obtain a fresh token before logout.
        token = client.get(BASE + "/csrf").data["csrfToken"]
        self.assertEqual(post(client, "/logout", HTTP_X_CSRFTOKEN=token).status_code, 200)


class MFASecurityTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client = APIClient()
        sign_in(self.client)
        # Fixed time far from a period boundary makes replay tests deterministic.
        self.step = int(time.time()) // 30
        self.clock = patch("accounts.security.time.time", return_value=self.step * 30 + 5)
        self.clock.start()
        self.addCleanup(self.clock.stop)

    def setup_device(self):
        response = post(self.client, "/mfa", {"password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.secret = response.data["secret"]
        self.totp = pyotp.TOTP(self.secret)
        return response

    def enable(self):
        self.setup_device()
        response = post(self.client, "/mfa/confirm", {"code": self.totp.at(self.step * 30)})
        self.assertEqual(response.status_code, 200, response.data)
        self.codes = response.data["recovery_codes"]
        return response

    def test_setup_requires_login_and_current_password(self):
        self.assertEqual(post(APIClient(), "/mfa", {"password": PASSWORD}).status_code, 401)
        self.assertEqual(post(self.client, "/mfa", {"password": "wrong"}).status_code, 400)
        self.assertFalse(MFADevice.objects.exists())

    def test_setup_does_not_enable_until_valid_code_and_secret_is_encrypted(self):
        response = self.setup_device()
        device = MFADevice.objects.get(user=self.user)
        self.assertFalse(device.enabled)
        self.assertNotIn(self.secret, device.encrypted_secret)
        self.assertEqual(decrypt_secret(device.encrypted_secret), self.secret)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(post(self.client, "/mfa/confirm", {"code": "invalid"}).status_code, 400)
        device.refresh_from_db()
        self.assertFalse(device.enabled)
        self.assertEqual(sign_in(APIClient()).data["user"]["username"], "alice")

    def test_confirmation_requires_recent_setup_from_same_browser(self):
        self.setup_device()
        other = APIClient()
        sign_in(other)
        self.assertEqual(post(other, "/mfa/confirm", {"code": self.totp.at(self.step * 30)}).status_code, 400)
        session = self.client.session
        setup = session["mfa_setup"]
        setup["created_at"] = timezone.now().timestamp() - 301
        session["mfa_setup"] = setup
        session.save()
        self.assertEqual(post(self.client, "/mfa/confirm", {"code": self.totp.at(self.step * 30)}).status_code, 400)

    def test_enabling_revokes_other_sessions_but_preserves_current(self):
        other = APIClient()
        sign_in(other)
        self.enable()
        self.assertEqual(other.get(BASE + "/me").status_code, 401)
        self.assertEqual(self.client.get(BASE + "/me").status_code, 200)
        status = self.client.get(BASE + "/mfa")
        self.assertEqual(status.data, {"enabled": True, "recovery_codes_remaining": 8})
        self.assertNotIn("secret", str(status.data))

    def test_password_alone_and_invalid_codes_never_authenticate(self):
        self.enable()
        other = APIClient()
        response = sign_in(other)
        self.assertTrue(response.data["mfa_required"])
        self.assertNotIn("user", response.data)
        self.assertEqual(other.get(BASE + "/me").status_code, 401)
        self.assertEqual(post(other, "/login/mfa", {"code": "invalid"}).status_code, 400)
        self.assertEqual(other.get(BASE + "/me").status_code, 401)

    def test_login_with_fresh_totp_and_challenge_is_consumed(self):
        self.enable()
        other = APIClient()
        sign_in(other)
        response = post(other, "/login/mfa", {"code": self.totp.at((self.step + 1) * 30)})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(other.get(BASE + "/me").status_code, 200)
        self.assertNotIn("mfa_pending", other.session)
        self.assertEqual(post(other, "/login/mfa", {"code": self.codes[0]}).status_code, 401)

    def test_used_totp_is_rejected_across_sessions(self):
        self.enable()
        other = APIClient()
        sign_in(other)
        self.assertEqual(post(other, "/login/mfa", {"code": self.totp.at(self.step * 30)}).status_code, 400)
        self.assertEqual(other.get(BASE + "/me").status_code, 401)

    def test_recovery_code_is_hashed_and_single_use(self):
        self.enable()
        device = MFADevice.objects.get(user=self.user)
        self.assertNotIn(self.codes[0], str(device.recovery_hashes))
        self.assertTrue(check_password(self.codes[0], device.recovery_hashes[0]))
        other = APIClient()
        sign_in(other)
        self.assertEqual(post(other, "/login/mfa", {"code": self.codes[0]}).status_code, 200)
        another = APIClient()
        sign_in(another)
        self.assertEqual(post(another, "/login/mfa", {"code": self.codes[0]}).status_code, 400)
        self.assertEqual(self.client.get(BASE + "/mfa").data["recovery_codes_remaining"], 7)

    def test_expired_challenge_and_password_change_invalidate_pending_login(self):
        self.enable()
        other = APIClient()
        sign_in(other)
        session = other.session
        pending = session["mfa_pending"]
        pending["created_at"] = timezone.now().timestamp() - 301
        session["mfa_pending"] = pending
        session.save()
        self.assertEqual(post(other, "/login/mfa", {"code": self.codes[0]}).status_code, 401)
        sign_in(other)
        post(self.client, "/password", {"current_password": PASSWORD, "new_password": "River72!Novel", "new_password_confirmation": "River72!Novel"})
        self.assertEqual(post(other, "/login/mfa", {"code": self.codes[0]}).status_code, 401)

    def test_mfa_failures_lock_account_and_password_cannot_reset_limit(self):
        self.enable()
        other = APIClient()
        sign_in(other)
        for _ in range(4):
            self.assertEqual(post(other, "/login/mfa", {"code": "invalid"}).status_code, 400)
            self.assertEqual(sign_in(other).status_code, 200)
        self.assertEqual(post(other, "/login/mfa", {"code": "invalid"}).status_code, 429)
        self.assertEqual(sign_in(other).status_code, 429)
        self.assertEqual(post(other, "/login/mfa", {"code": self.codes[0]}).status_code, 429)

    def test_disable_requires_both_factors_and_revokes_other_sessions(self):
        self.enable()
        other = APIClient()
        sign_in(other)
        post(other, "/login/mfa", {"code": self.codes[0]})
        self.assertEqual(post(self.client, "/mfa/disable", {"password": "wrong", "code": self.codes[1]}).status_code, 400)
        self.assertEqual(post(self.client, "/mfa/disable", {"password": PASSWORD, "code": "invalid"}).status_code, 400)
        self.assertEqual(post(self.client, "/mfa/disable", {"password": PASSWORD, "code": self.codes[1]}).status_code, 200)
        self.assertFalse(MFADevice.objects.exists())
        self.assertEqual(other.get(BASE + "/me").status_code, 401)
        self.assertEqual(self.client.get(BASE + "/me").status_code, 200)
        self.assertIn("user", sign_in(APIClient()).data)

    def test_session_created_without_mfa_cannot_bypass_second_factor(self):
        self.enable()
        self.user.refresh_from_db()
        other = APIClient()
        other.force_login(self.user)
        self.assertEqual(other.get(BASE + "/me").status_code, 401)

    def test_admin_cannot_bypass_mfa_but_verified_staff_can_enter(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.enable()
        other = APIClient()
        response = other.post("/admin/login/", {"username": "alice", "password": PASSWORD})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(other.get(BASE + "/me").status_code, 401)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_logout_revokes_session_cookie_after_mfa_login(self):
        self.enable()
        other = APIClient()
        sign_in(other)
        post(other, "/login/mfa", {"code": self.codes[0]})
        stolen_cookie = other.cookies["sessionid"].value
        self.assertEqual(post(other, "/logout").status_code, 200)
        replay = APIClient()
        replay.cookies["sessionid"] = stolen_cookie
        self.assertEqual(replay.get(BASE + "/me").status_code, 401)


class ConcurrentAuthenticationTests(TransactionTestCase):
    """Exercise row locks on PostgreSQL; SQLite has no equivalent row locking."""

    def setUp(self):
        self.user = make_user()

    def parallel(self, clients, path, payload):
        from concurrent.futures import ThreadPoolExecutor
        from django.db import connections

        def attempt(client):
            try:
                return post(client, path, payload).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(clients)) as executor:
            return list(executor.map(attempt, clients))

    @skipUnlessDBFeature("has_select_for_update")
    def test_simultaneous_failures_cannot_bypass_account_lock(self):
        statuses = self.parallel([APIClient() for _ in range(6)], "/login", {"username": "alice", "password": "wrong"})
        self.assertEqual(sorted(statuses), [400, 400, 400, 400, 429, 429])
        self.assertEqual(sign_in(APIClient()).status_code, 429)

    @skipUnlessDBFeature("has_select_for_update")
    def test_concurrent_requests_can_consume_a_recovery_code_only_once(self):
        from accounts.security import encrypt_secret, recovery_codes

        device = MFADevice.objects.create(user=self.user, encrypted_secret=encrypt_secret(pyotp.random_base32()), enabled=True)
        code = recovery_codes(device)[0]
        clients = [APIClient(), APIClient()]
        for client in clients:
            self.assertTrue(sign_in(client).data["mfa_required"])
        self.assertEqual(sorted(self.parallel(clients, "/login/mfa", {"code": code})), [200, 400])
        device.refresh_from_db()
        self.assertEqual(len(device.recovery_hashes), 7)
