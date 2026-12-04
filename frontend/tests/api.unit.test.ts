import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import {
  API_BASE,
  api,
  categoryName,
  idFor,
  imageFor,
  orderCounterpart,
  orderId,
  orderListing,
  mediaFileId,
  mediaUrl,
  memberAvatar,
  profileValue,
  readSummary,
  sellerName,
  sellerRating,
  sellerReviewCount,
  type Listing,
  type Order
} from '../src/api';
import {
  clearCookies,
  imageFile,
  listingFixture,
  mediaFixture,
  mockFetch,
  orderFixture,
  setCsrfCookie,
  summaryFixture
} from './testUtils';

describe('presentation helpers', () => {
  it('prefers image_url and falls back through the images array', () => {
    expect(imageFor({ ...listingFixture, image_url: 'https://example.com/main.jpg' } as Listing)).toBe('https://example.com/main.jpg');
    expect(imageFor(listingFixture as Listing)).toBe('https://example.com/1.jpg');
    expect(imageFor({ ...listingFixture, images: [{ url: 'https://example.com/alt.jpg' }] } as Listing)).toBe('https://example.com/alt.jpg');
    expect(imageFor({ ...listingFixture, images: [] } as Listing)).toBe('');
    expect(imageFor({ title: 't', description: 'd', price: 1, item_condition: 'good' } as Listing)).toBe('');
  });

  it('reads the identifier from either backend field name', () => {
    expect(idFor(listingFixture as Listing)).toBe('7');
    expect(idFor({ ...listingFixture, listing_id: undefined, id: 9 } as Listing)).toBe('9');
  });

  it('resolves category names from objects, strings and missing data', () => {
    expect(categoryName(listingFixture as Listing)).toBe('Books');
    expect(categoryName({ ...listingFixture, category: 'Electronics' } as Listing)).toBe('Electronics');
    expect(categoryName({ ...listingFixture, category: { name: 'Sports' } } as Listing)).toBe('Sports');
    expect(categoryName({ ...listingFixture, category: undefined } as Listing)).toBe('Uncategorised');
  });

  it('resolves seller names with a display-name preference', () => {
    expect(sellerName(listingFixture as Listing)).toBe('Alice A.');
    expect(sellerName({ ...listingFixture, seller: { username: 'bob' } } as Listing)).toBe('bob');
    expect(sellerName({ ...listingFixture, seller: 'Carol' } as Listing)).toBe('Carol');
    expect(sellerName({ ...listingFixture, seller: undefined } as Listing)).toBe('Seller');
  });
});

describe('order and profile helpers', () => {
  it('reads the order identifier and the embedded listing', () => {
    expect(orderId(orderFixture)).toBe('11');
    expect(orderId({ ...orderFixture, order_id: undefined, id: 12 } as Order)).toBe('12');
    expect(orderListing(orderFixture)?.title).toBe('Django Book');
    /* Some collections send the listing as a bare id, and the card must then
       fall back to the order number rather than render an empty title. */
    expect(orderListing({ ...orderFixture, listing: undefined } as Order)).toBeNull();
  });

  it('names the other side of the order for each role', () => {
    expect(orderCounterpart(orderFixture, 'buyer')?.username).toBe('alice');
    expect(orderCounterpart(orderFixture, 'seller')?.username).toBe('bob');
    expect(orderCounterpart({ ...orderFixture, seller: 'alice' } as Order, 'buyer')).toBeNull();
  });

  it('reads a profile field whether it is nested or flat', () => {
    expect(profileValue({ username: 'alice', profile: { phone: '0400 000 000' } }, 'phone')).toBe('0400 000 000');
    expect(profileValue({ username: 'alice', phone: '0411 111 111' }, 'phone')).toBe('0411 111 111');
    /* A blank nested value means "not filled in", so the flat field still wins. */
    expect(profileValue({ username: 'alice', profile: { phone: '' }, phone: '0422 222 222' }, 'phone')).toBe('0422 222 222');
    expect(profileValue(null, 'phone')).toBeUndefined();
  });

  it('reports a seller rating only when the backend sent one', () => {
    const rated = { ...listingFixture, seller: { user_id: 1, username: 'alice', rating: 4.5, review_count: 8 } } as Listing;
    expect(sellerRating(rated)).toBe(4.5);
    expect(sellerReviewCount(rated)).toBe(8);
    expect(sellerRating(listingFixture as Listing)).toBeNull();
    expect(sellerReviewCount(listingFixture as Listing)).toBe(0);
    expect(sellerRating({ ...listingFixture, seller: 'Alice' } as Listing)).toBeNull();
  });
});

describe('summary normalisation', () => {
  it('reads the flat body the backend sends today', () => {
    expect(readSummary(summaryFixture)).toEqual({
      for_sale: 2,
      sold: 5,
      purchased: 3,
      saved: 4,
      sold_this_month: 1,
      completeness: 60,
      missing: ['phone', 'bio']
    });
  });

  it('accepts counts nested under their own object', () => {
    const summary = readSummary({
      counts: { for_sale: 1, sold: 2, purchased: 3, saved: 4 },
      sold_this_month: 2,
      profile_completeness: { percentage: 80, missing: ['bio'] }
    });

    expect(summary).toMatchObject({ for_sale: 1, sold: 2, purchased: 3, saved: 4, completeness: 80, missing: ['bio'] });
  });

  it('accepts completeness as a bare number and copes with a missing body', () => {
    expect(readSummary({ profile_completeness: 45 }).completeness).toBe(45);
    expect(readSummary({ profile_completeness: { value: 30 } }).completeness).toBe(30);
    expect(readSummary(null)).toEqual({
      for_sale: 0,
      sold: 0,
      purchased: 0,
      saved: 0,
      sold_this_month: 0,
      completeness: 0,
      missing: []
    });
  });
});

describe('request plumbing', () => {
  beforeEach(() => clearCookies());
  afterEach(() => clearCookies());

  it('sends cookies and no CSRF preflight for safe methods', async () => {
    const { calls } = mockFetch([{ body: { username: 'alice' } }]);

    await api.me();

    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe(`${API_BASE}/auth/me`);
    expect(calls[0].init.credentials).toBe('include');
    expect((calls[0].init.method || 'GET').toUpperCase()).toBe('GET');
  });

  it('fetches a CSRF token before an unsafe request when the cookie is missing', async () => {
    const { calls } = mockFetch([
      { body: { csrfToken: 'abc' } },
      { body: { detail: 'Logged out successfully.' } }
    ]);

    await api.logout();

    expect(calls.map((c) => c.url)).toEqual([`${API_BASE}/auth/csrf`, `${API_BASE}/auth/logout`]);
  });

  it('reuses an existing cookie and forwards it as X-CSRFToken', async () => {
    setCsrfCookie('token-42');
    const { calls } = mockFetch([{ body: {} }]);

    await api.logout();

    expect(calls).toHaveLength(1);
    expect(calls[0].init.headers?.get('X-CSRFToken')).toBe('token-42');
  });

  it('sets a JSON content type only when a body is present', async () => {
    setCsrfCookie();
    const { calls } = mockFetch([{ body: {} }]);

    await api.createListing({ title: 'Lamp' });
    await api.favourite('7');

    expect(calls[0].init.headers?.get('Content-Type')).toBe('application/json');
    expect(calls[1].init.headers?.get('Content-Type')).toBeNull();
  });

  it('unwraps paginated envelopes', async () => {
    mockFetch([{ body: { count: 1, next: null, previous: null, results: [listingFixture] } }]);

    const page = await api.listings();

    expect(page.count).toBe(1);
    expect(page.results).toHaveLength(1);
    expect(page.results[0].title).toBe('Django Book');
  });

  it('passes through plain arrays', async () => {
    mockFetch([{ body: [{ category_id: 1, category_name: 'Books' }] }]);

    await expect(api.categories()).resolves.toEqual([{ category_id: 1, category_name: 'Books' }]);
  });

  it('resolves 204 responses with no body', async () => {
    setCsrfCookie();
    mockFetch([{ status: 204 }]);

    await expect(api.unfavourite('7')).resolves.toBeUndefined();
  });

  it('surfaces detail, message and field errors with the HTTP status', async () => {
    mockFetch([{ status: 404, body: { detail: 'Not found.' } }]);
    await expect(api.listing('7')).rejects.toMatchObject({ message: 'Not found.', status: 404 });

    mockFetch([{ status: 500, body: { message: 'Server exploded' } }]);
    await expect(api.listing('7')).rejects.toMatchObject({ message: 'Server exploded', status: 500 });

    mockFetch([{ status: 400, body: { title: ['This field is required.'], price: ['Must be positive.'] } }]);
    await expect(api.listing('7')).rejects.toMatchObject({
      message: 'This field is required. Must be positive.',
      status: 400
    });
  });

  it('falls back to the status code when the error body is not JSON', async () => {
    mockFetch([{ status: 502 }]);

    await expect(api.listing('7')).rejects.toMatchObject({ message: 'Request failed (502)', status: 502 });
  });

  it('falls back to the status code when the error body carries no usable text', async () => {
    mockFetch([{ status: 500, body: {} }]);

    await expect(api.listing('7')).rejects.toMatchObject({ message: 'Request failed (500)', status: 500 });
  });
});

describe('media helpers', () => {
  it('leaves an address the browser can already load untouched', () => {
    expect(mediaUrl('')).toBe('');
    expect(mediaUrl(null)).toBe('');
    expect(mediaUrl('https://cdn.example.com/a.jpg')).toBe('https://cdn.example.com/a.jpg');
    expect(mediaUrl('//cdn.example.com/a.jpg')).toBe('//cdn.example.com/a.jpg');
    expect(mediaUrl('blob:preview-1')).toBe('blob:preview-1');
    expect(mediaUrl('data:image/png;base64,AAAA')).toBe('data:image/png;base64,AAAA');
  });

  it('joins a stored path to the origin the API is served from', () => {
    /* The expectation is derived from the configured base so the test holds
       whether the API shares the app's origin or, as in development, does not. */
    const origin = new URL(API_BASE, window.location.href).origin;
    const joined = origin === window.location.origin;

    expect(mediaUrl('/media/uploads/1.webp')).toBe(joined ? '/media/uploads/1.webp' : `${origin}/media/uploads/1.webp`);
    expect(mediaUrl('media/uploads/1.webp')).toBe(joined ? 'media/uploads/1.webp' : `${origin}/media/uploads/1.webp`);
  });

  it('prefers the avatar a member summary resolved over its raw link', () => {
    expect(memberAvatar({ username: 'seller', avatar: 'https://cdn.example.com/up.webp', avatar_url: 'https://ext.example.com/a.jpg' })).toBe(
      'https://cdn.example.com/up.webp'
    );
    expect(memberAvatar({ username: 'seller', avatar_url: 'https://ext.example.com/a.jpg' })).toBe('https://ext.example.com/a.jpg');
    /* An empty result tells the screen to draw its own placeholder. */
    expect(memberAvatar({ username: 'seller' })).toBe('');
    expect(memberAvatar('seller')).toBe('');
    expect(memberAvatar(null)).toBe('');
    expect(memberAvatar(undefined)).toBe('');
  });

  it('reads the upload handle from either identifier the serializer may send', () => {
    expect(mediaFileId({ file_id: 4 })).toBe('4');
    expect(mediaFileId({ id: 5 } as Parameters<typeof mediaFileId>[0])).toBe('5');
    expect(mediaFileId({} as Parameters<typeof mediaFileId>[0])).toBe('');
  });
});

describe('upload endpoints', () => {
  beforeEach(() => setCsrfCookie());
  afterEach(() => clearCookies());

  it('posts the file as multipart without declaring a content type', async () => {
    const { calls } = mockFetch([{ status: 201, body: mediaFixture(9) }]);

    await expect(api.uploadImage(imageFile('desk.jpg'))).resolves.toMatchObject({ file_id: 9 });

    const [call] = calls;
    expect(call.url).toBe(`${API_BASE}/uploads`);
    expect(call.init.method).toBe('POST');
    /* Only the browser can add the multipart boundary, so the request must not
       carry a content type of its own. */
    expect(call.init.headers?.get('Content-Type')).toBeNull();
    expect(call.init.headers?.get('X-CSRFToken')).toBe('csrf-token-123');
    expect(call.init.credentials).toBe('include');

    const body = call.init.body as FormData;
    expect(body).toBeInstanceOf(FormData);
    expect((body.get('file') as File).name).toBe('desk.jpg');
  });

  it('fetches a CSRF token before uploading when the cookie is missing', async () => {
    clearCookies();
    const { calls } = mockFetch([{ status: 200, body: {} }, { status: 201, body: mediaFixture(9) }]);

    await api.uploadImage(imageFile());

    expect(calls.map((call) => call.url)).toEqual([`${API_BASE}/auth/csrf`, `${API_BASE}/uploads`]);
  });

  it('reports the reason an upload was refused', async () => {
    mockFetch([{ status: 400, body: { file: ['That image is too large.'] } }]);

    await expect(api.uploadImage(imageFile())).rejects.toMatchObject({
      status: 400,
      message: 'That image is too large.',
      fields: { file: ['That image is too large.'] }
    });
  });

  it('deletes an upload by its handle', async () => {
    const { calls } = mockFetch([{ status: 204 }]);

    await expect(api.deleteUpload('9')).resolves.toBeUndefined();
    expect(calls[0].url).toBe(`${API_BASE}/uploads/9`);
    expect(calls[0].init.method).toBe('DELETE');
  });

  it('surfaces the conflict raised while a listing still shows the file', async () => {
    mockFetch([{ status: 409, body: { detail: 'This image is still used by a listing.' } }]);

    await expect(api.deleteUpload('9')).rejects.toMatchObject({ status: 409 });
  });
});
