/**
 * HTTP client for the Django REST API.
 *
 * The backend uses session authentication with Django's CSRF protection, so
 * every request sends cookies and unsafe methods carry an `X-CSRFToken`
 * header. Routes are called without a trailing slash, which the backend also
 * accepts with one. List endpoints are paginated with `PAGE_SIZE = 20` and
 * answer with `{ count, next, previous, results }`. A request made without a
 * session fails with 401; 403 means the session exists but may not perform
 * the action.
 */

export type Profile = {
  display_name?: string;
  phone?: string;
  location?: string;
  bio?: string;
  avatar_url?: string;
  /**
   * Avatar the backend resolved for display: the uploaded file when the member
   * has one, otherwise `avatar_url`. Read this rather than the two sources.
   */
  avatar?: string;
  avatar_file_id?: number | null;
  new_device_alerts?: boolean;
  password_updated_at?: string | null;
};
export type User = {
  can_moderate?: boolean;
  user_id?: number;
  id?: number;
  username: string;
  email?: string;
  display_name?: string;
  created_at?: string;
  last_login?: string | null;
  profile?: Profile;
  /**
   * The account endpoints report the same profile fields, but a serializer may
   * nest them under `profile` or flatten them onto the member. Both shapes are
   * declared so `profileValue` can read either without a cast.
   */
  phone?: string;
  location?: string;
  bio?: string;
  avatar_url?: string;
  avatar?: string;
  avatar_file_id?: number | null;
  new_device_alerts?: boolean;
  password_updated_at?: string | null;
  seller_rating?: number | string | null;
  rating?: number | string | null;
  review_count?: number;
};
export type Category = { category_id?: number; id?: number; category_name?: string; name?: string };
export type BookLookup = {
  isbn: string;
  title: string;
  authors: string[];
  publishers: string[];
  publish_date: string;
  cover_url: string;
  source_url: string;
  cached: boolean;
};
export type ListingImage = {
  image_id?: number;
  /** External link, empty when the row points at an upload. */
  image_url?: string;
  /** Upload behind the row, null for an external link. */
  file_id?: number | null;
  /** Resolved address of either source, which is what screens should render. */
  url?: string;
  display_order?: number;
  is_primary?: boolean;
};

/**
 * Stored upload returned by `POST /uploads`. The server re-encodes the bytes
 * and caps the long edge, so these dimensions and this size describe the
 * stored file rather than the one the member picked.
 */
export type MediaFile = {
  file_id?: number;
  id?: number;
  url: string;
  width?: number;
  height?: number;
  byte_size?: number;
  content_type?: string;
  original_name?: string;
  created_at?: string;
};

/**
 * One entry of the writable `images` array. Exactly one source is allowed per
 * entry, an uploaded `file_id` or an external `image_url`, and the array index
 * becomes the stored display order.
 */
export type ListingImageInput = { file_id?: number; image_url?: string; is_primary?: boolean };
export type Listing = {
  moderation_hidden?: boolean;
  moderation_reason?: string;
  listing_id?: number;
  id?: number;
  seller_id?: number;
  seller?: User | string;
  category_id?: number;
  category?: Category | string;
  title: string;
  description: string;
  price: number | string;
  item_condition: string;
  created_at?: string;
  updated_at?: string;
  image_url?: string;
  images?: ListingImage[];
  is_favourite?: boolean;
  favorited?: boolean;
  status?: ListingStatus;
};
export type Comment = {
  comment_id?: number;
  id?: number;
  sender?: User | string;
  sender_id?: number;
  content: string;
  created_at?: string;
};

/**
 * Payload accepted by `POST /listings` and `PATCH /listings/{id}`. It differs
 * from `Listing` in one place: `images` carries upload references rather than
 * the resolved rows the API sends back, and the array replaces the whole set.
 */
export type ListingDraft = Partial<Omit<Listing, 'images'>> & { images?: ListingImageInput[] };

/** Lifecycle of a listing. Only the owner ever sees a `draft`. */
export type ListingStatus = 'active' | 'reserved' | 'sold' | 'draft';

/** Lifecycle of an order, as named by the backend state machine. */
export type OrderStatus = 'to_pay' | 'to_ship' | 'to_receive' | 'to_review' | 'completed' | 'refund_requested' | 'refunded' | 'cancelled';

/** Transitions the order endpoint accepts. `pay` is a mock with no gateway behind it. */
export type OrderAction = 'pay' | 'ship' | 'confirm' | 'cancel' | 'refund' | 'approve_refund';

/** Delivery address kept on the account and copied onto an order at checkout. */
export type Address = {
  address_id?: number;
  id?: number;
  recipient_name: string;
  phone: string;
  line1: string;
  line2?: string;
  city: string;
  state_region: string;
  postcode: string;
  country?: string;
  is_default?: boolean;
  created_at?: string;
};

/** Fields a member may send when saving an address. */
export type AddressInput = Omit<Address, 'address_id' | 'id' | 'created_at'>;

/** One recorded status change, which supplies the order card's detail line. */
export type OrderEvent = {
  event_id?: number;
  id?: number;
  from_status?: OrderStatus | '';
  to_status?: OrderStatus;
  actor?: User | string;
  note?: string;
  created_at?: string;
};

/**
 * Listing snapshot the order endpoints embed. The backend sends card fields
 * only, so body copy and condition are absent and must not be relied on here.
 */
export type OrderListing = Pick<Listing, 'listing_id' | 'id' | 'title' | 'price' | 'status' | 'image_url' | 'images'>;

/** Buyer's rating of a seller, written once the order reaches `to_review`. */
export type OrderReview = {
  review_id?: number;
  id?: number;
  rating: number;
  comment?: string;
  created_at?: string;
};

export type Order = {
  order_id?: number;
  id?: number;
  listing?: OrderListing | null;
  listing_id?: number;
  buyer?: User | string;
  seller?: User | string;
  unit_price: number | string;
  status: OrderStatus;
  shipping_address?: Address | number | null;
  shipping_snapshot?: string;
  events?: OrderEvent[];
  review?: OrderReview | null;
  created_at?: string;
  updated_at?: string;
};

/**
 * Sidebar counters and profile progress, normalised by `readSummary` so a
 * nested `counts` object and a flat body both reach the screens the same way.
 */
export type AccountSummary = {
  for_sale: number;
  sold: number;
  purchased: number;
  saved: number;
  sold_this_month: number;
  completeness: number;
  missing: string[];
};

/** Profile fields `PATCH /auth/me` accepts, all optional. */
export type ProfileUpdate = {
  display_name?: string;
  email?: string;
  phone?: string;
  location?: string;
  bio?: string;
  avatar_url?: string;
  /** Uploaded avatar, or null to clear it and fall back to `avatar_url`. */
  avatar_file_id?: number | null;
  new_device_alerts?: boolean;
};

/** Payload of `POST /auth/password`. */
export type PasswordChange = {
  current_password: string;
  new_password: string;
  new_password_confirmation: string;
};

/** Shape shared by every paginated list endpoint. */
export type Page<T> = { count: number; next: string | null; previous: string | null; results: T[] };

/** Error thrown by every failed request, carrying the status and field errors. */
export type ApiError = Error & { status?: number; fields?: Record<string, string[]> };

/** Filters accepted by the listing collection. */
export type ListingQuery = { q?: string; category?: string; page?: number; ordering?: 'price' };

/** Filters accepted by the order collections and by `GET /me/listings`. */
export type StatusQuery = { status?: string; page?: number };

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '');

function csrfToken(): string {
  return document.cookie.split('; ').find((value) => value.startsWith('csrftoken='))?.split('=')[1] || '';
}

async function ensureCsrf(): Promise<string> {
  const cookie = csrfToken();
  if (cookie) return cookie;
  // A different hostname cannot read the API's cookie. The bootstrap response
  // supplies its masked token, including after login rotates the CSRF secret.
  const response = await fetch(`${API_BASE}/auth/csrf`, { credentials: 'include' });
  if (!response.ok) throw describeFailure(await response.json().catch(() => null), response.status);
  const body = await response.json();
  return csrfToken() || body.csrfToken || '';
}

/**
 * Turns a DRF error body into a readable message plus per-field messages so
 * forms can show feedback next to the offending input.
 */
function describeFailure(body: unknown, status: number): ApiError {
  const fallback = `Request failed (${status})`;
  const error = new Error(fallback) as ApiError;
  error.status = status;
  error.fields = {};
  if (!body || typeof body !== 'object') return error;

  const record = body as Record<string, unknown>;
  const messages: string[] = [];
  for (const [key, value] of Object.entries(record)) {
    const parts = Array.isArray(value) ? value.map(String) : typeof value === 'string' ? [value] : [];
    if (!parts.length) continue;
    if (key === 'detail' || key === 'message' || key === 'non_field_errors') messages.unshift(...parts);
    else {
      error.fields[key] = parts;
      messages.push(...parts);
    }
  }
  if (messages.length) error.message = messages.join(' ');
  return error;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const unsafe = method !== 'GET' && method !== 'HEAD';
  const csrf = unsafe ? await ensureCsrf() : '';

  const headers = new Headers(options.headers);
  /* A multipart body is left alone: only the browser can append the boundary
     parameter that makes the header match the bytes it is about to send. */
  const multipart = typeof FormData !== 'undefined' && options.body instanceof FormData;
  if (options.body && !multipart && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (csrf) headers.set('X-CSRFToken', csrf);

  const response = await fetch(`${API_BASE}${path}`, { ...options, headers, credentials: 'include' });
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      /* Keep the HTTP status message when the body is empty or not JSON. */
    }
    throw describeFailure(body, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

/**
 * Normalises paginated and plain-array responses into a single page shape.
 * A body without a `results` array is treated as an empty page so an
 * unexpected payload cannot crash a screen.
 */
function toPage<T>(value: Page<T> | T[]): Page<T> {
  if (Array.isArray(value)) return { count: value.length, next: null, previous: null, results: value };
  const results = Array.isArray(value?.results) ? value.results : [];
  return { count: value?.count ?? results.length, next: value?.next ?? null, previous: value?.previous ?? null, results };
}

function unwrap<T>(value: Page<T> | T[]): T[] {
  return toPage(value).results;
}

function unwrapUser(value: User | { user: User }): User {
  return value && typeof value === 'object' && 'user' in value ? value.user : (value as User);
}

function listingQuery({ q, category, page, ordering }: ListingQuery): string {
  const params = new URLSearchParams();
  if (q && q.trim()) params.set('q', q.trim());
  if (category) params.set('category', category);
  if (ordering) params.set('ordering', ordering);
  if (page && page > 1) params.set('page', String(page));
  const query = params.toString();
  return query ? `?${query}` : '';
}

function pageQuery(page = 1): string {
  return page > 1 ? `?page=${page}` : '';
}

function statusQuery({ status, page }: StatusQuery = {}): string {
  const params = new URLSearchParams();
  if (status && status.trim()) params.set('status', status.trim());
  if (page && page > 1) params.set('page', String(page));
  const query = params.toString();
  return query ? `?${query}` : '';
}

function count(value: unknown): number {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? numeric : 0;
}

/**
 * Reads `GET /me/summary` into one flat shape. The counters may arrive nested
 * under `counts` and the completeness either as a number or as an object with
 * the missing field list, so both are accepted rather than assuming one.
 */
export function readSummary(body: unknown): AccountSummary {
  const record = (body && typeof body === 'object' ? body : {}) as Record<string, any>;
  const counts = (record.counts && typeof record.counts === 'object' ? record.counts : record) as Record<string, unknown>;
  const completeness = record.profile_completeness;
  const nested = completeness && typeof completeness === 'object' ? (completeness as Record<string, unknown>) : null;
  const missing = nested?.missing ?? nested?.missing_fields ?? record.missing_fields;
  return {
    for_sale: count(counts.for_sale),
    sold: count(counts.sold),
    purchased: count(counts.purchased),
    saved: count(counts.saved),
    sold_this_month: count(record.sold_this_month),
    completeness: count(nested ? nested.percentage ?? nested.percent ?? nested.value : completeness),
    missing: Array.isArray(missing) ? missing.map(String) : []
  };
}

export type MFAChallenge = { mfa_required: true; expires_in: number };
export type MFAStatus = { enabled: boolean; recovery_codes_remaining: number };
export type MFASetup = { secret: string; provisioning_uri: string; expires_in: number };

export type ModerationQuery = { q?: string; visibility?: string; status?: string; page?: number };
export type ManagedListing = Listing & { listing_id: number; moderation_hidden: boolean; moderation_reason: string };
export type ManagedComment = {
  comment_id: number; content: string; sender_name: string; listing_id: number; listing_title: string;
  listing_hidden: boolean; moderation_hidden: boolean; moderation_reason: string; created_at: string;
};
export type ModerationEvent = {
  id: number; actor_name: string; target_type: string; target_id: number; target_label: string;
  action: 'hide' | 'restore'; reason: string; created_at: string;
};
function moderationQuery(query: ModerationQuery): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) if (value) params.set(key, String(value));
  return `?${params.toString()}`;
}

export const api = {
  managementListings: (query: ModerationQuery = {}) => request<Page<ManagedListing>>(`/management/listings${moderationQuery(query)}`),
  managementComments: (query: ModerationQuery = {}) => request<Page<ManagedComment>>(`/management/comments${moderationQuery(query)}`),
  managementHistory: (page = 1) => request<Page<ModerationEvent>>(`/management/history${pageQuery(page)}`),
  moderate: (kind: 'listings' | 'comments', id: number, action: 'hide' | 'restore', reason: string) =>
    request<ModerationEvent>(`/management/${kind}/${id}/actions`, { method: 'POST', body: JSON.stringify({ action, reason }) }),
  me: () => request<User>('/auth/me'),
  login: async (identifier: string, password: string): Promise<User | MFAChallenge> => {
    const result = await request<User | { user: User } | MFAChallenge>('/auth/login', {
      method: 'POST', body: JSON.stringify({ username: identifier, email: identifier, password })
    });
    return 'mfa_required' in result ? result : unwrapUser(result);
  },
  verifyMfa: async (code: string) => unwrapUser(await request<{ user: User }>('/auth/login/mfa', { method: 'POST', body: JSON.stringify({ code }) })),
  mfaStatus: () => request<MFAStatus>('/auth/mfa'),
  setupMfa: (password: string) => request<MFASetup>('/auth/mfa', { method: 'POST', body: JSON.stringify({ password }) }),
  confirmMfa: (code: string) => request<{ enabled: boolean; recovery_codes: string[] }>('/auth/mfa/confirm', { method: 'POST', body: JSON.stringify({ code }) }),
  disableMfa: (password: string, code: string) => request<{ enabled: boolean }>('/auth/mfa/disable', { method: 'POST', body: JSON.stringify({ password, code }) }),
  register: async (username: string, email: string, password: string, password_confirmation: string) =>
    unwrapUser(
      await request<User | { user: User }>('/auth/register', {
        method: 'POST',
        body: JSON.stringify({ username, email, password, password_confirmation })
      })
    ),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  categories: async () => unwrap(await request<Category[] | Page<Category>>('/categories')),
  lookupBook: (isbn: string) => request<BookLookup>(`/books/lookup?isbn=${encodeURIComponent(isbn)}`),
  listings: async (query: ListingQuery = {}) => toPage(await request<Listing[] | Page<Listing>>(`/listings${listingQuery(query)}`)),
  listing: (id: string) => request<Listing>(`/listings/${id}`),
  createListing: (payload: ListingDraft) => request<Listing>('/listings', { method: 'POST', body: JSON.stringify(payload) }),
  updateListing: (id: string, payload: ListingDraft) => request<Listing>(`/listings/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteListing: (id: string) => request<void>(`/listings/${id}`, { method: 'DELETE' }),
  comments: async (id: string, page = 1) => toPage(await request<Comment[] | Page<Comment>>(`/listings/${id}/comments${pageQuery(page)}`)),
  addComment: (id: string, content: string) => request<Comment>(`/listings/${id}/comments`, { method: 'POST', body: JSON.stringify({ content }) }),
  favourites: async (page = 1) => toPage(await request<Listing[] | Page<Listing>>(`/me/favourites${pageQuery(page)}`)),
  myListings: async (page = 1, status = '') => toPage(await request<Listing[] | Page<Listing>>(`/me/listings${statusQuery({ status, page })}`)),
  favourite: (id: string) => request<void>(`/listings/${id}/favourite`, { method: 'POST' }),

  /**
   * Stores one image and returns the handle a listing or an avatar refers to.
   * The part is named `file`, and no `Content-Type` is set here on purpose so
   * the browser can describe the multipart boundary itself.
   */
  uploadImage: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<MediaFile>('/uploads', { method: 'POST', body: form });
  },
  /** Removes an upload. The server answers 409 while anything still shows it. */
  deleteUpload: (fileId: string) => request<void>(`/uploads/${fileId}`, { method: 'DELETE' }),

  unfavourite: (id: string) => request<void>(`/listings/${id}/favourite`, { method: 'DELETE' }),

  summary: async () => readSummary(await request<unknown>('/me/summary')),
  updateProfile: async (payload: ProfileUpdate) =>
    unwrapUser(await request<User | { user: User }>('/auth/me', { method: 'PATCH', body: JSON.stringify(payload) })),
  changePassword: (payload: PasswordChange) => request<void>('/auth/password', { method: 'POST', body: JSON.stringify(payload) }),

  addresses: async () => unwrap(await request<Address[] | Page<Address>>('/me/addresses')),
  createAddress: (payload: AddressInput) => request<Address>('/me/addresses', { method: 'POST', body: JSON.stringify(payload) }),
  updateAddress: (id: string, payload: Partial<AddressInput>) =>
    request<Address>(`/me/addresses/${id}`, { method: 'PATCH', body: JSON.stringify(payload) }),
  deleteAddress: (id: string) => request<void>(`/me/addresses/${id}`, { method: 'DELETE' }),
  promoteAddress: (id: string) => request<Address>(`/me/addresses/${id}/default`, { method: 'POST' }),

  purchases: async (query: StatusQuery = {}) => toPage(await request<Order[] | Page<Order>>(`/me/purchases${statusQuery(query)}`)),
  sales: async (query: StatusQuery = {}) => toPage(await request<Order[] | Page<Order>>(`/me/sales${statusQuery(query)}`)),
  order: (id: string) => request<Order>(`/orders/${id}`),
  createOrder: (listingId: string, addressId: string) =>
    request<Order>('/orders', { method: 'POST', body: JSON.stringify({ listing_id: Number(listingId), address_id: Number(addressId) }) }),
  transitionOrder: (id: string, action: OrderAction) =>
    request<Order>(`/orders/${id}/transitions`, { method: 'POST', body: JSON.stringify({ action }) }),
  reviewOrder: (id: string, rating: number, comment: string) =>
    request<Order>(`/orders/${id}/review`, { method: 'POST', body: JSON.stringify({ rating, comment }) })
};

/** Origin the API is served from, used to resolve the paths it returns. */
function apiOrigin(): string {
  try {
    const base = typeof window === 'undefined' ? 'http://localhost' : window.location.href;
    return new URL(API_BASE, base).origin;
  } catch {
    return '';
  }
}

/**
 * Resolves an address the API returned into one the browser can load. Uploads
 * are served from the backend under `/media/`, and in development that is a
 * different origin from the app, so a bare path has to be joined to the API
 * origin. Absolute, protocol-relative, `data:` and `blob:` values are already
 * loadable and are returned untouched.
 */
export function mediaUrl(value?: string | null): string {
  if (!value) return '';
  if (/^[a-z][a-z\d+.-]*:/i.test(value) || value.startsWith('//')) return value;
  const origin = apiOrigin();
  if (!origin || (typeof window !== 'undefined' && origin === window.location.origin)) return value;
  return value.startsWith('/') ? `${origin}${value}` : `${origin}/${value}`;
}

/** Handle of an upload, reading whichever identifier the serializer sent. */
export const mediaFileId = (file: Pick<MediaFile, 'file_id' | 'id'>) => String(file.file_id ?? file.id ?? '');

/**
 * Avatar to display for a member: the resolved field the backend computes from
 * the uploaded file, then the external link it falls back to. An empty result
 * means the caller should draw its own placeholder.
 */
export const avatarSource = (user?: User | null) =>
  mediaUrl(profileValue(user, 'avatar') || profileValue(user, 'avatar_url') || '');

/**
 * Avatar of a member summary embedded in a listing, an order or a comment. The
 * summary carries the same resolved `avatar` field as the signed-in member, so
 * screens read it here and only draw a placeholder when the value is empty or
 * the serializer sent a bare username.
 */
export const memberAvatar = (member?: User | string | null) =>
  member && typeof member === 'object' ? avatarSource(member) : '';

export const imageFor = (listing: Pick<Listing, 'image_url' | 'images'>) =>
  mediaUrl(listing.image_url || listing.images?.[0]?.url || listing.images?.[0]?.image_url || '');
export const idFor = (listing: Pick<Listing, 'listing_id' | 'id'>) => String(listing.listing_id ?? listing.id);
export const categoryName = (listing: Listing) =>
  typeof listing.category === 'string' ? listing.category : listing.category?.category_name || listing.category?.name || 'Uncategorised';
export const sellerName = (listing: Listing) =>
  typeof listing.seller === 'string' ? listing.seller : listing.seller?.display_name || listing.seller?.username || 'Seller';
export const categoryId = (category: Category) => String(category.category_id ?? category.id ?? '');
export const categoryLabel = (category: Category) => category.category_name || category.name || 'Category';
export const userId = (user?: User | null) => (user ? String(user.user_id ?? user.id ?? '') : '');
export const userLabel = (user?: User | null) => user?.profile?.display_name || user?.display_name || user?.username || 'Member';
export const orderId = (order: Order) => String(order.order_id ?? order.id ?? '');
export const addressId = (address: Address) => String(address.address_id ?? address.id ?? '');
export const orderListing = (order: Order): OrderListing | null =>
  order.listing && typeof order.listing === 'object' ? order.listing : null;
export const orderCounterpart = (order: Order, role: 'buyer' | 'seller'): User | null => {
  const value = role === 'buyer' ? order.seller : order.buyer;
  return value && typeof value === 'object' ? value : null;
};

/**
 * Reads a profile field from either shape the API may use: nested under
 * `profile`, as `GET /auth/me` returns it today, or flattened onto the member.
 */
export function profileValue<K extends keyof Profile>(user: User | null | undefined, key: K): Profile[K] | undefined {
  if (!user) return undefined;
  const nested = user.profile?.[key];
  if (nested !== undefined && nested !== null && nested !== '') return nested;
  return (user as Profile)[key];
}

/** Average rating of a listing's seller, or null when nobody has reviewed them. */
export function sellerRating(listing: Listing): number | null {
  const seller = typeof listing.seller === 'object' ? listing.seller : null;
  const raw = seller?.rating ?? seller?.seller_rating;
  const numeric = Number(raw);
  return raw === null || raw === undefined || !Number.isFinite(numeric) ? null : numeric;
}

/** Number of reviews behind `sellerRating`, defaulting to zero. */
export function sellerReviewCount(listing: Listing): number {
  const seller = typeof listing.seller === 'object' ? listing.seller : null;
  const numeric = Number(seller?.review_count);
  return Number.isFinite(numeric) ? numeric : 0;
}
