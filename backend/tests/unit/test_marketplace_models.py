"""Unit tests for marketplace models, constraints and delete rules."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase

from marketplace.models import Category, Listing, ListingImage

from tests.factories import make_category, make_comment, make_favourite, make_image, make_listing, make_user


class CategoryTests(TestCase):
    def test_category_name_is_unique(self):
        make_category("Books")
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Category.objects.create(category_name="Books")

    def test_string_representation(self):
        self.assertEqual(str(make_category("Electronics")), "Electronics")


class ListingTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.category = make_category()

    def test_default_ordering_is_newest_first(self):
        first = make_listing(self.seller, self.category, title="First")
        second = make_listing(self.seller, self.category, title="Second")

        self.assertEqual([l.listing_id for l in Listing.objects.all()], [second.listing_id, first.listing_id])

    def test_negative_price_is_rejected_by_the_database(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            Listing.objects.create(
                seller=self.seller,
                category=self.category,
                title="Broken",
                description="Negative price",
                price="-1.00",
                item_condition="good",
            )

    def test_zero_price_is_allowed(self):
        listing = make_listing(self.seller, self.category, price="0.00")

        self.assertEqual(str(listing.price), "0.00")

    def test_item_condition_choices_are_validated(self):
        listing = Listing(
            seller=self.seller,
            category=self.category,
            title="Bad condition",
            description="Description",
            price="1.00",
            item_condition="mint",
        )
        with self.assertRaises(ValidationError) as ctx:
            listing.full_clean()

        self.assertIn("item_condition", ctx.exception.message_dict)

    def test_all_five_report_conditions_are_accepted(self):
        for condition in ["new", "like_new", "good", "fair", "poor"]:
            listing = make_listing(self.seller, self.category, title=f"Item {condition}", item_condition=condition)
            listing.full_clean()
            self.assertEqual(listing.item_condition, condition)

    def test_seller_and_category_are_protected(self):
        make_listing(self.seller, self.category)

        with transaction.atomic(), self.assertRaises(ProtectedError):
            self.seller.delete()
        with transaction.atomic(), self.assertRaises(ProtectedError):
            self.category.delete()

    def test_timestamps_are_maintained(self):
        listing = make_listing(self.seller, self.category)
        created_at, updated_at = listing.created_at, listing.updated_at

        listing.title = "Renamed"
        listing.save()
        listing.refresh_from_db()

        self.assertEqual(listing.created_at, created_at)
        self.assertGreaterEqual(listing.updated_at, updated_at)

    def test_deleting_listing_cascades_to_children(self):
        listing = make_listing(self.seller, self.category)
        buyer = make_user("bob")
        make_image(listing)
        make_comment(listing, buyer)
        make_favourite(buyer, listing)

        listing.delete()

        self.assertEqual(ListingImage.objects.count(), 0)
        self.assertEqual(buyer.comments.count(), 0)
        self.assertEqual(buyer.favourites.count(), 0)

    def test_string_representation(self):
        self.assertEqual(str(make_listing(self.seller, self.category, title="Lamp")), "Lamp")


class ListingImageTests(TestCase):
    def setUp(self):
        self.listing = make_listing(make_user("alice"))

    def test_images_are_ordered_by_display_order(self):
        second = make_image(self.listing, url="https://example.com/2.jpg", display_order=2, is_primary=False)
        first = make_image(self.listing, url="https://example.com/1.jpg", display_order=1, is_primary=True)

        self.assertEqual([i.image_id for i in self.listing.images.all()], [first.image_id, second.image_id])

    def test_display_order_is_unique_per_listing(self):
        make_image(self.listing, display_order=0)
        with transaction.atomic(), self.assertRaises(IntegrityError):
            ListingImage.objects.create(listing=self.listing, image_url="https://example.com/dup.jpg", display_order=0)

    def test_same_display_order_allowed_across_listings(self):
        other = make_listing(make_user("bob"), title="Other")
        make_image(self.listing, display_order=0)
        make_image(other, display_order=0)

        self.assertEqual(ListingImage.objects.filter(display_order=0).count(), 2)

    def test_invalid_image_url_is_rejected_by_validation(self):
        image = ListingImage(listing=self.listing, image_url="not-a-url", display_order=5)
        with self.assertRaises(ValidationError) as ctx:
            image.full_clean()

        self.assertIn("image_url", ctx.exception.message_dict)


class ListingStatusTests(TestCase):
    def setUp(self):
        self.seller = make_user("alice")
        self.category = make_category()

    def test_a_new_listing_starts_on_the_market(self):
        listing = Listing.objects.create(
            seller=self.seller,
            category=self.category,
            title="Desk Lamp",
            description="Works fine.",
            price="15.00",
            item_condition="good",
        )

        self.assertEqual(listing.status, Listing.Status.ACTIVE)

    def test_the_four_documented_statuses_exist(self):
        self.assertEqual(
            [choice[0] for choice in Listing.Status.choices],
            ["active", "reserved", "sold", "draft"],
        )

    def test_only_active_and_draft_are_seller_settable(self):
        self.assertEqual(Listing.SELLER_SETTABLE_STATUSES, [Listing.Status.ACTIVE, Listing.Status.DRAFT])

    def test_an_unknown_status_fails_validation(self):
        listing = make_listing(self.seller, self.category, status="pending")

        with self.assertRaises(ValidationError):
            listing.full_clean(exclude=["seller", "category"])
