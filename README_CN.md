# Second Story — Secondhand Marketplace

A full-stack secondhand marketplace MVP. The backend is a Django REST Framework API backed by PostgreSQL and authenticated with session cookies. The frontend is a React + TypeScript single-page application built with Vite.

Main project overview: [README.md](README.md). This guide covers local development; use the [A3 production deployment guide](deploy/README.md) for the current production setup.

**Formal A3 submission branch: `a3-deployment`.** The A3 report records the final remote submission commit separately from the EC2 deployed source commit, `08d24191e3b553618f76214861fdbed0305bc32c`. See the [submission and deployment version notes](README.md#assignment-3-deployment) for the verified documentation-only differences.

## Features

### Book listing assistance

Sellers can enter an ISBN-10 or ISBN-13 when creating a listing. Clicking "Look up book" calls Django's `GET /api/v1/books/lookup?isbn=...` endpoint, which queries [Open Library](https://openlibrary.org/dev/docs/api/books) for a title, authors, publisher, publication date and cover preview. The form is populated only after the seller confirms the suggestion. The seller still supplies the price, condition and listing photos. No API key is required. Manual listing remains available if no result is found, the request times out or the external service fails. Successful results are cached in the local database for 30 days, with stale cache results available during service failures. External requests run only on the backend and have a three-second timeout.

The listing form offers "Published" and "Draft" options. Drafts appear only in the owner's listing collection; editing a draft and choosing Published makes it available on the market. Reserved or sold items cannot be edited while their state is governed by an order. For a demonstration, look up ISBN `9780140328721` at `/listings/new`, confirm the suggested details, then add a price and condition before publishing.

**Accounts**

- Registration checks matching password confirmation and unique usernames and email addresses. Passwords must contain at least eight characters, include letters and numbers, and use mixed case or punctuation. Common passwords and passwords similar to personal information are rejected.
- Sign in with a username or email address using a session cookie; signing out ends the session.
- Read and update profile details through `/auth/me`: display name, phone, location, biography and avatar.
- Avatars can use an uploaded image (`avatar_file_id`) or an external link (`avatar_url`); reads resolve either source into a single `avatar` URL.
- Change passwords through `/auth/password`: the current password is required, Django validators check the new password, the current session remains signed in and `password_updated_at` is recorded.
- A CSRF bootstrap endpoint is provided. The backend enforces CSRF checks for authentication writes, including registration and login before a session exists.
- Database-backed account/IP failure limits lock an account for 15 minutes after five failed attempts; the frontend displays a waiting message.
- Account & security supports authenticator MFA and single-use recovery codes. Codes are protected against replay, secrets are encrypted, and enabling or disabling MFA revokes other sessions.
- [Authentication review, API, deployment and demonstration guide](backend/docs/AUTH_SECURITY.md)

**Listings**

- Create, browse, view, edit and delete listings; only the seller can edit or delete their own items.
- Case-insensitive title searches (`?q=`) and category filtering (`?category=<id>`).
- Item conditions (`new`, `like_new`, `good`, `fair`, `poor`), decimal prices and a database constraint preventing negative prices.
- Up to eight images per listing, each supplied as either an uploaded file or an external URL. Display order is unique within a listing, an image can be marked as primary, and create/edit requests submit the complete ordered array.
- Listing states (`active`, `reserved`, `sold`, `draft`): the market list returns only `active` items; `/me/listings` returns every state and supports `?status=`.
- Sellers can view their own listing collection.
- A listing referenced by an order cannot be deleted. The API returns 409 to preserve the associated order history.

**Interactions**

- Comments on each listing appear in chronological order; blank submissions are rejected.
- Toggle favourites on or off, with a unique (user, listing) pair.
- A saved-items collection and an `is_favourite` flag included in listing data.

**Account centre**

- Summary counts for items for sale, sold, purchased and saved, plus sales this month.
- Profile completion percentage and a list of missing fields.
- Address book: a partial unique index permits at most one default address per user. Deleting the default automatically promotes the most recent remaining address.
- Seller ratings average buyer reviews, with the review count and average available in both profiles and listing data.

**Orders**

- The transaction flow is `to_pay → to_ship → to_receive → to_review → completed`, with `cancelled` and `refunded` alternatives. A transition table in `orders/services.py` drives the flow.
- Placing an order reserves the listing; confirming delivery marks it as `sold`; cancellation or refund returns it to the market.
- Each action belongs to a transaction participant: buyers pay, cancel, confirm, request refunds and review; sellers ship. Other users receive 403.
- A partial unique index allows only one open order per listing, preventing two buyers from claiming the same item.
- Every state change appends an order event containing the actor, state transition and optional note.
- Payments are simulated: `pay` records an event and advances the order without contacting a payment gateway.
- Purchased and sold tabs both support `?status=` filtering.
- A buyer can submit one review per order, with a rating of 1–5; the review moves the order to `completed`.

**Image uploads**

- `POST /uploads` stores an image and returns a `file_id` that listing and avatar writes can reference. Sellers can therefore select images before the listing exists.
- Validation examines file contents rather than trusting the filename. Only JPEG, PNG and WebP are accepted, with limits of 5 MB and 8000px. SVG is rejected because it can contain scripts.
- Valid images are re-encoded, reduced to a maximum long edge of 1600px and stripped of metadata, including GPS coordinates from phone photos.
- Uploading identical image bytes again under the same account returns the original record instead of storing another copy, using a SHA-256 digest of the uploaded bytes.
- Each account is limited to 100 files and 100 MB. `DELETE /uploads/{id}` returns 409 while a listing or profile references the file; `purge_orphan_uploads` removes unreferenced files.

**Platform**

- Page-number pagination (`page`, `page_size`; default 20, maximum 100).
- All models are registered with Django admin, and a deterministic `seed_data` management command is available.
- The historical 2026-10-20 backend test run comprised 471 tests, including PostgreSQL-only concurrency checks. Model, serializer and state-machine unit tests and API regression tests support PostgreSQL or in-memory SQLite; frontend Vitest coverage includes the API client, pages and application shell.
- CORS, CSRF trusted origins, database credentials and debug mode are configurable for each environment.

## Technology stack

The versions below describe the historical A2 baseline. Consult the dependency files and [A3 production deployment guide](deploy/README.md) for the current deployment.

| Layer | Technologies |
| --- | --- |
| Backend | Python, Django 4.2, Django REST Framework, django-cors-headers, PostgreSQL (psycopg2) |
| Frontend | React 18, TypeScript 5, Vite 5, React Router 6, TanStack Query 5 |
| Authentication | Django session cookie + CSRF request header (`X-CSRFToken`) |

## Project structure

```
.
├── backend/
│   ├── manage.py                # Entry point; adds src/ to sys.path
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── .env.example
│   ├── src/
│   │   ├── config/              # Settings, test settings, URLs, WSGI/ASGI, pagination
│   │   ├── accounts/            # User, UserProfile, authentication endpoints
│   │   ├── marketplace/         # Category, Listing, ListingImage, seed_data
│   │   ├── interactions/        # Comment, Favourite
│   │   ├── orders/              # Order, OrderEvent, Review, transition table
│   │   └── uploads/             # MediaFile, image validation, purge_orphan_uploads
│   ├── media/                   # Uploaded image files, stored outside the database; created on first upload
│   ├── tests/                   # unit/, regression/, factories.py
│   └── docs/                    # Implementation plans, reports and backend test reports
└── frontend/
    ├── index.html
    ├── vite.config.ts
    ├── vitest.config.ts
    ├── src/
    │   ├── main.tsx             # Mounts QueryClient, BrowserRouter, ToastProvider
    │   ├── App.tsx              # Route table
    │   ├── api.ts               # Typed API client
    │   ├── styles.css           # Prototype stylesheet and a commented set of supplementary rules
    │   ├── lib/                 # Price, condition, relative time and image fallbacks
    │   ├── components/          # AppShell, TopBar, MobileNav, ListingCard, StateBlock,
    │   │                        # ToastProvider, ConfirmDialog, CategoryIcon
    │   └── features/            # auth, listings, comments, favourites, account
    ├── tests/                   # Vitest unit and regression tests, alongside src/
    ├── legacy-prototype/        # Original static prototype, retained as a design reference
    └── docs/                    # Frontend plans, reports, test reports and bilingual guides
```

## Environment requirements

Historical A2 local-development baseline; use the current dependency files and A3 guide when setting up the deployed version:

- Python 3.9 or later
- Node.js 18 or later
- An available PostgreSQL 13+ instance

## Quick start

### 1. Backend

```bash
# Keep the virtual environment at the repository root for both the development server and tests.
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt

cd backend
cp .env.example .env              # Loaded automatically; see below

createdb secondhand               # Alternatively, create the database manually in psql
python manage.py migrate
python manage.py seed_data        # Optional: create local demo categories, sellers and listings
python manage.py createsuperuser  # Optional: access the local /admin interface
python manage.py runserver        # http://localhost:8000
```

For local development, a Homebrew PostgreSQL installation may not have a `postgres` role, and the database created by `createdb secondhand` belongs to the current account. Set `POSTGRES_USER` to that account, or first create the role with `createuser -s postgres`. The latter is a local-development convenience; production uses the restricted database roles described in the A3 guide.

At startup, `config/settings.py` automatically loads `backend/.env` through `python-dotenv`, so manual exports are unnecessary. Existing process environment variables take precedence over file values, allowing CI settings and temporary overrides such as `DJANGO_DEBUG=false python manage.py runserver`. A missing `.env` file is ignored.

### 2. Frontend

```bash
cd frontend
npm install

echo 'VITE_API_BASE_URL=http://localhost:8000/api/v1' > .env.local
npm run dev                       # http://localhost:5173
```

The default API base is `/api/v1`. The project has no Vite development proxy, so local development requires `VITE_API_BASE_URL` to point to Django. Every request uses `credentials: 'include'`. Before the first write, the client calls `GET /auth/csrf` and then includes the returned token in the `X-CSRFToken` header.

Production build:

```bash
npm run build      # Type-check first, then write the build to dist/
npm run preview    # Preview the build locally
```

Both `localhost:5173` and `127.0.0.1:5173` are trusted by default because Vite prints both addresses, and credentialed API requests require an allowed origin. For deployment, align `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` with the actual frontend origin.

## Usage

1. Open `http://localhost:5173`; unauthenticated visitors are redirected to `/login`.
2. Register at `/register` with a username, email, password and password confirmation, then sign in using a username or email address.
3. `/marketplace` displays market listings; the search field filters by listing title.
4. Open a card at `/listings/:id` to view its gallery, full description, seller details, questions and Save button.
5. Click "Post a listing" to open `/listings/new`. Choose a category and condition, enter a non-negative price, and upload up to eight images (JPEG, PNG or WebP, each no larger than 5 MB; the first is the cover), then publish. Selected images upload immediately, and saving waits for uploads to finish. Editing reuses the form at `/listings/:id/edit`.
6. `/account` opens the account centre, with "My profile" as the default view. It shows profile completion and missing fields, counts of listings for sale and purchases, and the two most recent orders. The sidebar links to the other account pages.
7. `/account/details` edits the display name, phone, location and biography and allows avatar uploads or removal. `/account/security` manages passwords and authenticator MFA. `/account/addresses` maintains delivery addresses for checkout.
8. `/account/for-sale` groups the user's listings under All, Active, Reserved and Drafts, with editing and confirmed deletion. `/account/saved` shows saved items, each with a Remove control.
9. To buy, open another member's listing and click "Buy now". Checkout asks for a saved delivery address; add one first if the address book is empty. Placing an order reserves the item and leaves the order awaiting payment. Payments in this project are simulated.
10. `/account/purchased` tracks orders under All, To pay, To ship, To receive, To review and Refunds. "Pay now" advances an order, "Cancel order" cancels an unpaid order, "Confirm delivery" acknowledges receipt, and "Leave a review" submits one seller review.
11. `/account/sold` provides the seller's view of these orders. "Mark as shipped" moves a paid order to awaiting delivery; buyer reviews update the seller rating shown on listing pages.

For local development only, running `seed_data` creates the demo seller login: `demo_seller` / `DemoPass123!`. These are local demo credentials, not production account credentials.

## Environment variables

The defaults below belong to the local-development configuration. Production configuration is documented in the [A3 deployment guide](deploy/README.md).

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | `dev-only-change-me` | Django secret; must be set for production |
| `DJANGO_DEBUG` | `true` | Debug-mode switch |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts |
| `DATABASE_URL` | — | Complete PostgreSQL connection string; overrides `POSTGRES_*` when set |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_HOST` / `POSTGRES_PORT` | `secondhand` / `postgres` / `postgres` / `localhost` / `5432` | Database connection settings |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated browser origins permitted to call the API with credentials |
| `CSRF_TRUSTED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated CSRF trusted origins |
| `VITE_API_BASE_URL` (frontend) | `/api/v1` | API base URL used by the single-page application |

## API overview

Every endpoint uses the `/api/v1` prefix. All require an authenticated session except `GET /auth/csrf`, `POST /auth/register`, `POST /auth/login` and `POST /auth/login/mfa`. Trailing slashes are optional. Unauthenticated requests return 401 with a `WWW-Authenticate: Session realm="api"` response header; authenticated users attempting to modify another seller's listing receive 403.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/auth/csrf` | Set the CSRF cookie and return its token |
| `POST` | `/auth/register` | Create an account and profile |
| `POST` | `/auth/login` | Validate username/email and password; start a session or an MFA challenge |
| `POST` | `/auth/login/mfa` | Complete second-factor verification with an authenticator or recovery code |
| `GET` / `POST` | `/auth/mfa` | Read MFA status / begin setup using the current password |
| `POST` | `/auth/mfa/confirm` | Confirm an authenticator code, enable MFA and return recovery codes once |
| `POST` | `/auth/mfa/disable` | Disable MFA using the password and a second factor |
| `POST` | `/auth/logout` | End the session |
| `GET` / `PATCH` | `/auth/me` | Read the current user, including `last_login`, `seller_rating` and profile data; update `email`, `display_name`, `phone`, `location`, `bio`, `avatar_url`, `avatar_file_id`, `new_device_alerts` |
| `POST` | `/auth/password` | Change the password while keeping the current session signed in |
| `GET` | `/categories` | List all categories without pagination |
| `GET` / `POST` | `/listings` | Search/list `active` listings (`q`, `category`, `page`, `page_size`); create a listing |
| `GET` / `PATCH` / `DELETE` | `/listings/{listing_id}` | Read, update or delete a listing; writes require its seller, and deletion returns 409 when an order references it |
| `GET` / `POST` | `/listings/{listing_id}/comments` | Read or post comments |
| `POST` / `DELETE` | `/listings/{listing_id}/favourite` | Save or unsave a listing |
| `GET` | `/me/listings` | All listings owned by the current user, with `?status=` support |
| `GET` | `/me/favourites` | The current user's saved listings |
| `GET` | `/me/summary` | Account summary counts, profile completion and seller rating |
| `GET` / `POST` | `/me/addresses` | List addresses with the default first, or add an address |
| `GET` / `PATCH` / `DELETE` | `/me/addresses/{address_id}` | Read, edit or delete an address; deleting the default promotes the next address |
| `POST` | `/me/addresses/{address_id}/default` | Set an address as the default |
| `POST` | `/orders` | Place an order and reserve the listing |
| `GET` | `/orders/{order_id}` | Order details, event history and review, visible only to buyer and seller |
| `POST` | `/orders/{order_id}/transitions` | Advance an order: `pay`, `ship`, `confirm`, `cancel`, `refund` |
| `POST` | `/orders/{order_id}/review` | Rate the seller from 1–5 and complete the order |
| `POST` | `/uploads` | Upload an image using multipart field `file` and return its identifier; identical bytes return 200 with the existing identifier |
| `DELETE` | `/uploads/{file_id}` | Delete an uploaded image and its file; return 409 if a listing or profile still references it |
| `GET` | `/me/purchases` | The current user's purchase orders (`?status=`) |
| `GET` | `/me/sales` | The current user's sales orders (`?status=`) |

Example listing request body: `images` is optional. When present, it replaces the entire existing image collection. `display_order` follows array order, and each item must contain exactly one of `file_id` (upload) or `image_url` (external link):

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

Each image is returned with `{ "image_id", "file_id", "url", "image_url", "display_order", "is_primary" }`. The absolute `url` already resolves the image source, so the frontend renders only that field. `image_url` retains the original external-link value and is an empty string for uploaded images.

### Image uploads

```text
POST /uploads      multipart/form-data, field name "file"
201 { "file_id": 42, "url": "http://localhost:8000/media/uploads/2026/09/ab12….jpg",
      "width": 1600, "height": 900, "byte_size": 148213,
      "content_type": "image/jpeg", "original_name": "desk.jpg", "created_at": "…" }
```

The decoded contents determine the format: a text file renamed to `.png` returns 400, and SVG is rejected by both filename and content checks. Valid images are re-encoded as JPEG, PNG or WebP with a maximum long edge of 1600px; EXIF, ICC and text metadata are removed. Re-uploading identical bytes under the same account returns 200 with the existing `file_id` instead of creating another copy.

Files are served through `MEDIA_URL` (`/media/`) from `MEDIA_ROOT` (`backend/media/`). Django handles that prefix itself only when `DEBUG` is enabled, as a development convenience. Production requires a web server or object storage to serve these files.

### Orders

Orders progress through `to_pay → to_ship → to_receive → to_review → completed`. They can also become `cancelled` before payment or `refunded` after payment and before delivery confirmation. Buyers trigger `pay`, `cancel`, `confirm`, refund requests and reviews; sellers trigger `ship`. Listing states follow order states: placing an order sets `reserved`, `confirm` marks it `sold`, and cancellation or refund returns it to the market.

Payments are simulated: `pay` records an event and moves the order to `to_ship`, without using a payment gateway or transferring real money.

```text
POST /orders            { "listing_id": 12, "address_id": 3 }
POST /orders/8/transitions   { "action": "pay", "note": "Paid by card." }
POST /orders/8/review        { "rating": 5, "comment": "Fast post." }
```

Order and address errors follow shared conventions: 401 when unauthenticated; 403 when the signed-in user is neither participant or lacks the role required for an action; and 404 when an order does not exist or an address is outside the caller's address book. State conflicts return 409: buying one's own listing, buying a listing that is not `active`, a listing already having an open order, an action being unavailable in the current state, or a duplicate review. A 409 response includes `detail` and the current `status`, allowing the client to update without another request.

```json
{ "detail": "An order in 'to_pay' cannot be moved by 'ship'.", "status": "to_pay" }
```

Django admin is available at `/admin` in the local development setup. Refer to the A3 deployment guide for production access restrictions.

## Testing

The backend includes model unit tests and API regression tests. `config/settings_test.py` reuses the application settings while selecting a separate test database.

```bash
cd backend

# Use PostgreSQL; this creates and deletes test_secondhand.
python manage.py test --settings=config.settings_test

# Without local PostgreSQL, run the same suite with in-memory SQLite.
TEST_DATABASE_ENGINE=sqlite python manage.py test --settings=config.settings_test

python manage.py check   # Check the application configuration
```

The historical test-directory breakdown listed `backend/tests/unit/` with 255 tests for models, serializers, the order state machine, configuration and seed commands; `backend/tests/regression/` with 175 tests for API flows, CSRF, permissions, order-state contracts, pagination and query counts; and `backend/tests/factories.py` for shared test-data builders. These directory counts predate the 471-test run recorded below. Override the PostgreSQL test database name with `TEST_POSTGRES_DB`. Pytest is configured in `backend/pytest.ini`; its tooling is listed in `backend/requirements-dev.txt`, which also includes `requirements.txt`. Install it with `pip install -r backend/requirements-dev.txt`:

```bash
cd backend
python -m pytest                                   # Historical run: 471 tests; SQLite skips 2 row-lock concurrency tests
python -m pytest --cov=src --cov-report=term-missing
```

The frontend uses Vitest + jsdom. The historical five-suite description covered the API client, pages and application shell:

```bash
cd frontend
npm test              # Historical run: 202 tests under frontend/tests/
npm run test:coverage # Measure src/ coverage, excluding main.tsx
```

Historical verification recorded on 2026-10-20: all 471 PostgreSQL backend tests and 202 frontend tests passed, and the frontend production build succeeded. This is a past result, not a claim that the current revision has just been tested. See [`backend/docs/AUTH_SECURITY.md`](backend/docs/AUTH_SECURITY.md) for authentication implementation and browser acceptance details. Earlier coverage and environment-setup records remain in [`frontend/docs/TEST_REPORT_CN.md`](frontend/docs/TEST_REPORT_CN.md) and [`backend/docs/TEST_REPORT_CN.md`](backend/docs/TEST_REPORT_CN.md).

## Known limitations

- Uploaded images are stored on local disk under `backend/media/`. Django serves that prefix itself only with `DEBUG` enabled; production requires a web server or object storage. There is no CDN, multiple thumbnail sizes or antivirus scanning; each image has one re-encoded copy.
- Unreferenced uploads are cleaned up manually with `python manage.py purge_orphan_uploads`; no scheduled cleanup job is provided.
- Search covers listing titles only; category filtering uses numeric IDs.
- Market price sorting is applied by the backend to all listings matching the filters before pagination, rather than only to pages already loaded in the browser.
- Browsing requires login; there is no guest-facing public listing collection.
- Visual fidelity to `frontend/legacy-prototype/` is assessed manually; CI does not include screenshot comparisons.
- Payments are simulated: `pay` records an event and advances the order. There is no payment gateway, billing or real refund transfer.
- There is no shipment tracking: `ship` records that the seller has dispatched the item, and the buyer confirms receipt manually.
- Chat and following relationships remain outside the scope, so the prototype's "Messages" entry and follower counts are not implemented.

Additional design notes and test reports are in [`backend/docs/`](backend/docs/) and [`frontend/docs/`](frontend/docs/).
