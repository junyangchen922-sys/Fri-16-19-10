# Backend Implementation Plan — Account Centre (Phase 2)

Companion: [frontend/docs/ACCOUNT_CENTER_PLAN.md](../../frontend/docs/ACCOUNT_CENTER_PLAN.md).
Related: [IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md), which covers the avatar and listing photos.
Baseline: commit `dfc2d73`, seven ERD tables, 147 passing tests.

## 1. Goal

The prototype's account sidebar (`frontend/legacy-prototype/app.js`, `accountSidebar()`) offers eight
destinations. Two of them are backed by the current API; six are static mock-ups:

| Sidebar entry | Prototype source | Current API | Work required |
| --- | --- | --- | --- |
| My profile | `overviewPanel()` | partial | counts, completeness, sold-this-month |
| For sale | `orderPanel('for-sale')` | `GET /me/listings` | listing status and tab filter |
| Sold | `orderPanel('sold')` | none | order table |
| Purchased | `orderPanel('purchased')` | none | order table |
| Saved items | `savedPanel()` | `GET /me/favourites` | none |
| Personal details | `settingsPanel('details')` | `PATCH /auth/me` | bio, avatar, email change |
| Account & security | `settingsPanel('security')` | none | password change, sign-in facts, alert preference |
| Addresses | `settingsPanel('addresses')` | none | address table |

Phase 1 deliberately left orders and delivery out of scope because the assignment report scopes the
MVP that way. This phase adds them because the sidebar cannot work without them; the assignment
schema stays intact and every new table is additive.

## 2. Schema changes

```mermaid
erDiagram
    USERS ||--o| USER_PROFILES : has
    USERS ||--o{ ADDRESSES : keeps
    USERS ||--o{ LISTINGS : sells
    USERS ||--o{ ORDERS : buys
    LISTINGS ||--o{ ORDERS : fulfils
    ADDRESSES ||--o{ ORDERS : "ships to"
    ORDERS ||--o{ ORDER_EVENTS : records
    ORDERS ||--o| ORDER_REVIEWS : receives
```

### 2.1 `accounts.UserProfile` (existing table, new columns)

`bio` `TextField(blank=True, max_length=500)`, `avatar_url` `URLField(blank=True)`,
`new_device_alerts` `BooleanField(default=True)`, `password_updated_at` `DateTimeField(null=True)`.
The avatar also gains an `avatar_file` foreign key to the uploaded-file table, planned in
[IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md).

The credential timestamp and the notification preference sit on the profile rather than on `USERS`
so the assignment's `USERS` table keeps exactly the columns the ERD draws.

### 2.2 `accounts.Address` (new)

`address_id` PK, `user` FK CASCADE, `recipient_name` (150), `phone` (32), `line1` (255),
`line2` (255, blank), `city` (100), `state_region` (100), `postcode` (20),
`country` (100, default `Australia`), `is_default` bool, `created_at`.

Constraint `unique_default_address_per_user`: `UniqueConstraint(fields=['user'],
condition=Q(is_default=True))`. Promoting an address clears the previous default inside one
transaction. The first address a user saves becomes the default automatically.

### 2.3 `marketplace.Listing` (existing table, new column)

`status` `CharField(max_length=12, choices=…, default='active', db_index=True)` with
`active`, `reserved`, `sold`, `draft`.

`GET /listings` returns `active` only. `draft` is visible to its owner through `GET /me/listings`.
`reserved` and `sold` are set by the order state machine, never by the client. Migration backfills
every existing row to `active`.

### 2.4 `orders.Order` (new app, new table)

`order_id` PK; `listing` FK PROTECT; `buyer` FK PROTECT; `seller` FK PROTECT (copied from the
listing at purchase time so the record survives later edits); `unit_price` `Decimal(10,2)` snapshot
of the listing price; `status` from `to_pay`, `to_ship`, `to_receive`, `to_review`, `completed`,
`refunded`, `cancelled`; `shipping_address` FK SET_NULL; `shipping_snapshot` TextField holding the
rendered address at checkout; `created_at`; `updated_at`.

Constraints: `order_price_non_negative` (`unit_price >= 0`), `order_buyer_is_not_seller`
(`~Q(buyer=F('seller'))`), and `unique_open_order_per_listing`, a partial unique index on `listing`
where `status IN (to_pay, to_ship, to_receive, to_review)`, so one item cannot be sold twice.

`shipping_snapshot` exists because an order must not change when the buyer later edits or deletes
the address it was shipped to.

### 2.5 `orders.OrderEvent` (new)

`event_id` PK, `order` FK CASCADE, `from_status`, `to_status`, `actor` FK PROTECT, `note` (255,
blank), `created_at`. One row per transition, which is what feeds the order card's detail line
("Delivered Aug 22") and gives the marker an audit trail instead of seven nullable timestamps.

### 2.6 `orders.OrderReview` (new)

`review_id` PK, `order` OneToOne PROTECT, `rating` `PositiveSmallIntegerField` with a
`review_rating_between_1_and_5` check, `comment` (500, blank), `created_at`. The reviewer is
`order.buyer` and the subject is `order.seller`, so a seller's rating becomes the average of their
reviews. This replaces the hard-coded `4.9` the prototype printed on the listing detail seller card.

## 3. Order state machine

```mermaid
stateDiagram-v2
    [*] --> to_pay: buyer places order
    to_pay --> to_ship: buyer pays
    to_pay --> cancelled: buyer cancels
    to_ship --> to_receive: seller ships
    to_ship --> refunded: buyer requests refund
    to_receive --> to_review: buyer confirms delivery
    to_receive --> refunded: buyer requests refund
    to_review --> completed: buyer leaves review
```

Listing side effects: placing an order sets `reserved`; confirming delivery sets `sold`; cancelling
or refunding returns the listing to `active`. Payment is an explicit mock transition with no gateway
behind it, and both the API reference and the report will say so.

Every transition checks the actor's role. Only the buyer may pay, cancel, confirm and review; only
the seller may ship. An authenticated stranger gets 403, an unknown order 404, and a transition that
the current status does not allow 409 with the current status in the body.

## 4. Endpoints

All under `/api/v1`, session-authenticated, optional trailing slash, same envelope and page size.

| Method | Path | Behaviour |
| --- | --- | --- |
| `GET` | `/me/summary` | sidebar counts (`for_sale`, `sold`, `purchased`, `saved`), `profile_completeness` with the list of missing fields, `sold_this_month` |
| `PATCH` | `/auth/me` | extended to `email`, `bio`, `avatar_url`, `new_device_alerts` alongside the existing profile fields |
| `POST` | `/auth/password` | `current_password`, `new_password`, `new_password_confirmation`; rotates the session with `update_session_auth_hash` and stamps `password_updated_at` |
| `GET` | `/me/addresses` | list, default first |
| `POST` | `/me/addresses` | create |
| `GET/PATCH/DELETE` | `/me/addresses/{id}` | owner only; deleting the default promotes the next address |
| `POST` | `/me/addresses/{id}/default` | promote |
| `POST` | `/orders` | `{listing_id, address_id}`; 409 when the listing is the buyer's own, not `active`, or already has an open order |
| `GET` | `/me/purchases` | buyer view, `?status=` filter |
| `GET` | `/me/sales` | seller view, `?status=` filter |
| `GET` | `/orders/{id}` | buyer or seller only |
| `POST` | `/orders/{id}/transitions` | `{action}` from `pay`, `ship`, `confirm`, `cancel`, `refund` |
| `POST` | `/orders/{id}/review` | `{rating, comment}`; moves the order to `completed` |

`GET /auth/me` grows `last_login`, `password_updated_at`, `new_device_alerts`, `bio`, `avatar_url`
and `seller_rating`, which keeps the security panel and the personal details form on one request.
`GET /me/listings` accepts `?status=`. `ListingSerializer` gains `status` plus `seller.rating` and
`seller.review_count`. `DELETE /listings/{id}` answers 409 when any order references the listing,
because `Order.listing` is PROTECT.

## 5. Files

New app `backend/src/orders/` with `models.py`, `serializers.py`, `services.py` (the transition
table and its side effects, kept out of the views so it can be unit-tested directly), `views.py`,
`urls.py`, `admin.py`, `migrations/0001_initial.py`. Edits to `accounts` (address model,
serializers, views, urls, migration `0002`), `marketplace` (status field, serializer, queryset
filter, delete guard, migration `0002`), `config/settings.py` (`INSTALLED_APPS`) and
`config/urls.py`.

`seed_data` gains two more demo users, three addresses, one draft and one reserved listing, and six
orders spread across `to_pay`, `to_ship`, `to_receive`, `to_review`, `completed` and `refunded`,
with matching events and two reviews, so every sidebar tab has content on a fresh database.

## 6. Tests

Unit tests for the address default constraint, the listing status transitions, the order
constraints (self-purchase, duplicate open order, rating bounds), the completeness calculation and
each serializer. Regression tests for the whole purchase path, the role matrix on every transition,
the tab filters, the password change including session survival, address CRUD with default
promotion, and the 401/403/404/409 contract on all new routes. Roughly 45 new tests, taking the
backend suite past 190.

## 7. Sequencing

Schema and migrations first, then the service layer with its unit tests, then the endpoints with
regression tests, then seed data, then the API reference in both READMEs and an updated
implementation report. Commits stay per-phase and conventional: `feat(orders): add order, event and
review models`, `feat(api): expose account centre endpoints`, `test: cover the order state machine`,
`docs: document the account centre API`.

## 8. Deliberate exclusions

No payment gateway, no shipment tracking integration, no messaging (the prototype's "Messages"
header link stays out of scope), and no follower graph. The popover's "5 followers
· 7 following" line will read from real counts only if a follow feature is added later; until then
the frontend drops it rather than printing invented numbers.
