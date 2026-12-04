# Frontend Implementation Plan — Account Centre (Phase 2)

Companion: [backend/docs/ACCOUNT_CENTER_PLAN.md](../../backend/docs/ACCOUNT_CENTER_PLAN.md).
Related: [IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md), which covers the avatar and listing photos.
Baseline: commit `dfc2d73`, 62 passing tests, 96.43% statement coverage.

## 1. Gap against the prototype

`frontend/legacy-prototype/app.js` renders an eight-entry account sidebar (`accountSidebar()`,
line 149). The React app ships two of those entries and no order surface at all.

| Sidebar entry | Prototype source | React today |
| --- | --- | --- |
| My profile | `overviewPanel()`, line 172 | missing |
| For sale | `orderPanel('for-sale')` | partly covered by `MyListingsPage` |
| Sold | `orderPanel('sold')` | missing |
| Purchased | `orderPanel('purchased')` | missing |
| Saved items | `savedPanel()`, line 176 | `SavedItemsPage`, no toolbar row |
| Personal details | `settingsPanel('details')`, line 180 | missing |
| Account & security | `settingsPanel('security')` | missing |
| Addresses | `settingsPanel('addresses')` | missing |

## 2. Routes

`AccountLayout` keeps its two-column shape and gains six children. `/account/listings` stays as a
redirect to `/account/for-sale` so existing links and tests keep working.

| Route | Screen | Tabs |
| --- | --- | --- |
| `/account` | `ProfileOverviewPage` | — |
| `/account/for-sale` | `ForSalePage` | All, Active, Reserved, Drafts |
| `/account/sold` | `SoldPage` | All, Completed, Refunded |
| `/account/purchased` | `PurchasedPage` | All, To pay, To ship, To receive, To review, Refunds |
| `/account/saved` | `SavedItemsPage` | — |
| `/account/details` | `PersonalDetailsPage` | — |
| `/account/security` | `AccountSecurityPage` | — |
| `/account/addresses` | `AddressesPage` | — |

Tab state lives in the query string (`?tab=to-pay`) so a reload and the browser back button both
land on the same list, and each tab maps to the backend `?status=` filter rather than filtering a
full page client-side.

## 3. Sidebar

The sidebar is rebuilt to the prototype's grouping: `My profile`, an `ACTIVITY` heading over For
sale / Sold / Purchased, `Saved items`, then an `ACCOUNT SETTINGS` heading over Personal details /
Account & security / Addresses. Counts come from `GET /me/summary`, fetched once in `AccountLayout`
and shared through outlet context so six children do not each issue the same request. While the
summary is loading the badges render empty rather than `0`, which would otherwise flash a wrong
number.

## 4. Components

New files under `src/features/account/`: `ProfileOverviewPage.tsx`, `ForSalePage.tsx`,
`SoldPage.tsx`, `PurchasedPage.tsx`, `PersonalDetailsPage.tsx`, `AccountSecurityPage.tsx`,
`AddressesPage.tsx`, plus `OrderCard.tsx`, `OrderTabs.tsx`, `AddressForm.tsx`, `PasswordDialog.tsx`
and `ReviewDialog.tsx`. `CheckoutDialog.tsx` goes under `src/features/orders/` because the listing
detail screen owns it.

`OrderCard` renders the prototype's thumbnail / copy / price / status layout and picks its action
buttons from the order status and the viewer's role, so one component serves Purchased, Sold and
the overview's recent-orders strip. The action set follows the backend transition table: buyer sees
Pay or Cancel on `to_pay`, Confirm delivery on `to_receive`, Leave a review on `to_review`; seller
sees Mark as shipped on `to_ship`.

`api.ts` gains typed wrappers for every new endpoint (`fetchSummary`, `fetchPurchases`,
`fetchSales`, `createOrder`, `transitionOrder`, `reviewOrder`, the address CRUD set and
`changePassword`) alongside `Order`, `OrderEvent`, `Address` and `AccountSummary` types, keeping the
existing pattern where components never build URLs themselves.

## 5. Listing detail and chrome

The listing detail page swaps the prototype's inert "I'm interested" button for **Buy now** on
active listings the visitor does not own; it opens `CheckoutDialog`, which asks for a delivery
address (offering a link to `/account/addresses` when the account has none), states plainly that
payment is mocked, and on success routes to `/account/purchased`. Listings the visitor owns keep the
Edit and Delete controls, and `reserved` or `sold` listings show a disabled state instead. The
seller card prints the real `seller.rating` and review count from the API in place of the
prototype's hard-coded `4.9`.

`TopBar`'s account popover wires its Purchased / Sold / Saved counts to the same summary request and
drops the invented "5 followers · 7 following" line, since no follow feature exists.
`MobileNav`'s Profile tab points at `/account`.

## 6. Styling

Every class these screens need already exists in `src/styles.css` lines 1–568, the verbatim
prototype copy: `order-card`, `order-tabs`, `order-tab`, `order-image`, `order-copy`, `order-price`,
`order-status`, `order-seller`, `order-actions`, `overview-card`, `overview-card-wide`,
`progress-track`, `card-kicker`, `text-action`, `recent-section`, `saved-toolbar`, `summary-filter`,
`empty-state`, `settings-card`, `settings-form`, `settings-actions`, `settings-avatar`,
`security-list`, `security-row`, `status-chip.success`, `status-chip.neutral`, `mini-toggle`,
`address-list`, `address-card`, `address-card.default`, `address-line`, `subtle-action`. Only the
checkout dialog and the review star row need new rules, and those go in the appended block after
line 569 that is already marked as additions the prototype did not have.

## 7. Tests

About 30 new tests in the existing five files. `api.unit.test.ts` covers request shape and payload
mapping for the new wrappers; `api.regression.test.ts` covers the 401/403/409 paths, particularly a
409 on buying an already-reserved listing. `screens.unit.test.tsx` covers `OrderCard` action
selection per status and role, tab-to-query mapping, the address form's validation and the password
form's confirmation check. `screens.regression.test.tsx` covers the full buyer journey against the
mocked API — buy, pay, confirm, review — plus deleting a default address and seeing the next one
promoted. `shell.unit.test.tsx` covers the new sidebar grouping, the counts and the
`/account/listings` redirect. Target stays above 90% statements.

## 8. Sequencing

API types and wrappers first, then the sidebar and layout with the summary request, then the three
order screens, then the three settings screens, then checkout on the listing detail, then tests and
the implementation report. Commits per phase and conventional: `feat(account): add the account
centre sidebar and overview`, `feat(orders): add purchase, sale and checkout screens`,
`feat(account): add personal details, security and address screens`, `test(frontend): cover the
account centre`, `docs: document the account centre screens`.

## 9. Deliberate exclusions

No messaging screen, no follower list,
and no shipment tracking timeline beyond the status line each order event provides.
Avatar upload is in scope through [IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md).
