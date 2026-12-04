# Test Report — Second Story (Second-hand Trading Platform)

Date: 2026-09-13 · Machine: macOS (Apple Silicon), Python 3.9.6, Node v26.7.0 · Chinese version: [TEST_REPORT_CN.md](TEST_REPORT_CN.md)

> Status, 2026-09-14: the counts in the tables below record the 2026-09-13 run. The frontend rows
> describe the pre-rebuild frontend, whose only suites targeted `src/api.ts`. The frontend was later
> rebuilt on the restored prototype design and now has 62 tests across five suites in
> `frontend/tests/`; see [`../../frontend/docs/TEST_REPORT.md`](../../frontend/docs/TEST_REPORT.md) for
> its current numbers.
>
> Also on 2026-09-14, finding F8 from the verification pass was closed: anonymous requests to protected
> endpoints now answer 401 rather than 403, because `config/authentication.py` advertises a
> `WWW-Authenticate: Session realm="api"` challenge, and every route accepts an optional trailing
> slash. That added five backend tests and one frontend test, so the backend suite is now 147 tests
> (83 unit, 64 regression) at 98% statement coverage (454 statements, 9 missed) and the project total
> is 209. Section 7's smoke pass and the appendix output below were re-run today against the new code;
> section 8's first paragraph now records the deviation as resolved.
>
> Later the same day the account centre and order lifecycle landed: a new `orders` app, an `Address`
> model, and the `/api/me/**` endpoints. The backend suite is now 325 tests (191 unit, 134 regression),
> green on both PostgreSQL 16 and in-memory SQLite, at 99% statement coverage (980 statements, 9 missed,
> all in the `wsgi`/`asgi` entry points and the PostgreSQL branch of the test settings). The new files are
> `tests/unit/test_orders_models.py`, `test_orders_serializers.py`, `test_orders_services.py`,
> `tests/regression/test_account_regression.py` and `tests/regression/test_orders_regression.py`. The
> per-file tables below still describe the 2026-09-13 phase-1 suite; for the phase-2 endpoints, status
> contract and coverage see
> [`IMPLEMENTATION_REPORT.md`](IMPLEMENTATION_REPORT.md).
>
> Image upload landed after that: a new `uploads` app with a `MediaFile` table, `POST /uploads` and
> `DELETE /uploads/{file_id}`, a writable `images` array on listings, and an uploadable avatar. The
> backend suite is now 427 tests (252 unit, 175 regression), green on both PostgreSQL 16 and in-memory
> SQLite, at 99% statement coverage (1327 statements, 10 missed: the `wsgi`/`asgi` entry points, the
> PostgreSQL branch of the test settings, and the `DEBUG`-only media route). The new files are
> `tests/unit/test_uploads_storage.py` (27 tests over the upload path builder, the format, size,
> dimension and quota gates, the resize, the EXIF strip and the checksum),
> `tests/unit/test_uploads_models.py` (26 over the checksum dedupe, the per-account quota, the
> reference check, the one-source constraint on image rows and the resolved avatar),
> `tests/unit/test_uploads_serializers.py` (6 over the absolute media URL helper and the ownership
> resolver) and `tests/regression/test_uploads_regression.py` (41 over the two endpoints, attaching
> and replacing a listing's image set, the avatar round trip through `PATCH /auth/me`, and the orphan
> purge command). All of them run under a temporary `MEDIA_ROOT` supplied by `tests/media.py`, with
> the images generated in memory by Pillow, so no fixture binaries are committed and nothing is
> written into the working tree. The appendix at the end of this report records this run.
>
> A live end-to-end pass on 2026-09-14 then exercised the running stack, browser to PostgreSQL,
> rather than a mocked one, and caught two defects the suites had missed. `seed_data` aborted on a
> database seeded by an earlier revision, because phase 2 renamed the seeded buyer while keeping its
> email and the command only ever looked an account up by username; `ensure_user()` now adopts the
> row that already owns the email. And a member who had uploaded a photo was still drawn with the
> generated placeholder on listing cards, listing detail, order cards and comment threads, because
> those screens called `avatarFor()` directly and `CommentSerializer.get_sender` built its own dict
> instead of the shared `user_summary()`. Both are fixed and pinned:
> `tests/unit/test_config_and_seed.py::test_seed_adopts_an_existing_account_that_owns_the_email`
> covers the first, an updated
> `tests/unit/test_interactions_serializers.py::test_sender_block_exposes_only_safe_fields` the
> serializer half of the second, and two new frontend cases the client half. The backend suite is now
> 430 tests (255 unit, 175 regression) and the frontend suite 145.
>
> A follow-up audit of the live database on 2026-09-14 removed the rows that manual verification had
> left behind and exposed one more gap in the same adoption path: an adopted account keeps the empty
> profile that registration created, because `ensure_user()` only passed the display name and location
> as `get_or_create` defaults. `seed_data` now fills blank profile fields on an existing profile and
> leaves anything a person set alone, pinned by
> `tests/unit/test_config_and_seed.py::test_seed_fills_a_blank_profile_on_an_adopted_account` and
> `::test_seed_keeps_profile_details_a_person_already_set`. That brought the backend suite to its
> current 430 tests (255 unit, 175 regression) at 99% statement coverage, 1341 statements with the
> same 10 missed.

## 1. Summary

All 163 automated tests pass. The backend suite was executed twice, once against the real PostgreSQL 16 target and once against in-memory SQLite, with identical results. Writing the tests surfaced three real defects in the API plus one wrong validator type, all of which are fixed; the three API defects are locked down by regression tests.

| Suite | Framework | Tests | Result | Runtime |
| --- | --- | --- | --- | --- |
| Backend unit (`backend/tests/unit/`) | Django `TestCase` / pytest | 81 | pass | — |
| Backend regression (`backend/tests/regression/`) | Django `TestCase` / pytest | 61 | pass | — |
| Backend total on PostgreSQL 16.15 | `manage.py test` | 142 | pass | 0.84 s |
| Backend total on SQLite (in-memory) | `pytest` | 142 | pass | 1.68 s |
| Frontend unit (`api.unit.test.ts`) | Vitest + jsdom | 14 | pass | — |
| Frontend regression (`api.regression.test.ts`) | Vitest + jsdom | 7 | pass | 0.7 s |

Coverage: backend 98% of statements (450 statements, 9 missed); frontend `src/api.ts` 100% of statements, branches, functions and lines.

Supporting checks: `manage.py check` reports no issues, `tsc -b` compiles cleanly with the test files included, `npm run build` still produces a production bundle, and a manual smoke pass against a live server on seeded PostgreSQL data confirms the documented request flow end to end.

## 2. Environment

The Python environment lives in `.venv` at the repository root and was created with the system interpreter:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m pip install pytest pytest-django pytest-cov coverage
```

Installed versions: Django 4.2.30, djangorestframework 3.15.2, django-cors-headers 4.9.0, psycopg2-binary 2.9.12, python-dotenv 1.2.1, pytest 8.4.2, pytest-django 4.11.1, pytest-cov 7.1.0, coverage 7.10.7.

Frontend test tooling was added to `frontend/devDependencies`:

```bash
cd frontend && npm install -D vitest@2.1.9 jsdom@25.0.1 @vitest/coverage-v8@2.1.9
```

The project targets PostgreSQL, so PostgreSQL 16 was installed and started locally rather than mocked:

```bash
brew install postgresql@16
export PATH="/opt/homebrew/opt/postgresql@16/bin:$PATH"
pg_ctl -D /opt/homebrew/var/postgresql@16 -l /tmp/pg16.log start
psql -d postgres -c "CREATE ROLE postgres LOGIN SUPERUSER PASSWORD 'postgres';"
createdb -O postgres secondhand
```

Reported server version: `PostgreSQL 16.15 (Homebrew) on aarch64-apple-darwin25.6.0`. The cluster was started with `pg_ctl` instead of `brew services` so it does not register itself as a login item; stop it with `pg_ctl -D /opt/homebrew/var/postgresql@16 stop`.

### Test configuration

`backend/src/config/settings_test.py` inherits everything from `config.settings` so the tests exercise the production configuration, and only redirects the database. With no environment override it keeps PostgreSQL and creates `test_secondhand`; with `TEST_DATABASE_ENGINE=sqlite` it swaps in an in-memory SQLite database so the suites also run on a machine without a server. It pins `PASSWORD_HASHERS` to MD5 (still a real hash/verify round trip, just fast) and forces `DEBUG=False` so error responses match production behaviour.

`backend/pytest.ini` wires pytest-django to that settings module, adds `src` and the backend root to `pythonpath`, and restricts collection to `tests`.

## 3. How to run

```bash
# Backend against PostgreSQL (creates and drops test_secondhand)
cd backend
../.venv/bin/python manage.py test tests --settings=config.settings_test
../.venv/bin/python -m pytest --cov=src --cov-report=term-missing

# Backend without a local PostgreSQL server
TEST_DATABASE_ENGINE=sqlite ../.venv/bin/python manage.py test tests --settings=config.settings_test

# Frontend
cd ../frontend
npm test              # vitest run
npm run test:coverage # vitest run --coverage
```

`npm test`, `npm run test:watch` and `npm run test:coverage` were added to `frontend/package.json`.

## 4. What the tests cover

### 4.1 Backend unit tests (81)

Unit tests talk to models and serializers directly, with no HTTP layer, and use the shared builders in `backend/tests/factories.py`.

| File | Tests | Focus |
| --- | --- | --- |
| `unit/test_accounts_models.py` | 10 | Custom manager (password hashing, email normalisation, required fields, superuser flags), unique username/email, one-to-one profile, string forms, timezone-aware timestamps |
| `unit/test_accounts_serializers.py` | 15 | Registration validation (confirmation match, 8-character minimum, case-insensitive duplicate username/email, email format, optional profile block), login by username or email, rejection of wrong credentials and inactive users, and the guarantee that password hashes are never serialised |
| `unit/test_marketplace_models.py` | 15 | Category uniqueness, newest-first ordering, the non-negative price database constraint (zero allowed, negative rejected), all five condition choices, `PROTECT` on seller and category, cascade to images, `display_order` uniqueness per listing, URL validation |
| `unit/test_marketplace_serializers.py` | 16 | `category_id` mapping, blank description rejection, negative price, unknown category, read-only seller/id fields, nested images, and `is_favourite` behaviour for anonymous versus annotated querysets |
| `unit/test_interactions_models.py` | 8 | Comment ordering oldest first, 1000-character boundary (1000 valid, 1001 rejected), blank rejection, `PROTECT` on sender, unique `(user, listing)` favourite pair, cascade on user deletion |
| `unit/test_interactions_serializers.py` | 8 | Content trimming, whitespace and length rejection, the sender block exposing only `user_id`/`username`/`display_name`, and sender being unwritable from the payload |
| `unit/test_config_and_seed.py` | 9 | Pagination defaults (20 per page, 100 cap), locked-down DRF defaults (session auth, `IsAuthenticated`, HTTP-only cookie), every documented route resolving to its view, both database configuration branches (`DATABASE_URL` versus discrete `POSTGRES_*` variables), and `seed_data` being deterministic, idempotent and producing valid rows |

### 4.2 Backend regression tests (61)

Regression tests drive the API through Django's test client over the real URL configuration, so they cover routing, authentication, CSRF, permissions, pagination and transaction behaviour together.

| File | Tests | Focus |
| --- | --- | --- |
| `regression/test_auth_regression.py` | 19 | Registration creating both user and profile without logging the caller in and without leaking credentials, field-scoped duplicate errors, rollback of the user row when the profile write fails, login by username or email starting a session, HTTP-only session cookie, logout invalidating the session, `PATCH /auth/me` (including creating a missing profile), the CSRF bootstrap endpoint, unsafe requests being refused without a token and accepted with one, and every protected endpoint refusing anonymous callers |
| `regression/test_listing_regression.py` | 21 | Full create/read/update/delete round trip, seller taken from the session rather than the payload, field-scoped validation errors, 404 for missing listings, images returned in display order, non-owners blocked from `PATCH`/`PUT`/`DELETE` but still able to read, `my listings` scoping, newest-first ordering, case-insensitive title-only search, category filtering and filter combination, a 400 for a non-numeric category, the pagination envelope with `page_size` capped at 100, and the categories endpoint staying unpaginated |
| `regression/test_interactions_regression.py` | 13 | Posting and listing comments oldest first, comments scoped to their listing, blank comment rejection, 404 on a missing listing, cascade on listing deletion, idempotent favourite and un-favourite, per-user isolation, the `is_favourite` flag following the toggle, and the saved-items collection reflecting deletions |
| `regression/test_query_regression.py` | 5 | `CaptureQueriesContext` assertions that the listing list, saved items, my listings, comment list and listing detail endpoints issue a bounded number of queries that does not grow with the number of rows returned, which is what protects the `select_related`/`prefetch_related`/`annotate` work from silent regressions |
| `regression/test_legacy_api.py` | 3 | The original `backend/tests/tests/test_api.py` smoke tests, relocated so the historical happy paths keep running alongside the new suites |

### 4.3 Frontend tests (21)

`frontend/src/main.tsx` calls `createRoot` at import time, so it cannot be imported by a test without mounting the whole application. The tests therefore target `frontend/src/api.ts`, which is where the browser-side contract with the backend actually lives. `frontend/src/__tests__/testUtils.ts` installs a `fetch` double that records every call and replays queued responses, plus cookie helpers and a listing fixture.

| File | Tests | Focus |
| --- | --- | --- |
| `api.unit.test.ts` | 14 | Presentation helpers (`imageFor`, `idFor`, `categoryName`, `sellerName`) across their fallback chains, and the request pipeline: no CSRF preflight for `GET`, a preflight fetch when the cookie is missing, `X-CSRFToken` forwarded when it exists, `Content-Type` set only when there is a body, pagination envelope unwrapping, `204` resolving to `undefined`, and error messages built from `detail`, `message`, field-error arrays or the bare status code with `status` attached |
| `api.regression.test.ts` | 7 | Pins the wire contract: authentication routes and payload shapes (login sending both `username` and `email`, registration sending all four fields), wrapped and bare user responses, search query encoding and blank-input trimming, listing CRUD verbs and paths, comment and favourite routes, `credentials: 'include'` on every request, and both collection shapes unwrapping |

## 5. Coverage

Backend, from `pytest --cov=src` (identical on PostgreSQL and SQLite):

```
TOTAL   450 statements   9 missed   98%
```

Every application module reaches 100%: models, serializers, views, urls, admin, pagination and the `seed_data` command. The nine uncovered statements are `config/wsgi.py` and `config/asgi.py` (four each, WSGI/ASGI entry points that only run under a real server) and one line in `config/settings_test.py` (the PostgreSQL branch, which is skipped when the suite runs on SQLite and covered when it runs on PostgreSQL).

Frontend, from `npm run test:coverage`:

```
File     | % Stmts | % Branch | % Funcs | % Lines
api.ts   |     100 |      100 |     100 |     100
```

## 6. Defects found and fixed

All four are fixed; the first three were found by tests that failed first and pass now.

**1. `PATCH /api/v1/auth/me` returned stale profile data.** `MeView.patch` saved the profile and then serialised `request.user`, whose cached `profile` relation still held the pre-update values, so a client that renamed itself to `Alice A.` got the old display name back and only saw the change after a reload. Fixed in `backend/src/accounts/views.py` by re-reading the user with `select_related("profile")` before serialising. Covered by `test_profile_can_be_patched_through_me`.

**2. Saved items always reported `is_favourite: false`.** `MyFavouritesView` did not annotate `_is_favourite`, so every listing in the saved-items list — a list that by definition contains only favourited listings — serialised the flag as false, which is enough to make an un-favourite button render in the wrong state. Fixed in `backend/src/interactions/views.py` with an `Exists(...)` annotation. Covered by `test_saved_items_collection`.

**3. A non-numeric `?category=` crashed the listing endpoint.** `ListingListCreateView.get_queryset` passed the raw query parameter into `filter(category_id=...)`, so `/api/v1/listings?category=abc` raised a database-level `ValueError` and returned 500. Fixed in `backend/src/marketplace/views.py` by raising a DRF `ValidationError`, which now returns `400 {"category": "Category filter must be a numeric category id."}`. Covered by `test_non_numeric_category_filter_returns_400`.

**4. The `DecimalField` min-value validator had the wrong type and produced 36 warnings per run.** `Listing.price` declared `MinValueValidator(0)`, from which DRF derives `min_value=0` and then warns `min_value should be a Decimal instance` on every serializer build. Validation worked, but the noise buried real warnings. Fixed in `backend/src/marketplace/models.py` by using `MinValueValidator(Decimal("0.00"))`. `makemigrations --check` confirms no new migration is needed (`0 == Decimal("0.00")`, so the field deconstructs identically), and the suite now reports zero warnings instead of 36.

### Performance fixes from the query-count suite

`test_query_regression.py` also exposed N+1 query patterns that were not functional bugs but grew linearly with page size. Both serializers read `seller.profile.display_name`, which was never joined, so listing pages issued one extra query per row. The listing, my-listings, saved-items and comment querysets now `select_related` the profile as well, and the query-count assertions keep it that way. The same pass removed a function-level `import` inside `MyFavouritesView` and two unused imports in `marketplace/views.py`.

## 7. Live API smoke check

To confirm the suites match real runtime behaviour rather than only the test client, the backend was migrated and seeded on the local PostgreSQL database and exercised with `curl` against `manage.py runserver` with `DJANGO_DEBUG=false`:

| Request | Result |
| --- | --- |
| `GET /api/v1/listings` (anonymous) | 401, with `WWW-Authenticate: Session realm="api"` |
| `GET /api/v1/auth/csrf` | 200, sets `csrftoken` |
| `POST /api/v1/auth/login` (`demo_seller`) | 200, user plus profile, no credentials in the body |
| `GET /api/v1/auth/me` | 200 |
| `GET /api/v1/listings` | 200, `{count: 2, next, previous, results}` with nested seller, category and images |
| `GET /api/v1/categories` | 200, five categories, unpaginated |
| `GET /api/v1/listings?category=abc` | 400 with the field-scoped message |
| `POST /api/v1/auth/logout` | 200, and `GET /auth/me` afterwards returns 401 |

One detail worth recording for frontend work: Django rotates the CSRF token on login, so a client that caches the token it read before logging in will get a 403 on its next write. The first smoke run reproduced exactly that. `api.ts` reads the cookie fresh on every request, so it is unaffected.

## 8. Known gaps and deviations

Anonymous requests to protected endpoints returned **403 instead of the 401 written in the implementation plan** when this report was first written, which is standard DRF behaviour for session authentication because it sends no `WWW-Authenticate` challenge. This is now fixed: `src/config/authentication.py` subclasses DRF's `SessionAuthentication` and returns a `Session realm="api"` challenge from `authenticate_header()`, which is enough for DRF to keep the 401 of `NotAuthenticated`. The scheme is deliberately not `Basic`, so browsers open no native credentials dialog. CSRF failures still raise `PermissionDenied` and keep their 403, and an authenticated user touching someone else's listing still gets 403 with no challenge header, so the two cases stay distinguishable. Both statuses are asserted in `tests/regression/test_auth_regression.py`.

There are no component or end-to-end browser tests. `main.tsx` mounts the application as a side effect of being imported, so testing the React tree would require refactoring the entry point; the API contract is covered instead, and the UI was verified manually through the smoke pass above.

The suite now runs warning-free; the 36 DRF `min_value should be a Decimal instance` warnings reported earlier are fixed as item 4 in section 6.

No lint or type gate runs in CI for the backend (Ruff, Black and mypy are not installed), and there is no CI configuration at all, so all of the above is run locally. Coverage of `wsgi.py`/`asgi.py` would require a live server harness and is not attempted.

## Appendix — key command output

```
$ ../.venv/bin/python manage.py test tests --settings=config.settings_test
Creating test database for alias 'default'...
Found 427 test(s).
System check identified no issues (0 silenced).
Ran 427 tests in 4.011s
OK

$ TEST_DATABASE_ENGINE=sqlite ../.venv/bin/python -m pytest --cov=src
427 passed, 1 warning in 3.34s
TOTAL   1327   10   99%

$ ../.venv/bin/python manage.py check
System check identified no issues (0 silenced).

$ ../.venv/bin/python manage.py makemigrations --check --dry-run
No changes detected
```

The single warning is `NotOpenSSLWarning` from `urllib3`, raised by the system OpenSSL build rather
than by anything in this project. Frontend command output lives in
[`../../frontend/docs/TEST_REPORT.md`](../../frontend/docs/TEST_REPORT.md), which is the current
record for that side.
