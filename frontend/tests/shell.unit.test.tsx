import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Route, Routes } from 'react-router-dom';
import { api, readSummary } from '../src/api';
import { App } from '../src/App';
import { AppShell } from '../src/components/AppShell';
import { ListingCard } from '../src/components/ListingCard';
import { AccountLayout } from '../src/features/account/AccountLayout';
import { apiFailure, emptyPage, LocationProbe, renderTree } from './renderScreen';
import { listingFixture, summaryFixture } from './testUtils';

const CATEGORIES = [
  { category_id: 1, category_name: 'Electronics' },
  { category_id: 2, category_name: 'Books' }
];

const MEMBER = { user_id: 1, username: 'alice', email: 'alice@example.com', display_name: 'Alice A.' };

/** Signed-in shell with a stand-in for every screen the header can reach. */
function shellRoutes() {
  return (
    <>
      <LocationProbe />
      <Routes>
        <Route element={<AppShell />}>
          <Route path="/marketplace" element={<p>Explore screen</p>} />
          <Route path="/listings/new" element={<p>Composer screen</p>} />
          <Route path="/account" element={<AccountLayout />}>
            <Route path="for-sale" element={<p>For sale screen</p>} />
            <Route path="sold" element={<p>Sold screen</p>} />
            <Route path="purchased" element={<p>Purchased screen</p>} />
            <Route path="saved" element={<p>Saved items screen</p>} />
          </Route>
        </Route>
        <Route path="/login" element={<p>Sign-in screen</p>} />
      </Routes>
    </>
  );
}

/** Silences the categories and the one summary request the chrome relies on. */
function stubHeaderCounters() {
  vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
  vi.spyOn(api, 'summary').mockResolvedValue(readSummary(summaryFixture));
}

describe('AppShell guards the signed-in area', () => {
  it('sends an anonymous visitor to sign-in', async () => {
    vi.spyOn(api, 'me').mockRejectedValue(apiFailure(401, 'Authentication credentials were not provided.'));

    renderTree(shellRoutes(), { route: '/marketplace' });

    expect(await screen.findByText('Sign-in screen')).toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent('/login');
  });

  it('reports that the session is still loading before deciding', async () => {
    stubHeaderCounters();
    let release: (value: typeof MEMBER) => void = () => {};
    vi.spyOn(api, 'me').mockReturnValue(new Promise((resolve) => (release = resolve)) as ReturnType<typeof api.me>);

    renderTree(shellRoutes(), { route: '/marketplace' });

    expect(screen.getByText('Loading your session…')).toBeInTheDocument();

    release(MEMBER);
    expect(await screen.findByText('Explore screen')).toBeInTheDocument();
  });
});

describe('TopBar navigation', () => {
  it('turns the header search box into a marketplace query', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);

    renderTree(shellRoutes(), { route: '/marketplace' });

    const box = await screen.findByLabelText('Search listings');
    await userEvent.type(box, 'desk lamp');
    await userEvent.click(screen.getByRole('button', { name: 'Search' }));

    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/marketplace?q=desk+lamp'));
  });

  it('clears the query when the search box is emptied', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);

    renderTree(shellRoutes(), { route: '/marketplace?q=lamp' });

    const box = await screen.findByLabelText('Search listings');
    await waitFor(() => expect(box).toHaveValue('lamp'));
    await userEvent.clear(box);
    await userEvent.keyboard('{Enter}');

    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/marketplace'));
    expect(screen.getByTestId('location')).not.toHaveTextContent('q=');
  });

  it.each(['button', 'enter'])('preserves category and sorting when searching with %s', async (method) => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    renderTree(shellRoutes(), { route: '/marketplace?category=2&tab=price&q=old' });
    const box = await screen.findByLabelText('Search listings');
    await userEvent.clear(box);
    await userEvent.type(box, '  desk lamp  ');
    if (method === 'button') await userEvent.click(screen.getByRole('button', { name: 'Search' }));
    else await userEvent.keyboard('{Enter}');
    await waitFor(() => {
      const url = new URL(screen.getByTestId('location').textContent!, 'http://localhost');
      expect(Object.fromEntries(url.searchParams)).toEqual({ category: '2', tab: 'price', q: 'desk lamp' });
    });
  });

  it('clears only the keyword while keeping marketplace filters', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    renderTree(shellRoutes(), { route: '/marketplace?category=2&tab=price&q=lamp' });
    const box = await screen.findByLabelText('Search listings');
    await userEvent.clear(box);
    await userEvent.type(box, '   {Enter}');
    await waitFor(() => {
      const url = new URL(screen.getByTestId('location').textContent!, 'http://localhost');
      expect(Object.fromEntries(url.searchParams)).toEqual({ category: '2', tab: 'price' });
    });
  });

  it('starts a fresh marketplace search from another page', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    renderTree(shellRoutes(), { route: '/account/saved?category=2&tab=price' });
    await userEvent.type(await screen.findByLabelText('Search listings'), 'lamp{Enter}');
    await waitFor(() => expect(screen.getByTestId('location').textContent).toBe('/marketplace?q=lamp'));
  });

  it('jumps straight to a category from the quick links', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);

    renderTree(shellRoutes(), { route: '/marketplace' });

    await userEvent.click(await screen.findByRole('link', { name: 'Books' }));

    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/marketplace?category=2'));
  });

  it('ends the session and returns to sign-in', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    const logout = vi.spyOn(api, 'logout').mockResolvedValue(undefined);

    const { queryClient } = renderTree(shellRoutes(), { route: '/marketplace' });

    await userEvent.click(await screen.findByRole('button', { name: /Sign out/ }));

    await waitFor(() => expect(logout).toHaveBeenCalledTimes(1));
    expect(await screen.findByText('Sign-in screen')).toBeInTheDocument();
    expect(queryClient.getQueryCache().getAll()).toHaveLength(0);
  });
});

describe('Account centre chrome', () => {
  it('badges every activity link from the one summary request', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);

    const { container } = renderTree(shellRoutes(), { route: '/account/for-sale' });

    expect(await screen.findByText('For sale screen')).toBeInTheDocument();
    expect(await screen.findByRole('link', { name: /For sale/ })).toHaveTextContent('2');
    expect(screen.getByRole('link', { name: /Sold/ })).toHaveTextContent('5');
    expect(screen.getByRole('link', { name: /Purchased/ })).toHaveTextContent('3');
    expect(screen.getByRole('link', { name: /Saved items/ })).toHaveTextContent('4');
    expect(container.querySelector('.account-user')).toHaveTextContent('alice@example.com');
    /* Display names are editable, so the generated avatar must retain the
       stable username seed after Personal details is saved. */
    expect(container.querySelector('.account-avatar')).toHaveAttribute('src', expect.stringContaining('u=alice'));
    /* Sidebar badges and popover counters must agree, and one request pays for both. */
    expect(api.summary).toHaveBeenCalledTimes(1);
  });

  it('shows the settings destinations without counters', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);

    renderTree(shellRoutes(), { route: '/account/for-sale' });

    for (const label of ['Personal details', 'Account & security', 'Addresses']) {
      const link = await screen.findByRole('link', { name: label });
      expect(link).toHaveTextContent(label);
      expect(link.querySelector('b')).toBeNull();
    }
  });

  it('repeats the counts in the header popover', async () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);

    renderTree(shellRoutes(), { route: '/marketplace' });

    const popover = await screen.findByRole('dialog', { name: 'Profile quick menu' });
    await waitFor(() => expect(popover).toHaveTextContent('Purchased3'));
    expect(popover).toHaveTextContent('Sold5');
    expect(popover).toHaveTextContent('Saved items4');
  });

  it('refreshes the saved-items badge after saving a listing', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    let saved = 0;
    const summary = vi.spyOn(api, 'summary').mockImplementation(async () => readSummary({ ...summaryFixture, saved }));
    const favourite = vi.spyOn(api, 'favourite').mockImplementation(async () => {
      saved = 1;
    });

    renderTree(
      <Routes>
        <Route path="/account" element={<AccountLayout />}>
          <Route index element={<ListingCard listing={listingFixture} />} />
        </Route>
      </Routes>,
      { route: '/account' }
    );

    const savedLink = await screen.findByRole('link', { name: /Saved items/ });
    await waitFor(() => expect(savedLink).toHaveTextContent('0'));

    await userEvent.click(screen.getByRole('button', { name: 'Save listing' }));

    await waitFor(() => expect(favourite).toHaveBeenCalledWith('7'));
    await waitFor(() => expect(savedLink).toHaveTextContent('1'));
    expect(summary).toHaveBeenCalledTimes(2);
  });
});

describe('Route table', () => {
  const stubExplore = () => {
    stubHeaderCounters();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    vi.spyOn(api, 'listings').mockResolvedValue(emptyPage());
  };

  it('opens the marketplace at the site root', async () => {
    stubExplore();

    renderTree(
      <>
        <LocationProbe />
        <App />
      </>,
      { route: '/' }
    );

    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/marketplace'));
    expect(await screen.findByText('No listings available.')).toBeInTheDocument();
  });

  it('keeps the retired my-listings address working', async () => {
    stubExplore();
    vi.spyOn(api, 'myListings').mockResolvedValue(emptyPage());

    renderTree(
      <>
        <LocationProbe />
        <App />
      </>,
      { route: '/account/listings' }
    );

    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/account/for-sale'));
    expect(await screen.findByText('You have no published listings.')).toBeInTheDocument();
  });

  it('redirects an unknown address to the marketplace', async () => {
    stubExplore();

    renderTree(
      <>
        <LocationProbe />
        <App />
      </>,
      { route: '/does-not-exist' }
    );

    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/marketplace'));
  });
});
