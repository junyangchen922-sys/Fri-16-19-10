"""Deterministic demo data.

The command is idempotent: it may be run repeatedly against the same database
without duplicating anything, which is what the sample data test relies on.
Orders are created through ``orders.services`` rather than written directly, so
the seeded listing statuses and order events are exactly what the API would
have produced.
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import Address, User, UserProfile
from marketplace.models import Category, Listing, ListingImage
from orders.models import Order
from orders.services import TRANSITIONS, apply_transition, place_order, submit_review

CATEGORIES = ["Electronics", "Books", "Furniture", "Clothing", "Sports"]

USERS = [
    ("demo_seller", "demo@example.com", "DemoPass123!", "Demo Seller", "Sydney"),
    ("demo_buyer", "buyer@example.com", "DemoPass123!", "Demo Buyer", "Newtown"),
    ("demo_trader", "trader@example.com", "DemoPass123!", "Demo Trader", "Redfern"),
]

ADDRESSES = [
    ("demo_buyer", "Demo Buyer", "0400000001", "12 Erskineville Road", "Unit 3", "Newtown", "NSW", "2042"),
    ("demo_buyer", "Demo Buyer (work)", "0400000002", "1 Broadway", "Level 6", "Ultimo", "NSW", "2007"),
    ("demo_seller", "Demo Seller", "0400000003", "45 King Street", "", "Sydney", "NSW", "2000"),
]

# title, description, price, condition, category, seller, status, image
LISTINGS = [
    ("Wireless Headphones", "Lightly used wireless headphones.", "49.99", "good", "Electronics", "demo_seller", "active", "photo-1505740420928-5e560c06d30e"),
    ("Programming Book", "Clean copy of a practical programming book.", "20.00", "like_new", "Books", "demo_seller", "active", "photo-1512820790803-83ca734da794"),
    ("Desk Lamp", "Draft listing, still deciding on the price.", "15.00", "good", "Furniture", "demo_seller", "draft", "photo-1507473885765-e6ed057f782c"),
    ("Study Chair", "Comfortable chair, two years old.", "60.00", "good", "Furniture", "demo_seller", "active", "photo-1519947486511-46149fa0a254"),
    ("Mountain Bike", "Hardtail, recently serviced.", "320.00", "fair", "Sports", "demo_seller", "active", "photo-1485965120184-e220f721d03e"),
    ("Winter Jacket", "Warm jacket, size medium.", "80.00", "like_new", "Clothing", "demo_seller", "active", "photo-1544022613-e87ca75a784a"),
    ("Coffee Table", "Solid timber, small scratch on top.", "120.00", "good", "Furniture", "demo_seller", "active", "photo-1555041469-a586c61ea9bc"),
    ("Desk Fan", "Quiet three-speed fan.", "25.00", "good", "Electronics", "demo_seller", "active", "photo-1527689368864-3a821dbccc34"),
    ("Acoustic Guitar", "Steel string, comes with a soft case.", "180.00", "good", "Sports", "demo_trader", "active", "photo-1510915361894-db8b60106cb1"),
    ("Textbook Bundle", "Three first-year textbooks.", "95.00", "fair", "Books", "demo_trader", "active", "photo-1524995997946-a1c2e315a42f"),
]

# listing title, buyer, actions to apply after placing the order, optional review
ORDERS = [
    ("Study Chair", "demo_buyer", [], None),
    ("Mountain Bike", "demo_buyer", ["pay"], None),
    ("Winter Jacket", "demo_buyer", ["pay", "ship"], None),
    ("Coffee Table", "demo_buyer", ["pay", "ship", "confirm"], None),
    ("Desk Fan", "demo_buyer", ["pay", "ship", "confirm"], (4, "Arrived quickly and worked straight away.")),
    ("Acoustic Guitar", "demo_seller", ["pay", "ship", "confirm"], (5, "Exactly as described, well packed.")),
    ("Textbook Bundle", "demo_seller", ["pay", "refund", "approve_refund"], None),
]


class Command(BaseCommand):
    help = "Seed deterministic categories, users, addresses, listings and orders."

    @transaction.atomic
    def handle(self, *args, **options):
        categories = {name: Category.objects.get_or_create(category_name=name)[0] for name in CATEGORIES}
        users = {username: self.ensure_user(username, email, password, display_name, location) for username, email, password, display_name, location in USERS}
        self.ensure_addresses(users)
        listings = self.ensure_listings(categories, users)
        self.ensure_orders(listings, users)
        self.stdout.write(self.style.SUCCESS("Seed data loaded."))

    def ensure_user(self, username, email, password, display_name, location):
        user = User.objects.filter(username=username).first()
        if user is None:
            # A database seeded by an earlier revision of this command can
            # already hold the address under a different username. Email is
            # unique, so creating the account again would abort the whole
            # transaction; adopt the existing row instead and leave its
            # username alone so anyone already signing in with it still can.
            user = User.objects.filter(email=email).first()
        if user is None:
            user = User.objects.create(username=username, email=email)
            user.set_password(password)
            user.save(update_fields=["password"])
        profile, created = UserProfile.objects.get_or_create(user=user, defaults={"display_name": display_name, "location": location})
        if not created:
            # An adopted account already has a profile row, usually an empty one
            # created at registration. Fill only the blanks so the demo accounts
            # look the same either way, without overwriting anything a person set.
            blanks = []
            for field, value in (("display_name", display_name), ("location", location)):
                if not getattr(profile, field):
                    setattr(profile, field, value)
                    blanks.append(field)
            if blanks:
                profile.save(update_fields=blanks)
        return user

    def ensure_addresses(self, users):
        for username, recipient, phone, line1, line2, city, state_region, postcode in ADDRESSES:
            user = users[username]
            address, created = Address.objects.get_or_create(
                user=user,
                recipient_name=recipient,
                defaults={
                    "phone": phone,
                    "line1": line1,
                    "line2": line2,
                    "city": city,
                    "state_region": state_region,
                    "postcode": postcode,
                },
            )
            if created and not Address.objects.filter(user=user, is_default=True).exists():
                address.make_default()

    def ensure_listings(self, categories, users):
        listings = {}
        for title, description, price, condition, category, seller, listing_status, photo in LISTINGS:
            listing, _ = Listing.objects.get_or_create(
                title=title,
                seller=users[seller],
                defaults={
                    "description": description,
                    "price": price,
                    "item_condition": condition,
                    "category": categories[category],
                    "status": listing_status,
                },
            )
            ListingImage.objects.get_or_create(
                listing=listing,
                display_order=0,
                defaults={"image_url": f"https://images.unsplash.com/{photo}", "is_primary": True},
            )
            listings[title] = listing
        return listings

    def ensure_orders(self, listings, users):
        for title, buyer_username, actions, review in ORDERS:
            listing = listings[title]
            if Order.objects.filter(listing=listing).exists():
                continue
            buyer = users[buyer_username]
            seller = listing.seller
            address = Address.objects.filter(user=buyer).order_by("-is_default", "address_id").first()
            order = place_order(buyer=buyer, listing=listing, address=address)
            for action in actions:
                actor = buyer if TRANSITIONS[action].actor_role == "buyer" else seller
                apply_transition(order=order, actor=actor, action=action)
            if review is not None:
                rating, comment = review
                submit_review(order=order, actor=buyer, rating=rating, comment=comment)
