import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Route, Routes } from 'react-router-dom';
import { api, readSummary, type OrderStatus } from '../src/api';
import { LoginPage } from '../src/features/auth/LoginPage';
import { CommentThread } from '../src/features/comments/CommentThread';
import { RegisterPage } from '../src/features/auth/RegisterPage';
import { AddressesPage } from '../src/features/account/AddressesPage';
import { PurchasedPage } from '../src/features/account/PurchasedPage';
import { ListingDetailPage } from '../src/features/listings/ListingDetailPage';
import { ListingFormPage } from '../src/features/listings/ListingFormPage';
import { MarketplacePage } from '../src/features/listings/MarketplacePage';
import { apiFailure, emptyPage, LocationProbe, pageOf, renderScreen, renderTree } from './renderScreen';
import { addressFixture, imageFile, listingFixture, mediaFixture, orderFixture, stubObjectUrls, summaryFixture } from './testUtils';

const CATEGORIES = [
  { category_id: 1, category_name: 'Electronics' },
  { category_id: 2, category_name: 'Books' }
];

const OWNER = { user_id: 1, username: 'alice', email: 'alice@example.com' };
const VISITOR = { user_id: 42, username: 'bob', email: 'bob@example.com' };

/** Second fixture used to assert ordering and paging behaviour. */
const cheaperListing = {
  ...listingFixture,
  listing_id: 9,
  title: 'Study Lamp',
  price: '4.50',
  created_at: '2026-01-02T00:00:00Z'
};

describe('marketplace filters stay wired to the URL', () => {
  it('forwards the category id from the query string', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const listings = vi.spyOn(api, 'listings').mockResolvedValue(emptyPage());

    renderScreen(<MarketplacePage />, { route: '/marketplace?category=2' });

    await waitFor(() => expect(listings).toHaveBeenCalledWith(expect.objectContaining({ category: '2', page: 1 })));
  });

  it('asks for the next page only while the API reports one', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const listings = vi
      .spyOn(api, 'listings')
      .mockResolvedValueOnce({ count: 2, next: 'http://localhost:8000/api/v1/listings?page=2', previous: null, results: [listingFixture] })
      .mockResolvedValueOnce(pageOf([cheaperListing]));

    renderScreen(<MarketplacePage />, { route: '/marketplace' });

    await userEvent.click(await screen.findByRole('button', { name: 'Load more listings' }));

    await waitFor(() => expect(screen.getByText('Study Lamp')).toBeInTheDocument());
    expect(listings).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2 }));
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Load more listings' })).not.toBeInTheDocument());
  });

  it('requests globally ordered results when the low price tab is selected', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const listings = vi.spyOn(api, 'listings').mockImplementation(async (query) =>
      pageOf(query?.ordering === 'price' ? [cheaperListing, listingFixture] : [listingFixture, cheaperListing]));

    renderScreen(<MarketplacePage />, { route: '/marketplace' });

    const titlesInOrder = () => screen.getAllByRole('link').map((node) => node.getAttribute('aria-label'));
    await waitFor(() => expect(titlesInOrder()).toEqual(['Django Book', 'Study Lamp']));

    await userEvent.click(screen.getByRole('button', { name: 'Low price' }));

    await waitFor(() => expect(titlesInOrder()).toEqual(['Study Lamp', 'Django Book']));
    expect(listings).toHaveBeenLastCalledWith(expect.objectContaining({ ordering: 'price', page: 1 }));
  });

  it('summarises a search and clears it again through the URL', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const listings = vi.spyOn(api, 'listings').mockResolvedValue(pageOf([listingFixture]));

    renderScreen(<MarketplacePage />, { route: '/marketplace?q=book' });

    expect(await screen.findByText('1 result for “book”')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /Clear search/ }));

    await waitFor(() => expect(listings).toHaveBeenLastCalledWith(expect.objectContaining({ q: '' })));
  });
});

describe('listing detail separates owners from visitors', () => {
  it('gives the seller the edit and delete controls', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
    const remove = vi.spyOn(api, 'deleteListing').mockResolvedValue(undefined);

    const { container } = renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId' });

    expect(await screen.findByRole('heading', { name: 'Django Book' })).toBeInTheDocument();
    // The stylesheet prints the currency symbol, so the node itself holds the amount only.
    expect(container.querySelector('.detail-price strong')).toHaveTextContent('10');
    expect(screen.queryByRole('button', { name: /Save/ })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /Delete listing/ }));
    const dialog = screen.getByRole('dialog', { name: 'Delete this listing?' });
    await userEvent.click(within(dialog).getByRole('button', { name: 'Delete listing' }));

    await waitFor(() => expect(remove).toHaveBeenCalledWith('7'));
  });

  it('offers a visitor the save toggle and the buy button', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
    const favourite = vi.spyOn(api, 'favourite').mockResolvedValue(undefined);

    renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId' });

    expect(await screen.findByRole('button', { name: /Buy now/ })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /Edit listing/ })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /^Save$/ }));

    await waitFor(() => expect(favourite).toHaveBeenCalledWith('7'));
  });

  it('refuses to sell a listing somebody else has reserved', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockResolvedValue({ ...listingFixture, status: 'reserved' });
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));

    renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId' });

    const buy = await screen.findByRole('button', { name: /unavailable/ });
    expect(buy).toBeDisabled();
    expect(buy).toHaveTextContent('Reserved — unavailable');
  });

  it('states that a missing listing is unavailable', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockRejectedValue(apiFailure(404, 'Not found.'));
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));

    renderScreen(<ListingDetailPage />, { route: '/listings/404', path: '/listings/:listingId' });

    expect(await screen.findByText('This listing is unavailable')).toBeInTheDocument();
  });
});

describe('the buyer journey runs from checkout to a posted review', () => {
  /** Detail screen plus the panel checkout redirects to, so one test can follow both. */
  const journeyRoutes = (
    <>
      <LocationProbe />
      <Routes>
        <Route path="/listings/:listingId" element={<ListingDetailPage />} />
        <Route path="/account/purchased" element={<PurchasedPage />} />
      </Routes>
    </>
  );

  it('buys, pays, confirms delivery and reviews the seller', async () => {
    /* One mutable status stands in for the backend state machine. The panel
       refetches after every transition, so reading the current value on each
       call keeps the cards in step however often React Query asks. */
    let status: OrderStatus = 'to_pay';
    const orderNow = () => ({ ...orderFixture, status });

    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
    vi.spyOn(api, 'summary').mockResolvedValue(readSummary(summaryFixture));
    vi.spyOn(api, 'addresses').mockResolvedValue([addressFixture]);
    vi.spyOn(api, 'purchases').mockImplementation(async () => pageOf([orderNow()]));
    const createOrder = vi.spyOn(api, 'createOrder').mockImplementation(async () => orderNow());
    const transition = vi.spyOn(api, 'transitionOrder').mockImplementation(async (_id, action) => {
      /* `pay` is followed by the seller posting the item, which the backend
         records as `to_receive` by the time the buyer looks again. */
      status = action === 'pay' ? 'to_receive' : 'to_review';
      return orderNow();
    });
    const review = vi.spyOn(api, 'reviewOrder').mockImplementation(async () => {
      status = 'completed';
      return orderNow();
    });

    renderTree(journeyRoutes, { route: '/listings/7' });

    await userEvent.click(await screen.findByRole('button', { name: /Buy now/ }));

    const checkout = await screen.findByRole('dialog', { name: 'Checkout' });
    // The default address is chosen for the member, so ordering needs one click.
    await waitFor(() => expect(within(checkout).getByRole('radio', { name: /12 Wattle Street/ })).toBeChecked());
    await userEvent.click(within(checkout).getByRole('button', { name: 'Place order' }));

    await waitFor(() => expect(createOrder).toHaveBeenCalledWith('7', '3'));
    expect(await screen.findByText('Order placed')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('location')).toHaveTextContent('/account/purchased'));

    await userEvent.click(await screen.findByRole('button', { name: 'Pay now' }));

    await waitFor(() => expect(transition).toHaveBeenCalledWith('11', 'pay'));
    expect(await screen.findByText('Payment recorded')).toBeInTheDocument();

    await userEvent.click(await screen.findByRole('button', { name: 'Confirm delivery' }));

    await waitFor(() => expect(transition).toHaveBeenLastCalledWith('11', 'confirm'));
    expect(await screen.findByText('Delivery confirmed')).toBeInTheDocument();

    await userEvent.click(await screen.findByRole('button', { name: 'Leave a review' }));
    const rating = await screen.findByRole('dialog', { name: 'Leave a review' });
    await userEvent.click(within(rating).getByRole('radio', { name: '4 stars' }));
    await userEvent.type(within(rating).getByLabelText('Comment'), 'Posted quickly.');
    await userEvent.click(within(rating).getByRole('button', { name: 'Post review' }));

    await waitFor(() => expect(review).toHaveBeenCalledWith('11', 4, 'Posted quickly.'));
    expect(await screen.findByText('Review posted')).toBeInTheDocument();
    // A closed order keeps its card but offers nothing further to do.
    await waitFor(() => expect(screen.getByText('Completed')).toBeInTheDocument());
    expect(screen.queryByRole('button', { name: 'Leave a review' })).not.toBeInTheDocument();
  });

  it('reports the listing being taken while the checkout dialog is open', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
    vi.spyOn(api, 'addresses').mockResolvedValue([addressFixture]);
    vi.spyOn(api, 'createOrder').mockRejectedValue(apiFailure(409, 'This listing is no longer available.'));

    renderTree(journeyRoutes, { route: '/listings/7' });

    await userEvent.click(await screen.findByRole('button', { name: /Buy now/ }));
    const checkout = await screen.findByRole('dialog', { name: 'Checkout' });
    await waitFor(() => expect(within(checkout).getByRole('button', { name: 'Place order' })).toBeEnabled());
    await userEvent.click(within(checkout).getByRole('button', { name: 'Place order' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('This listing is no longer available.');
    expect(screen.getByTestId('location')).toHaveTextContent('/listings/7');
  });
});

describe('the address book follows the backend default', () => {
  it('shows the promoted address after the default one is removed', async () => {
    const second = {
      ...addressFixture,
      address_id: 4,
      recipient_name: 'Bob B.',
      line1: '5 Fig Lane',
      is_default: false
    };
    /* Deleting the default promotes the newest of the rest, and that decision
       belongs to the backend, so the screen simply refetches and re-reads it. */
    let saved = [addressFixture, second];
    vi.spyOn(api, 'addresses').mockImplementation(async () => saved);
    const remove = vi.spyOn(api, 'deleteAddress').mockImplementation(async () => {
      saved = [{ ...second, is_default: true }];
    });

    const { container } = renderScreen(<AddressesPage />, { route: '/account/addresses', path: '/account/addresses' });

    const cardFor = (name: string) => screen.getByText(name).closest('.address-card') as HTMLElement;
    expect(await screen.findByText('Alice A.')).toBeInTheDocument();
    expect(within(cardFor('Alice A.')).getByText('Default')).toBeInTheDocument();
    expect(within(cardFor('Bob B.')).getByRole('button', { name: 'Set as default' })).toBeInTheDocument();

    await userEvent.click(within(cardFor('Alice A.')).getByRole('button', { name: 'Remove' }));
    const confirm = await screen.findByRole('dialog', { name: 'Remove this address?' });
    await userEvent.click(within(confirm).getByRole('button', { name: 'Remove address' }));

    await waitFor(() => expect(remove).toHaveBeenCalledWith('3'));
    expect(await screen.findByText('Address removed')).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('Alice A.')).not.toBeInTheDocument());
    expect(within(cardFor('Bob B.')).getByText('Default')).toBeInTheDocument();
    expect(container.querySelectorAll('.address-card')).toHaveLength(1);
  });
});

describe('question thread', () => {
  it('lists existing questions oldest first with their authors', async () => {
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([
      {
        comment_id: 1,
        sender: { user_id: 3, username: 'dana', display_name: 'Dana D.' },
        content: 'Is the charger included?',
        created_at: '2026-01-01T09:00:00Z'
      },
      { comment_id: 2, sender: 'alice', content: 'Yes, it is.', created_at: '2026-01-01T10:00:00Z' }
    ]));

    const { container } = renderScreen(<CommentThread listingId="7" />);

    expect(await screen.findByText('Questions · 2')).toBeInTheDocument();
    const authors = Array.from(container.querySelectorAll('.comment-top strong')).map((node) => node.textContent);
    expect(authors).toEqual(['Dana D.', 'alice']);
    expect(screen.getByText('Is the charger included?')).toBeInTheDocument();
  });

  it('reports a thread that cannot be loaded', async () => {
    vi.spyOn(api, 'comments').mockRejectedValue(apiFailure(500, 'Server error'));

    renderScreen(<CommentThread listingId="7" />);

    expect(await screen.findByText('Unable to load questions. Please try again.')).toBeInTheDocument();
  });
});

describe('listing composer reports API failures with the prescribed wording', () => {
  const fillRequiredFields = async () => {
    await userEvent.type(await screen.findByLabelText('Title'), 'Desk lamp');
    await userEvent.type(screen.getByLabelText('Description'), 'Warm light');
    await userEvent.type(screen.getByLabelText('Price (AUD)'), '35.50');
    await userEvent.selectOptions(screen.getByLabelText('Condition'), 'like_new');
    await userEvent.selectOptions(screen.getByLabelText('Category'), '1');
  };

  it('keeps the draft on screen when publishing fails', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'createListing').mockRejectedValue(apiFailure(500, 'Server error'));

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await fillRequiredFields();
    await userEvent.click(screen.getByRole('button', { name: 'Publish listing' }));

    expect(await screen.findByText('Unable to publish listing. Please try again.')).toBeInTheDocument();
    expect(screen.getByLabelText('Title')).toHaveValue('Desk lamp');
  });

  it('saves a draft and publishes it later', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const create = vi.spyOn(api, 'createListing').mockResolvedValue({ ...listingFixture, status: 'draft' });

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });
    await fillRequiredFields();
    await userEvent.selectOptions(screen.getByLabelText('Listing status'), 'draft');
    await userEvent.click(screen.getByRole('button', { name: 'Save draft' }));
    await waitFor(() => expect(create).toHaveBeenCalledWith(expect.objectContaining({ status: 'draft' })));
  });

  it('uses an ISBN result only after the seller accepts it', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const lookup = vi.spyOn(api, 'lookupBook').mockResolvedValue({
      isbn: '9780140328721', title: 'Fantastic Mr Fox', authors: ['Roald Dahl'], publishers: ['Puffin'],
      publish_date: '1988', cover_url: '', source_url: 'https://openlibrary.org/isbn/9780140328721', cached: false
    });

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });
    await userEvent.type(screen.getByLabelText('Book ISBN (optional)'), '9780140328721');
    await userEvent.click(screen.getByRole('button', { name: 'Look up book' }));
    await waitFor(() => expect(lookup).toHaveBeenCalledWith('9780140328721'));
    expect(screen.getByLabelText('Title')).toHaveValue('');
    await userEvent.click(await screen.findByRole('button', { name: 'Use book details' }));
    expect(screen.getByLabelText('Title')).toHaveValue('Fantastic Mr Fox');
    expect((screen.getByLabelText('Description') as HTMLTextAreaElement).value).toContain('Roald Dahl');
    expect(screen.getByLabelText('Category')).toHaveValue('2');
  });

  it('reports a failed edit and confirms a successful one', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    const update = vi
      .spyOn(api, 'updateListing')
      .mockRejectedValueOnce(apiFailure(500, 'Server error'))
      .mockResolvedValueOnce({ ...listingFixture, title: 'Django Book 2e' });

    renderScreen(<ListingFormPage />, { route: '/listings/7/edit', path: '/listings/:listingId/edit' });

    const title = await screen.findByLabelText('Title');
    await waitFor(() => expect(title).toHaveValue('Django Book'));
    await userEvent.clear(title);
    await userEvent.type(title, 'Django Book 2e');
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByText('Unable to save changes. Please try again.')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByText('Changes saved')).toBeInTheDocument();
    expect(update).toHaveBeenCalledTimes(2);
  });
});

describe('registration hands the sign-in notice to the login screen', () => {
  it('sends the credentials the backend expects', async () => {
    const register = vi.spyOn(api, 'register').mockResolvedValue({ user_id: 5, username: 'carol' });

    renderScreen(<RegisterPage />, { route: '/register', path: '/register' });

    await userEvent.type(screen.getByLabelText('Username'), 'carol');
    await userEvent.type(screen.getByLabelText('Email address'), 'carol@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'CarolPass123!');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'CarolPass123!');
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));

    await waitFor(() =>
      expect(register).toHaveBeenCalledWith('carol', 'carol@example.com', 'CarolPass123!', 'CarolPass123!')
    );
    expect(await screen.findByTestId('navigated-away')).toBeInTheDocument();
  });

  it('refuses a mismatched confirmation before contacting the API', async () => {
    const register = vi.spyOn(api, 'register');

    renderScreen(<RegisterPage />, { route: '/register', path: '/register' });

    await userEvent.type(screen.getByLabelText('Username'), 'carol');
    await userEvent.type(screen.getByLabelText('Email address'), 'carol@example.com');
    await userEvent.type(screen.getByLabelText('Password'), 'CarolPass123!');
    await userEvent.type(screen.getByLabelText('Confirm password'), 'Different123!');
    await userEvent.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText('Passwords do not match')).toBeInTheDocument();
    expect(register).not.toHaveBeenCalled();
  });

  it('shows the notice carried over from registration', async () => {
    vi.spyOn(api, 'me').mockRejectedValue(apiFailure(401));

    renderScreen(<LoginPage />, {
      route: '/login',
      path: '/login',
      state: { notice: 'Account created. Please sign in.' }
    });

    expect(await screen.findByText('Account created. Please sign in.')).toBeInTheDocument();
  });
});

describe('listing photos', () => {
  let urls = stubObjectUrls();

  const install = () => {
    urls.restore();
    urls = stubObjectUrls();
    return urls;
  };

  afterEach(() => urls.restore());

  /** Fills the required fields so a submission reaches the API. */
  async function fillListing() {
    await userEvent.type(await screen.findByLabelText('Title'), 'Desk lamp');
    await userEvent.type(screen.getByLabelText('Description'), 'Warm light, dimmer works');
    await userEvent.type(screen.getByLabelText('Price (AUD)'), '35.50');
    await userEvent.selectOptions(screen.getByLabelText('Condition'), 'like_new');
    await userEvent.selectOptions(screen.getByLabelText('Category'), '1');
  }

  it('publishes with the photos in the order the seller arranged them', async () => {
    install();
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    let file = 0;
    vi.spyOn(api, 'uploadImage').mockImplementation(async () => mediaFixture((file += 1)));
    const create = vi.spyOn(api, 'createListing').mockResolvedValue({ ...listingFixture, listing_id: 12 });

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await fillListing();
    await userEvent.upload(screen.getByLabelText('Add photos'), [imageFile('one.jpg'), imageFile('two.jpg')]);
    await waitFor(() => expect(screen.getAllByAltText(/^Photo /)).toHaveLength(2));
    await userEvent.click(screen.getByRole('button', { name: 'Set photo 2 as cover' }));
    await userEvent.click(screen.getByRole('button', { name: 'Publish listing' }));

    await waitFor(() =>
      expect(create).toHaveBeenCalledWith(
        expect.objectContaining({
          title: 'Desk lamp',
          images: [{ file_id: 2, is_primary: true }, { file_id: 1 }]
        })
      )
    );
  });

  it('replaces the stored set on edit rather than adding to it', async () => {
    install();
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    vi.spyOn(api, 'uploadImage').mockResolvedValue(mediaFixture(8));
    const update = vi.spyOn(api, 'updateListing').mockResolvedValue(listingFixture);

    renderScreen(<ListingFormPage />, { route: '/listings/7/edit', path: '/listings/:listingId/edit' });

    /* The fixture arrives with one linked photo, which has to survive the edit
       alongside the newly uploaded one. */
    await waitFor(() => expect(screen.getByAltText('Photo 1')).toHaveAttribute('src', 'https://example.com/1.jpg'));
    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('extra.jpg'));
    await waitFor(() => expect(screen.getAllByAltText(/^Photo /)).toHaveLength(2));
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith(
        '7',
        expect.objectContaining({
          images: [{ image_url: 'https://example.com/1.jpg', is_primary: true }, { file_id: 8 }]
        })
      )
    );
  });

  it('sends an empty array when the seller removes every photo', async () => {
    install();
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    const update = vi.spyOn(api, 'updateListing').mockResolvedValue(listingFixture);

    renderScreen(<ListingFormPage />, { route: '/listings/7/edit', path: '/listings/:listingId/edit' });

    await waitFor(() => expect(screen.getByAltText('Photo 1')).toBeInTheDocument());
    await userEvent.click(screen.getByRole('button', { name: 'Remove photo 1' }));
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => expect(update).toHaveBeenCalledWith('7', expect.objectContaining({ images: [] })));
  });

  it('holds the submit button until every upload has settled', async () => {
    install();
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    let settle: ((media: ReturnType<typeof mediaFixture>) => void) | undefined;
    vi.spyOn(api, 'uploadImage').mockReturnValue(new Promise((resolve) => (settle = resolve)));
    const create = vi.spyOn(api, 'createListing').mockResolvedValue({ ...listingFixture, listing_id: 12 });

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await fillListing();
    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('slow.jpg'));

    const waiting = await screen.findByRole('button', { name: 'Waiting for photos…' });
    expect(waiting).toBeDisabled();
    expect(create).not.toHaveBeenCalled();

    settle?.(mediaFixture(3));

    await userEvent.click(await screen.findByRole('button', { name: 'Publish listing' }));
    await waitFor(() =>
      expect(create).toHaveBeenCalledWith(expect.objectContaining({ images: [{ file_id: 3, is_primary: true }] }))
    );
  });

  it('asks the seller to deal with a failed upload before publishing', async () => {
    install();
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'uploadImage').mockRejectedValue(apiFailure(502, 'Storage is unavailable.'));
    const create = vi.spyOn(api, 'createListing');

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await fillListing();
    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('broken.jpg'));
    expect(await screen.findByText('Storage is unavailable.')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Publish listing' }));

    expect(await screen.findByText('Retry or remove the photo that failed to upload.')).toBeInTheDocument();
    expect(create).not.toHaveBeenCalled();
  });

  it('shows a rejected image set beside the photo picker', async () => {
    install();
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'uploadImage').mockResolvedValue(mediaFixture(4));
    const message = 'Unknown image file id: 4.';
    vi.spyOn(api, 'createListing').mockRejectedValue(
      Object.assign(new Error(message), { status: 400, fields: { images: [message] } })
    );

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await fillListing();
    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('one.jpg'));
    await waitFor(() => expect(screen.getByAltText('Photo 1')).toHaveAttribute('src', mediaFixture(4).url));
    await userEvent.click(screen.getByRole('button', { name: 'Publish listing' }));

    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it('renders the detail gallery from the resolved upload address', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockResolvedValue({
      ...listingFixture,
      images: [
        { image_id: 1, file_id: 4, url: mediaFixture(4).url, image_url: '', is_primary: true },
        { image_id: 2, image_url: 'https://example.com/second.jpg' }
      ]
    });
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));

    const view = renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId' });

    await waitFor(() => expect(screen.getByRole('heading', { name: 'Django Book' })).toBeInTheDocument());
    /* The thumbnails are decorative, so they carry an empty alt and are read
       from the container rather than through the image role. */
    const sources = Array.from(view.container.querySelectorAll('img')).map((image) => image.getAttribute('src'));
    expect(sources).toContain(mediaFixture(4).url);
    expect(sources).toContain('https://example.com/second.jpg');
  });

  it('shows the avatar the seller uploaded instead of the generated placeholder', async () => {
    const avatar = 'https://cdn.example.com/media/uploads/avatar.webp';
    vi.spyOn(api, 'me').mockResolvedValue(VISITOR);
    vi.spyOn(api, 'listing').mockResolvedValue({
      ...listingFixture,
      seller: { ...listingFixture.seller, avatar, avatar_url: '' }
    });
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));

    const view = renderScreen(<ListingDetailPage />, { route: '/listings/7', path: '/listings/:listingId' });

    await waitFor(() => expect(screen.getByRole('heading', { name: 'Django Book' })).toBeInTheDocument());
    const sources = Array.from(view.container.querySelectorAll('img')).map((image) => image.getAttribute('src'));
    expect(sources).toContain(avatar);
    expect(sources.some((source) => source?.includes('pravatar'))).toBe(false);
  });
});
