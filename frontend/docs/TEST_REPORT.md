# Frontend Test Report

Date: 2026-09-14
Scope: `frontend/` after the rebuild on the prototype design, the account centre (phase 2) and
image upload (phase 3)
Chinese version: [TEST_REPORT_CN.md](TEST_REPORT_CN.md)

## 1. Result

145 automated tests pass in five Vitest suites. `npm run build` (`tsc -b && vite build`) completes
with no type errors. Browsing, listing, the account centre and both upload surfaces were additionally
exercised in a browser against the live Django API and PostgreSQL, including an avatar and a listing
photo travelling from the file picker to storage and back onto the screen; the suites themselves run
against a mocked API.

```bash
cd frontend
npm test               # 145 tests, 5 files, ~4 s
npm run test:coverage
npm run build
```

| Suite | Tests | What it protects |
| --- | --- | --- |
| `tests/api.unit.test.ts` | 30 | URL building, CSRF bootstrap, header assembly, error normalisation, field accessors that tolerate both nested and flat payloads, the order and profile helpers, `readSummary` normalisation, `mediaUrl` and `mediaFileId` resolution, and the upload endpoints: a multipart body sent with no `Content-Type` but with `X-CSRFToken`, the CSRF pre-flight when the cookie is missing, a field error on `file`, `DELETE /uploads/:id` and its 409, and `memberAvatar` preferring a resolved photo over the placeholder service |
| `tests/api.regression.test.ts` | 16 | Query-string encoding, the paginated envelope, no-content responses, the 401 that means "no session" as distinct from a 403 refusal, the `/me/summary` and `PATCH /auth/me` contract, address CRUD and default promotion, `?status=` filtering, the 409 on a reserved listing and on an illegal transition |
| `tests/screens.unit.test.tsx` | 61 | Per-screen behaviour: empty states, search wiring, favourite toggle, comment validation, the five composer messages, confirmed delete, login rejection, order-card action selection per status and role, tab-to-status mapping, address validation and editing, the password confirmation check, the new-device toggle including its rollback, the details form patching only what changed, the overview printing a dash instead of a zero while the summary is in flight, the image rules and slot helpers, ten `ImageUploader` cases (preview-to-stored swap, oversized and non-image refusals, an accepted drop, arrow and cover reordering, revoke on removal and on unmount, the limit of eight, failure and retry, single-tile replacement) and four avatar cases including the payload `avatarChange` produces and the save refused while a photo is uploading |
| `tests/screens.regression.test.tsx` | 26 | Report-mandated copy and contract fidelity: category id passthrough, incremental paging, sort tab, owner versus visitor controls, failure wording, question ordering, the notice handed from registration to sign-in, the buyer journey from checkout to a posted review, the 409 on an already-reserved listing, the address book following the backend default, and the photo contract: publishing in the arranged order, an edit replacing the stored set rather than appending, `images: []` when every photo is removed, submission held at `Waiting for photos…` until an upload settles, a failed upload blocking publication, a server error on `images` surfacing beside the picker, the detail gallery rendering resolved upload addresses, and a seller's uploaded avatar replacing the generated placeholder |
| `tests/shell.unit.test.tsx` | 12 | Authentication guard, session placeholder, header search and quick links, sign-out cache clearing, the eight-entry sidebar with counters from one summary request, the header popover reading the same query, route table redirects including `/account/listings` |

## 2. Coverage

`npm run test:coverage` measures everything under `src/` except `main.tsx`, which only mounts the
tree and is covered by the browser pass instead.

| Metric | Result |
| --- | --- |
| Statements | 96.85% |
| Branches | 85.05% |
| Functions | 82.43% |
| Lines | 96.85% |

`api.ts`, `App.tsx`, `session.ts`, `AccountLayout.tsx`, `PersonalDetailsPage.tsx`, `SoldPage.tsx`,
`PurchasedPage.tsx`, `AddressForm.tsx`, `CommentThread.tsx`, `useFavourite.ts`, `ToastProvider.tsx`,
`MarketplacePage.tsx`, `ListingFormPage.tsx`, `AvatarUploader.tsx` and `imageRules.ts` are at or near
full statement coverage, and `ImageUploader.tsx` sits at 93.88%. What remains
uncovered is decorative or defensive: icon variants in `CategoryIcon`, the `onError` image fallbacks
in `ListingCard` and `format.ts`, the pending-state branches of buttons that only appear while a
mutation is in flight, and the "unable to load" blocks behind a failed collection request.

## 3. How the suites are built

Tests live in `frontend/tests/`, a sibling of `src/`, and run on jsdom with
`@testing-library/react` and `@testing-library/user-event`.

API-layer suites replace `fetch` with a recording double (`tests/testUtils.ts`) so a test can assert
the exact URL, method and headers that left the client. Screen suites keep the real client wiring and
spy on the exported `api` object with `vi.spyOn`, which keeps every assertion at the level the screen
actually depends on: which endpoint was called, with which arguments.

`tests/renderScreen.tsx` mounts a screen inside the providers the application really uses — a
throwaway QueryClient with retries off, a `MemoryRouter` seeded with the route and history state
under test, and the toast surface — plus `renderTree` for shell tests and for the overview, which
needs the real `AccountLayout` above it to supply the summary through outlet context, and
`LocationProbe` for asserting where a navigation ended up.

Upload tests need three helpers, all in `tests/testUtils.ts`. jsdom implements neither
`URL.createObjectURL` nor `URL.revokeObjectURL`, so `stubObjectUrls()` installs doubles that hand
back predictable `blob:preview-N` addresses and record every revoke, which is how the leak assertions
are made. `imageFile()` builds a `File` from a few real bytes and overrides `size`, so the 6 MB
rejection costs nothing to test. `mediaFixture(id)` returns the upload response shape.

One thing worth recording for anyone extending these suites: `userEvent.upload` silently filters the
files it is handed against the input's `accept` attribute, so a `.txt` file can never reach the
component through the picker. The type rejection is therefore driven with `fireEvent.drop` on the
upload grid, which exercises the drop zone at the same time. The uploader is a controlled component,
so those tests mount a small harness that holds the array in `useState` and records every emitted
value, and payload assertions read the last one.

Order tests share `orderFixture`, `addressFixture` and `summaryFixture` from `tests/testUtils.ts`.
The buyer-journey regression keeps one mutable `status` variable behind its `api.purchases` stub, so
the refetch after each transition returns the order in the state the backend would have moved it to
rather than a stale copy.

## 4. Defects the suites caught

- The composer sent `category` where the serializer expects `category_id`, so publishing failed with
  a validation error that had nowhere to render. The payload test now pins all five writeable fields.
- Clearing the header search box left the previous `q` in the URL, so the grid kept showing the old
  result set. The shell suite asserts the query is dropped.
- `useInfiniteQuery` kept offering "Load more listings" after the last page because the control was
  driven by the page length rather than `next`. The paging test asserts the button disappears.
- Signing out left the previous member's listings in the query cache, briefly visible to the next
  member on the same browser. The sign-out test asserts the cache is empty afterwards.
- `Order.listing` was first typed as a full `Listing`, but the order serializer embeds a summary with
  no `description` or `item_condition`. Writing the order helper tests surfaced the mismatch, and the
  narrower `OrderListing` type replaced it.
- The details and security screens read profile fields that arrive nested under `profile` from one
  endpoint and flattened onto the member from another, so an edit could open with empty inputs. The
  `profileValue` tests pin both shapes and the `User` type now declares them.
- The personal details form initially sent every field on save, which made an untouched email collide
  with itself in the backend's uniqueness check. `changedFields` now sends only what moved, and both
  a unit test and a screen test hold that line.
- `request()` set `Content-Type: application/json` for every body, which would have broken every
  upload, because the browser has to write that header itself to append the multipart boundary. The
  guard was fixed while planning phase 3 and an API test now asserts that a `FormData` body leaves
  with no content type and with `X-CSRFToken` present.
- Sending only `{file_id}` entries on edit would have dropped the external image links the seeded
  listings carry, since those have no upload record behind them. The edit regression pins the mixed
  payload, `{image_url}` for what the listing already had and `{file_id}` for the new photo.

## 5. Browser verification

Run against PostgreSQL 16, Django on `:8000` and Vite on `:5173`, signed in first as the seeded
seller `demo_seller` and then as a second account created through the interface.

Confirmed: the explore grid renders in the prototype design with hero, category rail, sort tabs and
priced cards; the detail page shows gallery, pills, facts and owner controls; posting a question moves
the heading to `Questions · 1` while a blank submission is refused with `Comment cannot be empty.`;
the card heart reports `Saved to your list` and the item appears under `/account/saved`, where Remove
reports `Removed from saved items` and leaves `No available favourite listings.`; an empty composer
reports all five field messages, publishing reports `Listing published`, editing prefills and reports
`Changes saved`, and deleting asks `Delete this listing?` before reporting `Listing deleted`; signing
out returns to `/login`, a wrong password gives `Invalid login credentials`, and registration returns
to sign-in with `Account created. Please sign in.`; and a search with no matches shows
`No listings found.` with `Clear search`.

A second live pass on 2026-09-14 covered the account centre and both upload surfaces. `/account/sold`
listed five orders with `Mark as shipped` offered only on the `to_ship` card, and the Completed tab
moved the URL to `?tab=completed` and narrowed the list to one; `/account/purchased` showed two orders;
the overview reported profile completeness and the month's sold count from one `/me/summary` request;
`/account/addresses` created an address, showed it with `Set as default` and removed it through the
confirm dialog reporting `Address removed`; `/account/security` and `/account/saved` rendered live
data; and the checkout dialog on another member's listing opened with the buyer's address and the
mocked-payment note, then cancelled without placing an order. An avatar and a listing photo each
travelled from the file picker through `POST /uploads` to storage and back onto the screen, and
re-uploading identical bytes returned the same stored address through the backend's
`(owner, checksum)` dedupe. The password endpoint was exercised over HTTP rather than through the
dialog: a wrong current password and a too-short new one both came back as 400 field errors with the
session intact, and no password was changed.

## 6. Not covered

- Order transitions past `to_ship` in a browser. Delivery and completion were exercised through the
  API and the suites; the live pass stopped after `Mark as shipped`.
- A password change carried through the settings dialog. The endpoint was verified over HTTP instead,
  so the seeded account's password stays as documented.
- Visual regression. Design fidelity was judged by eye against `frontend/legacy-prototype/`; no
  screenshot comparison runs in CI.
- Image upload inside the automated suites. Every upload test replaces `fetch` or `api.uploadImage`
  with a double; the real round trip is covered by the browser pass in section 5 rather than by CI.
- Drag-and-drop reordering with a real pointer. jsdom has no drag implementation, so the reordering
  assertions go through the move-earlier, move-later and cover buttons, and the drop zone is exercised
  with a synthesised drop event. Dragging one tile onto another is unverified.
- Cross-browser and real-device layout. The responsive rules come from the prototype stylesheet and
  were checked by resizing one browser.
