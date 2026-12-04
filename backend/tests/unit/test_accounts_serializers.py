"""Unit tests for the account serializers."""

from django.test import TestCase

from accounts.models import UserProfile
from accounts.serializers import (
    AddressSerializer,
    LoginSerializer,
    MeUpdateSerializer,
    PasswordChangeSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserSerializer,
    seller_rating,
    user_summary,
)
from orders.models import Order

from tests.factories import make_address, make_listing, make_order, make_user


class RegisterSerializerTests(TestCase):
    payload = {
        "username": "newbie",
        "email": "Newbie@Example.com",
        "password": "Password123!",
        "password_confirmation": "Password123!",
    }

    def test_valid_payload_lowercases_email(self):
        serializer = RegisterSerializer(data=self.payload)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["email"], "newbie@example.com")

    def test_password_confirmation_must_match(self):
        serializer = RegisterSerializer(data={**self.payload, "password_confirmation": "Mismatch123!"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("password_confirmation", serializer.errors)

    def test_password_minimum_length_is_enforced(self):
        serializer = RegisterSerializer(data={**self.payload, "password": "short", "password_confirmation": "short"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)

    def test_duplicate_username_is_rejected_case_insensitively(self):
        make_user("newbie", email="taken@example.com")
        serializer = RegisterSerializer(data={**self.payload, "username": "NewBie"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("username", serializer.errors)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        make_user("someone", email="newbie@example.com")
        serializer = RegisterSerializer(data=self.payload)

        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_email_must_be_well_formed(self):
        serializer = RegisterSerializer(data={**self.payload, "email": "not-an-email"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_optional_profile_fields_are_accepted(self):
        serializer = RegisterSerializer(data={**self.payload, "display_name": "New Bie", "phone": "0400000000", "location": "Sydney"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["location"], "Sydney")


class LoginSerializerTests(TestCase):
    def setUp(self):
        self.user = make_user("alice", email="alice@example.com")

    def test_login_with_username(self):
        serializer = LoginSerializer(data={"username": "alice", "password": "Password123!"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["user"], self.user)

    def test_login_with_email_is_case_insensitive(self):
        serializer = LoginSerializer(data={"username": "ALICE@example.com", "password": "Password123!"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["user"], self.user)

    def test_wrong_password_is_rejected(self):
        serializer = LoginSerializer(data={"username": "alice", "password": "nope"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("Invalid credentials.", str(serializer.errors))

    def test_unknown_identifier_is_rejected(self):
        serializer = LoginSerializer(data={"username": "ghost@example.com", "password": "Password123!"})

        self.assertFalse(serializer.is_valid())
        self.assertIn("Invalid credentials.", str(serializer.errors))

    def test_inactive_user_cannot_authenticate(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        serializer = LoginSerializer(data={"username": "alice", "password": "Password123!"})

        self.assertFalse(serializer.is_valid())


class UserSerializerTests(TestCase):
    def test_sensitive_fields_are_never_exposed(self):
        user = make_user("alice", display_name="Alice A.", phone="0400000000", location="Sydney")

        data = UserSerializer(user).data

        self.assertEqual(set(data), {"user_id", "username", "email", "created_at", "last_login", "profile", "can_moderate", "seller_rating", "seller_review_count"})
        self.assertEqual(data["profile"]["display_name"], "Alice A.")
        self.assertNotIn("password", data)
        self.assertNotIn("is_staff", data)
        self.assertNotIn("is_superuser", data)

    def test_profile_is_none_when_missing(self):
        data = UserSerializer(make_user("bob")).data

        self.assertIsNone(data["profile"])

    def test_profile_serializer_updates_editable_fields_only(self):
        user = make_user("alice", display_name="Old")
        serializer = ProfileSerializer(user.profile, data={"display_name": "New", "user": 99}, partial=True)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        profile = serializer.save()

        self.assertEqual(profile.display_name, "New")
        self.assertEqual(profile.user_id, user.user_id)


class SellerRatingTests(TestCase):
    def test_a_seller_without_reviews_has_no_rating(self):
        seller = make_user("alice")

        self.assertEqual(seller_rating(seller.user_id), (None, 0))

    def test_the_rating_is_the_average_over_the_sellers_reviews(self):
        seller = make_user("alice")
        listing_one = make_listing(seller, title="One")
        listing_two = make_listing(seller, title="Two")
        make_order(make_user("bob"), listing_one, status=Order.Status.COMPLETED, rating=5)
        make_order(make_user("carol"), listing_two, status=Order.Status.COMPLETED, rating=4)

        self.assertEqual(seller_rating(seller.user_id), (4.5, 2))

    def test_the_user_body_exposes_the_rating_for_the_security_and_profile_panels(self):
        seller = make_user("alice", display_name="Alice A.")
        make_order(make_user("bob"), make_listing(seller), status=Order.Status.COMPLETED, rating=3)

        data = UserSerializer(seller).data

        self.assertEqual(data["seller_rating"], 3.0)
        self.assertEqual(data["seller_review_count"], 1)

    def test_the_author_block_carries_the_avatar(self):
        user = make_user("alice", display_name="Alice A.", avatar_url="https://example.com/a.png")

        self.assertEqual(
            user_summary(user),
            {
                "user_id": user.user_id,
                "username": "alice",
                "display_name": "Alice A.",
                "avatar_url": "https://example.com/a.png",
                # ``avatar`` is the resolved field; with no upload it mirrors the link.
                "avatar": "https://example.com/a.png",
            },
        )

    def test_the_author_block_tolerates_a_missing_profile(self):
        summary = user_summary(make_user("bob"))

        self.assertEqual(summary["display_name"], "")
        self.assertEqual(summary["avatar_url"], "")


class MeUpdateSerializerTests(TestCase):
    def setUp(self):
        self.user = make_user("alice", display_name="Alice A.")

    def serializer(self, **payload):
        return MeUpdateSerializer(data=payload, partial=True, context={"user": self.user})

    def test_the_new_profile_fields_are_writable(self):
        serializer = self.serializer(bio="Selling textbooks.", avatar_url="https://example.com/a.png", new_device_alerts=False)
        self.assertTrue(serializer.is_valid(), serializer.errors)

        serializer.save()

        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(profile.bio, "Selling textbooks.")
        self.assertEqual(profile.avatar_url, "https://example.com/a.png")
        self.assertFalse(profile.new_device_alerts)

    def test_the_email_is_written_to_the_user_row_and_lowercased(self):
        serializer = self.serializer(email="Alice.New@Example.COM")
        self.assertTrue(serializer.is_valid(), serializer.errors)

        serializer.save()

        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "alice.new@example.com")

    def test_an_email_another_account_already_uses_is_rejected(self):
        make_user("bob", email="taken@example.com")

        serializer = self.serializer(email="taken@example.com")

        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_keeping_your_own_email_is_not_a_duplicate(self):
        serializer = self.serializer(email=self.user.email)

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_a_profile_is_created_when_the_account_has_none(self):
        bare = make_user("bob")
        serializer = MeUpdateSerializer(data={"display_name": "Bob B."}, partial=True, context={"user": bare})
        self.assertTrue(serializer.is_valid(), serializer.errors)

        serializer.save()

        self.assertEqual(UserProfile.objects.get(user=bare).display_name, "Bob B.")

    def test_untouched_fields_keep_their_values(self):
        serializer = self.serializer(bio="New bio.")
        serializer.is_valid()

        serializer.save()

        self.assertEqual(UserProfile.objects.get(user=self.user).display_name, "Alice A.")

    def test_the_credential_timestamp_cannot_be_written_through_the_profile(self):
        self.assertTrue(ProfileSerializer().fields["password_updated_at"].read_only)
        self.assertNotIn("password_updated_at", MeUpdateSerializer().fields)


class PasswordChangeSerializerTests(TestCase):
    def setUp(self):
        self.user = make_user("alice")

    def serializer(self, **payload):
        return PasswordChangeSerializer(data=payload, context={"user": self.user})

    def test_a_valid_change_passes(self):
        serializer = self.serializer(
            current_password="Password123!",
            new_password="BrandNew456!",
            new_password_confirmation="BrandNew456!",
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_the_wrong_current_password_is_rejected(self):
        serializer = self.serializer(
            current_password="Nope123!",
            new_password="BrandNew456!",
            new_password_confirmation="BrandNew456!",
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("current_password", serializer.errors)

    def test_a_mismatched_confirmation_is_rejected(self):
        serializer = self.serializer(
            current_password="Password123!",
            new_password="BrandNew456!",
            new_password_confirmation="Different456!",
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("new_password_confirmation", serializer.errors)

    def test_reusing_the_current_password_is_rejected(self):
        serializer = self.serializer(
            current_password="Password123!",
            new_password="Password123!",
            new_password_confirmation="Password123!",
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("new_password", serializer.errors)

    def test_the_projects_password_validators_are_applied(self):
        """A password built out of the username fails the similarity check.

        The serializer already enforces a minimum length on its own, so this
        proves the configured validators run as well.
        """

        serializer = self.serializer(
            current_password="Password123!",
            new_password="alice1234",
            new_password_confirmation="alice1234",
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("new_password", serializer.errors)

    def test_a_password_shorter_than_eight_characters_is_rejected(self):
        serializer = self.serializer(
            current_password="Password123!",
            new_password="Short1!",
            new_password_confirmation="Short1!",
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("new_password", serializer.errors)

    def test_passwords_are_never_echoed_back(self):
        serializer = self.serializer(
            current_password="Password123!",
            new_password="BrandNew456!",
            new_password_confirmation="BrandNew456!",
        )
        serializer.is_valid()

        self.assertEqual(serializer.data, {})


class AddressSerializerTests(TestCase):
    def setUp(self):
        self.user = make_user("alice")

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

    def test_a_valid_payload_maps_onto_the_model(self):
        serializer = AddressSerializer(data=self.payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)

        address = serializer.save(user=self.user)

        self.assertEqual(address.city, "Sydney")
        self.assertEqual(address.country, "Australia")
        self.assertFalse(address.is_default)

    def test_the_body_exposes_the_documented_fields(self):
        address = make_address(self.user, "Alice A.", is_default=True)

        self.assertEqual(
            set(AddressSerializer(address).data),
            {
                "address_id",
                "recipient_name",
                "phone",
                "line1",
                "line2",
                "city",
                "state_region",
                "postcode",
                "country",
                "is_default",
                "created_at",
            },
        )

    def test_the_default_flag_cannot_be_written(self):
        serializer = AddressSerializer(data=self.payload(is_default=True))
        self.assertTrue(serializer.is_valid(), serializer.errors)

        address = serializer.save(user=self.user)

        self.assertFalse(address.is_default)

    def test_whitespace_only_required_fields_are_rejected(self):
        serializer = AddressSerializer(data=self.payload(recipient_name="   ", city=" "))

        self.assertFalse(serializer.is_valid())
        self.assertEqual(set(serializer.errors), {"recipient_name", "city"})

    def test_a_second_line_stays_optional(self):
        serializer = AddressSerializer(data=self.payload())

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save(user=self.user).line2, "")

    def test_a_partial_update_keeps_the_untouched_required_fields_valid(self):
        address = make_address(self.user, "Alice A.")

        serializer = AddressSerializer(address, data={"city": "Newtown"}, partial=True)

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save().city, "Newtown")
