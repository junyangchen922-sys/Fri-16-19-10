import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';
import { Route, Routes } from 'react-router-dom';
import { api } from '../src/api';
import { ListingCard } from '../src/components/ListingCard';
import { ListingDetailPage } from '../src/features/listings/ListingDetailPage';
import { apiFailure, LocationProbe, pageOf, renderScreen, renderTree } from './renderScreen';
import { listingFixture } from './testUtils';

beforeEach(() => {
  vi.spyOn(api, 'me').mockResolvedValue({ user_id: 42, username: 'buyer' });
  vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
});

it.each([false, true])('returns to the original marketplace filters (detail failed: %s)', async (failed) => {
  const get = vi.spyOn(api, 'listing');
  if (failed) get.mockRejectedValue(apiFailure(404));
  else get.mockResolvedValue(listingFixture);
  const origin = '/marketplace?q=desk+lamp&category=2&tab=price';
  renderTree(<><LocationProbe /><Routes>
    <Route path="/marketplace" element={<ListingCard listing={listingFixture} />} />
    <Route path="/listings/:listingId" element={<ListingDetailPage />} />
  </Routes></>, { route: origin });
  await userEvent.click(screen.getByRole('link', { name: listingFixture.title }));
  const back = await screen.findByRole('link', { name: 'Back to explore' });
  expect(back).toHaveAttribute('href', origin);
  await userEvent.click(back);
  expect(screen.getByTestId('location').textContent).toBe(origin);
});

it.each([undefined, { marketplaceFrom: 'https://example.com' }, { marketplaceFrom: '/account/saved' }])(
  'uses the default marketplace without a valid marketplace origin: %j', async (state) => {
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId', state });
    expect(await screen.findByRole('link', { name: 'Back to explore' })).toHaveAttribute('href', '/marketplace');
  }
);
