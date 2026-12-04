import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import { api } from '../src/api';
import { MarketplacePage } from '../src/features/listings/MarketplacePage';
import { pageOf, renderScreen } from './renderScreen';
import { listingFixture } from './testUtils';

beforeEach(() => vi.spyOn(api, 'categories').mockResolvedValue([]));

it('retries a failed first page without presenting a false empty result', async () => {
  const get = vi.spyOn(api, 'listings').mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce(pageOf([listingFixture]));
  renderScreen(<MarketplacePage />, { route: '/marketplace?q=book&category=2&tab=price' });
  await screen.findByRole('button', { name: 'Retry listings' });
  expect(screen.queryByText('No listings found.')).not.toBeInTheDocument();
  expect(screen.queryByText(/0 results for/)).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Retry listings' }));
  await screen.findByText(listingFixture.title);
  expect(get).toHaveBeenLastCalledWith({ q: 'book', category: '2', ordering: 'price', page: 1 });
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('retains loaded listings and retries the same next page with its filters', async () => {
  const second = { ...listingFixture, listing_id: 999, title: 'Second page item' };
  const get = vi.spyOn(api, 'listings').mockResolvedValueOnce(pageOf([listingFixture], '?page=2'))
    .mockRejectedValueOnce(new Error('server error')).mockResolvedValueOnce(pageOf([second]));
  renderScreen(<MarketplacePage />, { route: '/marketplace?q=book&category=2&tab=price' });
  await userEvent.click(await screen.findByRole('button', { name: 'Load more listings' }));
  await screen.findByRole('button', { name: 'Retry loading more' });
  expect(screen.getByText(listingFixture.title)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Retry listings' })).not.toBeInTheDocument();
  await userEvent.click(screen.getByRole('button', { name: 'Retry loading more' }));
  await screen.findByText(second.title);
  expect(screen.getByText(listingFixture.title)).toBeInTheDocument();
  expect(get.mock.calls.slice(1)).toEqual([
    [{ q: 'book', category: '2', ordering: 'price', page: 2 }],
    [{ q: 'book', category: '2', ordering: 'price', page: 2 }]
  ]);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('recovers categories independently without refetching the listings', async () => {
  vi.mocked(api.categories).mockRejectedValueOnce(new Error('offline')).mockResolvedValue([]);
  const get = vi.spyOn(api, 'listings').mockResolvedValue(pageOf([listingFixture]));
  renderScreen(<MarketplacePage />);
  await screen.findByText(listingFixture.title);
  await userEvent.click(await screen.findByRole('button', { name: 'Retry categories' }));
  await waitFor(() => expect(screen.queryByText('Unable to load categories. Please try again.')).not.toBeInTheDocument());
  expect(get).toHaveBeenCalledTimes(1);
  expect(api.categories).toHaveBeenCalledTimes(2);
});

it('prevents duplicate next-page retries while pending and allows retry after another failure', async () => {
  let reject!: (reason: Error) => void;
  const pending = new Promise<ReturnType<typeof pageOf<typeof listingFixture>>>((_, fail) => { reject = fail; });
  const get = vi.spyOn(api, 'listings').mockResolvedValueOnce(pageOf([listingFixture], '?page=2'))
    .mockRejectedValueOnce(new Error('offline')).mockReturnValueOnce(pending);
  renderScreen(<MarketplacePage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Load more listings' }));
  await userEvent.click(await screen.findByRole('button', { name: 'Retry loading more' }));
  const loading = screen.getByRole('button', { name: 'Loading…' });
  expect(loading).toBeDisabled();
  await userEvent.click(loading);
  expect(get).toHaveBeenCalledTimes(3);
  await act(async () => reject(new Error('still offline')));
  expect(await screen.findByRole('button', { name: 'Retry loading more' })).toBeEnabled();
  expect(screen.getByText(listingFixture.title)).toBeInTheDocument();
});
