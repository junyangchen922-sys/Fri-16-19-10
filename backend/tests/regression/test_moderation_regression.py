from io import StringIO
from django.contrib.auth.models import Permission
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import User
from interactions.models import Comment
from marketplace.models import Listing
from marketplace.serializers import ListingSerializer
from moderation.models import ModerationEvent
from orders.models import Order
from orders.services import place_order, OrderConflict
from tests.factories import make_user, make_listing, make_comment, make_favourite, make_address, make_order


class ModerationRegressionTests(TestCase):
    def setUp(self):
        self.seller = make_user("seller")
        self.buyer = make_user("buyer")
        self.moderator = make_user("moderator")
        call_command("set_content_moderator", "moderator", stdout=StringIO())
        self.listing = make_listing(self.seller)
        self.comment = make_comment(self.listing, self.buyer)
        self.client = APIClient()
        self.client.force_authenticate(self.moderator)

    def action(self, kind="listings", pk=None, action="hide", reason="Violates marketplace rules", **extra):
        pk = pk or (self.listing.pk if kind == "listings" else self.comment.pk)
        return self.client.post(f"/api/v1/management/{kind}/{pk}/actions", {"action": action, "reason": reason, **extra}, format="json")

    def test_permissions_on_every_endpoint(self):
        paths = ["listings", "comments", "history"]
        for user, expected in [(None, 401), (self.buyer, 403)]:
            self.client.force_authenticate(user)
            for path in paths:
                with self.subTest(user=user, path=path):
                    self.assertEqual(self.client.get(f"/api/v1/management/{path}").status_code, expected)
            self.assertEqual(self.action().status_code, expected)
            self.assertEqual(self.action("comments").status_code, expected)
        self.assertFalse(ModerationEvent.objects.exists())

    def test_staff_flag_alone_is_not_a_moderation_role(self):
        self.buyer.is_staff = True
        self.buyer.save()
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.get("/api/v1/management/listings").status_code, 403)

    def test_moderator_has_limited_permissions_and_can_be_revoked(self):
        self.moderator.refresh_from_db()
        self.assertFalse(self.moderator.is_staff)
        self.assertFalse(self.moderator.is_superuser)
        self.assertFalse(self.moderator.has_perm("accounts.change_user"))
        self.assertTrue(self.client.get("/api/v1/auth/me").data["can_moderate"])
        call_command("set_content_moderator", "moderator", revoke=True, stdout=StringIO())
        self.client.force_authenticate(User.objects.get(pk=self.moderator.pk))
        self.assertEqual(self.client.get("/api/v1/management/listings").status_code, 403)
        self.assertFalse(self.client.get("/api/v1/auth/me").data["can_moderate"])

    def test_profile_and_registration_cannot_escalate_roles(self):
        self.client.force_authenticate(self.buyer)
        payload = {"can_moderate": True, "is_staff": True, "is_superuser": True, "groups": [1]}
        self.client.patch("/api/v1/auth/me", payload, format="json")
        self.buyer.refresh_from_db()
        self.assertFalse(self.buyer.is_staff)
        self.assertFalse(self.buyer.is_superuser)
        self.assertFalse(self.buyer.groups.exists())
        self.assertEqual(self.action().status_code, 403)
        self.client.force_authenticate(None)
        response = self.client.post("/api/v1/auth/register", {**payload, "username": "newuser", "email": "new@example.com", "password": "Password123!", "password_confirmation": "Password123!"}, format="json")
        self.assertEqual(response.status_code, 201)
        created = User.objects.get(username="newuser")
        self.assertFalse(created.has_perm("moderation.moderate_content"))
        self.assertFalse(created.is_staff)

    def test_hidden_listing_is_blocked_across_public_paths_and_restore_works(self):
        make_favourite(self.buyer, self.listing)
        address = make_address(self.buyer)
        self.assertEqual(self.action().status_code, 200)
        self.client.force_authenticate(self.buyer)
        for path in ["listings", "me/favourites"]:
            self.assertEqual(self.client.get(f"/api/v1/{path}").data["count"], 0)
        self.assertEqual(self.client.get("/api/v1/me/summary").data["saved"], 0)
        self.assertEqual(self.client.get(f"/api/v1/listings/{self.listing.pk}").status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/listings/{self.listing.pk}/comments").status_code, 404)
        self.assertEqual(self.client.post(f"/api/v1/listings/{self.listing.pk}/comments", {"content": "hello"}).status_code, 404)
        self.assertEqual(self.client.post(f"/api/v1/listings/{self.listing.pk}/favourite").status_code, 404)
        self.assertEqual(self.client.post("/api/v1/orders", {"listing_id": self.listing.pk, "address_id": address.pk}).status_code, 409)
        self.assertFalse(Order.objects.exists())
        self.client.force_authenticate(self.moderator)
        self.assertEqual(self.action(action="restore", reason="Corrected content").status_code, 200)
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.client.get("/api/v1/listings").data["count"], 1)
        self.assertEqual(self.client.get(f"/api/v1/listings/{self.listing.pk}").data["moderation_reason"], "")
        self.assertEqual(self.client.get("/api/v1/me/favourites").data["count"], 1)
        self.assertEqual(self.client.post("/api/v1/orders", {"listing_id": self.listing.pk, "address_id": address.pk}).status_code, 201)

    def test_seller_can_read_reason_and_edit_but_cannot_restore(self):
        self.action()
        self.client.force_authenticate(self.seller)
        response = self.client.get(f"/api/v1/listings/{self.listing.pk}")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["moderation_hidden"])
        response = self.client.patch(f"/api/v1/listings/{self.listing.pk}", {"title": "Revised title", "moderation_hidden": False, "moderation_reason": ""}, format="json")
        self.assertEqual(response.status_code, 200)
        self.listing.refresh_from_db()
        self.assertTrue(self.listing.moderation_hidden)
        self.assertEqual(self.listing.moderation_reason, "Violates marketplace rules")
        self.assertEqual(self.client.get("/api/v1/me/listings").data["count"], 1)

    def test_stale_seller_edit_cannot_overwrite_moderation(self):
        stale = Listing.objects.get(pk=self.listing.pk)
        self.action()
        serializer = ListingSerializer(instance=stale, data={"title": "New title"}, partial=True)
        self.assertTrue(serializer.is_valid())
        serializer.save()
        self.listing.refresh_from_db()
        self.assertTrue(self.listing.moderation_hidden)

    def test_stale_checkout_cannot_buy_a_hidden_listing(self):
        stale = Listing.objects.get(pk=self.listing.pk)
        self.action()
        with self.assertRaises(OrderConflict):
            place_order(buyer=self.buyer, listing=stale)
        self.assertFalse(Order.objects.exists())

    def test_orders_and_trading_states_survive_moderation(self):
        for state in [Order.Status.TO_PAY, Order.Status.TO_SHIP, Order.Status.COMPLETED]:
            with self.subTest(state=state):
                listing = make_listing(self.seller, title=state)
                order = make_order(self.buyer, listing, status=state)
                listing.refresh_from_db()
                original = listing.status
                self.assertEqual(self.action(pk=listing.pk).status_code, 200)
                self.assertEqual(self.action(pk=listing.pk, action="restore").status_code, 200)
                listing.refresh_from_db(); order.refresh_from_db()
                self.assertEqual(listing.status, original)
                self.assertEqual(order.status, state)

    def test_refund_does_not_unhide_listing(self):
        order = make_order(self.buyer, self.listing, status=Order.Status.TO_SHIP)
        self.action()
        self.client.force_authenticate(self.buyer)
        response = self.client.post(f"/api/v1/orders/{order.pk}/transitions", {"action": "refund"})
        self.assertEqual(response.status_code, 200)
        self.listing.refresh_from_db()
        self.assertTrue(self.listing.moderation_hidden)
        self.assertEqual(self.listing.status, Listing.Status.RESERVED)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REFUND_REQUESTED)
        self.client.force_authenticate(self.seller)
        response = self.client.post(f"/api/v1/orders/{order.pk}/transitions", {"action": "approve_refund"})
        self.assertEqual(response.status_code, 200)
        self.listing.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.REFUNDED)
        self.assertTrue(self.listing.moderation_hidden)
        self.assertEqual(self.listing.status, Listing.Status.ACTIVE)
        self.assertEqual(self.client.get("/api/v1/listings").data["count"], 0)

    def test_comment_hide_restore_and_audit(self):
        make_comment(self.listing, self.seller, content="Visible response")
        self.assertEqual(self.action("comments", reason="Spam").status_code, 200)
        self.client.force_authenticate(self.buyer)
        response = self.client.get(f"/api/v1/listings/{self.listing.pk}/comments")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["content"], "Visible response")
        self.client.force_authenticate(self.moderator)
        self.assertEqual(self.action("comments", action="restore", reason="False positive").status_code, 200)
        self.assertEqual(self.client.get(f"/api/v1/listings/{self.listing.pk}/comments").data["count"], 2)
        history = self.client.get("/api/v1/management/history").data["results"]
        self.assertEqual([row["action"] for row in history], ["restore", "hide"])
        self.assertEqual(history[0]["actor_name"], "moderator")
        self.assertEqual(history[0]["reason"], "False positive")
        self.assertTrue(history[0]["created_at"])

    def test_duplicate_actions_rejected_without_duplicate_history(self):
        self.assertEqual(self.action().status_code, 200)
        self.assertEqual(self.action().status_code, 409)
        self.assertEqual(ModerationEvent.objects.count(), 1)
        self.assertEqual(self.action(action="restore").status_code, 200)
        self.assertEqual(self.action(action="restore").status_code, 409)
        self.assertEqual(ModerationEvent.objects.count(), 2)

    def test_bad_payload_and_missing_targets_do_not_mutate(self):
        for reason in ["", "   ", "x" * 501]:
            self.assertEqual(self.action(reason=reason).status_code, 400)
        self.assertEqual(self.action(action="delete").status_code, 400)
        self.assertEqual(self.action(is_superuser=True).status_code, 400)
        self.assertEqual(self.action(pk=999999).status_code, 404)
        self.assertEqual(self.action("comments", pk=999999).status_code, 404)
        self.assertFalse(ModerationEvent.objects.exists())

    def test_search_filters_and_pagination(self):
        for index in range(23):
            make_listing(self.seller, title=f"Other {index}")
        self.action()
        response = self.client.get("/api/v1/management/listings")
        self.assertEqual(response.data["count"], 24)
        self.assertIsNotNone(response.data["next"])
        self.assertEqual(len(self.client.get("/api/v1/management/listings?page=2").data["results"]), 4)
        response = self.client.get("/api/v1/management/listings?q=Django&visibility=hidden&status=active")
        self.assertEqual(response.data["count"], 1)
        self.assertTrue(response.data["results"][0]["moderation_hidden"])
        self.assertEqual(self.client.get("/api/v1/management/listings?visibility=visible").data["count"], 23)
        self.assertEqual(self.client.get("/api/v1/management/listings?visibility=invalid").status_code, 400)
        self.assertEqual(self.client.get("/api/v1/management/listings?status=invalid").status_code, 400)
        self.assertEqual(self.client.get("/api/v1/management/comments?q=buyer").data["count"], 1)
        self.assertEqual(self.client.get("/api/v1/management/comments?q=not-found").data["count"], 0)

    def test_audit_survives_content_deletion_and_is_read_only(self):
        self.action("comments")
        self.comment.delete()
        event = ModerationEvent.objects.get()
        self.assertEqual(event.target_label, "Is this still available?")
        for method in [self.client.post, self.client.patch, self.client.delete]:
            self.assertEqual(method("/api/v1/management/history").status_code, 405)
        self.assertEqual(self.client.delete(f"/api/v1/management/listings/{self.listing.pk}/actions").status_code, 405)

    def test_real_session_requires_csrf_for_moderation(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertTrue(client.login(username="moderator", password="Password123!"))
        url = f"/api/v1/management/listings/{self.listing.pk}/actions"
        self.assertEqual(client.post(url, {"action": "hide", "reason": "Spam"}).status_code, 403)
        token = client.get("/api/v1/auth/csrf").data["csrfToken"]
        self.assertEqual(client.post(url, {"action": "hide", "reason": "Spam"}, HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(client.post("/api/v1/auth/logout", HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(client.get("/api/v1/management/listings").status_code, 401)

    def test_detail_preserves_both_draft_and_moderation_visibility(self):
        for state in [Listing.Status.ACTIVE, Listing.Status.DRAFT]:
            for hidden in [False, True]:
                listing = make_listing(self.seller, status=state)
                listing.moderation_hidden = hidden
                listing.save(update_fields=["moderation_hidden"])
                url = f"/api/v1/listings/{listing.pk}"
                with self.subTest(state=state, hidden=hidden):
                    self.client.force_authenticate(self.buyer)
                    expected = 200 if state == Listing.Status.ACTIVE and not hidden else 404
                    self.assertEqual(self.client.get(url).status_code, expected)
                    self.client.force_authenticate(self.seller)
                    self.assertEqual(self.client.get(url).status_code, 200)
