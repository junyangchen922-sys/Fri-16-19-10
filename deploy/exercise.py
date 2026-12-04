#!/usr/bin/env python3
"""Exercise A3 business APIs using explicitly created demonstration records.

Run only against the group's own deployment:
  python3 deploy/exercise.py https://HOST --accounts /private/accounts.json \
      --moderator /private/moderator.json --output /private/business.json \
      --create-demo-data

Accounts uses verify.py's five-user JSON format. Account 1 is the buyer,
account 2 the seller, and account 3 is an unrelated user. Moderator is a private
JSON object {"username": "...", "password": "..."}. All supplied users must
be dedicated test accounts without MFA. This script never resets passwords of
supplied users. It leaves clearly prefixed demo records for inspection and only
deletes a draft created by this invocation. It does not move real money.

The API rendering probe stores inert markup, not executable actions. Its success
does not prove browser XSS safety; browser/UI checks are explicitly outstanding.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import stat
import struct
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request
import uuid
import zlib

from verify import BODY_LIMIT, Client, Reply, TRACE_MARKERS, elapsed, load_accounts, validate_base_url


class CheckFailed(Exception):
    pass


def load_moderator(path):
    info = path.stat()
    if os.name == "posix" and (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077 or info.st_uid not in (0, os.getuid())):
        raise ValueError("The moderator file must be private and owned by you or root (chmod 600).")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("Could not read the private moderator JSON file.") from None
    if not isinstance(data, dict) or any(not isinstance(data.get(k), str) or not data[k].strip() for k in ("username", "password")):
        raise ValueError("The moderator file needs a username and password.")
    return {"username": data["username"].strip(), "password": data["password"]}


def small_png():
    """A fresh 32x32 RGB test fixture, with no external libraries or metadata."""
    def chunk(kind, payload):
        return struct.pack("!I", len(payload)) + kind + payload + struct.pack("!I", zlib.crc32(kind + payload) & 0xffffffff)
    color = secrets.token_bytes(3)
    pixels = (b"\x00" + color * 32) * 32
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack("!IIBBBBB", 32, 32, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b"")


class Session(Client):
    def csrf_headers(self):
        csrf = next((c.value for c in self.cookies if c.name == "csrftoken"), None)
        if not csrf:
            raise CheckFailed("csrf_cookie_missing")
        return {"X-CSRFToken": csrf, "Origin": self.base, "Referer": self.base + "/"}

    def api(self, path, method="GET", data=None):
        headers = self.csrf_headers() if method not in ("GET", "HEAD") else None
        return self.request("/api/v1/" + path, method=method, data=data, headers=headers)

    def upload(self, filename, content, mime):
        boundary = "A3" + uuid.uuid4().hex
        body = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n'.encode()
                + content + f"\r\n--{boundary}--\r\n".encode())
        headers = {**self.csrf_headers(), "Content-Type": "multipart/form-data; boundary=" + boundary}
        started = time.perf_counter()
        try:
            request = Request(self.base + "/api/v1/uploads", data=body, headers=headers, method="POST")
            try:
                response = self.opener.open(request, timeout=self.timeout)
            except HTTPError as exc:
                response = exc
            with response:
                content = response.read(BODY_LIMIT + 1)
                if len(content) > BODY_LIMIT:
                    return Reply(response.code, response.headers, b"", elapsed(started), "response_too_large")
                return Reply(response.code, response.headers, content, elapsed(started))
        except (URLError, TimeoutError, OSError):
            return Reply(None, {}, b"", elapsed(started), "connection_or_tls_error")


class Exercise:
    def __init__(self, base, accounts, moderator, timeout):
        self.base = base
        self.accounts = accounts
        self.moderator_credentials = moderator
        self.timeout = timeout
        self.tag = "A3-verify-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + secrets.token_hex(3)
        self.report = {
            "schema_version": 1, "base_url": base, "run_tag": self.tag,
            "started_at": datetime.now(timezone.utc).isoformat(), "checks": [],
            "created": {"listings": [], "addresses": [], "comments": [], "orders": [], "files": [], "users": [], "moderation_events": []},
            "deleted_test_listing_ids": [], "business_scope_passed": False,
            "full_a3_compliance_verified": False,
            "still_requires": ["Browser rendering/XSS and full UI interaction", "MFA enrollment, recovery and disable flows", "Reboot, database grants, SSH and credential-history inspection", "Report evidence and five-human use of the deployed website"],
        }

    def expect(self, name, reply, statuses=(200,), predicate=None):
        data = reply.json()
        trace = any(marker in reply.body for marker in TRACE_MARKERS)
        valid = reply.status in statuses and not reply.error and not trace
        if valid and predicate:
            try:
                valid = bool(predicate(data))
            except (KeyError, TypeError, ValueError, IndexError):
                valid = False
        self.report["checks"].append({"name": name, "result": "pass" if valid else "fail", "http_status": reply.status,
                                      "elapsed_ms": reply.elapsed_ms, "error": reply.error, "traceback_detected": trace})
        if not valid:
            raise CheckFailed(name)
        return data

    def login(self, label, account, moderator=False):
        session = Session(self.base, self.timeout)
        self.expect(label + "_csrf", session.api("auth/csrf"), predicate=lambda d: isinstance(d["csrfToken"], str))
        data = self.expect(label + "_login", session.api("auth/login", "POST", account),
                           predicate=lambda d: isinstance(d.get("user", {}).get("user_id"), int) and d["user"]["can_moderate"] is moderator)
        return session, data["user"]["user_id"]

    def address(self, session, role):
        data = self.expect(role + "_create_address", session.api("me/addresses", "POST", {
            "recipient_name": self.tag + " " + role, "phone": "0400000000", "line1": "1 Test Street",
            "line2": "Demonstration only", "city": "Sydney", "state_region": "NSW", "postcode": "2000", "country": "Australia",
        }), (201,), lambda d: isinstance(d["address_id"], int))
        self.report["created"]["addresses"].append(data["address_id"])
        return data["address_id"]

    def listing(self, suffix, price="19.95", status="active", image=None):
        payload = {"title": self.tag + " " + suffix, "description": "Dedicated A3 verification item. No real sale or money.",
                   "price": price, "category_id": self.category_id, "item_condition": "good", "status": status}
        if image:
            payload["images"] = [{"file_id": image, "is_primary": True}]
        data = self.expect("create_listing_" + suffix, self.seller.api("listings", "POST", payload), (201,), lambda d: isinstance(d["listing_id"], int))
        self.report["created"]["listings"].append(data["listing_id"])
        return data["listing_id"]

    def order(self, listing, suffix):
        if listing not in self.report["created"]["listings"]:
            raise CheckFailed("refused_to_order_a_preexisting_listing")
        data = self.expect("place_order_" + suffix, self.buyer.api("orders", "POST", {"listing_id": listing, "address_id": self.buyer_address}),
                           (201,), lambda d: d["status"] == "to_pay")
        self.report["created"]["orders"].append(data["order_id"])
        return data

    def transition(self, session, order, action, state, status=200):
        if order not in self.report["created"]["orders"]:
            raise CheckFailed("refused_to_modify_a_preexisting_order")
        return self.expect(f"order_{order}_{action}_{status}", session.api(f"orders/{order}/transitions", "POST", {"action": action}),
                           (status,), (lambda d: d["status"] == state) if status == 200 else None)

    def moderation(self, kind, target, action):
        data = self.expect(f"moderate_{kind}_{action}", self.moderator.api(f"management/{kind}/{target}/actions", "POST",
                           {"action": action, "reason": self.tag + " verification"}), predicate=lambda d: d["action"] == action)
        self.report["created"]["moderation_events"].append(data["id"])

    def registration(self):
        password = "A3!" + secrets.token_urlsafe(24) + "9z"
        name = "a3_" + secrets.token_hex(8)
        fresh = Session(self.base, self.timeout)
        self.expect("registration_csrf", fresh.api("auth/csrf"))
        registered = self.expect("register_without_role_escalation", fresh.api("auth/register", "POST", {
            "username": name, "email": name + "@example.invalid", "password": password, "password_confirmation": password,
            "display_name": self.tag + " registered", "is_staff": True, "is_superuser": True, "can_moderate": True,
        }), (201,), lambda d: d["user"]["can_moderate"] is False)
        self.report["created"]["users"].append(registered["user"]["user_id"])
        fresh, _ = self.login("registered_user", {"username": name, "password": password})
        self.expect("edit_own_profile_without_role_escalation", fresh.api("auth/me", "PATCH", {
            "display_name": self.tag + " updated", "bio": "Dedicated verification account", "can_moderate": True,
            "is_superuser": True, "is_staff": True,
        }), predicate=lambda d: d["can_moderate"] is False and d["profile"]["display_name"].endswith("updated"))
        self.expect("registered_user_management_denied", fresh.api("management/listings"), (403,))
        next_password = "A3!" + secrets.token_urlsafe(24) + "4x"
        self.expect("change_new_account_password", fresh.api("auth/password", "POST", {
            "current_password": password, "new_password": next_password, "new_password_confirmation": next_password,
        }))
        self.expect("logout_new_account", fresh.api("auth/logout", "POST", {}))
        self.expect("logged_out_identity_denied", fresh.api("auth/me"), (401, 403))
        fresh, _ = self.login("changed_password", {"username": name, "password": next_password})
        self.expect("final_logout_new_account", fresh.api("auth/logout", "POST", {}))

    def run(self):
        try:
            self.buyer, buyer_id = self.login("buyer", self.accounts[0])
            self.seller, seller_id = self.login("seller", self.accounts[1])
            self.other, other_id = self.login("unrelated_user", self.accounts[2])
            self.moderator, moderator_id = self.login("moderator", self.moderator_credentials, moderator=True)
            if len({buyer_id, seller_id, other_id, moderator_id}) != 4:
                raise CheckFailed("roles_must_be_different_accounts")
            categories = self.expect("list_categories", self.buyer.api("categories"))
            categories = categories["results"] if isinstance(categories, dict) else categories
            if not isinstance(categories, list) or not categories or not isinstance(categories[0].get("category_id"), int):
                raise CheckFailed("at_least_one_category_is_required")
            self.category_id = categories[0]["category_id"]
            self.registration()
            self.buyer_address = self.address(self.buyer, "buyer")
            seller_address = self.address(self.seller, "seller")
            self.expect("foreign_address_read_denied", self.seller.api(f"me/addresses/{self.buyer_address}"), (404,))

            uploaded = self.expect("upload_png", self.seller.upload(self.tag + ".png", small_png(), "image/png"), (200, 201),
                                   lambda d: isinstance(d["file_id"], int) and d["width"] == 32 and d["height"] == 32)
            file_id = uploaded["file_id"]
            self.report["created"]["files"].append(file_id)
            media = urlsplit(uploaded["url"])
            origin = urlsplit(self.base)
            if media.scheme != "https" or media.netloc != origin.netloc or not media.path.startswith("/media/") or media.query or media.fragment:
                raise CheckFailed("uploaded_image_must_use_same_origin_https")
            image_reply = self.seller.request(media.path)
            self.expect("uploaded_image_served", image_reply, predicate=None)
            if not image_reply.headers.get("Content-Type", "").startswith("image/") or not image_reply.body.startswith(b"\x89PNG"):
                raise CheckFailed("uploaded_image_response_is_not_png")
            self.expect("reject_svg_upload", self.seller.upload("probe.svg", b'<svg xmlns="http://www.w3.org/2000/svg"/>', "image/svg+xml"), (400,))

            completed_listing = self.listing("purchase", image=file_id)
            refund_listing = self.listing("refund", "25.00")
            cancel_listing = self.listing("cancel", "3.50")
            draft = self.listing("draft", "7.00", status="draft")
            self.expect("draft_hidden_from_buyer", self.buyer.api(f"listings/{draft}"), (404,))
            self.expect("edit_own_listing", self.seller.api(f"listings/{draft}", "PATCH", {"title": self.tag + " edited draft", "price": "8.00"}),
                        predicate=lambda d: d["price"] == "8.00")
            self.expect("delete_own_unused_draft", self.seller.api(f"listings/{draft}", "DELETE"), (204,))
            self.report["deleted_test_listing_ids"].append(draft)
            self.expect("deleted_draft_not_found", self.seller.api(f"listings/{draft}"), (404,))
            self.expect("foreign_listing_edit_denied", self.buyer.api(f"listings/{completed_listing}", "PATCH", {}), (403,))
            self.expect("referenced_upload_delete_denied", self.seller.api(f"uploads/{file_id}", "DELETE"), (409,))
            query = urlencode({"q": self.tag, "ordering": "price", "category": self.category_id})
            self.expect("search_category_price_sort", self.buyer.api("listings?" + query), predicate=lambda d: [row["listing_id"] for row in d["results"]] == [cancel_listing, completed_listing, refund_listing])
            self.expect("literal_sql_like_search_does_not_expand_results", self.buyer.api("listings?" + urlencode({"q": self.tag + "' OR 1=1--"})),
                        predicate=lambda d: d["count"] == 0)

            favourite = self.expect("add_favourite", self.buyer.api(f"listings/{completed_listing}/favourite", "POST", {}), predicate=lambda d: d["favourited"] is True)
            self.expect("favourite_is_idempotent", self.buyer.api(f"listings/{completed_listing}/favourite", "POST", {}), predicate=lambda d: d["favourite_id"] == favourite["favourite_id"])
            self.expect("saved_collection_contains_listing", self.buyer.api("me/favourites?page_size=100"), predicate=lambda d: any(row["listing_id"] == completed_listing for row in d["results"]))
            inert_markup = "<script>/* " + self.tag + " inert rendering probe */</script>"
            comment = self.expect("post_comment_as_buyer", self.buyer.api(f"listings/{completed_listing}/comments", "POST", {"content": inert_markup}),
                                  (201,), lambda d: d["sender"]["user_id"] == buyer_id and d["content"] == inert_markup)
            comment_id = comment["comment_id"]
            self.report["created"]["comments"].append(comment_id)
            self.report["markup_probe_note"] = "API stored inert markup as text. Verify the React page displays text without creating a script element; this API test alone does not establish XSS protection."
            self.expect("blank_comment_rejected", self.buyer.api(f"listings/{completed_listing}/comments", "POST", {"content": "   "}), (400,))
            self.expect("ordinary_user_moderation_denied", self.buyer.api(f"management/comments/{comment_id}/actions", "POST", {"action": "hide", "reason": "test"}), (403,))
            self.expect("moderation_reason_required", self.moderator.api(f"management/comments/{comment_id}/actions", "POST", {"action": "hide", "reason": ""}), (400,))
            self.moderation("comments", comment_id, "hide")
            for label, session in (("buyer", self.buyer), ("seller", self.seller)):
                self.expect(label + "_cannot_see_hidden_comment", session.api(f"listings/{completed_listing}/comments"), predicate=lambda d: not any(row["comment_id"] == comment_id for row in d["results"]))
            self.moderation("comments", comment_id, "restore")
            self.expect("restored_comment_visible", self.buyer.api(f"listings/{completed_listing}/comments"), predicate=lambda d: any(row["comment_id"] == comment_id for row in d["results"]))
            self.moderation("listings", completed_listing, "hide")
            self.expect("hidden_listing_not_public", self.buyer.api(f"listings/{completed_listing}"), (404,))
            self.expect("hidden_listing_not_buyable", self.buyer.api("orders", "POST", {"listing_id": completed_listing, "address_id": self.buyer_address}), (409,))
            self.expect("seller_cannot_clear_moderation_flag", self.seller.api(f"listings/{completed_listing}", "PATCH", {"moderation_hidden": False}), predicate=lambda d: d["moderation_hidden"] is True)
            self.moderation("listings", completed_listing, "restore")
            self.expect("restored_listing_visible", self.buyer.api(f"listings/{completed_listing}"), predicate=lambda d: d["moderation_hidden"] is False)
            self.expect("moderation_audit_recorded", self.moderator.api("management/history?page_size=100"), predicate=lambda d: set(self.report["created"]["moderation_events"]).issubset({row["id"] for row in d["results"]}))
            self.expect("remove_favourite", self.buyer.api(f"listings/{completed_listing}/favourite", "DELETE"), (204,))

            self.expect("cannot_order_using_foreign_address", self.buyer.api("orders", "POST", {"listing_id": completed_listing, "address_id": seller_address}), (400,))
            self.expect("cannot_purchase_own_listing", self.seller.api("orders", "POST", {"listing_id": completed_listing, "address_id": seller_address}), (409,))
            placed = self.order(completed_listing, "complete")
            order_id = placed["order_id"]
            self.expect("unrelated_order_read_denied", self.other.api(f"orders/{order_id}"), (403,))
            self.expect("duplicate_open_order_denied", self.buyer.api("orders", "POST", {"listing_id": completed_listing, "address_id": self.buyer_address}), (409,))
            self.expect("ordered_listing_delete_denied", self.seller.api(f"listings/{completed_listing}", "DELETE"), (409,))
            self.expect("update_own_test_address", self.buyer.api(f"me/addresses/{self.buyer_address}", "PATCH", {"line1": "2 Updated Test Street"}))
            self.expect("order_preserves_price_and_address_snapshot", self.buyer.api(f"orders/{order_id}"), predicate=lambda d: d["unit_price"] == "19.95" and d["shipping_snapshot"] == placed["shipping_snapshot"])
            self.transition(self.seller, order_id, "pay", None, 403)
            self.transition(self.buyer, order_id, "confirm", None, 409)
            self.transition(self.buyer, order_id, "pay", "to_ship")
            self.transition(self.buyer, order_id, "ship", None, 403)
            self.transition(self.seller, order_id, "ship", "to_receive")
            self.transition(self.buyer, order_id, "confirm", "to_review")
            self.expect("review_completes_purchase", self.buyer.api(f"orders/{order_id}/review", "POST", {"rating": 5, "comment": self.tag + " simulated purchase"}),
                        (201,), lambda d: d["status"] == "completed" and d["review"]["rating"] == 5 and len(d["events"]) >= 5)
            self.expect("duplicate_review_denied", self.buyer.api(f"orders/{order_id}/review", "POST", {"rating": 4, "comment": "duplicate"}), (409,))
            refunded = self.order(refund_listing, "refund")["order_id"]
            self.transition(self.buyer, refunded, "pay", "to_ship")
            self.transition(self.buyer, refunded, "refund", "refund_requested")
            self.transition(self.buyer, refunded, "approve_refund", None, 403)
            self.transition(self.seller, refunded, "approve_refund", "refunded")
            self.expect("refunded_listing_returns_to_market", self.buyer.api(f"listings/{refund_listing}"), predicate=lambda d: d["status"] == "active")
            cancelled = self.order(cancel_listing, "cancel")["order_id"]
            self.transition(self.buyer, cancelled, "cancel", "cancelled")
            self.expect("cancelled_listing_returns_to_market", self.buyer.api(f"listings/{cancel_listing}"), predicate=lambda d: d["status"] == "active")
            self.expect("invalid_isbn_rejected", self.seller.api("books/lookup?isbn=invalid"), (400,))
            self.expect("open_library_isbn_lookup", self.seller.api("books/lookup?isbn=9780140328721"), predicate=lambda d: isinstance(d, dict))
            self.report["business_scope_passed"] = True
        except CheckFailed as exc:
            self.report["stopped_at"] = str(exc)
        except Exception:
            # Never serialize arbitrary exceptions: they can include credentials.
            self.report["stopped_at"] = "verification_internal_error"
        self.report["finished_at"] = datetime.now(timezone.utc).isoformat()
        return self.report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base_url")
    parser.add_argument("--accounts", type=Path, required=True)
    parser.add_argument("--moderator", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=20)
    parser.add_argument("--create-demo-data", action="store_true", help="Explicitly allow this run to create tagged demonstration records")
    args = parser.parse_args(argv)
    try:
        if not args.create_demo_data:
            raise ValueError("This test creates tagged demonstration records; pass --create-demo-data to proceed.")
        if not 1 <= args.timeout <= 120:
            raise ValueError("Use a timeout between 1 and 120 seconds.")
        if args.output.resolve() in (args.accounts.resolve(), args.moderator.resolve()):
            raise ValueError("The report must not overwrite a credentials file.")
        base = validate_base_url(args.base_url)
        accounts = load_accounts(args.accounts)
        moderator = load_moderator(args.moderator)
    except (ValueError, OSError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "Could not access a private input file.")
    report = Exercise(base, accounts, moderator, args.timeout).run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if os.name == "posix":
        args.output.chmod(0o600)
    print(json.dumps({"business_scope_passed": report["business_scope_passed"], "run_tag": report["run_tag"],
                      "checks_recorded": len(report["checks"]), "stopped_at": report.get("stopped_at"), "full_a3_compliance_verified": False}))
    return 0 if report["business_scope_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
