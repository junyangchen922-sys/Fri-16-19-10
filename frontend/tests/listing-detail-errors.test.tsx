import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { api, type Listing } from '../src/api';
import { ListingDetailPage } from '../src/features/listings/ListingDetailPage';
import { apiFailure, pageOf, renderScreen } from './renderScreen';
import { listingFixture } from './testUtils';

const renderDetail = () => renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId' });
beforeEach(() => {
  vi.spyOn(api, 'me').mockResolvedValue({ user_id: 42, username: 'buyer' });
  vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
});

describe('listing detail errors', () => {
  it.each([404, 410])('shows unavailable without a retry for HTTP %s', async status => {
    const get = vi.spyOn(api, 'listing').mockRejectedValue(apiFailure(status));
    renderDetail();
    expect(await screen.findByRole('alert')).toHaveTextContent('This listing is unavailable');
    expect(screen.queryByRole('button', { name: 'Retry loading listing' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to explore' })).toHaveAttribute('href', '/marketplace');
    expect(get).toHaveBeenCalledTimes(1);
  });

  it.each([new TypeError('Failed to fetch'), apiFailure(500, 'Internal database detail')])(
    'allows recovery from a temporary failure', async error => {
      const get = vi.spyOn(api, 'listing').mockRejectedValueOnce(error).mockResolvedValueOnce(listingFixture);
      renderDetail();
      const alert = await screen.findByRole('alert');
      expect(alert).toHaveTextContent(error instanceof TypeError ? 'Unable to connect' : 'Unable to load this listing');
      expect(screen.queryByText('This listing is unavailable')).not.toBeInTheDocument();
      expect(screen.queryByText('Internal database detail')).not.toBeInTheDocument();
      await userEvent.click(screen.getByRole('button', { name: 'Retry loading listing' }));
      expect(await screen.findByRole('heading', { name: listingFixture.title })).toBeInTheDocument();
      expect(get).toHaveBeenCalledTimes(2);
      expect(get).toHaveBeenLastCalledWith('7');
      expect(screen.queryByRole('button', { name: 'Retry loading listing' })).not.toBeInTheDocument();
    }
  );

  it('allows another retry after a repeated failure', async () => {
    const get = vi.spyOn(api, 'listing').mockRejectedValue(apiFailure(503));
    renderDetail();
    await userEvent.click(await screen.findByRole('button', { name: 'Retry loading listing' }));
    await waitFor(() => expect(get).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole('alert')).toHaveTextContent('Unable to load this listing');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Retry loading listing' })).toBeEnabled());
  });

  it('does not send duplicate requests while a retry is pending', async () => {
    let resolve!: (value: Listing) => void;
    const pending = new Promise<Listing>(done => { resolve = done; });
    const get = vi.spyOn(api, 'listing').mockRejectedValueOnce(apiFailure(503)).mockReturnValueOnce(pending);
    renderDetail();
    await userEvent.click(await screen.findByRole('button', { name: 'Retry loading listing' }));
    expect(screen.queryByRole('button', { name: 'Retry loading listing' })).not.toBeInTheDocument();
    expect(get).toHaveBeenCalledTimes(2);
    resolve(listingFixture);
    await screen.findByRole('heading', { name: listingFixture.title });
  });

  it('offers sign-in for an expired session rather than reporting a missing listing', async () => {
    vi.spyOn(api, 'listing').mockRejectedValue(apiFailure(401));
    renderDetail();
    expect(await screen.findByRole('alert')).toHaveTextContent('Please sign in again');
    expect(screen.getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/login');
    expect(screen.queryByRole('button', { name: 'Retry loading listing' })).not.toBeInTheDocument();
  });

  it('reports forbidden access without suggesting a retry', async () => {
    vi.spyOn(api, 'listing').mockRejectedValue(apiFailure(403));
    renderDetail();
    expect(await screen.findByRole('alert')).toHaveTextContent('You do not have permission');
    expect(screen.queryByRole('button', { name: 'Retry loading listing' })).not.toBeInTheDocument();
  });
});
