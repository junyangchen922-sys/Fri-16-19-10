"""Regression tests for the account centre: summary, details, security, addresses.

These cover the endpoint contract in ``docs/ACCOUNT_CENTER_PLAN.md`` section 4
for everything that hangs off ``/auth`` and ``/me`` other than orders.
"""

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import Address, UserProfile
from marketplace.models import Listing
from orders.models import Order

from tests.factories import make_address, make_category, make_favourite, make_listing, make_order, make_user

ME_URL = "/api/v1/auth/me"
PASSWORD_URL = "/api/v1/auth/password"
SUMMARY_URL = "/api/v1/me/summary"
ADDRESSES_URL = "/api/v1/me/addresses"
LOGIN_URL = "/api/v1/auth/login"


class AccountSummaryRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", display_name="Alice A.")
        self.other = make_user("bob")
        self.category = make_category()
        self.client.force_authenticate(self.user)

    def test_a_fresh_account_reports_zeroes_and_a_partly_filled_profile(self):
        response = self.client.get(SUMMARY_URL)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["for_sale"], 0)
        self.assertEqual(response.data["sold"], 0)
        self.assertEqual(response.data["purchased"], 0)
        self.assertEqual(response.data["saved"], 0)
        self.assertEqual(response.data["sold_this_month"], 0)
        self.assertEqual(response.data["profile_completeness"]["percent"], 20)
        self.assertNotIn("display_name", response.data["profile_completeness"]["missing_fields"])
        self.assertIsNone(response.data["seller_rating"])
        self.assertEqual(response.data["seller_review_count"], 0)

    def test_the_counts_match_the_sidebar_tabs(self):
        for_sale = make_listing(self.user, self.category, title="On sale")
        make_listing(self.user, self.category, title="Draft", status=Listing.Status.DRAFT)
        sold_listing = make_listing(self.user, self.category, title="Will sell")
        make_order(self.other, sold_listing, status=Order.Status.COMPLETED, rating=4)
        bought = make_listing(self.other, self.category, title="Bought")
        make_order(self.user, bought, status=Order.Status.TO_SHIP)
        make_favourite(self.user, make_listing(self.other, self.category, title="Saved"))

        response = self.client.get(SUMMARY_URL)

        self.assertEqual(response.data["for_sale"], 2, "the draft and the active listing both belong to the seller")
        self.assertEqual(response.data["sold"], 1)
        self.assertEqual(response.data["purchased"], 1)
        self.assertEqual(response.data["saved"], 1)
        self.assertEqual(response.data["sold_this_month"], 1)
        self.assertEqual(response.data["seller_rating"], 4.0)
        self.assertEqual(response.data["seller_review_count"], 1)
        self.assertNotIn(for_sale.title, str(response.data))

    def test_cancelled_orders_are_left_out_of_the_counts(self):
        listing = make_listing(self.other, self.category, title="Changed my mind")
        make_order(self.user, listing, status=Order.Status.CANCELLED)

        response = self.client.get(SUMMARY_URL)

        self.assertEqual(response.data["purchased"], 0)
        self.assertEqual(self.client.get("/api/v1/me/purchases?status=cancelled").data["count"], 1)

    def test_a_completed_profile_reports_one_hundred_percent(self):
        self.client.patch(
            ME_URL,
            {"phone": "0400000000", "location": "Sydney", "bio": "Selling textbooks.", "avatar_url": "https://example.com/a.png"},
            format="json",
        )

        response = self.client.get(SUMMARY_URL)

        self.assertEqual(response.data["profile_completeness"], {"percent": 100, "missing_fields": []})

    def test_the_summary_is_private(self):
        self.assertEqual(APIClient().get(SUMMARY_URL).status_code, 401)


class PersonalDetailsRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", display_name="Alice A.")
        self.client.force_authenticate(self.user)

    def test_the_details_form_can_save_every_field_it_shows(self):
        response = self.client.patch(
            ME_URL,
            {
                "email": "alice.new@example.com",
                "display_name": "Alice Anderson",
                "phone": "0400000000",
                "location": "Newtown",
                "bio": "Third-year student clearing out textbooks.",
                "avatar_url": "https://example.com/alice.png",
                "new_device_alerts": False,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["email"], "alice.new@example.com")
        self.assertEqual(response.data["profile"]["display_name"], "Alice Anderson")
        self.assertEqual(response.data["profile"]["bio"], "Third-year student clearing out textbooks.")
        self.assertFalse(response.data["profile"]["new_device_alerts"])

    def test_the_security_panel_facts_come_back_from_one_request(self):
        self.client.post(
            PASSWORD_URL,
            {"current_password": "Password123!", "new_password": "BrandNew456!", "new_password_confirmation": "BrandNew456!"},
            format="json",
        )

        response = self.client.get(ME_URL)

        self.assertEqual(response.status_code, 200)
        self.assertIn("last_login", response.data)
        self.assertIsNotNone(response.data["profile"]["password_updated_at"])
        self.assertTrue(response.data["profile"]["new_device_alerts"])

    def test_taking_another_accounts_email_is_a_field_error(self):
        make_user("bob", email="taken@example.com")

        response = self.client.patch(ME_URL, {"email": "taken@example.com"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_an_invalid_avatar_url_is_a_field_error(self):
        response = self.client.patch(ME_URL, {"avatar_url": "not-a-url"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("avatar_url", response.data)

    def test_privileged_columns_cannot_be_patched_through_the_details_form(self):
        response = self.client.patch(ME_URL, {"is_staff": True, "password_updated_at": None}, format="json")

        self.user.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(self.user.is_staff)

    def test_anonymous_callers_cannot_patch_a_profile(self):
        self.assertEqual(APIClient().patch(ME_URL, {"bio": "x"}, format="json").status_code, 401)


class PasswordChangeRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice", display_name="Alice A.")

    def login(self):
        response = self.client.post(LOGIN_URL, {"username": "alice", "password": "Password123!"}, format="json")
        self.assertEqual(response.status_code, 200)

    def change(self, **overrides):
        payload = {
            "current_password": "Password123!",
            "new_password": "BrandNew456!",
            "new_password_confirmation": "BrandNew456!",
        }
        payload.update(overrides)
        return self.client.post(PASSWORD_URL, payload, format="json")

    def test_a_successful_change_rotates_the_hash_and_keeps_the_session(self):
        self.login()

        response = self.change()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["detail"], "Password updated successfully.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("BrandNew456!"))
        self.assertEqual(self.client.get(ME_URL).status_code, 200, "the caller was logged out by their own request")

    def test_the_new_password_works_on_a_fresh_login(self):
        self.login()
        self.change()
        self.client.post("/api/v1/auth/logout", format="json")

        self.assertEqual(self.client.post(LOGIN_URL, {"username": "alice", "password": "Password123!"}, format="json").status_code, 400)
        self.assertEqual(self.client.post(LOGIN_URL, {"username": "alice", "password": "BrandNew456!"}, format="json").status_code, 200)

    def test_the_change_stamps_the_credential_timestamp(self):
        self.login()

        response = self.change()

        self.assertIsNotNone(response.data["password_updated_at"])
        self.assertIsNotNone(UserProfile.objects.get(user=self.user).password_updated_at)

    def test_the_wrong_current_password_is_rejected_and_changes_nothing(self):
        self.login()

        response = self.change(current_password="Wrong123!")

        self.assertEqual(response.status_code, 400)
        self.assertIn("current_password", response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Password123!"))

    def test_the_response_never_echoes_a_password(self):
        self.login()

        body = str(self.change().data)

        self.assertNotIn("Password123!", body)
        self.assertNotIn("BrandNew456!", body)

    def test_anonymous_callers_cannot_change_a_password(self):
        self.assertEqual(APIClient().post(PASSWORD_URL, {}, format="json").status_code, 401)


class AddressRegressionTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("alice")
        self.client.force_authenticate(self.user)

    def payload(self, **overrides):
        data = {
            "recipient_name": "Alice A.",
            "phone": "0400000000",
            "line1": "1 Test Street",
            "city": "Sydney",
            "state_region": "NSW",
            "postcode": "2000",
        }
        data.update(overrides)
        return data

    def test_create_read_update_delete_round_trip(self):
        created = self.client.post(ADDRESSES_URL, self.payload(), format="json")
        self.assertEqual(created.status_code, 201)
        address_id = created.data["address_id"]

        detail = self.client.get(f"{ADDRESSES_URL}/{address_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["line1"], "1 Test Street")

        patched = self.client.patch(f"{ADDRESSES_URL}/{address_id}", {"city": "Newtown"}, format="json")
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.data["city"], "Newtown")

        deleted = self.client.delete(f"{ADDRESSES_URL}/{address_id}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(self.client.get(f"{ADDRESSES_URL}/{address_id}").status_code, 404)

    def test_the_first_address_becomes_the_default_automatically(self):
        first = self.client.post(ADDRESSES_URL, self.payload(), format="json")
        second = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Alice at work"), format="json")

        self.assertTrue(first.data["is_default"])
        self.assertFalse(second.data["is_default"])

    def test_the_list_puts_the_default_first(self):
        self.client.post(ADDRESSES_URL, self.payload(recipient_name="Home"), format="json")
        work = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Work"), format="json")
        self.client.post(f"{ADDRESSES_URL}/{work.data['address_id']}/default", format="json")

        listed = self.client.get(ADDRESSES_URL)

        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["count"], 2)
        self.assertEqual(listed.data["results"][0]["recipient_name"], "Work")
        self.assertTrue(listed.data["results"][0]["is_default"])

    def test_promoting_an_address_demotes_the_previous_default(self):
        home = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Home"), format="json")
        work = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Work"), format="json")

        promoted = self.client.post(f"{ADDRESSES_URL}/{work.data['address_id']}/default", format="json")

        self.assertEqual(promoted.status_code, 200)
        self.assertTrue(promoted.data["is_default"])
        self.assertFalse(self.client.get(f"{ADDRESSES_URL}/{home.data['address_id']}").data["is_default"])
        self.assertEqual(Address.objects.filter(user=self.user, is_default=True).count(), 1)

    def test_deleting_the_default_promotes_the_next_address(self):
        home = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Home"), format="json")
        work = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Work"), format="json")

        self.client.delete(f"{ADDRESSES_URL}/{home.data['address_id']}")

        self.assertTrue(self.client.get(f"{ADDRESSES_URL}/{work.data['address_id']}").data["is_default"])

    def test_the_default_flag_in_the_body_is_ignored(self):
        self.client.post(ADDRESSES_URL, self.payload(recipient_name="Home"), format="json")

        second = self.client.post(ADDRESSES_URL, self.payload(recipient_name="Work", is_default=True), format="json")

        self.assertEqual(second.status_code, 201)
        self.assertFalse(second.data["is_default"])

    def test_a_blank_required_field_is_a_field_error(self):
        response = self.client.post(ADDRESSES_URL, self.payload(postcode="  "), format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("postcode", response.data)

    def test_another_users_address_is_invisible_rather_than_forbidden(self):
        foreign = make_address(make_user("bob"), "Bob B.", is_default=True)

        self.assertEqual(self.client.get(f"{ADDRESSES_URL}/{foreign.address_id}").status_code, 404)
        self.assertEqual(self.client.patch(f"{ADDRESSES_URL}/{foreign.address_id}", {"city": "X"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(f"{ADDRESSES_URL}/{foreign.address_id}").status_code, 404)
        self.assertEqual(self.client.post(f"{ADDRESSES_URL}/{foreign.address_id}/default", format="json").status_code, 404)

    def test_an_unknown_address_is_a_404(self):
        self.assertEqual(self.client.get(f"{ADDRESSES_URL}/99999").status_code, 404)

    def test_the_address_book_is_private(self):
        anonymous = APIClient()

        self.assertEqual(anonymous.get(ADDRESSES_URL).status_code, 401)
        self.assertEqual(anonymous.post(ADDRESSES_URL, self.payload(), format="json").status_code, 401)
        self.assertEqual(anonymous.get(f"{ADDRESSES_URL}/1").status_code, 401)
        self.assertEqual(anonymous.post(f"{ADDRESSES_URL}/1/default", format="json").status_code, 401)
