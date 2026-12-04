from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import User, UserProfile
from marketplace.models import Category, Listing
from interactions.models import Favourite


class MarketplaceApiTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=False)
        self.user = User.objects.create_user("alice", "alice@example.com", "Password123!")
        UserProfile.objects.create(user=self.user, display_name="Alice")
        self.category = Category.objects.create(category_name="Books")
        self.client.force_authenticate(self.user)

    def test_registration_requires_matching_password_confirmation(self):
        response = self.client.post("/api/v1/auth/register", {"username": "new", "email": "new@example.com", "password": "Password123!", "password_confirmation": "Mismatch123!"}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_create_search_and_favourite_listing(self):
        response = self.client.post("/api/v1/listings", {"title": "Django Book", "description": "A useful guide", "price": "10.00", "item_condition": "good", "category_id": self.category.category_id}, format="json")
        self.assertEqual(response.status_code, 201)
        listing_id = response.data["listing_id"]
        self.assertEqual(self.client.get("/api/v1/listings?q=django").data["count"], 1)
        self.assertEqual(self.client.post(f"/api/v1/listings/{listing_id}/favourite").status_code, 200)
        self.assertTrue(Favourite.objects.filter(user=self.user, listing_id=listing_id).exists())

    def test_listing_ownership_is_enforced(self):
        listing = Listing.objects.create(seller=self.user, category=self.category, title="Item", description="Description", price="1.00", item_condition="new")
        other = User.objects.create_user("bob", "bob@example.com", "Password123!")
        self.client.force_authenticate(other)
        self.assertEqual(self.client.patch(f"/api/v1/listings/{listing.listing_id}", {"title": "Changed"}, format="json").status_code, 403)
