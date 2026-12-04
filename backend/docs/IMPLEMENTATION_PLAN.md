# Backend Implementation Plan

## 1. Goal and scope

Implement the MVP backend for the second-hand trading platform described in the assignment report. The backend will expose a JSON REST API for account registration/login, marketplace browsing and title search, listing CRUD, comments, favourites, category lookup, and the authenticated user's own listings/favourites.

The implementation is a Django modular monolith. Real-time chat, orders/payments, delivery, ratings, auctions, addresses, and sold/purchased workflows shown in exploratory UI screens are outside the MVP and are not added to this schema.

## 2. Technology architecture

```text
React SPA (frontend)
        |
        | HTTPS REST/JSON (same-origin in production; CORS in development)
        v
Django + Django REST Framework
        |
        | Django ORM and migrations
        v
PostgreSQL
```

Planned backend components:

- Python 3.x and Django.
- Django REST Framework (DRF) for serializers, request validation, permissions, pagination, and API responses.
- PostgreSQL as the only supported application database for development, test, and production. Use `psycopg`/`psycopg2` as the Django driver.
- Django's password hashing, session framework, CSRF protection, and authentication middleware.
- Environment-based settings (`DJANGO_SECRET_KEY`, `DATABASE_URL` or individual PostgreSQL variables, `ALLOWED_HOSTS`, CORS/CSRF origins, and debug flag). Secrets are never committed.

Keep the first release as a modular monolith so transactions, authorization, and database constraints are easy to reason about. Redis, Celery, WebSockets, a separate search service, and microservices are not required for this MVP.

## 3. Suggested Django layout

The exact package names may be adjusted when the project is scaffolded, but responsibilities should remain separated:

```text
backend/
├── manage.py
├── config/                 # settings, URL configuration, WSGI/ASGI
├── accounts/               # custom User, UserProfile, auth endpoints
├── marketplace/            # Category, Listing, ListingImage
├── interactions/           # Comment and Favourite endpoints/models
├── api/                    # API routers, shared pagination/error handling
├── fixtures/               # deterministic seed categories/listings/images
├── tests/
└── docs/                   # implementation and operation documentation
```

Use one settings package (base/development/test/production) or an equivalent environment switch. Keep domain models in their owning app; do not duplicate model definitions in an API-only app.

## 4. Database and ORM mapping

The seven tables in the report are business tables. Django will also create framework tables such as `django_migrations`, `django_session`, and (if enabled) admin/content-type tables; these are implementation support tables and are not part of the business ERD.

### 4.1 `USERS` -> custom `accounts.User`

Use a custom Django user model from the first migration (`AUTH_USER_MODEL = "accounts.User"`). Suggested columns:

- `user_id`: big integer primary key, matching the integer identifier shown in the report's ERD.
- `username`: required, unique, indexed.
- `email`: required, unique, normalized to lower case at validation time.
- `password`: Django-managed password hash; it corresponds to the report's `password_hash` and is never returned by serializers.
- `created_at`: timezone-aware creation timestamp.

The model should implement Django's authentication interfaces (`AbstractBaseUser`/`PermissionsMixin`) and a manager that uses `set_password`, never raw password assignment. Add `is_active` and staff flags only as Django operational fields; they are not exposed as marketplace features.

### 4.2 `USER_PROFILES` -> `accounts.UserProfile`

- `user`: `OneToOneField(User, primary_key=True, on_delete=PROTECT, related_name="profile")`.
- `display_name`, `phone`, and `location`: nullable/blank according to the report's optional profile fields.

Creating a user through registration must create its profile in the same `transaction.atomic()` block. Profile updates must be limited to the authenticated owner.

### 4.3 `CATEGORIES` -> `marketplace.Category`

- `category_id`: primary key.
- `category_name`: required, unique, indexed.

Categories are seed/reference data for the MVP. Listing creation accepts an existing category ID; arbitrary category names are not created through the listing endpoint. Deleting a category referenced by a listing is blocked (`PROTECT`).

### 4.4 `LISTINGS` -> `marketplace.Listing`

Suggested fields:

- `listing_id`: primary key.
- `seller`: `ForeignKey(User, on_delete=PROTECT, related_name="listings")`.
- `category`: `ForeignKey(Category, on_delete=PROTECT, related_name="listings")`.
- `title`: required, bounded `CharField`, indexed for search.
- `description`: required `TextField`; it must contain non-whitespace text.
- `price`: non-negative `DecimalField` with an appropriate precision/scale (for example `max_digits=10, decimal_places=2`).
- `item_condition`: constrained choice field with exactly the five values specified in the report.
- `created_at`, `updated_at`: timezone-aware timestamps; `updated_at` changes on edits.

There is deliberately no `status`, sold, draft, or unpublish field in the MVP: a row in `LISTINGS` represents a published listing. Seller ownership is enforced both in DRF permissions/querysets and in the service/update path. A user cannot edit or delete another user's listing.

### 4.5 `LISTING_IMAGES` -> `marketplace.ListingImage`

- `image_id`: primary key.
- `listing`: `ForeignKey(Listing, on_delete=CASCADE, related_name="images")`.
- `image_url`: validated URL (or storage key if a later media service is adopted).
- `display_order`: non-negative integer.
- `is_primary`: boolean.

The MVP uses deterministic seeded image URLs; uploads and object storage are deferred. Add a uniqueness rule for `(listing, display_order)` if the UI depends on stable ordering. A listing deletion cascades to its images.

### 4.6 `COMMENTS` -> `interactions.Comment`

- `comment_id`: primary key.
- `sender`: `ForeignKey(User, on_delete=PROTECT, related_name="comments")`.
- `listing`: `ForeignKey(Listing, on_delete=CASCADE, related_name="comments")`.
- `content`: non-empty, bounded text.
- `created_at`: timezone-aware timestamp.

Comment reads order by `created_at ASC, comment_id ASC` for deterministic display. Posting requires authentication; the sender is always taken from `request.user`, never from request payload. Listing deletion cascades comments.

### 4.7 `FAVOURITES` -> `interactions.Favourite`

Represent the report's many-to-many join table with:

- `favourite_id`: surrogate primary key for Django ergonomics.
- `user`: `ForeignKey(User, on_delete=CASCADE, related_name="favourites")`.
- `listing`: `ForeignKey(Listing, on_delete=CASCADE, related_name="favourited_by")`.
- optional `created_at` if ordering or audit is useful.

Add `UniqueConstraint(fields=["user", "listing"], name="unique_user_listing_favourite")`. This preserves the ERD rule that one user cannot favourite the same listing twice while avoiding complex composite-primary-key handling in Django. Listing deletion cascades favourites; deleting a favourite never deletes its listing.

## 5. Integrity, validation, and deletion rules

Enforce important rules at both serializer/service level (clear API errors) and database level (race-safe integrity):

- Unique username, email, category name, and `(user, listing)` favourite pair.
- `price >= 0` using a PostgreSQL/Django `CheckConstraint`.
- `item_condition` limited to the five report-approved values.
- Required title/category/condition fields and maximum lengths.
- Comments cannot be blank and should have a reasonable maximum length.
- Foreign keys use `PROTECT` for seller, comment sender, and category references; use `CASCADE` from listing to images/comments/favourites.
- Profile deletion follows the user lifecycle policy; do not silently orphan profiles.
- All writes use timezone-aware timestamps and database transactions where multiple rows are changed (registration, listing plus images, favourite toggle).

Avoid relying only on client-side checks. Return HTTP 400 with field-level errors for validation failures, 401 for unauthenticated requests, 403 for authenticated users lacking ownership, 404 for missing/non-visible resources, and 409 where a uniqueness race is surfaced as a conflict.

## 6. Authentication and authorization

Use Django session authentication to match the report's requirement that a successful login establishes an authenticated session:

1. `POST /api/auth/register` validates credentials, creates `User` and `UserProfile` atomically, and returns an account-created confirmation. The frontend then directs the user to the login page, matching the report.
2. `POST /api/auth/login` authenticates username/email plus password, rotates the session key, and sets the HttpOnly session cookie.
3. `POST /api/auth/logout` logs out and invalidates the session.
4. `GET /api/auth/me` returns the current user/profile or 401.

Use CSRF protection for cookie-authenticated unsafe methods. The React client obtains/forwards the CSRF token as configured. In development, explicitly configure `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`; in production prefer same-origin deployment behind a reverse proxy and HTTPS. Do not put passwords or session identifiers in JSON responses or logs.

DRF permissions:

- Public only where the report allows it; marketplace, details, comments, favourites, and My Listings endpoints require authentication.
- Any authenticated user may create a listing/comment/favourite for themselves.
- Only the listing seller may patch/delete that listing. Enforce ownership in the queryset and object permission to avoid ID enumeration through unauthorized updates.
- A user can read/update only their own profile and own listing/favourite collections.

## 7. REST API contract (initial version)

Prefix all endpoints with `/api` and return JSON. Use a consistent envelope for paginated collections (`count`, `next`, `previous`, `results`) and a consistent error shape (`detail` plus optional field errors).

### Authentication

```text
POST   /api/auth/register
POST   /api/auth/login
POST   /api/auth/logout
GET    /api/auth/me
```

### Reference data and listings

```text
GET    /api/categories
GET    /api/listings?q=<title-query>&category=<id>&page=<n>
POST   /api/listings
GET    /api/listings/{listing_id}
PATCH  /api/listings/{listing_id}
DELETE /api/listings/{listing_id}
```

`q` performs case-insensitive title containment (`title__icontains`), with an index/strategy added only if measurements show it is needed. Listing responses include category, seller's safe display information, ordered images, and the requesting user's favourite state where applicable.

### Comments, favourites, and user collections

```text
GET    /api/listings/{listing_id}/comments
POST   /api/listings/{listing_id}/comments
POST   /api/listings/{listing_id}/favourite
DELETE /api/listings/{listing_id}/favourite
GET    /api/me/listings
GET    /api/me/favourites
```

Favourite `POST` should be idempotent from the client's perspective (existing row returns success); the database unique constraint handles concurrent requests. Use pagination for listings, comments, and favourites even if seed data is small.

## 8. Serialization and query performance

Use dedicated read/write serializers where useful: write serializers accept IDs and form fields; read serializers expose nested safe seller/profile/category/image data. Never expose password hashes, staff flags, or internal security fields.

For list/detail queries, use `select_related("seller", "category")` and `prefetch_related("images")`; annotate or prefetch the current user's favourite relation without N+1 queries. Add indexes for foreign keys, `created_at`, and title/category filters based on PostgreSQL `EXPLAIN` results. Keep pagination limits bounded.

## 9. Testing and quality gates

Tests are part of the implementation plan and should run against PostgreSQL (a dedicated test database or container), not only SQLite:

- Model tests: constraints, choices, timestamps, cascading/protected deletes, and favourite uniqueness.
- Authentication tests: registration/login/logout/session persistence, CSRF behavior, duplicate username/email, and password hashing.
- API tests: status codes, serializer validation, pagination/search, comments, favourite idempotency, and ownership permissions.
- Transaction tests: failed registration/listing writes leave no partial rows.
- Query checks for representative list/detail endpoints to catch N+1 regressions.
- Formatting/linting/type checks as selected by the project (for example Ruff, Black, and mypy where practical).

Every migration should be reviewed for destructive operations. CI should run migrations, tests, and lint checks against a clean PostgreSQL service.

## 10. Delivery milestones

1. **Project bootstrap**: create Django project/apps, environment settings, PostgreSQL connection, DRF, CORS/CSRF, and custom User configuration.
2. **Schema and migrations**: implement the seven models, constraints, indexes, admin/read fixtures, and deterministic seed data.
3. **Authentication**: registration, session login/logout, `/me`, profile handling, and permission primitives.
4. **Marketplace API**: categories, listing CRUD, ownership checks, ordered images, pagination, and title search.
5. **Interactions API**: comments and favourite toggle/list endpoints with cascade/uniqueness behavior.
6. **Integration and hardening**: connect React client, verify CSRF/CORS and error contract, run PostgreSQL test suite, query profiling, and deployment configuration.

The API and schema should remain backward-compatible within the MVP. Future capabilities (orders, payments, messaging, reviews, or media uploads) should be introduced as new models/apps and migrations rather than repurposing the seven core tables.
