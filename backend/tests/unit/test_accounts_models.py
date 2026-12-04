"""Unit tests for the custom user model and manager."""

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.models import Address, User, UserProfile

from tests.factories import make_address, make_user


class UserManagerTests(TestCase):
    def test_create_user_hashes_password_and_normalises_email(self):
        user = make_user("alice", email="Alice@Example.COM")

        self.assertEqual(user.email, "alice@example.com")
        self.assertNotEqual(user.password, "Password123!")
        self.assertTrue(user.check_password("Password123!"))
        self.assertFalse(user.check_password("wrong-password"))

    def test_create_user_requires_username_and_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", "someone@example.com", "Password123!")
        with self.assertRaises(ValueError):
            User.objects.create_user("someone", "", "Password123!")

    def test_create_user_defaults(self):
        user = make_user("bob")

        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_create_superuser_sets_staff_and_superuser_flags(self):
        admin = User.objects.create_superuser("root", "root@example.com", "Password123!")

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_created_at_is_timezone_aware(self):
        user = make_user("carol")

        self.assertIsNotNone(user.created_at)
        self.assertIsNotNone(timezone.is_aware(user.created_at))
        self.assertTrue(timezone.is_aware(user.created_at))


class UserConstraintTests(TestCase):
    def test_username_is_unique(self):
        make_user("alice")
        with transaction.atomic(), self.assertRaises(IntegrityError):
            User.objects.create_user("alice", "other@example.com", "Password123!")

    def test_email_is_unique(self):
        make_user("alice", email="shared@example.com")
        with transaction.atomic(), self.assertRaises(IntegrityError):
            User.objects.create_user("other", "shared@example.com", "Password123!")

    def test_string_representations(self):
        user = make_user("alice")
        profile = UserProfile.objects.create(user=user, display_name="Alice A.")

        self.assertEqual(str(user), "alice")
        self.assertEqual(str(profile), "Alice A.")

    def test_profile_falls_back_to_username_in_string(self):
        user = make_user("alice")
        profile = UserProfile.objects.create(user=user)

        self.assertEqual(str(profile), "alice")

    def test_profile_is_one_to_one(self):
        user = make_user("alice")
        UserProfile.objects.create(user=user, display_name="First")
        with transaction.atomic(), self.assertRaises(IntegrityError):
            UserProfile.objects.create(user=user, display_name="Second")


class ProfileCompletenessTests(TestCase):
    def test_empty_profile_is_zero_percent_and_lists_every_field(self):
        profile = UserProfile.objects.create(user=make_user("alice"))

        self.assertEqual(profile.completeness(), 0)
        self.assertEqual(profile.missing_fields(), UserProfile.COMPLETENESS_FIELDS)

    def test_full_profile_is_one_hundred_percent(self):
        profile = UserProfile.objects.create(
            user=make_user("bob"),
            display_name="Bob B.",
            phone="0400000000",
            location="Sydney",
            bio="Selling my old textbooks.",
            avatar_url="https://example.com/bob.png",
        )

        self.assertEqual(profile.completeness(), 100)
        self.assertEqual(profile.missing_fields(), [])

    def test_partial_profile_rounds_the_percentage(self):
        profile = UserProfile.objects.create(user=make_user("carol"), display_name="Carol C.", phone="0400000000")

        self.assertEqual(profile.completeness(), 40)
        self.assertEqual(profile.missing_fields(), ["location", "bio", "avatar_url"])

    def test_whitespace_does_not_count_as_a_filled_field(self):
        profile = UserProfile.objects.create(user=make_user("dave"), display_name="   ")

        self.assertIn("display_name", profile.missing_fields())
        self.assertEqual(profile.completeness(), 0)

    def test_security_defaults(self):
        profile = UserProfile.objects.create(user=make_user("erin"))

        self.assertTrue(profile.new_device_alerts)
        self.assertIsNone(profile.password_updated_at)


class AddressModelTests(TestCase):
    def setUp(self):
        self.user = make_user("alice")

    def test_only_one_default_address_per_user_is_allowed(self):
        make_address(self.user, "First", is_default=True)

        with transaction.atomic(), self.assertRaises(IntegrityError):
            Address.objects.create(
                user=self.user,
                recipient_name="Second",
                phone="0400000000",
                line1="2 Test Street",
                city="Sydney",
                state_region="NSW",
                postcode="2000",
                is_default=True,
            )

    def test_two_users_may_each_have_a_default(self):
        other = make_user("bob")

        first = make_address(self.user, "Alice", is_default=True)
        second = make_address(other, "Bob", is_default=True)

        self.assertTrue(first.is_default)
        self.assertTrue(second.is_default)

    def test_make_default_moves_the_flag_without_breaking_the_constraint(self):
        first = make_address(self.user, "First", is_default=True)
        second = make_address(self.user, "Second")

        second.make_default()

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertFalse(first.is_default)
        self.assertTrue(second.is_default)
        self.assertEqual(Address.objects.filter(user=self.user, is_default=True).count(), 1)

    def test_make_default_on_the_current_default_is_a_no_op(self):
        address = make_address(self.user, "Only", is_default=True)

        address.make_default()

        self.assertEqual(Address.objects.filter(user=self.user, is_default=True).count(), 1)

    def test_deleting_the_default_promotes_the_newest_remaining_address(self):
        old = make_address(self.user, "Old")
        newer = make_address(self.user, "Newer")
        default = make_address(self.user, "Default", is_default=True)

        default.delete()

        newer.refresh_from_db()
        old.refresh_from_db()
        self.assertTrue(newer.is_default)
        self.assertFalse(old.is_default)

    def test_deleting_a_non_default_address_leaves_the_default_alone(self):
        default = make_address(self.user, "Default", is_default=True)
        spare = make_address(self.user, "Spare")

        spare.delete()

        default.refresh_from_db()
        self.assertTrue(default.is_default)

    def test_deleting_the_last_address_leaves_nothing_to_promote(self):
        make_address(self.user, "Only", is_default=True).delete()

        self.assertEqual(Address.objects.filter(user=self.user).count(), 0)

    def test_default_first_ordering(self):
        make_address(self.user, "First")
        promoted = make_address(self.user, "Promoted", is_default=True)

        self.assertEqual(Address.objects.filter(user=self.user).first(), promoted)

    def test_render_skips_blank_parts_and_string_representation(self):
        address = make_address(self.user, "Alice A.", line2="")

        rendered = address.render()

        self.assertIn("Alice A.", rendered)
        self.assertIn("Australia", rendered)
        self.assertNotIn(", ,", rendered)
        self.assertEqual(str(address), "Alice A., 1 Test Street, Sydney")

    def test_deleting_the_user_cascades_the_address_book(self):
        make_address(self.user, "Only", is_default=True)
        UserProfile.objects.filter(user=self.user).delete()

        self.user.delete()

        self.assertEqual(Address.objects.count(), 0)
