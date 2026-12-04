/**
 * Regression tests pinning the HTTP contract the React client depends on.
 * Every expectation mirrors a route in backend/docs/IMPLEMENTATION_PLAN.md so a
 * drifting client or server path fails here first.
 */
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { API_BASE, api } from '../src/api';
import { addressFixture, clearCookies, listingFixture, mockFetch, orderFixture, setCsrfCookie, summaryFixture } from './testUtils';

const paginated = (results: unknown[]) => ({ count: results.length, next: null, previous: null, results });

describe('endpoint contract', () => {
  beforeEach(() => setCsrfCookie('token-1'));
  afterEach(() => clearCookies());

  it('keeps the authentication routes and payload shapes', async () => {
    const { calls } = mockFetch([
      { body: { user: { username: 'alice' } } },
      { body: { user: { username: 'newbie' } } },
      { body: {} }
    ]);

    const loggedIn = await api.login('alice@example.com', 'Password123!');
    const registered = await api.register('newbie', 'newbie@example.com', 'Password123!', 'Password123!');
    await api.logout();

    expect(calls.map((c) => `${(c.init.method || 'GET').toUpperCase()} ${c.url}`)).toEqual([
      `POST ${API_BASE}/auth/login`,
      `POST ${API_BASE}/auth/register`,
      `POST ${API_BASE}/auth/logout`
    ]);
    expect(JSON.parse(String(calls[0].init.body))).toEqual({
      username: 'alice@example.com',
      email: 'alice@example.com',
      password: 'Password123!'
    });
    expect(JSON.parse(String(calls[1].init.body))).toEqual({
      username: 'newbie',
      email: 'newbie@example.com',
      password: 'Password123!',
      password_confirmation: 'Password123!'
    });
    expect(loggedIn).toMatchObject({ username: 'alice' });
    expect(registered.username).toBe('newbie');
  });

  it('accepts a bare user object as well as the wrapped form', async () => {
    mockFetch([{ body: { user_id: 1, username: 'alice' } }]);

    await expect(api.login('alice', 'Password123!')).resolves.toMatchObject({ username: 'alice' });
  });

  it('encodes marketplace search queries and trims blank input', async () => {
    const { calls } = mockFetch([{ body: paginated([listingFixture]) }]);

    await api.listings({ q: '  vintage lamp & chair  ' });
    await api.listings({ q: '   ' });
    await api.listings({ q: 'lamp', category: '3', page: 2 });
    await api.listings({ page: 1 });

    expect(calls[0].url).toBe(`${API_BASE}/listings?q=vintage+lamp+%26+chair`);
    expect(calls[1].url).toBe(`${API_BASE}/listings`);
    expect(calls[2].url).toBe(`${API_BASE}/listings?q=lamp&category=3&page=2`);
    expect(calls[3].url).toBe(`${API_BASE}/listings`);
  });

  it('keeps the listing CRUD routes and verbs', async () => {
    const { calls } = mockFetch([{ body: listingFixture }]);

    await api.listing('7');
    await api.createListing({ title: 'Lamp', description: 'Nice', price: 5, category_id: 2, item_condition: 'good' } as never);
    await api.updateListing('7', { title: 'Lamp 2' });
    await api.deleteListing('7');
    await api.myListings();

    expect(calls.map((c) => `${(c.init.method || 'GET').toUpperCase()} ${c.url}`)).toEqual([
      `GET ${API_BASE}/listings/7`,
      `POST ${API_BASE}/listings`,
      `PATCH ${API_BASE}/listings/7`,
      `DELETE ${API_BASE}/listings/7`,
      `GET ${API_BASE}/me/listings`
    ]);
    expect(JSON.parse(String(calls[1].init.body))).toMatchObject({ category_id: 2, item_condition: 'good' });
  });

  it('requests later pages of the member collections', async () => {
    const { calls } = mockFetch([{ body: paginated([]) }]);

    await api.myListings(3);
    await api.favourites(2);

    expect(calls.map((c) => c.url)).toEqual([`${API_BASE}/me/listings?page=3`, `${API_BASE}/me/favourites?page=2`]);
  });

  it('keeps the comment and favourite routes', async () => {
    const { calls } = mockFetch([{ body: paginated([]) }]);

    await api.comments('7');
    await api.addComment('7', 'Still available?');
    await api.favourite('7');
    await api.unfavourite('7');
    await api.favourites();

    expect(calls.map((c) => `${(c.init.method || 'GET').toUpperCase()} ${c.url}`)).toEqual([
      `GET ${API_BASE}/listings/7/comments`,
      `POST ${API_BASE}/listings/7/comments`,
      `POST ${API_BASE}/listings/7/favourite`,
      `DELETE ${API_BASE}/listings/7/favourite`,
      `GET ${API_BASE}/me/favourites`
    ]);
    expect(JSON.parse(String(calls[1].init.body))).toEqual({ content: 'Still available?' });
  });

  it('keeps the account summary and profile routes', async () => {
    const { calls } = mockFetch([
      { body: summaryFixture },
      { body: { user: { user_id: 1, username: 'alice', profile: { phone: '0400 000 000' } } } },
      { status: 204 }
    ]);

    const summary = await api.summary();
    const updated = await api.updateProfile({ display_name: 'Alice A.', phone: '0400 000 000' });
    await api.changePassword({ current_password: 'OldPass123', new_password: 'NewPass123', new_password_confirmation: 'NewPass123' });

    expect(calls.map((c) => `${(c.init.method || 'GET').toUpperCase()} ${c.url}`)).toEqual([
      `GET ${API_BASE}/me/summary`,
      `PATCH ${API_BASE}/auth/me`,
      `POST ${API_BASE}/auth/password`
    ]);
    expect(JSON.parse(String(calls[1].init.body))).toEqual({ display_name: 'Alice A.', phone: '0400 000 000' });
    expect(JSON.parse(String(calls[2].init.body))).toEqual({
      current_password: 'OldPass123',
      new_password: 'NewPass123',
      new_password_confirmation: 'NewPass123'
    });
    expect(summary).toMatchObject({ for_sale: 2, saved: 4, completeness: 60 });
    expect(updated.profile?.phone).toBe('0400 000 000');
  });

  it('reports a duplicate email as a field error on the profile form', async () => {
    mockFetch([{ status: 400, body: { email: ['This email address is already in use.'] } }]);

    await expect(api.updateProfile({ email: 'taken@example.com' })).rejects.toMatchObject({
      status: 400,
      fields: { email: ['This email address is already in use.'] }
    });
  });

  it('keeps the address book routes, verbs and the default promotion', async () => {
    const { calls } = mockFetch([{ body: addressFixture }]);
    const payload = {
      recipient_name: 'Alice A.',
      phone: '0400 000 000',
      line1: '12 Wattle Street',
      line2: '',
      city: 'Sydney',
      state_region: 'NSW',
      postcode: '2000',
      country: 'Australia'
    };

    await api.addresses();
    await api.createAddress(payload);
    await api.updateAddress('3', { city: 'Newcastle' });
    await api.promoteAddress('3');
    await api.deleteAddress('3');

    expect(calls.map((c) => `${(c.init.method || 'GET').toUpperCase()} ${c.url}`)).toEqual([
      `GET ${API_BASE}/me/addresses`,
      `POST ${API_BASE}/me/addresses`,
      `PATCH ${API_BASE}/me/addresses/3`,
      `POST ${API_BASE}/me/addresses/3/default`,
      `DELETE ${API_BASE}/me/addresses/3`
    ]);
    expect(JSON.parse(String(calls[1].init.body))).toEqual(payload);
    expect(JSON.parse(String(calls[2].init.body))).toEqual({ city: 'Newcastle' });
    expect(calls[3].init.body).toBeUndefined();
  });

  it('filters the order collections by status and drops a blank filter', async () => {
    const { calls } = mockFetch([{ body: paginated([orderFixture]) }]);

    await api.purchases();
    await api.purchases({ status: 'to_pay' });
    await api.purchases({ status: 'to_ship', page: 2 });
    await api.sales({ status: '' });
    await api.sales({ page: 3 });

    expect(calls.map((c) => c.url)).toEqual([
      `${API_BASE}/me/purchases`,
      `${API_BASE}/me/purchases?status=to_pay`,
      `${API_BASE}/me/purchases?status=to_ship&page=2`,
      `${API_BASE}/me/sales`,
      `${API_BASE}/me/sales?page=3`
    ]);
  });

  it('keeps the order routes and sends numeric identifiers at checkout', async () => {
    const { calls } = mockFetch([{ body: orderFixture }]);

    await api.createOrder('7', '3');
    await api.order('11');
    await api.transitionOrder('11', 'pay');
    await api.reviewOrder('11', 5, 'Posted quickly.');

    expect(calls.map((c) => `${(c.init.method || 'GET').toUpperCase()} ${c.url}`)).toEqual([
      `POST ${API_BASE}/orders`,
      `GET ${API_BASE}/orders/11`,
      `POST ${API_BASE}/orders/11/transitions`,
      `POST ${API_BASE}/orders/11/review`
    ]);
    // The backend expects integers here, not the string ids the router hands us.
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ listing_id: 7, address_id: 3 });
    expect(JSON.parse(String(calls[2].init.body))).toEqual({ action: 'pay' });
    expect(JSON.parse(String(calls[3].init.body))).toEqual({ rating: 5, comment: 'Posted quickly.' });
  });

  it('surfaces a 409 when the listing is already reserved or the transition is illegal', async () => {
    mockFetch([{ status: 409, body: { detail: 'This listing is no longer available.' } }]);
    await expect(api.createOrder('7', '3')).rejects.toMatchObject({
      status: 409,
      message: 'This listing is no longer available.'
    });

    mockFetch([{ status: 409, body: { detail: 'This order cannot be paid for from its current status.' } }]);
    await expect(api.transitionOrder('11', 'pay')).rejects.toMatchObject({ status: 409 });
  });

  it('refuses an address that belongs to somebody else', async () => {
    mockFetch([{ status: 404, body: { detail: 'Not found.' } }]);

    await expect(api.updateAddress('999', { city: 'Perth' })).rejects.toMatchObject({ status: 404 });
  });

  it('sends session cookies on every request', async () => {
    const { calls } = mockFetch([{ body: paginated([]) }]);

    await api.listings();
    await api.favourite('7');

    expect(calls.every((c) => c.init.credentials === 'include')).toBe(true);
  });

  it('separates a missing session from a forbidden action', async () => {
    mockFetch([{ status: 401, body: { detail: 'Authentication credentials were not provided.' } }]);
    await expect(api.me()).rejects.toMatchObject({ status: 401, message: 'Authentication credentials were not provided.' });

    mockFetch([{ status: 403, body: { detail: 'Only the seller can update this listing.' } }]);
    await expect(api.updateListing('7', { title: 'Hijacked' })).rejects.toMatchObject({
      status: 403,
      message: 'Only the seller can update this listing.'
    });
  });

  it('unwraps collection endpoints that return either shape', async () => {
    mockFetch([{ body: paginated([listingFixture]) }]);
    await expect(api.favourites()).resolves.toMatchObject({ count: 1, results: [listingFixture] });

    mockFetch([{ body: [listingFixture] }]);
    await expect(api.myListings()).resolves.toMatchObject({ count: 1, next: null, results: [listingFixture] });

    mockFetch([{ body: paginated([{ comment_id: 1, content: 'Hi' }]) }]);
    await expect(api.comments('7')).resolves.toMatchObject({ count: 1, results: [{ comment_id: 1, content: 'Hi' }] });

    mockFetch([{ body: paginated([addressFixture]) }]);
    await expect(api.addresses()).resolves.toEqual([addressFixture]);

    mockFetch([{ body: [orderFixture] }]);
    await expect(api.sales()).resolves.toMatchObject({ count: 1, results: [orderFixture] });
  });
});
