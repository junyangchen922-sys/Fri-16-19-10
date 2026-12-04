import { act, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api, readSummary } from '../src/api';
import { App } from '../src/App';
import { SESSION_KEY, useSession } from '../src/features/auth/session';
import { apiFailure, emptyPage, LocationProbe, renderTree } from './renderScreen';

const moderator = { username: 'moderator', can_moderate: true };

function SessionProbe() {
  const { user } = useSession();
  return <p>{user ? `Signed in: ${user.username}` : 'Signed out'}</p>;
}

function stubHeader() {
  vi.spyOn(api, 'categories').mockResolvedValue([]);
  vi.spyOn(api, 'summary').mockResolvedValue(readSummary({}));
}

describe('Session expiry while entering management', () => {
  it('does not use retained user data after a session refetch fails', async () => {
    const session = vi.spyOn(api, 'me').mockResolvedValue(moderator);
    const { queryClient } = renderTree(<SessionProbe />);
    expect(await screen.findByText('Signed in: moderator')).toBeInTheDocument();
    session.mockRejectedValue(apiFailure(401, 'Not signed in'));
    await act(async () => { await queryClient.invalidateQueries({ queryKey: SESSION_KEY }); });
    expect(await screen.findByText('Signed out')).toBeInTheDocument();
  });

  it('clears a cached moderator on management 401 and returns here after re-login', async () => {
    stubHeader();
    vi.spyOn(api, 'me').mockResolvedValue(moderator);
    const listings = vi.spyOn(api, 'managementListings').mockRejectedValue(apiFailure(401, 'Not signed in'));
    vi.spyOn(api, 'login').mockResolvedValue(moderator);
    const user = userEvent.setup();
    const { queryClient } = renderTree(<><LocationProbe /><App /></>, { route: '/management' });
    expect(await screen.findByRole('heading', { name: 'Sign in to Second Story' })).toBeInTheDocument();
    expect(queryClient.getQueryData(SESSION_KEY)).toBeNull();
    queryClient.setQueryData(['old-private-data'], { previousUser: true });
    expect(screen.getByTestId('location')).toHaveTextContent('/login');
    listings.mockResolvedValue(emptyPage());
    await user.type(screen.getByLabelText('Username or email'), 'moderator');
    await user.type(screen.getByLabelText('Password', { exact: true }), 'ExamplePassword123!');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('heading', { name: 'Management' })).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/management'));
    expect(queryClient.getQueryData(['old-private-data'])).toBeUndefined();
  });

  it('navigates from the profile menu to management for a valid session', async () => {
    stubHeader();
    vi.spyOn(api, 'me').mockResolvedValue(moderator);
    vi.spyOn(api, 'listings').mockResolvedValue(emptyPage());
    vi.spyOn(api, 'managementListings').mockResolvedValue(emptyPage());
    const user = userEvent.setup();
    renderTree(<><LocationProbe /><App /></>, { route: '/marketplace' });
    await user.click(await screen.findByRole('button', { name: 'Management' }));
    expect(await screen.findByRole('heading', { name: 'Management' })).toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent('/management');
  });
});
