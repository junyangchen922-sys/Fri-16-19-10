"""Regression tests for the session authentication flow.

Covers the contract in ``docs/IMPLEMENTATION_PLAN.md`` section 6: registration
creates the user plus profile atomically, login accepts username or email,
sessions persist across requests, logout invalidates the session, and CSRF
protection guards unsafe cookie-authenticated methods. Section 5 of the same
plan splits the failure statuses: anonymous callers get 401 with a
``WWW-Authenticate`` challenge, authenticated callers without rights get 403.
"""

from unittest import mock

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User, UserProfile

from tests.factories import make_user

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/auth/me"
CSRF_URL = "/api/v1/auth/csrf"


class RegistrationRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.payload = {
            "username": "newbie",
            "email": "Newbie@Example.com",
            "password": "Password123!",
            "password_confirmation": "Password123!",
            "display_name": "New Bie",
            "location": "Sydney",
        }

    def test_registration_creates_user_and_profile(self):
        response = self.client.post(REGISTER_URL, self.payload, format="json")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["detail"], "Account created successfully.")
        user = User.objects.get(username="newbie")
        self.assertEqual(user.email, "newbie@example.com")
        self.assertTrue(user.check_password("Password123!"))
        self.assertEqual(user.profile.display_name, "New Bie")
        self.assertEqual(user.profile.location, "Sydney")

    def test_registration_response_never_leaks_credentials(self):
        response = self.client.post(REGISTER_URL, self.payload, format="json")

        body = str(response.data)
        self.assertNotIn("Password123!", body)
        self.assertNotIn("password", response.data["user"])
        self.assertEqual(set(response.data["user"]), {"user_id", "username", "email", "created_at", "last_login", "profile", "can_moderate", "seller_rating", "seller_review_count"})

    def test_registration_does_not_log_the_user_in(self):
        self.client.post(REGISTER_URL, self.payload, format="json")

        self.assertEqual(self.client.get(ME_URL).status_code, 401)

    def test_duplicate_username_and_email_return_field_errors(self):
        make_user("newbie", email="newbie@example.com")

        duplicate_username = self.client.post(REGISTER_URL, {**self.payload, "email": "fresh@example.com"}, format="json")
        duplicate_email = self.client.post(REGISTER_URL, {**self.payload, "username": "fresh"}, format="json")

        self.assertEqual(duplicate_username.status_code, 400)
        self.assertIn("username", duplicate_username.data)
        self.assertEqual(duplicate_email.status_code, 400)
        self.assertIn("email", duplicate_email.data)

    def test_mismatched_password_confirmation_returns_400(self):
        response = self.client.post(REGISTER_URL, {**self.payload, "password_confirmation": "Mismatch123!"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("password_confirmation", response.data)
        self.assertEqual(User.objects.count(), 0)

    def test_failed_profile_write_rolls_back_the_user(self):
        with mock.patch("accounts.views.UserProfile.objects.create", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                self.client.post(REGISTER_URL, self.payload, format="json")

        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(UserProfile.objects.count(), 0)


class LoginRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", email="alice@example.com", display_name="Alice A.")

    def test_login_with_username_starts_a_session(self):
        response = self.client.post(LOGIN_URL, {"username": "alice", "password": "Password123!"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["username"], "alice")
        self.assertIn("sessionid", response.cookies)

        me = self.client.get(ME_URL)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["profile"]["display_name"], "Alice A.")

    def test_login_with_email_is_supported(self):
        response = self.client.post(LOGIN_URL, {"username": "ALICE@example.com", "password": "Password123!"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(ME_URL).status_code, 200)

    def test_invalid_credentials_return_400_without_a_session(self):
        response = self.client.post(LOGIN_URL, {"username": "alice", "password": "wrong"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("Invalid credentials.", str(response.data))
        self.assertEqual(self.client.get(ME_URL).status_code, 401)

    def test_session_cookie_is_http_only(self):
        response = self.client.post(LOGIN_URL, {"username": "alice", "password": "Password123!"}, format="json")

        self.assertTrue(response.cookies["sessionid"]["httponly"])

    def test_logout_invalidates_the_session(self):
        self.client.post(LOGIN_URL, {"username": "alice", "password": "Password123!"}, format="json")

        logout = self.client.post(LOGOUT_URL)

        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get(ME_URL).status_code, 401)

    def test_profile_can_be_patched_through_me(self):
        self.client.force_authenticate(self.user)

        response = self.client.patch(ME_URL, {"display_name": "Alice Updated", "phone": "0400000000"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["profile"]["display_name"], "Alice Updated")
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.phone, "0400000000")

    def test_patching_me_creates_a_missing_profile(self):
        user = make_user("bob")
        self.client.force_authenticate(user)

        response = self.client.patch(ME_URL, {"display_name": "Bobby"}, format="json")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(UserProfile.objects.filter(user=user, display_name="Bobby").exists())


class CsrfRegressionTests(TestCase):
    def test_csrf_endpoint_sets_the_cookie_and_returns_the_token(self):
        client = APIClient()

        response = client.get(CSRF_URL)

        self.assertEqual(response.status_code, 200)
        self.assertIn("csrftoken", response.cookies)
        self.assertTrue(response.data["csrfToken"])

    def test_unsafe_request_without_csrf_token_is_rejected(self):
        make_user("alice")
        client = APIClient(enforce_csrf_checks=True)
        client.login(username="alice", password="Password123!")

        response = client.post("/api/v1/listings", {"title": "x"}, format="json")

        self.assertEqual(response.status_code, 403)

    def test_unsafe_request_with_csrf_token_is_accepted(self):
        from tests.factories import make_category

        make_user("alice")
        category = make_category()
        client = APIClient(enforce_csrf_checks=True)
        token = client.get(CSRF_URL).data["csrfToken"]
        client.login(username="alice", password="Password123!")

        response = client.post(
            "/api/v1/listings",
            {"title": "Lamp", "description": "Nice lamp", "price": "5.00", "item_condition": "good", "category_id": category.category_id},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 201)

    def test_safe_requests_do_not_require_a_token(self):
        make_user("alice")
        client = APIClient(enforce_csrf_checks=True)
        client.login(username="alice", password="Password123!")

        self.assertEqual(client.get("/api/v1/listings").status_code, 200)


class AnonymousAccessRegressionTests(TestCase):
    """Every marketplace endpoint stays closed to anonymous callers."""

    def test_protected_endpoints_reject_anonymous_callers(self):
        client = APIClient()
        listing_paths = [
            ("get", ME_URL),
            ("get", "/api/v1/categories"),
            ("get", "/api/v1/listings"),
            ("get", "/api/v1/listings/1"),
            ("post", "/api/v1/listings"),
            ("get", "/api/v1/listings/1/comments"),
            ("post", "/api/v1/listings/1/comments"),
            ("post", "/api/v1/listings/1/favourite"),
            ("delete", "/api/v1/listings/1/favourite"),
            ("get", "/api/v1/me/listings"),
            ("get", "/api/v1/me/favourites"),
        ]

        for method, path in listing_paths:
            with self.subTest(path=f"{method.upper()} {path}"):
                response = getattr(client, method)(path)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response["WWW-Authenticate"], 'Session realm="api"')

    def test_anonymous_and_unowned_requests_use_different_statuses(self):
        """401 means "no session"; 403 is reserved for a session without rights."""
        from tests.factories import make_category, make_listing

        seller = make_user("alice")
        intruder = make_user("mallory")
        listing = make_listing(seller, make_category())

        anonymous = APIClient().patch(f"/api/v1/listings/{listing.listing_id}", {"title": "Hijacked"}, format="json")

        authenticated = APIClient()
        authenticated.force_authenticate(intruder)
        unowned = authenticated.patch(f"/api/v1/listings/{listing.listing_id}", {"title": "Hijacked"}, format="json")

        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(unowned.status_code, 403)
        self.assertNotIn("WWW-Authenticate", unowned.headers)

    def test_public_endpoints_stay_public(self):
        client = APIClient()

        self.assertEqual(client.get(CSRF_URL).status_code, 200)
        self.assertEqual(client.post(REGISTER_URL, {}, format="json").status_code, 400)
        self.assertEqual(client.post(LOGIN_URL, {}, format="json").status_code, 400)
