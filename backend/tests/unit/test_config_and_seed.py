"""Unit tests for pagination, authentication, URL wiring and the seed command."""

import importlib.util
import os
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import resolve

from accounts.models import Address, User, UserProfile
from config.authentication import SessionAuthentication
from config.pagination import StandardPagination
from marketplace.models import Category, Listing, ListingImage
from orders.models import Order, OrderReview


class PaginationConfigTests(TestCase):
    def test_pagination_defaults(self):
        paginator = StandardPagination()

        self.assertEqual(paginator.page_size_query_param, "page_size")
        self.assertEqual(paginator.max_page_size, 100)
        self.assertEqual(settings.REST_FRAMEWORK["PAGE_SIZE"], 20)

    def test_api_defaults_are_locked_down(self):
        self.assertEqual(settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"], ["rest_framework.permissions.IsAuthenticated"])
        self.assertEqual(settings.REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"], ["config.authentication.SessionAuthentication"])
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertTrue(settings.CORS_ALLOW_CREDENTIALS)
        self.assertEqual(settings.AUTH_USER_MODEL, "accounts.User")


class SessionAuthenticationTests(SimpleTestCase):
    """The challenge header is what keeps anonymous requests on 401."""

    def test_challenge_is_advertised_without_triggering_a_browser_dialog(self):
        header = SessionAuthentication().authenticate_header(None)

        self.assertEqual(header, 'Session realm="api"')
        self.assertNotIn("Basic", header)


class DatabaseConfigTests(SimpleTestCase):
    """Loads config/settings.py in isolation to check both database branches.

    The running suite always uses the settings imported at start-up, so the
    deployment-oriented DATABASE_URL branch can only be verified by executing
    the module again with a patched environment.
    """

    def load(self, env):
        path = Path(settings.BASE_DIR) / "config" / "settings.py"
        spec = importlib.util.spec_from_file_location("config._settings_probe", path)
        module = importlib.util.module_from_spec(spec)
        with mock.patch.dict(os.environ, env, clear=False):
            spec.loader.exec_module(module)
        return module.DATABASES["default"]

    def test_database_url_overrides_the_discrete_variables(self):
        database = self.load({
            "DATABASE_URL": "postgres://svc_user:s3cret@db.internal:6543/shop",
            "POSTGRES_DB": "ignored",
        })

        self.assertEqual(database["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(database["NAME"], "shop")
        self.assertEqual(database["USER"], "svc_user")
        self.assertEqual(database["PASSWORD"], "s3cret")
        self.assertEqual(database["HOST"], "db.internal")
        self.assertEqual(database["PORT"], "6543")

    def test_database_url_falls_back_to_postgres_defaults(self):
        database = self.load({"DATABASE_URL": "postgres:///shop"})

        self.assertEqual(database["HOST"], "localhost")
        self.assertEqual(database["PORT"], "5432")
        self.assertEqual(database["USER"], "")
        self.assertEqual(database["PASSWORD"], "")

    def test_discrete_variables_are_used_without_a_database_url(self):
        database = self.load({
            "DATABASE_URL": "",
            "POSTGRES_DB": "shop_discrete",
            "POSTGRES_USER": "app",
            "POSTGRES_HOST": "127.0.0.1",
            "POSTGRES_PORT": "15432",
        })

        self.assertEqual(database["NAME"], "shop_discrete")
        self.assertEqual(database["USER"], "app")
        self.assertEqual(database["HOST"], "127.0.0.1")
        self.assertEqual(database["PORT"], "15432")


class UrlWiringTests(TestCase):
    def test_documented_routes_resolve(self):
        expected = {
            "/api/v1/auth/csrf": "CsrfView",
            "/api/v1/auth/register": "RegisterView",
            "/api/v1/auth/login": "LoginView",
            "/api/v1/auth/logout": "LogoutView",
            "/api/v1/auth/me": "MeView",
            "/api/v1/categories": "CategoryListView",
            "/api/v1/listings": "ListingListCreateView",
            "/api/v1/listings/1": "ListingDetailView",
            "/api/v1/listings/1/comments": "CommentListCreateView",
            "/api/v1/listings/1/favourite": "FavouriteToggleView",
            "/api/v1/me/listings": "MyListingsView",
            "/api/v1/me/favourites": "MyFavouritesView",
            "/api/v1/auth/password": "PasswordChangeView",
            "/api/v1/me/summary": "AccountSummaryView",
            "/api/v1/me/addresses": "AddressListCreateView",
            "/api/v1/me/addresses/1": "AddressDetailView",
            "/api/v1/me/addresses/1/default": "AddressDefaultView",
            "/api/v1/orders": "OrderCreateView",
            "/api/v1/orders/1": "OrderDetailView",
            "/api/v1/orders/1/transitions": "OrderTransitionView",
            "/api/v1/orders/1/review": "OrderReviewView",
            "/api/v1/me/purchases": "MyPurchasesView",
            "/api/v1/me/sales": "MySalesView",
        }

        for path, view_name in expected.items():
            with self.subTest(path=path):
                self.assertEqual(resolve(path).func.cls.__name__, view_name)

    def test_documented_routes_also_accept_a_trailing_slash(self):
        paths = [
            "/api/v1/auth/me",
            "/api/v1/categories",
            "/api/v1/listings",
            "/api/v1/listings/1",
            "/api/v1/listings/1/comments",
            "/api/v1/listings/1/favourite",
            "/api/v1/me/listings",
            "/api/v1/me/favourites",
            "/api/v1/auth/password",
            "/api/v1/me/summary",
            "/api/v1/me/addresses",
            "/api/v1/me/addresses/1",
            "/api/v1/me/addresses/1/default",
            "/api/v1/orders",
            "/api/v1/orders/1",
            "/api/v1/orders/1/transitions",
            "/api/v1/orders/1/review",
            "/api/v1/me/purchases",
            "/api/v1/me/sales",
        ]

        for path in paths:
            with self.subTest(path=f"{path}/"):
                self.assertEqual(resolve(f"{path}/").func.cls, resolve(path).func.cls)
                self.assertEqual(resolve(f"{path}/").kwargs, resolve(path).kwargs)


class SeedDataCommandTests(TestCase):
    def call(self):
        out = StringIO()
        call_command("seed_data", stdout=out)
        return out.getvalue()

    def test_seed_creates_reference_data(self):
        output = self.call()

        self.assertIn("Seed data loaded.", output)
        self.assertEqual(Category.objects.count(), 5)
        self.assertEqual(Listing.objects.count(), 10)
        self.assertEqual(ListingImage.objects.count(), 10)
        self.assertEqual(Address.objects.count(), 3)
        self.assertEqual(Order.objects.count(), 7)
        self.assertEqual(OrderReview.objects.count(), 2)
        seller = User.objects.get(username="demo_seller")
        self.assertTrue(seller.check_password("DemoPass123!"))
        self.assertEqual(seller.profile.display_name, "Demo Seller")

    def test_seed_covers_every_order_status(self):
        """The account centre tabs are only demonstrable if each status exists."""

        self.call()

        self.assertEqual(
            set(Order.objects.values_list("status", flat=True)),
            {"to_pay", "to_ship", "to_receive", "to_review", "completed", "refunded"},
        )
        self.assertEqual(Order.objects.filter(status="completed").count(), 2)
        self.assertTrue(Listing.objects.filter(status="draft").exists())
        self.assertTrue(Listing.objects.filter(status="sold").exists())
        self.assertTrue(Listing.objects.filter(status="reserved").exists())
        self.assertEqual(Address.objects.filter(user__username="demo_buyer", is_default=True).count(), 1)

    def test_seed_is_idempotent(self):
        self.call()
        self.call()

        self.assertEqual(Category.objects.count(), 5)
        self.assertEqual(Listing.objects.count(), 10)
        self.assertEqual(ListingImage.objects.count(), 10)
        self.assertEqual(Address.objects.count(), 3)
        self.assertEqual(Order.objects.count(), 7)
        self.assertEqual(OrderReview.objects.count(), 2)
        self.assertEqual(User.objects.filter(username="demo_seller").count(), 1)

    def test_seed_adopts_an_existing_account_that_owns_the_email(self):
        """An older seed used a different username for the buyer address.

        Email is unique, so the command has to reuse that account rather than
        insert a second one and abort the whole transaction.
        """
        legacy = User.objects.create_user(username="campus_buyer", email="buyer@example.com", password="BuyerPass123!")

        self.call()

        self.assertFalse(User.objects.filter(username="demo_buyer").exists())
        self.assertEqual(User.objects.filter(email="buyer@example.com").count(), 1)
        self.assertEqual(Order.objects.count(), 7)
        self.assertEqual(Order.objects.filter(buyer=legacy).count(), 5)
        self.assertEqual(Address.objects.filter(user=legacy).count(), 2)
        self.assertTrue(legacy.check_password("BuyerPass123!"))

    def test_seed_fills_a_blank_profile_on_an_adopted_account(self):
        """Registration leaves the profile empty, so the demo data has to fill it.

        Otherwise an adopted account shows an unnamed member and a half-empty
        account centre while a freshly seeded one does not.
        """
        legacy = User.objects.create_user(username="campus_buyer", email="buyer@example.com", password="BuyerPass123!")
        UserProfile.objects.create(user=legacy)

        self.call()

        legacy.profile.refresh_from_db()
        self.assertEqual(legacy.profile.display_name, "Demo Buyer")
        self.assertEqual(legacy.profile.location, "Newtown")

    def test_seed_keeps_profile_details_a_person_already_set(self):
        legacy = User.objects.create_user(username="campus_buyer", email="buyer@example.com", password="BuyerPass123!")
        UserProfile.objects.create(user=legacy, display_name="Campus Buyer", location="Camperdown")

        self.call()

        legacy.profile.refresh_from_db()
        self.assertEqual(legacy.profile.display_name, "Campus Buyer")
        self.assertEqual(legacy.profile.location, "Camperdown")

    def test_seeded_listings_are_valid(self):
        self.call()

        for listing in Listing.objects.all():
            listing.full_clean(exclude=["seller", "category"])
            self.assertGreaterEqual(listing.price, 0)
            self.assertIn(listing.item_condition, dict(Listing.Condition.choices))
