import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { api } from '../src/api';
import { MarketplacePage } from '../src/features/listings/MarketplacePage';
import { SavedItemsPage } from '../src/features/account/SavedItemsPage';
import { pageOf, renderScreen } from './renderScreen';
import { listingFixture } from './testUtils';

it('keeps a confirmed save across cached markets and detail when refresh fails', async () => {
  vi.spyOn(api, 'categories').mockResolvedValue([]);
  vi.spyOn(api, 'listings').mockResolvedValueOnce(pageOf([{ ...listingFixture, is_favourite: false }]))
    .mockRejectedValue(new Error('refresh failed'));
  vi.spyOn(api, 'favourite').mockResolvedValue(undefined);
  const { queryClient } = renderScreen(<MarketplacePage />);
  queryClient.setQueryDefaults(['listing'], { gcTime: Infinity });
  queryClient.setQueryDefaults(['listings'], { gcTime: Infinity });
  queryClient.setQueryData(['listing', '7'], { ...listingFixture, is_favourite: false });
  queryClient.setQueryData(['listings', { ordering: 'price' }], { pages: [pageOf([listingFixture])], pageParams: [1] });
  await userEvent.click(await screen.findByRole('button', { name: 'Save listing' }));
  expect(await screen.findByRole('button', { name: 'Remove from saved items' })).toHaveAttribute('aria-pressed', 'true');
  await screen.findByText('Unable to load listings. Please try again.');
  expect(queryClient.getQueryData(['listing', '7'])).toMatchObject({ is_favourite: true });
  expect(queryClient.getQueryData(['listings', { ordering: 'price' }])).toMatchObject({ pages: [{ results: [{ is_favourite: true }] }] });
  expect(screen.getByRole('button', { name: 'Remove from saved items' })).toHaveAttribute('aria-pressed', 'true');
});

it('does not change the heart when saving fails', async () => {
  vi.spyOn(api, 'categories').mockResolvedValue([]);
  vi.spyOn(api, 'listings').mockResolvedValue(pageOf([{ ...listingFixture, is_favourite: false }]));
  vi.spyOn(api, 'favourite').mockRejectedValue(new Error('failed'));
  renderScreen(<MarketplacePage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Save listing' }));
  await screen.findByText('Unable to update saved items. Please try again.');
  expect(screen.getByRole('button', { name: 'Save listing' })).toHaveAttribute('aria-pressed', 'false');
});

it('keeps a confirmed removal removed even if the saved-list refresh fails', async () => {
  vi.spyOn(api, 'favourites').mockResolvedValueOnce(pageOf([listingFixture])).mockRejectedValue(new Error('offline'));
  vi.spyOn(api, 'unfavourite').mockResolvedValue(undefined);
  renderScreen(<SavedItemsPage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Remove' }));
  await screen.findByRole('button', { name: 'Retry saved items' });
  expect(screen.queryByText(listingFixture.title)).not.toBeInTheDocument();
  expect(screen.getByText('0 saved items')).toBeInTheDocument();
});

it('retries the initial saved list without a false zero count', async () => {
  vi.spyOn(api, 'favourites').mockRejectedValueOnce(new Error('offline')).mockResolvedValue(pageOf([listingFixture]));
  renderScreen(<SavedItemsPage />);
  const retry = await screen.findByRole('button', { name: 'Retry saved items' });
  expect(screen.queryByText('0 saved items')).not.toBeInTheDocument();
  expect(screen.queryByText('No available favourite listings.')).not.toBeInTheDocument();
  await userEvent.click(retry);
  await screen.findByText(listingFixture.title);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
});

it('retains the first saved page and retries the failed second page', async () => {
  const second = { ...listingFixture, listing_id: 99, title: 'Second saved item' };
  const get = vi.spyOn(api, 'favourites').mockResolvedValueOnce(pageOf([listingFixture], '?page=2'))
    .mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(pageOf([second]));
  renderScreen(<SavedItemsPage />);
  await userEvent.click(await screen.findByRole('button', { name: 'Load more' }));
  const retry = await screen.findByRole('button', { name: 'Retry loading more' });
  expect(screen.getByText(listingFixture.title)).toBeInTheDocument();
  await userEvent.click(retry);
  await screen.findByText(second.title);
  expect(screen.getByText(listingFixture.title)).toBeInTheDocument();
  await waitFor(() => expect(get.mock.calls).toEqual([[1], [2], [2]]));
});
