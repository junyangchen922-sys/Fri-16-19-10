import { vi } from 'vitest';

export type FetchCall = { url: string; init: RequestInit & { headers?: Headers } };

/**
 * Installs a fetch double that records every call and replays queued responses.
 * Queue entries are consumed in order; the last entry is reused when the queue
 * runs out so simple tests only need to describe one response.
 */
export function mockFetch(responses: Array<{ status?: number; body?: unknown; headers?: Record<string, string> }>) {
  const calls: FetchCall[] = [];
  const queue = [...responses];
  const fetchMock = vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url: String(url), init: init as FetchCall['init'] });
    const spec = queue.length > 1 ? queue.shift()! : queue[0] ?? { status: 200, body: {} };
    const status = spec.status ?? 200;
    const hasBody = status !== 204 && spec.body !== undefined;
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => {
        if (!hasBody) throw new SyntaxError('No content');
        return spec.body;
      }
    } as unknown as Response;
  });
  vi.stubGlobal('fetch', fetchMock);
  return { calls, fetchMock };
}

/**
 * Installs counted doubles for the object-URL API, which jsdom does not
 * implement. Upload tests read `revoked` to prove a preview is freed when a
 * tile goes away, since a leaked bitmap is invisible in the DOM.
 */
export function stubObjectUrls() {
  const created: string[] = [];
  const revoked: string[] = [];
  const original = { create: URL.createObjectURL, revoke: URL.revokeObjectURL };
  let sequence = 0;

  URL.createObjectURL = () => {
    sequence += 1;
    const url = `blob:preview-${sequence}`;
    created.push(url);
    return url;
  };
  URL.revokeObjectURL = (url: string) => {
    revoked.push(url);
  };

  return {
    created,
    revoked,
    restore() {
      URL.createObjectURL = original.create;
      URL.revokeObjectURL = original.revoke;
    }
  };
}

/**
 * File for the picker. The reported size is set directly so an oversized case
 * costs no memory, which matters because the limit is five megabytes.
 */
export function imageFile(name = 'photo.jpg', { type = 'image/jpeg', size = 2048 } = {}) {
  const file = new File([new Uint8Array(8)], name, { type });
  if (file.size !== size) Object.defineProperty(file, 'size', { value: size });
  return file;
}

/** Upload response in the shape `MediaFileSerializer` returns. */
export function mediaFixture(fileId: number, name = 'photo.jpg') {
  return {
    file_id: fileId,
    url: `http://localhost:8000/media/uploads/${fileId}.webp`,
    width: 800,
    height: 600,
    byte_size: 2048,
    content_type: 'image/webp',
    original_name: name,
    created_at: '2026-03-01T00:00:00Z'
  };
}

export function setCsrfCookie(token = 'csrf-token-123') {
  document.cookie = `csrftoken=${token}`;
}

export function clearCookies() {
  for (const cookie of document.cookie.split('; ')) {
    const name = cookie.split('=')[0];
    if (name) document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT`;
  }
}

export const listingFixture = {
  listing_id: 7,
  title: 'Django Book',
  description: 'A useful guide',
  price: '10.00',
  item_condition: 'good',
  seller: { user_id: 1, username: 'alice', display_name: 'Alice A.' },
  category: { category_id: 2, category_name: 'Books' },
  images: [{ image_url: 'https://example.com/1.jpg' }],
  is_favourite: false
};

/** Saved address in the shape `AddressSerializer` returns. */
export const addressFixture = {
  address_id: 3,
  recipient_name: 'Alice A.',
  phone: '0400 000 000',
  line1: '12 Wattle Street',
  line2: '',
  city: 'Sydney',
  state_region: 'NSW',
  postcode: '2000',
  country: 'Australia',
  is_default: true,
  created_at: '2026-01-01T00:00:00Z'
};

/** Order in the shape the order endpoints return, awaiting payment. */
export const orderFixture = {
  order_id: 11,
  status: 'to_pay' as const,
  unit_price: '10.00',
  listing: { listing_id: 7, title: 'Django Book', price: '10.00', status: 'reserved' as const, image_url: 'https://example.com/1.jpg' },
  buyer: { user_id: 42, username: 'bob', display_name: 'Bob B.' },
  seller: { user_id: 1, username: 'alice', display_name: 'Alice A.' },
  shipping_snapshot: 'Alice A., 12 Wattle Street, Sydney NSW 2000',
  events: [{ event_id: 1, to_status: 'to_pay' as const, created_at: '2026-02-01T00:00:00Z' }],
  review: null,
  created_at: '2026-02-01T00:00:00Z'
};

/** Summary payload with the nested completeness block the backend sends. */
export const summaryFixture = {
  for_sale: 2,
  sold: 5,
  purchased: 3,
  saved: 4,
  sold_this_month: 1,
  profile_completeness: { percent: 60, missing_fields: ['phone', 'bio'] },
  seller_rating: 4.5,
  seller_review_count: 8
};
