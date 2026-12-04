import os
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from accounts.models import User, UserProfile
from interactions.models import Comment
from marketplace.models import Category, Listing


class Command(BaseCommand):
    help = "Create a limited demo moderator and a labelled sample listing; never reset existing passwords."

    @transaction.atomic
    def handle(self, *args, **options):
        try:
            seller = User.objects.get(username="demo_seller")
            buyer = User.objects.get(username="demo_buyer")
        except User.DoesNotExist as exc:
            raise CommandError("Run seed_data first to create the demo seller and buyer.") from exc
        moderator = User.objects.filter(username="demo_moderator").first()
        if moderator is None:
            password = os.getenv("MODERATION_DEMO_PASSWORD", "")
            if not password:
                raise CommandError("Set MODERATION_DEMO_PASSWORD to create the new demo account.")
            try:
                validate_password(password)
            except ValidationError as exc:
                raise CommandError(" ".join(exc.messages)) from exc
            moderator = User.objects.create_user("demo_moderator", "demo_moderator@example.test", password)
            UserProfile.objects.create(user=moderator, display_name="Content Moderator")
            self.stdout.write("Created demo_moderator with the password supplied in the environment.")
        else:
            self.stdout.write("Reusing demo_moderator; password unchanged.")
        call_command("set_content_moderator", moderator.username, stdout=self.stdout)
        category, _ = Category.objects.get_or_create(category_name="Furniture")
        listing, created = Listing.objects.get_or_create(
            seller=seller, title="Moderation demo - Desk lamp",
            defaults={"category": category, "description": "A sample listing for testing removal and restoration. Existing orders are preserved.",
                      "price": "18.00", "item_condition": "good"},
        )
        if created:
            Comment.objects.create(listing=listing, sender=buyer, content="Moderation demo: sample spam comment to hide.")
            Comment.objects.create(listing=listing, sender=buyer, content="Does this lamp include a bulb?")
        self.stdout.write(f"Demo listing ID: {listing.pk}; existing content and moderation decisions preserved.")
