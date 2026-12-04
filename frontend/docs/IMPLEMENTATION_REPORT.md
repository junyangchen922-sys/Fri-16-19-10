# Frontend Implementation Report

Repository state: `main`, frontend rebuilt on the original prototype design and extended with the
account centre (phase 2) and image upload (phase 3).
Companion documents: [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md),
[ACCOUNT_CENTER_PLAN.md](ACCOUNT_CENTER_PLAN.md), [IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md),
[TEST_REPORT.md](TEST_REPORT.md).

## 1. What was delivered

A Vite React 18 + TypeScript 5 single-page application that serves the whole MVP against the Django
REST API. React Router 6 owns the URL, TanStack Query 5 owns server state, and every request goes
through one typed client in `src/api.ts` that carries the session cookie and the CSRF token.

Phase 2 completes the prototype's account centre: the eight-entry sidebar, the profile overview, the
three order screens (For sale, Sold, Purchased), the three settings screens (Personal details,
Account & security, Addresses) and the checkout the listing detail page opens. Orders are real
records moved through the backend's transition table; only the payment step is mocked, and the
interface says so.

Phase 3 adds image upload. Sellers pick, reorder and remove up to eight photos on the listing form
and members replace their avatar from Personal details, both through one `ImageUploader` component
backed by `POST /uploads`. Until this phase a listing created in the app had no picture at all,
because `images` was read-only on the serializer and artwork only ever arrived from the seed data.

The visual layer is the original static prototype. The first 567 lines of `src/styles.css` are the
prototype stylesheet byte for byte, custom properties and component rules included, followed by one
marked block (lines 568-711) for surfaces the prototype never had: toasts, the confirmation dialog,
field-level validation text, the account panels, the wider checkout and address dialogs and the
review star picker, and the upload grid with its drop-zone, spinner, cover-badge and circular avatar
rules. Markup class names were taken from the prototype's `app.js`, which stays in the
repository under `frontend/legacy-prototype/` as the reference.

## 2. Screen inventory

| Screen | Route | Behaviour |
| --- | --- | --- |
| Explore | `/marketplace` | Hero, category rail from `/categories`, search summary, three sort tabs, listing grid, incremental paging through `next`, heart toggle on each card |
| Listing detail | `/listings/:listingId` | Gallery with thumbnails, seller card with the real rating and review count, category and condition pills, price, facts table, owner Edit/Delete or visitor Save and **Buy now**, question thread |
| Composer | `/listings/new`, `/listings/:listingId/edit` | Shared form for publishing and editing, a Photos uploader above Title, five field-level validation messages, prefilled from the API when editing, ownership checked before the form is offered |
| Profile overview | `/account` | Profile completeness from `GET /me/summary`, items sold this month, saved count, the two most recent purchases |
| For sale | `/account/for-sale` | Own listings with All / Active / Reserved / Drafts tabs, edit and confirmed delete |
| Sold | `/account/sold` | Orders against own listings, All / Completed / Refunded tabs, `Mark as shipped` on `to_ship` |
| Purchased | `/account/purchased` | Own orders, All / To pay / To ship / To receive / To review / Refunds tabs, pay, cancel, confirm delivery, request a refund, leave a review |
| Saved items | `/account/saved` | Favourited listings with a remove control |
| Personal details | `/account/details` | Avatar upload plus display name, email, phone, location and bio, patched field by field |
| Account & security | `/account/security` | Sign-in method, when the password last changed, the password dialog, new-device alert toggle |
| Addresses | `/account/addresses` | Address book with add, edit, remove and `Set as default` |
| Sign in | `/login` | Username or email, notice slot for the message registration hands over, `Invalid login credentials` on rejection |
| Register | `/register` | Username, email, password and confirmation, field errors mapped from the backend response |

`AppShell` wraps every authenticated screen with the prototype header, floating tools and mobile
navigation bar. It reads `GET /auth/me` once, shows a session placeholder while that request is in
flight, and redirects anonymous visitors to `/login` with the path they asked for in history state.
`/` and unknown paths redirect to `/marketplace`, and `/account/listings` redirects to
`/account/for-sale` so older links keep working.

`AccountLayout` fetches `GET /me/summary` once and shares it with all eight panels through outlet
context, and `TopBar`'s account popover reads the same query rather than issuing its own. Sidebar
badges stay empty until the summary lands, because a `0` that later becomes `36` reads as a wrong
answer rather than a pending one.

`ImageUploader` is the one control behind both upload surfaces. The parent form owns the ordered
array of tiles, so it can send the order the member arranged and refuse to submit while a photo is
still in flight — the listing button reads `Waiting for photos…` in that state. Each file is checked
against the accepted types and the 5 MB ceiling before any request leaves, then shown immediately
from `URL.createObjectURL` and swapped for the stored address when the server answers; those object
URLs are revoked on removal and on unmount, which keeps a composer session with several large photos
from holding their decoded bitmaps for the life of the tab. A failed tile stays on screen with a
retry action instead of vanishing. Reordering works by dragging a tile and by the move-earlier and
move-later buttons, and any tile after the first carries a `Set photo N as cover` action; the
keyboard path is the buttons, since drag-and-drop alone would be unreachable. The picker locks at
eight tiles and reads `Limit of 8 reached`. `AvatarUploader` is the same component with `max={1}`,
which drops the ordering controls and rounds the tile, rendered into the `settings-avatar` block the
prototype stylesheet already had.

## 3. Interface copy

Report §4 prescribes exact strings, and all of them are implemented verbatim:
`No listings available.`, `No listings found.`, `You have no published listings.`,
`No available favourite listings.`, `Post question`, `Comment cannot be empty.`, `No comments yet.`,
`Invalid login credentials`, `Account created. Please sign in.`, `Title is required`,
`Price must be a non-negative number`, `Please select an item condition`,
`Unable to publish listing. Please try again.`, `Unable to save changes. Please try again.`,
`Changes saved`, `This listing is unavailable`.

The account centre adds its own copy in the same style. Field messages render beside the field that
caused them, and mutation outcomes that have no page of their own are announced through a polite live
region: `Listing published`, `Listing deleted`, `Saved to your list`, `Removed from saved items`,
`Order placed`, `Payment recorded`, `Marked as shipped`, `Delivery confirmed`, `Order cancelled`,
`Refund requested`, `Review posted`, `Profile updated`, `Password updated`,
`New device alerts on` / `off`, `Address saved`, `Address updated`, `Address removed`,
`Default address updated`. Empty panels read `Nothing here yet`, `No saved addresses yet.` and
`No orders yet. Anything you buy will show up here.`

Upload copy names the file that was refused, because someone who picked six photos at once needs to
know which one failed: `photo.gif is not a JPEG, PNG or WebP image.` and
`beach.jpg is 6.0 MB, over the 5.0 MB limit.` A tile that fails shows
`Could not upload photo.jpg.` beside its retry action, the picker reads `Limit of 8 reached` once the
array is full, the cover tile is badged `Cover`, and the submit button reads `Waiting for photos…`
while an upload is in flight. The form refuses a save with
`Retry or remove the photo that failed to upload.`, and Personal details adds
`Your photo is still uploading.`

## 4. API integration

Base URL `VITE_API_BASE_URL`, defaulting to `/api/v1`. Paths carry no trailing slash because the
backend registers them that way. Reads and writes send `credentials: 'include'`; before the first
write the client calls `GET /auth/csrf` and then sends `X-CSRFToken`. Failures are normalised into
one error shape carrying `status`, `message` and `fields`, so a serializer rejection can be shown on
the offending input while transport failures become page-level messages.

Phase 2 wrappers cover `GET /me/summary`, `PATCH /auth/me`, `POST /auth/password`,
`GET /me/purchases` and `GET /me/sales` with a `?status=` filter, the address CRUD set including
`POST /me/addresses/:id/default`, and the order routes `POST /orders`, `POST /orders/:id/:action` and
`POST /orders/:id/review`. Phase 3 adds `api.uploadImage(file)` posting a `FormData` body to
`POST /uploads` and `api.deleteUpload(fileId)`. `request()` now skips its JSON `Content-Type` default
when the body is `FormData`, because the browser has to set that header itself to append the
multipart boundary; the CSRF token and `credentials: 'include'` still apply, so an upload travels the
same session path as every other write. `mediaUrl()` resolves a stored path against the API origin
and passes absolute, `blob:` and `data:` addresses through untouched, so the same helper serves
previews and stored photos. `readSummary` normalises the summary body, accepting counters either flat
or nested under `counts` and completeness either as a number or as an object with the missing-field
list, so one screen shape survives either serializer.

List endpoints return `{count, next, previous, results}`. The explore grid and the order panels
consume this with `useInfiniteQuery` and a "Load more" control; the settings panels read the first
page and use `count` for their counters.

Mutations invalidate the narrowest useful set. Publishing or editing invalidates `listings`,
`my-listings` and that listing's detail query; deleting adds `favourites`; the favourite toggle
invalidates `listings`, `favourites` and the detail query. Every order transition invalidates the
order collections, the account summary and the listing queries, because a sale changes the listing
status too. Address mutations refetch the address book instead of reordering it locally, since the
backend owns which address is default. Signing out clears the whole cache.

## 5. Deviations from the plan

| Plan | Delivered | Reason |
| --- | --- | --- |
| §2 React Hook Form + Zod | Hand-written validation in each form | The report prescribes exact per-field wording and ordering; the two packages were removed from `package.json` once unused |
| §3 `/my-listings`, `/saved-items` | `/account/listings`, `/account/saved` | The prototype presents both as panels of one account centre, and the shared sidebar needs a parent route |
| §4 "a successful create opens My Listings" | Create and edit both open the listing detail page | The seller sees the published result immediately; the account panel is one click away and its query is invalidated |
| §4 image placeholder only | Uploader on the composer, gallery on the detail page, placeholder when a listing has no photo | The serializer's `images` array became writable in the backend's upload phase, so a listing published in the app can carry its own photos |
| Upload plan §4 `saveListing` sends `{file_id}` only | Entries are `{file_id}` for uploads and `{image_url}` for photos the listing already had | Seeded listings hold external links with no upload record behind them, and sending only `file_id` would have silently dropped them on the first edit |
| Account plan §4 `fetchSummary`, `fetchPurchases`, … | `api.summary`, `api.purchases`, … | Matches the naming already used across the client, where the object provides the verb |
| Account plan §4 `Order.listing` as a full `Listing` | New `OrderListing` type | The order serializer embeds a listing summary without `description` or `item_condition`, so typing it as a full listing would have promised fields that never arrive |
| Account plan §4 profile fields under `profile` | `User` also declares them flat | The account endpoints nest or flatten the same fields depending on the serializer, and `profileValue` reads either shape without a cast |

## 6. Known limitations

- Payment is mocked. `Pay now` moves the order from `to_pay` to `to_ship` through the backend
  transition endpoint; no payment provider is involved, and the checkout dialog states this.
- Image upload is covered by doubles in the automated suites; every Vitest case replaces `fetch` or
  `api.uploadImage`. The real path was exercised manually instead: a photo uploaded from the browser
  reached `/api/v1/uploads`, came back as a stored URL, appeared on the listing tile and on the
  member avatar, and re-uploading identical bytes returned the same row through the
  `(owner, checksum)` dedupe.
- The uploader does no client-side cropping, rotation or compression, offers no paste-from-clipboard
  or camera capture, and shows a spinner per tile instead of a progress percentage, since `fetch`
  cannot report upload progress. These exclusions are the ones agreed in the upload plan's §8.
- Every member block prefers the `avatar` the API resolves and only falls back to a deterministic
  placeholder service when that field is empty, so a member who has never uploaded a photo still
  gets a generated face. A listing with no photo falls back to the shared placeholder image.
- Browsing needs a session. The backend rejects anonymous reads with 401, so there is no public
  catalogue and the shell redirects before any listing request is made.
- Sorting is applied to the pages already loaded rather than by the API, so "Low price" orders what
  is on screen instead of the whole catalogue.
- Search covers listing titles only, and the category filter takes a numeric id, both following the
  backend contract.
- Messaging, follower lists and shipment tracking beyond the status line each order event provides
  are out of scope, as recorded in the account plan's §9.

## 7. Verification

`npm run build` (`tsc -b && vite build`) succeeds with no type errors. 145 Vitest tests pass across
five suites with 96.85% statement coverage over `src/`. Browsing, listing, the account centre and
both upload surfaces were also exercised in a browser against the live Django API and PostgreSQL:
the sold and purchased tabs filtered by status, an address was created and removed, the checkout
dialog opened on a listing owned by another member, and an avatar and a listing photo each
travelled from the file picker to storage and back onto the screen. Details are in
[TEST_REPORT.md](TEST_REPORT.md).
