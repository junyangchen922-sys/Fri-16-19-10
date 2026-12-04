# Second Story — Second-hand Trading Platform

> **Portfolio copy:** This is a snapshot of a team University of Sydney course project, taken from the original `a3-deployment` branch. The original Git history is not included in this ZIP-based copy; its single import commit and GitHub contributor count do not represent the team's contributions.

A full-stack second-hand marketplace MVP. The backend is a Django REST Framework API on PostgreSQL with session-cookie authentication; the frontend is a React + TypeScript single-page app built with Vite. Both sides ship automated unit and regression suites.

Setup and API reference (English): [README_CN.md](README_CN.md)

## Assignment 3 deployment

**Formal A3 submission branch: `a3-deployment`.** Use this branch for Assignment 3 assessment under the separate-branch submission option. The final A3 report records the full remote submission commit SHA after the documentation update, separately from the EC2 deployment commit. A merge into `main` is not part of this submission.

**EC2 deployed source commit: `08d24191e3b553618f76214861fdbed0305bc32c`.** The frontend build marker records a build on 3 November 2026. A read-only SSH comparison on 4 November confirmed that all 118 files in the original release archive, including the built frontend assets, match the current EC2 release. Comparing that source commit with the A3 submission branch shows changes only to Markdown documentation; application source, deployment scripts and dependency files are unchanged. This documentation update does not redeploy EC2.

The AWS deployment is available at **https://34.195.123.111** while the Learner Lab is running. It uses Ubuntu 24.04, Nginx, two systemd-managed uWSGI services, PostgreSQL and a trusted Let's Encrypt IP certificate. Production settings enforce HTTPS and use a restricted database account; uploaded media persists across releases.

Deployment, renewal, backup and verification commands are in [the A3 deployment guide](deploy/README.md). The production API is served from the same origin at `/api/v1`; no frontend development server is required. Assessment account credentials are distributed privately and are never stored in this repository.

## Features

### Book listing assistance

The listing form accepts an optional ISBN-10 or ISBN-13. **Look up book** calls the Django `GET /api/v1/books/lookup?isbn=...` endpoint, which fetches title, author, publisher, publication date and a cover preview from [Open Library](https://openlibrary.org/dev/docs/api/books). The seller reviews the result and chooses **Use book details**; price, condition and photos remain the seller's own inputs. This works for the Books category and needs no API key. A missing book, timeout or service outage leaves manual listing creation available. Django stores successful results in `BookLookupCache` for 30 days and serves stale data during an outage, avoiding repeated external requests. Open Library is contacted only by the backend with a three-second timeout.

Sellers can select **Published** or **Draft** on the listing form. A draft appears only in My listings; editing it and selecting Published puts it on the marketplace. Reserved and sold listings cannot be edited while their order owns the status. To demonstrate the integration, look up ISBN `9780140328721` on `/listings/new`, apply its details, enter a price and condition, and publish. If the lookup is unavailable, enter the book manually.

**Accounts**
- Registration with password confirmation, unique username/email checks, and server-side password complexity/common-password validation
- Login with either username or email, session-cookie based; logout ends the session
- Profile data (display name, phone, location, bio, avatar) readable and patchable through `/auth/me`
- Avatar from either an uploaded photo (`avatar_file_id`) or an external link (`avatar_url`); the read shape resolves both into one `avatar` URL
- Password change through `/auth/password`: the current password is required, the new one goes through Django's validators, the session survives, and `password_updated_at` is stamped
- CSRF bootstrap endpoint; all authentication writes require CSRF, including anonymous login/registration
- Persistent account/IP failure limits: 5 account failures lock sign-in for 15 minutes
- Authenticator MFA with encrypted TOTP secrets, replay protection, single-use recovery codes, and session revocation; setup in Account & security
- [Authentication security audit, API, deployment and demo guide](backend/docs/AUTH_SECURITY.md)

**Listings**
- Create, browse, view, edit, and delete listings; edit/delete are restricted to the seller
- Case-insensitive title search (`?q=`) and category filter (`?category=<id>`, non-numeric values return 400)
- Item condition (`new`, `like_new`, `good`, `fair`, `poor`), decimal price with a non-negative database constraint
- Up to 8 images per listing, each either an uploaded photo or an external URL, with explicit display order (unique per listing) and a primary-image flag; the composer sends the whole ordered array on create and edit
- Listing status (`active`, `reserved`, `sold`, `draft`); the public browse list returns `active` only, while `/me/listings` returns every status and accepts `?status=`
- "My listings" view for the signed-in seller
- Deleting a listing that already has orders answers 409 instead of destroying the order history

**Interactions**
- Comments per listing, ordered oldest first, blank content rejected
- Favourite / un-favourite toggle with a unique (user, listing) constraint
- "Saved items" list, plus an `is_favourite` flag annotated on every listing payload

**Account centre**
- Overview counts for items on sale, sold, purchased and saved, plus how many sold this month
- Profile completeness as a percentage with the list of fields still missing
- Address book with at most one default per user, enforced by a partial unique index; deleting the default promotes the newest remaining address
- Seller rating and review count averaged from buyer reviews, printed on the profile and on every listing payload

**Orders**
- Purchase path `to_pay → to_ship → to_receive → to_review → completed`, plus `cancelled` and `refunded`, driven by one transition table in `orders/services.py`
- Placing an order reserves the listing, confirming delivery marks it sold, and cancelling or refunding returns it to the market
- Each action belongs to exactly one party: the buyer pays, cancels, confirms, refunds and reviews, the seller ships; anyone else gets 403
- One open order per listing, enforced by a partial unique index, so two buyers cannot claim the same item
- Every transition appends an order event recording the actor, the status change and an optional note
- Payment is mocked: `pay` records the event and moves the order along without contacting a gateway
- Purchased and sold tabs, both filterable with `?status=`
- Buyer reviews rate the seller 1–5 and complete the order; one review per order

**Image uploads**
- `POST /uploads` stores one image and returns a `file_id` the listing and avatar writes point at, so photos can be picked before the thing they belong to exists
- Server-side validation by content, not by filename: JPEG, PNG and WebP only, 5 MB and 8000px caps, SVG refused outright because it can carry script
- Every accepted image is re-encoded with its long edge capped at 1600px and its metadata dropped, which is what removes the GPS coordinates phone photos embed
- Re-uploading the same photo returns the first row instead of a second copy, keyed on a sha256 of the uploaded bytes per account
- Per-account caps of 100 files and 100 MB; `DELETE /uploads/{id}` answers 409 while a listing or profile still points at the file, and `purge_orphan_uploads` collects what nothing references

**Platform**
- Page-number pagination (`page`, `page_size`; default 20, max 100)
- Query-count-bounded list endpoints (`select_related` / `prefetch_related` / `annotate`), guarded by regression tests
- Django admin for all models, plus a deterministic `seed_data` management command
- Automated tests: 430 backend tests across the model/serializer unit suites and the API regression suites, plus the frontend Vitest suites covering the API client, every screen and the application shell
- CORS and CSRF trusted origins, database credentials, and debug flags all configurable per environment

## Tech stack

| Layer | Stack |
| --- | --- |
| Backend | Python, Django 4.2, Django REST Framework, django-cors-headers, PostgreSQL (psycopg2) |
| Frontend | React 18, TypeScript 5, Vite 5, React Router 6, TanStack Query 5 |
| Auth | Django session cookies + CSRF token header (`X-CSRFToken`) |
| Tests | Django `TestCase` / pytest + pytest-django (backend), Vitest + jsdom (frontend) |

## Project structure

```
.
├── backend/
│   ├── manage.py                # launcher; inserts src/ into sys.path
│   ├── requirements.txt
│   ├── pytest.ini               # pytest-django wiring for the test suites
│   ├── .env.example
│   ├── src/
│   │   ├── config/              # settings, settings_test, urls, wsgi/asgi, pagination
│   │   ├── accounts/            # User, UserProfile, auth endpoints
│   │   ├── marketplace/         # Category, Listing, ListingImage, seed_data
│   │   ├── interactions/        # Comment, Favourite
│   │   ├── orders/              # Order, OrderEvent, Review, transition table
│   │   └── uploads/             # MediaFile, image validation, purge_orphan_uploads
│   ├── media/                   # uploaded images (git-ignored, created on first upload)
│   ├── tests/
│   │   ├── unit/                # model and serializer behaviour
│   │   ├── regression/          # end-to-end API flows and query budgets
│   │   └── factories.py         # shared test data builders
│   └── docs/                    # backend plan, implementation report, test report
└── frontend/
    ├── index.html
    ├── vite.config.ts
    ├── vitest.config.ts
    ├── src/
    │   ├── main.tsx             # providers: QueryClient, BrowserRouter, ToastProvider
    │   ├── App.tsx              # route table
    │   ├── api.ts               # typed API client
    │   ├── styles.css           # prototype stylesheet plus a marked additions block
    │   ├── lib/                 # price, condition, relative time and image fallbacks
    │   ├── components/          # AppShell, TopBar, MobileNav, ListingCard, StateBlock,
    │   │                        # ToastProvider, ConfirmDialog, CategoryIcon
    │   └── features/            # auth, listings, comments, favourites, account
    ├── tests/                   # Vitest unit and regression suites, sibling of src/
    ├── legacy-prototype/        # original static demo, kept as the design reference
    └── docs/                    # frontend plan, report, test report, bilingual notes
```

## Prerequisites

- Python 3.9 or newer
- Node.js 18 or newer
- A running PostgreSQL 13+ instance (optional for tests — see [Tests](#tests))

## Getting started

### 1. Backend

```bash
# One virtual environment lives at the repository root and serves both the
# development server and the test suites.
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt

cd backend
cp .env.example .env              # loaded automatically; see the note below

createdb secondhand               # or create the database from psql
python manage.py migrate
python manage.py seed_data        # optional: demo categories, seller, listings
python manage.py createsuperuser  # optional: access /admin
python manage.py runserver        # http://localhost:8000
```

Note: on a Homebrew PostgreSQL install there is no `postgres` role, so `createdb secondhand` creates the database owned by your own account. Either leave `POSTGRES_USER` pointing at your account or create the role yourself with `createuser -s postgres`.

Note: `config/settings.py` loads `backend/.env` through `python-dotenv` on startup, so no manual export step is needed. Variables already present in the process environment win over the file, which keeps CI settings and one-off overrides such as `DJANGO_DEBUG=false python manage.py runserver` in charge, and a missing `.env` is simply ignored.

### 2. Frontend

```bash
cd frontend
npm install
echo 'VITE_API_BASE_URL=http://localhost:8000/api/v1' > .env.local
npm run dev                       # http://localhost:5173
```

The API base URL defaults to `/api/v1`, and no Vite dev proxy is configured, so point `VITE_API_BASE_URL` at the Django origin during development. Every request is sent with `credentials: 'include'`; before the first write the client calls `GET /auth/csrf` and then sends the token in the `X-CSRFToken` header.

Production build:

```bash
npm run build      # type-checks, then emits dist/
npm run preview    # serve the built bundle locally
```

Both `localhost:5173` and `127.0.0.1:5173` are accepted by default, because Vite prints both hostnames and only the listed origins may send credentialed requests. Keep `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` in sync with whatever origin serves the frontend.

## Using the app

1. Open `http://localhost:5173`. Unauthenticated visitors are redirected to `/login`.
2. Register at `/register` (username, email, password, confirmation), then sign in. Login accepts a username or an email address.
3. `/marketplace` lists all items; the header search box filters by listing title.
4. Click a card to open `/listings/:id` for the gallery, full description, seller card, question thread and the Save button.
5. "Post a listing" opens `/listings/new`; pick a category and condition, set a non-negative price, attach up to eight photos (JPEG, PNG or WebP, 5 MB each, first one is the cover) and publish. Photos upload as soon as you choose them, and saving waits until they finish. Editing reuses the same screen at `/listings/:id/edit`.
6. `/account` opens the account centre on "My profile": how complete your profile is and what is missing, counters for what you are selling and have bought, and your two most recent orders. The left-hand nav reaches everything below.
7. `/account/details` edits your display name, phone, location and bio, and uploads or removes your avatar. `/account/security` changes your password and configures authenticator MFA. `/account/addresses` is the delivery address book that checkout draws on.
8. `/account/for-sale` shows your own items across All, Active, Reserved and Drafts, each with edit and confirmed delete; `/account/saved` shows everything you saved, each with a Remove control.
9. To buy, open someone else's listing and press "Buy now". Checkout asks which saved address to deliver to, so add one first if your book is empty. Placing the order reserves the item and records it as awaiting payment; payment is mocked in this build.
10. `/account/purchased` follows your orders through All, To pay, To ship, To receive, To review and Refunds. "Pay now" moves an order on, "Cancel order" drops it while it is still unpaid, "Confirm delivery" accepts the item once it arrives, and "Leave a review" rates the seller once.
11. `/account/sold` is the same list from the seller's side; "Mark as shipped" moves a paid order to To receive, and the buyer's review updates the seller rating shown on the listing page.

If you ran `seed_data`, you can sign in with the demo seller: `demo_seller` / `DemoPass123!`.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | `dev-only-change-me` | Django secret key; must be set in production |
| `DJANGO_DEBUG` | `true` | Debug mode toggle |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts |
| `DATABASE_URL` | — | Full PostgreSQL URL; overrides the `POSTGRES_*` values when set |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_HOST` / `POSTGRES_PORT` | `secondhand` / `postgres` / `postgres` / `localhost` / `5432` | Database connection parts |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated browser origins allowed to call the API with credentials |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated origins trusted for CSRF |
| `TEST_DATABASE_ENGINE` | `postgresql` | Set to `sqlite` to run the backend suites on in-memory SQLite |
| `TEST_POSTGRES_DB` | `test_secondhand` | Name of the PostgreSQL test database |
| `VITE_API_BASE_URL` (frontend) | `/api/v1` | API base the SPA calls |

## API reference

All endpoints are prefixed with `/api/v1`. Every endpoint requires an authenticated session except `GET /auth/csrf`, `POST /auth/register`, `POST /auth/login`, and `POST /auth/login/mfa`. A trailing slash is optional on every path. Requests without a session get 401 with a `WWW-Authenticate: Session realm="api"` header; a signed-in user acting on someone else's listing gets 403.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/auth/csrf` | Set the CSRF cookie and return the token |
| `POST` | `/auth/register` | Create an account and profile |
| `POST` | `/auth/login` | Verify username/email and password; start a session or return an MFA challenge |
| `POST` | `/auth/login/mfa` | Complete the MFA challenge with an authenticator or recovery code |
| `GET` / `POST` | `/auth/mfa` | Read MFA status / start setup with the current password |
| `POST` | `/auth/mfa/confirm` | Confirm an authenticator code and receive recovery codes once |
| `POST` | `/auth/mfa/disable` | Disable MFA with password and a second factor |
| `POST` | `/auth/logout` | End the session |
| `GET` / `PATCH` | `/auth/me` | Read the current user (including `last_login`, `seller_rating` and the profile block); patch `email`, `display_name`, `phone`, `location`, `bio`, `avatar_url`, `avatar_file_id`, `new_device_alerts` |
| `POST` | `/auth/password` | Change the password; the session stays signed in |
| `GET` | `/categories` | List all categories (unpaginated) |
| `GET` / `POST` | `/listings` | Search/list `active` listings (`q`, `category`, `page`, `page_size`); create a listing |
| `GET` / `PATCH` / `DELETE` | `/listings/{listing_id}` | Retrieve, update, or delete a listing (writes: seller only; 409 once the listing has orders) |
| `GET` / `POST` | `/listings/{listing_id}/comments` | List or add comments |
| `POST` / `DELETE` | `/listings/{listing_id}/favourite` | Favourite or un-favourite a listing |
| `GET` | `/me/listings` | Listings owned by the current user, in every status (`?status=`) |
| `GET` | `/me/favourites` | Listings the current user favourited |
| `GET` | `/me/summary` | Account overview counts, profile completeness and seller rating |
| `GET` / `POST` | `/me/addresses` | List the address book (default first) or add an address |
| `GET` / `PATCH` / `DELETE` | `/me/addresses/{address_id}` | Read, edit or remove an address; deleting the default promotes the next one |
| `POST` | `/me/addresses/{address_id}/default` | Promote an address to the default |
| `POST` | `/orders` | Place an order for a listing and reserve it |
| `GET` | `/orders/{order_id}` | Order detail with its event trail and review (buyer or seller only) |
| `POST` | `/orders/{order_id}/transitions` | Move the order along: `pay`, `ship`, `confirm`, `cancel`, `refund` |
| `POST` | `/orders/{order_id}/review` | Rate the seller 1–5 and complete the order |
| `POST` | `/uploads` | Store one image (multipart, part named `file`) and return its handle; identical bytes answer 200 with the existing handle |
| `DELETE` | `/uploads/{file_id}` | Delete an upload and its bytes; 409 while a listing or profile still uses it |
| `GET` | `/me/purchases` | Orders the current user bought (`?status=`) |
| `GET` | `/me/sales` | Orders the current user sold (`?status=`) |

Create-listing payload. The `images` array is optional; when present it replaces the whole set, `display_order` follows the array order, and each entry carries exactly one of `file_id` (an upload) or `image_url` (an external link):

```json
{
  "title": "Wireless Headphones",
  "description": "Lightly used, includes case.",
  "price": "49.99",
  "item_condition": "good",
  "category_id": 1,
  "images": [
    { "file_id": 42, "is_primary": true },
    { "image_url": "https://example.com/case.jpg" }
  ]
}
```

Each image reads back as `{ "image_id", "file_id", "url", "image_url", "display_order", "is_primary" }`. `url` is absolute and resolves whichever source the row carries, so a client renders one field; `image_url` stays the raw column and is empty for uploads.

### Image uploads

```text
POST /uploads      multipart/form-data, one part named "file"
201 { "file_id": 42, "url": "http://localhost:8000/media/uploads/2026/09/ab12….jpg",
      "width": 1600, "height": 900, "byte_size": 148213,
      "content_type": "image/jpeg", "original_name": "desk.jpg", "created_at": "…" }
```

The format is decided by decoding the bytes, so a text file renamed `.png` is refused with 400 and an SVG is refused by name and by sniff. Accepted images are re-encoded to JPEG, PNG or WebP with the long edge capped at 1600px and all EXIF, ICC and text chunks dropped. Uploading bytes the same account already holds answers 200 with the existing `file_id` rather than storing a second copy.

Stored files are served from `MEDIA_URL` (`/media/`) out of `MEDIA_ROOT` (`backend/media/`). Django serves that prefix itself only while `DEBUG` is on, which is a development convenience; a deployment needs a web server or object storage in front of the directory.

### Orders

An order moves `to_pay → to_ship → to_receive → to_review → completed`, and can leave the path as `cancelled` (before payment) or `refunded` (after payment, before the buyer confirms). The buyer triggers `pay`, `cancel`, `confirm`, `refund` and the review; the seller triggers `ship`. The listing follows along: placing an order reserves it, `confirm` marks it sold, and `cancel` or `refund` puts it back on the market.

Payment is mocked. `pay` records an event and moves the order to `to_ship`; no gateway is contacted and no money moves.

```text
POST /orders            { "listing_id": 12, "address_id": 3 }
POST /orders/8/transitions   { "action": "pay", "note": "Paid by card." }
POST /orders/8/review        { "rating": 5, "comment": "Fast post." }
```

Order and address errors follow one contract: 401 without a session; 403 for a signed-in user who is neither the buyer nor the seller, or who holds the wrong role for the action; 404 for an unknown order and for an address that does not exist in the caller's own book; 409 when the request clashes with the current state — buying your own listing, buying a listing that is not `active`, a listing that already has an open order, an action the current status does not allow, or a second review. A 409 body carries both `detail` and the current `status`, so the client can re-render without a second request.

```json
{ "detail": "An order in 'to_pay' cannot be moved by 'ship'.", "status": "to_pay" }
```

Django admin is available at `/admin`.

## Tests

430 backend tests (`backend/tests/unit/` for models, serializers, upload normalisation and the order state machine, `backend/tests/regression/` for API flows, permissions, pagination and query budgets, with shared builders in `backend/tests/factories.py`), plus the frontend Vitest suites in `frontend/tests/` covering the API client, every screen and the application shell. The frontend report is in [`frontend/docs/TEST_REPORT.md`](frontend/docs/TEST_REPORT.md) ([Chinese](frontend/docs/TEST_REPORT_CN.md)); the backend phase is in [`backend/docs/TEST_REPORT.md`](backend/docs/TEST_REPORT.md) ([Chinese](backend/docs/TEST_REPORT_CN.md)).

`backend/src/config/settings_test.py` inherits the production settings and only redirects the database, so the suites exercise the real configuration.

Backend:

```bash
cd backend

# Against PostgreSQL (creates and drops test_secondhand)
python manage.py test tests --settings=config.settings_test

# No local PostgreSQL? Run the same suites on in-memory SQLite
TEST_DATABASE_ENGINE=sqlite python manage.py test tests --settings=config.settings_test

python manage.py check   # quick configuration sanity check
```

The pytest entry point is also wired up through `backend/pytest.ini`. The test tooling lives in `backend/requirements-dev.txt`, which pulls in `requirements.txt` as well:

```bash
pip install -r backend/requirements-dev.txt
cd backend && python -m pytest --cov=src --cov-report=term-missing
```

Frontend:

```bash
cd frontend
npm test              # vitest run, 202 tests in 14 suites
npm run test:watch    # watch mode
npm run test:coverage # coverage over src/, excluding main.tsx
```

## Known limitations

- Uploaded images are written to the local disk under `backend/media/`, and Django only serves that prefix while `DEBUG` is on, so a deployment needs a web server or object storage in front of it. There is no CDN, no thumbnail set and no virus scan; one re-encoded copy is stored per image.
- Orphaned uploads are collected by running `python manage.py purge_orphan_uploads` by hand; nothing schedules it.
- Search covers listing titles only; category filtering is by numeric id.
- Sorting on the explore grid runs in the browser over the pages already loaded, so it orders the visible listings rather than the whole catalogue.
- Browsing requires a session — there is no public, unauthenticated catalogue.
- Design fidelity to `frontend/legacy-prototype/` was judged by eye; no screenshot comparison runs in CI.
- Payment is mocked: the `pay` transition records an event and moves the order on, with no gateway, invoice or refund of real money.
- No shipment tracking: `ship` records that the seller posted the item, and the buyer confirms receipt by hand.
- Chat and a follower graph remain out of scope, so the prototype's "Messages" link and follower counts are not implemented.

Further design notes live in [`backend/docs/`](backend/docs/) and [`frontend/docs/`](frontend/docs/).
