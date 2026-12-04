# Second Story Frontend

React and TypeScript single-page application for the Second Story second-hand marketplace. The
interface reproduces the original static prototype (kept in `frontend/legacy-prototype/` as the
design reference) and is driven entirely by the Django REST API.

Chinese version: [README_CN.md](README_CN.md)

## Development

```bash
npm install
echo 'VITE_API_BASE_URL=http://localhost:8000/api/v1' > .env.local
npm run dev        # http://localhost:5173
```

The API base defaults to `/api/v1` and is overridden with `VITE_API_BASE_URL`. Every request is
sent with `credentials: 'include'` so Django session cookies apply; before the first write the
client fetches `GET /auth/csrf` and replays the token in the `X-CSRFToken` header.

```bash
npm run build          # tsc -b && vite build, emits dist/
npm run preview        # serve the production bundle
npm test               # vitest run
npm run test:coverage  # coverage over src/, excluding main.tsx
```

## Routes

| Route | Screen |
| --- | --- |
| `/login`, `/register` | Sign-in and registration, outside the application shell |
| `/marketplace` | Explore grid with hero, category rail, search summary and sort tabs |
| `/listings/:listingId` | Listing detail with gallery, seller card, owner controls and question thread |
| `/listings/new`, `/listings/:listingId/edit` | Listing composer, shared by publishing and editing, with the photo uploader |
| `/account` | Profile overview: completeness, items sold this month, saved count, recent purchases |
| `/account/for-sale` | Seller's own listings with All / Active / Reserved / Drafts tabs, edit and confirmed delete |
| `/account/sold` | Orders against the member's listings, with `Mark as shipped` |
| `/account/purchased` | Orders the member placed: pay, cancel, confirm delivery, request a refund, leave a review |
| `/account/saved` | Favourited listings with a remove control |
| `/account/details` | Avatar upload plus display name, email, phone, location and bio, patched field by field |
| `/account/security` | Sign-in method, password change dialog, authenticator MFA enrollment and recovery codes |
| `/account/addresses` | Address book with add, edit, remove and `Set as default` |
| `/account/listings` | Redirect to `/account/for-sale`, kept for older links |
| `/`, anything else | Redirect to `/marketplace` |

Everything below the shell requires a session. `AppShell` reads `GET /auth/me` and sends anonymous
visitors to `/login`, remembering the path they asked for. The eight account panels render inside
`AccountLayout`, which fetches `GET /me/summary` once and shares it through outlet context.

## Source layout

```text
frontend/
├── index.html
├── vite.config.ts
├── vitest.config.ts
├── src/
│   ├── main.tsx                 # providers: QueryClient, BrowserRouter, ToastProvider
│   ├── App.tsx                  # route table
│   ├── api.ts                   # typed client, CSRF handling, pagination envelope
│   ├── styles.css               # prototype stylesheet plus a marked additions block
│   ├── lib/format.ts            # price, condition, relative time, avatar and image fallbacks
│   ├── lib/imageRules.ts        # accepted image types, 5 MB ceiling, per-file validation
│   ├── components/              # AppShell, TopBar, MobileNav, ListingCard, StateBlock,
│   │                            # ToastProvider, ConfirmDialog, CategoryIcon,
│   │                            # ImageUploader, AvatarUploader
│   └── features/
│       ├── auth/                # session hooks, LoginPage, RegisterPage
│       ├── listings/            # MarketplacePage, ListingDetailPage, ListingFormPage
│       ├── comments/            # CommentThread
│       ├── favourites/          # useFavourite toggle
│       ├── orders/              # CheckoutDialog
│       └── account/             # AccountLayout plus the eight panels, OrderCard,
│                                # OrderListPanel, OrderTabs, AddressForm,
│                                # PasswordDialog, ReviewDialog
├── tests/                       # Vitest suites, sibling of src/
└── legacy-prototype/            # original static demo, design reference only
```

## Documents

- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) — agreed plan for the browsing and listing screens
- [ACCOUNT_CENTER_PLAN.md](ACCOUNT_CENTER_PLAN.md) — agreed plan for the account centre and orders
- [IMAGE_UPLOAD_PLAN.md](IMAGE_UPLOAD_PLAN.md) — agreed plan for listing photos and avatar upload
- [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) — what was delivered and where it deviates
- [TEST_REPORT.md](TEST_REPORT.md) ([中文](TEST_REPORT_CN.md)) — suites, coverage and the browser pass
