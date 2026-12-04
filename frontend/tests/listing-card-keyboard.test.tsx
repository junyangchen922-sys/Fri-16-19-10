import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import { api, idFor } from '../src/api';
import { ListingCard } from '../src/components/ListingCard';
import { LocationProbe, renderTree } from './renderScreen';
import { listingFixture } from './testUtils';

it.each(['{Enter}', ' '])('saves with %s without opening the listing', async (key) => {
  const save = vi.spyOn(api, 'favourite').mockResolvedValue(undefined);
  renderTree(<><ListingCard listing={{ ...listingFixture, is_favourite: false }} /><LocationProbe /></>, { route: '/marketplace' });
  screen.getByRole('button', { name: 'Save listing' }).focus();
  await userEvent.keyboard(key);
  await waitFor(() => expect(save).toHaveBeenCalledWith(idFor(listingFixture)));
  expect(save).toHaveBeenCalledTimes(1);
  expect(screen.getByTestId('location')).toHaveTextContent('/marketplace');
});

it.each(['{Enter}', ' '])('removes a saved item with %s without opening it', async (key) => {
  const remove = vi.spyOn(api, 'unfavourite').mockResolvedValue(undefined);
  renderTree(<><ListingCard listing={{ ...listingFixture, is_favourite: true }} /><LocationProbe /></>, { route: '/account/saved' });
  screen.getByRole('button', { name: 'Remove from saved items' }).focus();
  await userEvent.keyboard(key);
  await waitFor(() => expect(remove).toHaveBeenCalledWith(idFor(listingFixture)));
  expect(remove).toHaveBeenCalledTimes(1);
  expect(screen.getByTestId('location')).toHaveTextContent('/account/saved');
});

it.each(['{Enter}', ' '])('still opens the focused card with %s', async (key) => {
  renderTree(<><ListingCard listing={listingFixture} /><LocationProbe /></>, { route: '/marketplace' });
  screen.getByRole('link', { name: listingFixture.title }).focus();
  await userEvent.keyboard(key);
  expect(screen.getByTestId('location')).toHaveTextContent(`/listings/${idFor(listingFixture)}`);
});
