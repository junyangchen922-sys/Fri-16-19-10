# Frontend Implementation Plan — Image Upload

Companion: [backend/docs/IMAGE_UPLOAD_PLAN.md](../../backend/docs/IMAGE_UPLOAD_PLAN.md).
Related: [ACCOUNT_CENTER_PLAN.md](ACCOUNT_CENTER_PLAN.md), whose avatar field this plan replaces
with a real upload.
Baseline: commit `032e0c7`.

## 1. Current state

`ListingFormPage.tsx` has five fields — Title, Description, Price, Condition, Category — and no
image control of any kind; the word `image` does not appear in the file. Cards and detail pages show
photos through `imageFor()` in `api.ts`, which reads the seed data's external links, so a listing a
user creates through the app has no picture at all.

## 2. The request helper has to change first

`request()` in `src/api.ts` sets `Content-Type: application/json` whenever a body is present and no
header was passed. A `FormData` body sent through it would be broken, because the browser has to set
that header itself in order to append the multipart boundary. The guard becomes
`if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type'))`. The
CSRF header and `credentials: 'include'` still apply, so uploads go through the same session path as
every other write.

## 3. `ImageUploader`

New `src/components/ImageUploader.tsx`, controlled by its parent, holding an ordered array of
`{ fileId, url, status }`.

A hidden `<input type="file" multiple accept="image/jpeg,image/png,image/webp">` behind a labelled
button, plus a drop zone on the surrounding area. Selected files are checked client-side for type
and the 5 MB limit before anything is sent, with the offending filename named in the message, since
a rejection that arrives after a slow upload of a 20 MB photo is a poor experience. The server
repeats every check, because a client-side check is a courtesy and not a control.

Each file gets an immediate local preview from `URL.createObjectURL`, replaced by the server URL on
success and revoked on unmount and on removal; without the revoke, composing a listing with several
large photos leaks the decoded bitmaps for the life of the tab. A failed upload leaves the tile in
place with a retry action rather than silently dropping the file.

Uploads show a spinner per tile rather than a percentage. `fetch` cannot report upload progress, and
introducing `XMLHttpRequest` solely for a progress bar would leave the codebase with two request
paths and two CSRF handling sites, which is not worth a number that is only interesting for a few
hundred milliseconds on a campus network.

Reordering is drag-and-drop, with move-left and move-right buttons and `aria-label`s alongside it.
Drag-and-drop alone is unreachable by keyboard and screen reader, so the buttons are the accessible
path, not a fallback. The first tile is the primary image and is labelled as such; a "Set as cover"
action on any other tile promotes it. Maximum eight images, matching the server limit, with the
picker disabled once the array is full.

## 4. Wiring

`api.ts` gains `uploadImage(file: File): Promise<MediaFile>` posting `FormData` to `/uploads`,
`deleteUpload(fileId)`, and a `MediaFile` type. `ListingImage` gains `file_id` and the resolved
`url`. `saveListing` sends `images` as the ordered array of `{ file_id }`, so the whole set is
replaced on edit, which matches the server's replacement semantics and keeps the client from having
to diff.

`ListingFormPage` gets a Photos section above Title, prefilled from the existing images when
editing. Submitting is blocked while an upload is pending, so the listing cannot be saved with a
half-uploaded photo, and the button says why. A listing may still be saved with no photo; the
placeholder path in `imageFor()` already covers that and the assignment does not require an image.

`PersonalDetailsPage` from the account centre plan uses a single-file `AvatarUploader` built on the
same component with `multiple` off, rendered into the `settings-avatar` block that already exists in
the stylesheet.

## 5. Styling

The upload grid needs rules the prototype never had — the tile grid, the drop-zone hover state, the
spinner overlay and the cover badge — so they go into the appended block after line 569 of
`src/styles.css`, alongside the other additions, and reuse the existing `subtle-action`,
`status-chip` and `empty-state` classes where they fit.

## 6. Tests

Unit tests in `screens.unit.test.tsx` and `api.unit.test.ts`: a `File` built in the test is posted as
`FormData` with no explicit `Content-Type` header and with `X-CSRFToken` present; an oversized file
and a `.txt` file are rejected before any request is made, naming the file; the move buttons and the
cover action reorder the array; removal revokes the object URL; the picker is disabled at eight
files; a failed upload keeps its tile and offers retry.

Regression tests in `screens.regression.test.tsx` and `api.regression.test.ts`: composing a listing
with two uploads sends `images` in the displayed order; editing replaces the set rather than
appending; a `400` from the server surfaces on the Photos field; submit stays disabled until every
upload settles; the avatar round-trips through the details form. Roughly 20 tests, with the suite
staying above 90% statements.

## 7. Sequencing

The `FormData` fix and the API wrappers first, then `ImageUploader` with its unit tests, then the
listing form, then the avatar, then the regression tests and the implementation report. Commits:
`fix(api): send multipart bodies without a JSON content type`,
`feat(listings): add the image uploader to the listing form`,
`feat(account): upload an avatar from personal details`,
`test(frontend): cover image upload`.

## 8. Deliberate exclusions

No client-side cropping, rotation or compression, no paste-from-clipboard, no camera capture, and no
upload progress percentage.
