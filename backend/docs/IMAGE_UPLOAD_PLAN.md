# Backend Implementation Plan — Image Upload

Companion: [frontend/docs/IMAGE_UPLOAD_PLAN.md](../../frontend/docs/IMAGE_UPLOAD_PLAN.md).
Related: [ACCOUNT_CENTER_PLAN.md](ACCOUNT_CENTER_PLAN.md), whose avatar field this plan replaces
with a real upload.
Baseline: commit `032e0c7`.

## 1. Current state

Images are external links only. `ListingImage.image_url` is a `URLField(max_length=1000)`, there is
no `ImageField` or `FileField` anywhere in `backend/src`, `settings.py` defines no `MEDIA_ROOT` or
`MEDIA_URL`, Pillow is not in `requirements.txt`, and no view accepts multipart data. On top of
that, `ListingSerializer` marks `images` read-only, so `POST /listings` and `PATCH /listings/{id}`
silently drop any image the client sends. Every image in the database today came from
`seed_data`.

## 2. Why a separate file table

A file table is needed, and `ListingImage` cannot be it. Upload has to happen before the thing the
file belongs to exists: a seller picks photos while composing a listing that has no `listing_id`
yet, so the upload endpoint must store the bytes and hand back a durable handle that the later
`POST /listings` call references. The same handle type serves avatars, which have no listing at all.
`ListingImage` therefore stays what it is, a join row that orders images within one listing, and it
gains a foreign key to the new file table.

```mermaid
erDiagram
    USERS ||--o{ MEDIA_FILES : uploads
    MEDIA_FILES ||--o{ LISTING_IMAGES : "rendered by"
    LISTINGS ||--o{ LISTING_IMAGES : shows
    MEDIA_FILES ||--o| USER_PROFILES : "avatar of"
```

## 3. `uploads.MediaFile` (new app, new table)

`file_id` PK; `owner` FK CASCADE; `file` `ImageField(upload_to=media_upload_path)`;
`original_name` (255); `content_type` (100); `byte_size` PositiveInteger; `width`, `height`
PositiveInteger; `checksum` (64, sha256 hex); `created_at`.

`media_upload_path` ignores the client filename entirely and returns
`uploads/<YYYY>/<MM>/<uuid4hex>.<ext>`, where the extension comes from the format Pillow detected.
A client-supplied name is untrusted input that invites path traversal and collisions, so it is kept
in `original_name` for display and never touches the filesystem.

Constraint `unique_upload_per_owner_checksum` on `(owner, checksum)`. A repeated upload of the same
bytes returns the existing row with `200` instead of creating a second copy, which keeps a seller
who re-picks the same photo from doubling the disk usage.

## 4. Validation

Enforced in the serializer, in this order, so the cheapest check fails first:

- Size: over 5 MB is `400`. Django's `DATA_UPLOAD_MAX_MEMORY_SIZE` does not cover file parts, so
  the limit has to be explicit; `FILE_UPLOAD_MAX_MEMORY_SIZE` only decides memory versus temp file.
- Format: the bytes are opened with Pillow and the detected format must be JPEG, PNG or WebP. The
  extension and the client's `Content-Type` are both trivially spoofable and are not trusted for
  this decision.
- SVG is refused. It can carry script, and it would be served from the same origin as the app, so
  accepting it would hand any seller a stored-XSS vector.
- Dimensions: over 8000px on either side is `400`, which stops a decompression bomb before the
  resize step allocates the pixels.
- Quota: an account holding more than 100 files, or more than 100 MB in total, is `400`. Without a
  cap one account can fill the server's disk.

Accepted files are re-encoded rather than stored verbatim. The long edge is capped at 1600px, which
is more than the largest card or detail view needs, and the re-encode drops EXIF along with it.
That matters here because phone photos routinely carry GPS coordinates, and a marketplace that
publishes a student's home location alongside their furniture has leaked something real. No separate
thumbnail sizes; one capped original keeps the model simple and the cards fast enough.

## 5. Endpoints

| Method | Path | Behaviour |
| --- | --- | --- |
| `POST` | `/uploads` | multipart, single part named `file`; `201` with `{file_id, url, width, height, byte_size, content_type, original_name}`, or `200` with the existing row when the checksum already matches |
| `DELETE` | `/uploads/{id}` | owner only; `409` when a listing or profile still references the file |

Anonymous requests get `401`, another user's file gets `404` rather than `403` so the endpoint does
not confirm that an unknown id exists. `MultiPartParser` is added for these routes only; the rest of
the API stays JSON.

`MEDIA_URL = "/media/"` and `MEDIA_ROOT = BASE_DIR.parent / "media"` (already gitignored). Under
`DEBUG` the files are served by `static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)` in
`config/urls.py`. This is a development convenience and the README will say so plainly: a real
deployment needs a web server or object storage in front, with `X-Content-Type-Options: nosniff`
and ideally a separate origin, because user-uploaded bytes served from the app's own origin are a
standing risk.

## 6. Attaching files

`ListingImage` gains `file` FK PROTECT `null=True`, and `image_url` becomes `blank=True`. A check
constraint `listing_image_has_one_source` requires exactly one of the two to be set, so a row can
never be both an upload and a link, or neither. PROTECT is what makes `DELETE /uploads/{id}` return
`409` instead of leaving a listing with a dangling image.

`ListingImageSerializer` exposes a computed `url` that resolves to `file.url` when the row points at
an upload and to `image_url` otherwise, so clients read one field regardless of source. The frontend
already falls back to `images[0].url` in `imageFor()`, so that side needs no change to keep working.

`images` becomes writable on `POST /listings` and `PATCH /listings/{id}`, taking an ordered list of
`{file_id}` or `{image_url}` entries with an optional `is_primary`. The list replaces the whole set,
which is simpler to reason about and idempotent, and `display_order` follows the array index so the
client's drag order is the stored order. Validation: 1 to 8 entries, exactly one source each, at
most one `is_primary` (the first entry wins by default), and every `file_id` must belong to the
requesting user. A file id owned by someone else fails as an unknown id, which avoids confirming
that another account's file exists.

`UserProfile` gains `avatar_file` FK SET_NULL and keeps `avatar_url` for external links, resolved
into a single computed `avatar` field the same way. This supersedes the account centre plan's
URL-only avatar.

Existing rows migrate untouched: `image_url` is already populated everywhere, `file` starts null,
and the check constraint holds for every current row. Seed data keeps using external links so no
binary blobs enter the repository.

## 7. Files

New app `backend/src/uploads/` with `models.py`, `serializers.py`, `storage.py` (the upload path
callable, the Pillow validation and the resize, kept out of the views so it is unit-testable),
`views.py`, `urls.py`, `admin.py`, `migrations/0001_initial.py`, plus a
`purge_orphan_uploads` management command that deletes unreferenced files older than 24 hours, since
a browser tab abandoned mid-compose leaves bytes behind. Edits to `marketplace` (model, migration,
writable serializer), `accounts` (avatar field, migration), `config/settings.py` (`INSTALLED_APPS`,
media settings, upload limits) and `config/urls.py`. `Pillow>=10.2,<12.0` joins
`requirements.txt`.

## 8. Tests

Tests run under `override_settings(MEDIA_ROOT=<tmpdir>)` with images generated in memory by Pillow,
so nothing is written into the working tree and no fixture binaries are committed.

Unit tests: the upload path callable never reflects the client filename; the format check rejects a
text file renamed `.png` and an SVG; the size, dimension and quota limits; the resize caps the long
edge and leaves a smaller image alone; EXIF is absent after re-encode; the checksum dedupe returns
the first row; the `listing_image_has_one_source` constraint rejects both-set and neither-set rows.

Regression tests: upload then create a listing referencing the file; the full image set is replaced
on `PATCH`; `display_order` follows the array; attaching another user's file fails; deleting a
referenced file is `409` and an unreferenced one is `204`; anonymous upload is `401`; the avatar
round-trip through `PATCH /auth/me`; the orphan purge leaves referenced and recent files alone.
Roughly 30 tests.

## 9. Sequencing

Model, migrations and the storage helper with its unit tests first, then the upload endpoints, then
the writable image set on listings, then the avatar, then the purge command, then the API reference
in the README. Commits: `feat(uploads): add the media file model and storage rules`,
`feat(api): accept image uploads`, `feat(api): attach uploads to listings and avatars`,
`test: cover image upload and validation`, `docs: document the upload API`.

## 10. Deliberate exclusions

No object storage or CDN, no multiple generated sizes, no image moderation, no cropping or rotation
on the server, and no video or document uploads.
