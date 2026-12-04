import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api, API_BASE } from '../src/api';
import { MarketplacePage } from '../src/features/listings/MarketplacePage';
import { renderScreen, pageOf } from './renderScreen';
import { listingFixture, mockFetch } from './testUtils';

it('sends price ordering together with search, category and page', async () => {
  const { calls } = mockFetch([{ body: pageOf([]) }]);
  await api.listings({ q: ' lamp ', category: '2', ordering: 'price', page: 2 });
  const url = new URL(calls[0].url, 'http://localhost');
  expect(url.pathname).toBe(new URL(`${API_BASE}/listings`, 'http://localhost').pathname);
  expect(Object.fromEntries(url.searchParams)).toEqual({ q: 'lamp', category: '2', ordering: 'price', page: '2' });
});

describe('price sort pagination', () => {
  it('starts a separate first page, preserves filters, and carries ordering to the next page', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue([]);
    const row = (id: number, title: string) => ({ ...listingFixture, listing_id: id, title });
    const get = vi.spyOn(api, 'listings').mockImplementation(async (query) => {
      const sorted = query?.ordering === 'price';
      const second = query?.page === 2;
      return { count: 2, next: second ? null : '?page=2', previous: null,
        results: [row(sorted ? (second ? 4 : 3) : (second ? 2 : 1),
          sorted ? (second ? 'Sorted second' : 'Sorted first') : (second ? 'Original second' : 'Original first'))] };
    });
    renderScreen(<MarketplacePage />, { route: '/marketplace?q=lamp&category=2' });
    await screen.findByText('Original first');
    await userEvent.click(screen.getByRole('button', { name: 'Load more listings' }));
    await screen.findByText('Original second');
    await userEvent.click(screen.getByRole('button', { name: 'Low price' }));
    await screen.findByText('Sorted first');
    expect(get).toHaveBeenLastCalledWith({ q: 'lamp', category: '2', ordering: 'price', page: 1 });
    expect(screen.queryByText('Original second')).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Load more listings' }));
    await screen.findByText('Sorted second');
    expect(get).toHaveBeenLastCalledWith({ q: 'lamp', category: '2', ordering: 'price', page: 2 });
    await userEvent.click(screen.getByRole('button', { name: 'All finds' }));
    await waitFor(() => expect(screen.getByText('Original first')).toBeInTheDocument());
    expect(screen.queryByText('Sorted first')).not.toBeInTheDocument();
  });

  it('restores price ordering from a bookmarked URL', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue([]);
    const get = vi.spyOn(api, 'listings').mockResolvedValue(pageOf([]));
    renderScreen(<MarketplacePage />, { route: '/marketplace?tab=price' });
    await waitFor(() => expect(get).toHaveBeenCalledWith(expect.objectContaining({ ordering: 'price', page: 1 })));
  });
});
