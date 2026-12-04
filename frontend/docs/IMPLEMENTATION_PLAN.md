# Frontend Implementation Plan

## 1. Purpose and scope

This plan covers the React frontend for the Second Story second-hand trading platform. It follows the Assignment 1 MVP and its ERD. The MVP includes registration, login, logout, authenticated marketplace browsing, title search, item details, public listing comments, listing creation/editing/deletion, and favourite listings.

The following prototype-only or future features are excluded: image upload and management, orders, payments, delivery tracking, ratings, private or real-time messaging, auctions, sold/reserved workflows, and account/profile editing.

All frontend implementation documents created later should be stored under `frontend/docs/`.

## 2. Frontend stack

- React with TypeScript and Vite.
- React Router for URL routing and protected routes.
- TanStack Query for server state, caching, loading/error states, and invalidation after mutations.
- React Hook Form with Zod for form state and client-side validation.
- A small API client based on `fetch` or Axios, configured to send cookies with requests.
- Existing visual styles may be reused where useful, but prototype sample state must be replaced by API-backed state.

Redux is not planned for the MVP. Authentication and listing data are server state and can be handled by TanStack Query.

## 3. Route structure

Public routes:

- `/login`
- `/register`

Authenticated routes:

- `/marketplace`
- `/listings/:listingId`
- `/listings/new`
- `/listings/:listingId/edit`
- `/my-listings`
- `/saved-items`

An authentication guard should redirect unauthenticated users to `/login`. After login, the user is sent to `/marketplace`; after logout, the user is sent to `/login`.

## 4. Page responsibilities

### Login and registration

- Login accepts username or email plus password.
- Registration accepts trimmed username, email, password, and password confirmation.
- Display field-level validation errors and preserve valid values after failed submission.
- Never store or display a password hash on the client.

### Marketplace

- Load published listings for authenticated users.
- Search only listing titles using a trimmed, case-insensitive substring query.
- An empty or whitespace-only query loads all listings.
- Display loading, request-failure, no-listings, and no-search-results states distinctly.
- Each card displays title, price, image or placeholder, seller identifier/display name, and a link to details.

### Item detail

- Load one listing by ID and display title, price, category, condition, description, seller, image area, and comments.
- Show `This listing is unavailable` for a missing or deleted listing.
- Display comments for this listing only, oldest to newest.
- Allow an authenticated user to post a non-empty public comment.
- Allow saving/removing the listing from favourites.

### My Listings

- Load only the authenticated seller's listings.
- Provide create, edit, and delete controls.
- Confirm deletion in the UI, then invalidate marketplace, search, detail, and favourite queries.
- Display the required empty state when no listings remain.

### Create and edit listing

- Fields: title, price, category, item condition, and description.
- Preserve valid input on validation errors.
- Conditions are `new`, `like_new`, `good`, `fair`, and `poor`.
- A successful create opens My Listings; a successful edit keeps the same listing ID and seller.
- No image upload control is included in the MVP. New listings use an image placeholder.

### Saved Items

- Load only the current user's available favourite listings.
- Provide detail navigation and Remove from saved.
- Do not show deleted listings; display the required empty state when none remain.

## 5. API integration contract

The frontend will consume versioned REST endpoints under `/api/v1/`:

- `/auth/register`, `/auth/login`, `/auth/logout`, `/auth/me`
- `/categories`
- `/listings`, `/listings/:id`
- `/listings/:id/comments`
- `/listings/:id/favourite`
- `/me/listings`, `/me/favourites`

The API client will use `credentials: 'include'` for session cookies. It will normalize API errors into field errors and page-level errors without hiding failed requests as empty data.

Mutations should invalidate the smallest relevant query set. For example, deleting a listing invalidates My Listings, Marketplace, Saved Items, and the listing detail query; posting a comment invalidates that listing's comments query.

## 6. Validation and accessibility

Client validation mirrors the report but the backend remains authoritative:

- Trim username, email, search text, title, description, and comment text where specified.
- Require non-whitespace title, description, and comment.
- Require a non-negative numeric price.
- Require a valid category and item condition.
- Provide labels, keyboard-accessible controls, visible focus states, and useful empty/loading/error messages.
- Use placeholder artwork when an image URL is missing or fails to load.

## 7. Suggested component boundaries

- `app/`: router, providers, authentication guard, global error handling.
- `api/`: API client, endpoint functions, response/error types.
- `features/auth/`: login, registration, current-user query.
- `features/listings/`: cards, marketplace, detail, create/edit forms, My Listings.
- `features/comments/`: comment list and form.
- `features/favourites/`: save button and Saved Items page.
- `components/`: shared navigation, form fields, loading/error/empty states, image placeholder.
- `styles/` or the existing stylesheet location for shared visual rules.

The exact file layout can be adjusted when implementation begins; the feature boundaries should remain stable.

## 8. Development sequence

1. Establish the Vite/TypeScript app, routing, API client, and shared layout.
2. Add session bootstrap and protected-route behavior.
3. Implement login, registration, and logout flows.
4. Implement categories, marketplace listing cards, title search, and item details.
5. Implement listing creation, editing, My Listings, and deletion.
6. Implement comments and favourites.
7. Replace prototype sample state and exploratory controls with MVP behavior.
8. Add responsive/accessibility polish, error states, and regression checks against the report's verification criteria.

## 9. Frontend verification

Verify the complete user flows described in the report, including unauthenticated redirects, username/email login, whitespace trimming, invalid form submissions, title-only case-insensitive search, listing ownership controls, cascading disappearance after deletion, chronological comments, duplicate-safe favourites, image placeholders, and distinct loading-failure versus empty states.
