import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import { api, readSummary } from '../src/api';
import {
  ImageUploader,
  hasFailedUpload,
  hasPendingUpload,
  imagePayload,
  nextSlotKey,
  slotFromImage,
  type UploadSlot
} from '../src/components/ImageUploader';
import { formatFileSize, validateImageFile } from '../src/lib/imageRules';
import { CommentThread } from '../src/features/comments/CommentThread';
import { LoginPage } from '../src/features/auth/LoginPage';
import { ListingFormPage } from '../src/features/listings/ListingFormPage';
import { MarketplacePage } from '../src/features/listings/MarketplacePage';
import { AccountLayout } from '../src/features/account/AccountLayout';
import { AccountSecurityPage, lastUsedLine } from '../src/features/account/AccountSecurityPage';
import { AddressesPage } from '../src/features/account/AddressesPage';
import { ForSalePage } from '../src/features/account/ForSalePage';
import { actionsFor } from '../src/features/account/OrderCard';
import { addressProblems } from '../src/features/account/AddressForm';
import { passwordProblem } from '../src/features/account/PasswordDialog';
import { PersonalDetailsPage, avatarChange, changedFields } from '../src/features/account/PersonalDetailsPage';
import { ProfileOverviewPage, completenessHint } from '../src/features/account/ProfileOverviewPage';
import { PurchasedPage } from '../src/features/account/PurchasedPage';
import { SavedItemsPage } from '../src/features/account/SavedItemsPage';
import { SoldPage } from '../src/features/account/SoldPage';
import { LocationProbe, apiFailure, emptyPage, pageOf, renderScreen, renderTree } from './renderScreen';
import { addressFixture, imageFile, listingFixture, mediaFixture, orderFixture, stubObjectUrls, summaryFixture } from './testUtils';

beforeEach(() => { vi.spyOn(api, 'mfaStatus').mockResolvedValue({ enabled: false, recovery_codes_remaining: 0 }); });

const CATEGORIES = [
  { category_id: 1, category_name: 'Electronics' },
  { category_id: 2, category_name: 'Books' }
];

const OWNER = { user_id: 1, username: 'alice', email: 'alice@example.com' };

describe('MarketplacePage', () => {
  it('offers to publish the first item when the catalogue is empty', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listings').mockResolvedValue(emptyPage());

    renderScreen(<MarketplacePage />, { route: '/marketplace' });

    expect(await screen.findByText('No listings available.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Post an item' })).toBeInTheDocument();
  });

  it('passes the search term to the API and reports an empty result set', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const listings = vi.spyOn(api, 'listings').mockResolvedValue(emptyPage());

    renderScreen(<MarketplacePage />, { route: '/marketplace?q=chair' });

    expect(await screen.findByText('No listings found.')).toBeInTheDocument();
    expect(listings).toHaveBeenCalledWith(expect.objectContaining({ q: 'chair' }));
  });

  it('saves a listing from the card heart and confirms with a toast', async () => {
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listings').mockResolvedValue(pageOf([listingFixture]));
    const favourite = vi.spyOn(api, 'favourite').mockResolvedValue(undefined);

    renderScreen(<MarketplacePage />, { route: '/marketplace' });

    await userEvent.click(await screen.findByRole('button', { name: 'Save listing' }));

    expect(favourite).toHaveBeenCalledWith('7');
    expect(await screen.findByText('Saved to your list')).toBeInTheDocument();
  });
});

describe('CommentThread', () => {
  it('refuses a blank question without calling the API', async () => {
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
    const addComment = vi.spyOn(api, 'addComment');

    renderScreen(<CommentThread listingId="7" />);

    expect(await screen.findByText('No comments yet.')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Post question' }));

    expect(screen.getByText('Comment cannot be empty.')).toBeInTheDocument();
    expect(addComment).not.toHaveBeenCalled();
  });

  it('trims the draft before posting and clears the box afterwards', async () => {
    vi.spyOn(api, 'comments').mockResolvedValue(pageOf([]));
    const addComment = vi.spyOn(api, 'addComment').mockResolvedValue({
      comment_id: 3,
      sender: { user_id: 2, username: 'bob' },
      content: 'Is the case included?',
      created_at: new Date().toISOString()
    });

    renderScreen(<CommentThread listingId="7" />);

    const box = await screen.findByLabelText('Ask the seller a question');
    await userEvent.type(box, '  Is the case included?  ');
    await userEvent.click(screen.getByRole('button', { name: 'Post question' }));

    expect(addComment).toHaveBeenCalledWith('7', 'Is the case included?');
    await waitFor(() => expect(box).toHaveValue(''));
  });
});

describe('ListingFormPage', () => {
  it('reports every missing field with the wording from the report', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const create = vi.spyOn(api, 'createListing');

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await userEvent.click(await screen.findByRole('button', { name: 'Publish listing' }));

    expect(screen.getByText('Title is required')).toBeInTheDocument();
    expect(screen.getByText('Description is required')).toBeInTheDocument();
    expect(screen.getByText('Price must be a non-negative number')).toBeInTheDocument();
    expect(screen.getByText('Please select an item condition')).toBeInTheDocument();
    expect(screen.getByText('Please select a category')).toBeInTheDocument();
    expect(create).not.toHaveBeenCalled();
  });

  it('rejects a negative price', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const create = vi.spyOn(api, 'createListing');

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await userEvent.type(await screen.findByLabelText('Title'), 'Desk lamp');
    await userEvent.type(screen.getByLabelText('Description'), 'Warm light, dimmer works');
    await userEvent.type(screen.getByLabelText('Price (AUD)'), '-5');
    await userEvent.selectOptions(screen.getByLabelText('Condition'), 'good');
    await userEvent.selectOptions(screen.getByLabelText('Category'), '2');
    await userEvent.click(screen.getByRole('button', { name: 'Publish listing' }));

    expect(screen.getByText('Price must be a non-negative number')).toBeInTheDocument();
    expect(create).not.toHaveBeenCalled();
  });

  it('sends the writeable listing fields when publishing', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    const create = vi.spyOn(api, 'createListing').mockResolvedValue({ ...listingFixture, listing_id: 12 });

    renderScreen(<ListingFormPage />, { route: '/listings/new', path: '/listings/new' });

    await userEvent.type(await screen.findByLabelText('Title'), '  Desk lamp  ');
    await userEvent.type(screen.getByLabelText('Description'), '  Warm light, dimmer works  ');
    await userEvent.type(screen.getByLabelText('Price (AUD)'), '35.50');
    await userEvent.selectOptions(screen.getByLabelText('Condition'), 'like_new');
    await userEvent.selectOptions(screen.getByLabelText('Category'), '1');
    await userEvent.click(screen.getByRole('button', { name: 'Publish listing' }));

    await waitFor(() =>
      expect(create).toHaveBeenCalledWith({
        title: 'Desk lamp',
        description: 'Warm light, dimmer works',
        price: '35.50',
        category_id: 1,
        item_condition: 'like_new',
        status: 'active'
      })
    );
  });

  it('blocks the edit form for a listing owned by somebody else', async () => {
    vi.spyOn(api, 'me').mockResolvedValue({ user_id: 99, username: 'bob' });
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);

    renderScreen(<ListingFormPage />, { route: '/listings/7/edit', path: '/listings/:listingId/edit' });

    expect(await screen.findByText('This listing is unavailable')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Save changes' })).not.toBeInTheDocument();
  });

  it('patches only the fields the owner changed', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(OWNER);
    vi.spyOn(api, 'categories').mockResolvedValue(CATEGORIES);
    vi.spyOn(api, 'listing').mockResolvedValue(listingFixture);
    const update = vi.spyOn(api, 'updateListing').mockResolvedValue({ ...listingFixture, price: '8.00' });

    renderScreen(<ListingFormPage />, { route: '/listings/7/edit', path: '/listings/:listingId/edit' });

    const price = await screen.findByLabelText('Price (AUD)');
    await waitFor(() => expect(price).toHaveValue('10.00'));
    await userEvent.clear(price);
    await userEvent.type(price, '8.00');
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith('7', expect.objectContaining({ price: '8.00', title: 'Django Book', category_id: 2 }))
    );
  });
});

describe('SavedItemsPage', () => {
  it('shows the report copy when nothing is saved', async () => {
    vi.spyOn(api, 'favourites').mockResolvedValue(emptyPage());

    renderScreen(<SavedItemsPage />, { route: '/account/saved' });

    expect(await screen.findByText('No available favourite listings.')).toBeInTheDocument();
  });

  it('removes a saved listing from its own card', async () => {
    vi.spyOn(api, 'favourites').mockResolvedValue(pageOf([{ ...listingFixture, is_favourite: true }]));
    const unfavourite = vi.spyOn(api, 'unfavourite').mockResolvedValue(undefined);

    renderScreen(<SavedItemsPage />, { route: '/account/saved' });

    await userEvent.click(await screen.findByRole('button', { name: 'Remove' }));

    expect(unfavourite).toHaveBeenCalledWith('7');
    expect(await screen.findByText('Removed from saved items')).toBeInTheDocument();
  });
});

describe('ForSalePage', () => {
  it('invites the member to publish when the list is empty', async () => {
    vi.spyOn(api, 'myListings').mockResolvedValue(emptyPage());

    renderScreen(<ForSalePage />, { route: '/account/for-sale' });

    expect(await screen.findByText('You have no published listings.')).toBeInTheDocument();
  });

  it('asks for confirmation before deleting and honours a cancel', async () => {
    vi.spyOn(api, 'myListings').mockResolvedValue(pageOf([listingFixture]));
    const remove = vi.spyOn(api, 'deleteListing').mockResolvedValue(undefined);

    renderScreen(<ForSalePage />, { route: '/account/for-sale' });

    await userEvent.click(await screen.findByRole('button', { name: 'Delete' }));
    expect(screen.getByRole('dialog', { name: 'Delete this listing?' })).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(remove).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole('button', { name: 'Delete' }));
    await userEvent.click(screen.getByRole('button', { name: 'Delete listing' }));

    expect(remove).toHaveBeenCalledWith('7');
    expect(await screen.findByText('Listing deleted')).toBeInTheDocument();
  });
});

describe('LoginPage', () => {
  it('translates a rejected sign-in into the prescribed message', async () => {
    vi.spyOn(api, 'me').mockRejectedValue(apiFailure(401, 'Authentication credentials were not provided.'));
    vi.spyOn(api, 'login').mockRejectedValue(apiFailure(400, 'Unable to log in with provided credentials.'));

    renderScreen(<LoginPage />, { route: '/login' });

    await userEvent.type(screen.getByLabelText('Username or email'), 'alice');
    await userEvent.type(screen.getByLabelText('Password'), 'wrong-password');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid login credentials');
  });

  it('asks for both fields before contacting the API', async () => {
    vi.spyOn(api, 'me').mockRejectedValue(apiFailure(401));
    const login = vi.spyOn(api, 'login');

    renderScreen(<LoginPage />, { route: '/login' });

    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(screen.getByRole('alert')).toHaveTextContent('Enter your username or email and your password');
    expect(login).not.toHaveBeenCalled();
  });
});

describe('order card action selection', () => {
  it('offers the buyer only the transitions the backend allows', () => {
    expect(actionsFor('to_pay', 'buyer').map((button) => button.action)).toEqual(['cancel', 'pay']);
    expect(actionsFor('to_ship', 'buyer').map((button) => button.action)).toEqual(['refund']);
    expect(actionsFor('to_receive', 'buyer').map((button) => button.action)).toEqual(['refund', 'confirm']);
    expect(actionsFor('to_review', 'buyer').map((button) => button.action)).toEqual(['review']);
    expect(actionsFor('completed', 'buyer')).toEqual([]);
    expect(actionsFor('cancelled', 'buyer')).toEqual([]);
  });

  it('leaves the seller with shipping alone', () => {
    expect(actionsFor('to_ship', 'seller').map((button) => button.action)).toEqual(['ship']);
    expect(actionsFor('to_pay', 'seller')).toEqual([]);
    expect(actionsFor('to_receive', 'seller')).toEqual([]);
    expect(actionsFor('refunded', 'seller')).toEqual([]);
  });
});

describe('PurchasedPage tabs', () => {
  it('asks the API for the status behind the selected tab and records it in the URL', async () => {
    const purchases = vi.spyOn(api, 'purchases').mockResolvedValue(emptyPage());

    renderScreen(<PurchasedPage />, { route: '/account/purchased' });

    await waitFor(() => expect(purchases).toHaveBeenCalledWith(expect.objectContaining({ status: undefined })));

    await userEvent.click(screen.getByRole('tab', { name: 'To receive' }));

    await waitFor(() => expect(purchases).toHaveBeenLastCalledWith(expect.objectContaining({ status: 'to_receive' })));
  });

  it('opens on the tab named in the query string and ignores an unknown one', async () => {
    const purchases = vi.spyOn(api, 'purchases').mockResolvedValue(emptyPage());

    renderScreen(<PurchasedPage />, { route: '/account/purchased?tab=refunds' });

    await waitFor(() => expect(purchases).toHaveBeenCalledWith(expect.objectContaining({ status: 'refunded' })));
    expect(screen.getByRole('tab', { name: 'Refunded' })).toHaveAttribute('aria-selected', 'true');

    purchases.mockClear();
    renderScreen(<PurchasedPage />, { route: '/account/purchased?tab=not-a-tab' });

    await waitFor(() => expect(purchases).toHaveBeenCalledWith(expect.objectContaining({ status: undefined })));
  });

  it('reports an empty collection instead of an endless spinner', async () => {
    vi.spyOn(api, 'purchases').mockResolvedValue(emptyPage());

    renderScreen(<PurchasedPage />, { route: '/account/purchased' });

    expect(await screen.findByText('Nothing here yet')).toBeInTheDocument();
    expect(screen.getByText('0 orders shown')).toBeInTheDocument();
  });

  it('sends the buyer transition the card offers', async () => {
    vi.spyOn(api, 'purchases').mockResolvedValue(pageOf([orderFixture]));
    const transition = vi.spyOn(api, 'transitionOrder').mockResolvedValue({ ...orderFixture, status: 'to_ship' });

    renderScreen(<PurchasedPage />, { route: '/account/purchased' });

    await userEvent.click(await screen.findByRole('button', { name: 'Pay now' }));

    await waitFor(() => expect(transition).toHaveBeenCalledWith('11', 'pay'));
    expect(await screen.findByText('Payment recorded')).toBeInTheDocument();
  });
});

describe('profile completeness copy', () => {
  it('names the missing fields in the prototype sentence', () => {
    expect(completenessHint([])).toContain('complete');
    expect(completenessHint(['phone'])).toBe('Add a phone number to make your account feel complete.');
    expect(completenessHint(['phone', 'bio'])).toBe('Add a phone number and a profile bio to make your account feel complete.');
    expect(completenessHint(['display_name', 'phone', 'avatar_url'])).toContain('a display name, a phone number and a profile photo');
    expect(completenessHint(['something_new'])).toContain('something new');
  });
});

describe('address form validation', () => {
  it('names every field the backend refuses to store blank', () => {
    const problems = addressProblems({ recipient_name: '', phone: ' ', line1: '', city: '', state_region: '', postcode: '' });

    expect(Object.keys(problems).sort()).toEqual(['city', 'line1', 'phone', 'postcode', 'recipient_name', 'state_region']);
    expect(problems.recipient_name[0]).toBe('Recipient name is required.');
    expect(addressProblems(addressFixture)).toEqual({});
  });

  it('refuses to call the API until the required fields are filled in', async () => {
    vi.spyOn(api, 'addresses').mockResolvedValue([]);
    const create = vi.spyOn(api, 'createAddress').mockResolvedValue(addressFixture);

    renderScreen(<AddressesPage />, { route: '/account/addresses' });

    await userEvent.click(await screen.findByRole('button', { name: /Add address/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Save address' }));

    expect(create).not.toHaveBeenCalled();
    expect(await screen.findByText('Postcode is required.')).toBeInTheDocument();
  });

  it('sends a trimmed payload once the form is complete', async () => {
    vi.spyOn(api, 'addresses').mockResolvedValue([]);
    const create = vi.spyOn(api, 'createAddress').mockResolvedValue(addressFixture);

    renderScreen(<AddressesPage />, { route: '/account/addresses' });

    await userEvent.click(await screen.findByRole('button', { name: /Add address/ }));
    await userEvent.type(screen.getByLabelText('Recipient name'), '  Alice A. ');
    await userEvent.type(screen.getByLabelText('Phone number'), '0400 000 000');
    await userEvent.type(screen.getByLabelText('Address line 1'), '12 Wattle Street');
    await userEvent.type(screen.getByLabelText('City'), 'Sydney');
    await userEvent.type(screen.getByLabelText('State or region'), 'NSW');
    await userEvent.type(screen.getByLabelText('Postcode'), '2000');
    await userEvent.click(screen.getByRole('button', { name: 'Save address' }));

    await waitFor(() => expect(create).toHaveBeenCalledWith(expect.objectContaining({ recipient_name: 'Alice A.', postcode: '2000' })));
    expect(await screen.findByText('Address saved')).toBeInTheDocument();
  });
});

describe('password change checks', () => {
  it('reports the reason a payload is not worth sending', () => {
    expect(passwordProblem({ current_password: '', new_password: 'longenough', new_password_confirmation: 'longenough' })).toBe(
      'Enter your current password.'
    );
    expect(passwordProblem({ current_password: 'old-secret', new_password: 'short', new_password_confirmation: 'short' })).toContain(
      'at least 8 characters'
    );
    expect(passwordProblem({ current_password: 'old-secret', new_password: 'longenough', new_password_confirmation: 'different' })).toBe(
      'The two new passwords do not match.'
    );
    expect(passwordProblem({ current_password: 'old-secret', new_password: 'old-secret', new_password_confirmation: 'old-secret' })).toContain(
      'must differ'
    );
    expect(passwordProblem({ current_password: 'old-secret', new_password: 'new-secret', new_password_confirmation: 'new-secret' })).toBeNull();
  });

  it('keeps a mismatched confirmation away from the API', async () => {
    vi.spyOn(api, 'me').mockResolvedValue({ user_id: 1, username: 'alice', email: 'alice@example.com' });
    const change = vi.spyOn(api, 'changePassword').mockResolvedValue(undefined);

    renderScreen(<AccountSecurityPage />, { route: '/account/security' });

    await userEvent.click(await screen.findByRole('button', { name: 'Change' }));
    await userEvent.type(screen.getByLabelText('Current password'), 'old-secret');
    await userEvent.type(screen.getByLabelText('New password'), 'brand-new-secret');
    await userEvent.type(screen.getByLabelText('Confirm new password'), 'brand-new-secre');
    await userEvent.click(screen.getByRole('button', { name: 'Update password' }));

    expect(change).not.toHaveBeenCalled();
    expect(await screen.findByRole('alert')).toHaveTextContent('The two new passwords do not match.');

    await userEvent.type(screen.getByLabelText('Confirm new password'), 't');
    await userEvent.click(screen.getByRole('button', { name: 'Update password' }));

    await waitFor(() =>
      expect(change).toHaveBeenCalledWith({
        current_password: 'old-secret',
        new_password: 'brand-new-secret',
        new_password_confirmation: 'brand-new-secret'
      })
    );
    expect(await screen.findByText('Password updated')).toBeInTheDocument();
  });

  it('offers real MFA setup instead of an inactive notification toggle', async () => {
    vi.spyOn(api, 'me').mockResolvedValue({ user_id: 1, username: 'alice' });
    renderScreen(<AccountSecurityPage />, { route: '/account/security' });
    expect(await screen.findByRole('button', { name: 'Set up MFA' })).toBeInTheDocument();
    expect(screen.queryByLabelText('New device alerts')).not.toBeInTheDocument();
  });
});

/** Member whose profile fields arrive nested, the shape the account API sends. */
const MEMBER = {
  user_id: 1,
  username: 'alice',
  email: 'alice@example.com',
  profile: { display_name: 'Alice A.', phone: '0400 000 000', location: 'Sydney', bio: 'Book lover' }
};

/** Rejection carrying per-field messages, which `apiFailure` leaves empty. */
function fieldFailure(status: number, fields: Record<string, string[]>, message: string) {
  return Object.assign(new Error(message), { status, fields });
}

describe('PersonalDetailsPage', () => {
  it('sends only the fields the member actually touched', () => {
    const original = { display_name: 'Alice A.', email: 'alice@example.com', phone: '', location: 'Sydney', bio: '' };

    expect(changedFields(original, original)).toEqual({});
    expect(changedFields({ ...original, phone: ' 0400 111 222 ' }, original)).toEqual({ phone: '0400 111 222' });
    expect(changedFields({ ...original, bio: '   ' }, original)).toEqual({});
    expect(changedFields({ ...original, display_name: 'Alice B.', location: 'Newtown' }, original)).toEqual({
      display_name: 'Alice B.',
      location: 'Newtown'
    });
  });

  it('fills the form from the session and patches the single changed field', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    const update = vi.spyOn(api, 'updateProfile').mockResolvedValue(MEMBER);

    renderScreen(<PersonalDetailsPage />, { route: '/account/details' });

    const phone = await screen.findByLabelText('Phone number');
    await waitFor(() => expect(phone).toHaveValue('0400 000 000'));
    expect(screen.getByLabelText('Display name')).toHaveValue('Alice A.');
    expect(screen.getByLabelText('Email address')).toHaveValue('alice@example.com');
    expect(screen.getByLabelText('Bio')).toHaveValue('Book lover');

    await userEvent.clear(phone);
    await userEvent.type(phone, '0400 111 222');
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => expect(update).toHaveBeenCalledWith({ phone: '0400 111 222' }));
    expect(await screen.findByText('Profile updated')).toBeInTheDocument();
  });

  it('says nothing has changed rather than sending an empty patch', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    const update = vi.spyOn(api, 'updateProfile');

    renderScreen(<PersonalDetailsPage />, { route: '/account/details' });

    await waitFor(() => expect(screen.getByLabelText('Display name')).toHaveValue('Alice A.'));
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Nothing has changed yet.');
    expect(update).not.toHaveBeenCalled();
  });

  it('shows a rejected email beside the field that caused it', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    const message = 'A user with that email already exists.';
    vi.spyOn(api, 'updateProfile').mockRejectedValue(fieldFailure(400, { email: [message] }, message));

    renderScreen(<PersonalDetailsPage />, { route: '/account/details' });

    const email = await screen.findByLabelText('Email address');
    await waitFor(() => expect(email).toHaveValue('alice@example.com'));
    await userEvent.clear(email);
    await userEvent.type(email, 'taken@example.com');
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByText(message, { selector: '.field-error' })).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(message);
  });
});

/** Mounts the overview under the layout that supplies the summary context. */
function renderOverview() {
  return renderTree(
    <Routes>
      <Route path="/account" element={<AccountLayout />}>
        <Route index element={<ProfileOverviewPage />} />
      </Route>
      <Route path="*" element={<LocationProbe />} />
    </Routes>,
    { route: '/account' }
  );
}

describe('ProfileOverviewPage', () => {
  it('reads every number from the one summary the layout fetched', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    const summary = vi.spyOn(api, 'summary').mockResolvedValue(readSummary(summaryFixture));
    vi.spyOn(api, 'purchases').mockResolvedValue(pageOf([orderFixture]));

    const { container } = renderOverview();

    expect(await screen.findByText('Almost there')).toBeInTheDocument();
    expect(screen.getByText('60%')).toBeInTheDocument();
    expect(screen.getByText('Add a phone number and a profile bio to make your account feel complete.')).toBeInTheDocument();
    expect(container.querySelector('.progress-track span')).toHaveStyle({ width: '60%' });
    expect([...container.querySelectorAll('.overview-number')].map((node) => node.textContent)).toEqual(['1', '4']);
    expect(screen.getByText('Django Book')).toBeInTheDocument();
    expect(summary).toHaveBeenCalledTimes(1);
  });

  it('prints a dash instead of a zero while the summary is still in flight', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    vi.spyOn(api, 'summary').mockImplementation(() => new Promise(() => {}));
    vi.spyOn(api, 'purchases').mockResolvedValue(emptyPage());

    const { container } = renderOverview();

    expect(await screen.findByText('Checking your profile')).toBeInTheDocument();
    expect(screen.queryByText('0%')).not.toBeInTheDocument();
    expect([...container.querySelectorAll('.overview-number')].map((node) => node.textContent)).toEqual(['—', '—']);
    expect(container.querySelector('.progress-track span')).toHaveStyle({ width: '0%' });
  });

  it('offers the empty order state and a way through to the details form', async () => {
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    vi.spyOn(api, 'summary').mockResolvedValue(readSummary(summaryFixture));
    vi.spyOn(api, 'purchases').mockResolvedValue(emptyPage());

    renderOverview();

    expect(await screen.findByText('No orders yet. Anything you buy will show up here.')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: /Edit profile/ }));

    expect(await screen.findByTestId('location')).toHaveTextContent('/account/details');
  });
});

describe('SoldPage', () => {
  it('offers the seller the one transition the backend allows', async () => {
    vi.spyOn(api, 'sales').mockResolvedValue(pageOf([{ ...orderFixture, status: 'to_ship' as const }]));
    const transition = vi.spyOn(api, 'transitionOrder').mockResolvedValue({ ...orderFixture, status: 'to_receive' as const });

    renderScreen(<SoldPage />, { route: '/account/sold' });

    await userEvent.click(await screen.findByRole('button', { name: 'Mark as shipped' }));

    await waitFor(() => expect(transition).toHaveBeenCalledWith('11', 'ship'));
    expect(await screen.findByText('Marked as shipped')).toBeInTheDocument();
  });

  it('filters the sales collection by the status behind the chosen tab', async () => {
    const sales = vi.spyOn(api, 'sales').mockResolvedValue(emptyPage());

    renderScreen(<SoldPage />, { route: '/account/sold' });

    await waitFor(() => expect(sales).toHaveBeenCalledWith(expect.objectContaining({ status: undefined })));
    expect(await screen.findByText('0 orders shown')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('tab', { name: 'Completed' }));

    await waitFor(() => expect(sales).toHaveBeenLastCalledWith(expect.objectContaining({ status: 'completed' })));
  });
});

describe('account security details', () => {
  it('reports when the password was last changed, or that it never was', () => {
    expect(lastUsedLine(null, 'Never changed since sign-up')).toBe('Never changed since sign-up');
    expect(lastUsedLine(undefined, 'Never changed since sign-up')).toBe('Never changed since sign-up');
    expect(lastUsedLine(new Date(Date.now() - 3 * 86_400_000).toISOString(), 'Never changed since sign-up')).toBe(
      'Last updated 3 days ago'
    );
  });

  it('reports a failed MFA status request and offers retry', async () => {
    vi.spyOn(api, 'me').mockResolvedValue({ user_id: 1, username: 'alice' });
    vi.spyOn(api, 'mfaStatus').mockRejectedValue(apiFailure(500));
    renderScreen(<AccountSecurityPage />, { route: '/account/security' });
    expect(await screen.findByRole('alert')).toHaveTextContent('Unable to load two-step verification');
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Set up MFA' })).toBeDisabled();
  });

  it('closes the password dialog without sending anything', async () => {
    vi.spyOn(api, 'me').mockResolvedValue({ user_id: 1, username: 'alice' });
    const change = vi.spyOn(api, 'changePassword');

    renderScreen(<AccountSecurityPage />, { route: '/account/security' });

    await userEvent.click(await screen.findByRole('button', { name: 'Change' }));
    await userEvent.type(screen.getByLabelText('Current password'), 'old-secret');
    await userEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    expect(screen.queryByLabelText('Current password')).not.toBeInTheDocument();
    expect(change).not.toHaveBeenCalled();
  });
});

describe('editing a saved address', () => {
  it('prefills the form from the stored address and patches it', async () => {
    vi.spyOn(api, 'addresses').mockResolvedValue([addressFixture]);
    const update = vi.spyOn(api, 'updateAddress').mockResolvedValue({ ...addressFixture, city: 'Newtown' });

    renderScreen(<AddressesPage />, { route: '/account/addresses' });

    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }));

    expect(screen.getByLabelText('Address line 1')).toHaveValue('12 Wattle Street');
    expect(screen.getByLabelText('Recipient name')).toHaveValue('Alice A.');

    const city = screen.getByLabelText('City');
    await userEvent.clear(city);
    await userEvent.type(city, 'Newtown');
    await userEvent.click(screen.getByRole('button', { name: 'Save address' }));

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith('3', expect.objectContaining({ city: 'Newtown', line1: '12 Wattle Street' }))
    );
    expect(await screen.findByText('Address updated')).toBeInTheDocument();
  });

  it('keeps the form open and explains a rejected save', async () => {
    vi.spyOn(api, 'addresses').mockResolvedValue([addressFixture]);
    vi.spyOn(api, 'updateAddress').mockRejectedValue(apiFailure(400, 'Enter a valid postcode.'));

    renderScreen(<AddressesPage />, { route: '/account/addresses' });

    await userEvent.click(await screen.findByRole('button', { name: 'Edit' }));
    await userEvent.click(screen.getByRole('button', { name: 'Save address' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Enter a valid postcode.');
    expect(screen.getByLabelText('City')).toBeInTheDocument();
  });
});

describe('image rules', () => {
  it('accepts a supported image and names the file it refuses', () => {
    expect(validateImageFile(imageFile('desk.jpg'))).toBe('');
    expect(validateImageFile(imageFile('desk.png', { type: 'image/png' }))).toBe('');
    expect(validateImageFile(imageFile('desk.webp', { type: 'image/webp' }))).toBe('');
    expect(validateImageFile(imageFile('notes.txt', { type: 'text/plain' }))).toBe(
      'notes.txt is not a JPEG, PNG or WebP image.'
    );
    /* SVG is refused on purpose: it can carry script and would be served from
       the application's own origin. */
    expect(validateImageFile(imageFile('logo.svg', { type: 'image/svg+xml' }))).toContain('is not a JPEG');
    expect(validateImageFile(imageFile('huge.jpg', { size: 6 * 1024 * 1024 }))).toBe(
      'huge.jpg is 6.0 MB, over the 5.0 MB limit.'
    );
    expect(validateImageFile(imageFile('', { type: 'text/plain' }))).toBe('This file is not a JPEG, PNG or WebP image.');
  });

  it('formats sizes in the unit a person would use', () => {
    expect(formatFileSize(-1)).toBe('0 KB');
    expect(formatFileSize(Number.NaN)).toBe('0 KB');
    expect(formatFileSize(512)).toBe('512 B');
    expect(formatFileSize(2048)).toBe('2 KB');
    expect(formatFileSize(3 * 1024 * 1024)).toBe('3.0 MB');
  });
});

/** Settled tile, as the form holds one after an upload or after loading. */
function readySlot(fileId: string, url: string): UploadSlot {
  return { key: nextSlotKey(), fileId, url, status: 'ready' };
}

describe('upload slots', () => {
  it('turns a stored image into a settled tile, preferring the resolved url', () => {
    expect(slotFromImage({ image_id: 1, file_id: 4, url: 'https://cdn.example.com/4.webp', image_url: '' })).toMatchObject({
      fileId: '4',
      url: 'https://cdn.example.com/4.webp',
      status: 'ready'
    });
    /* A linked image has no handle, so the tile carries the address instead. */
    expect(slotFromImage({ image_id: 2, image_url: 'https://example.com/linked.jpg' })).toMatchObject({
      fileId: '',
      url: 'https://example.com/linked.jpg'
    });
  });

  it('sends the displayed order and marks the first tile as the cover', () => {
    const slots = [readySlot('4', 'https://cdn.example.com/4.webp'), readySlot('', 'https://example.com/linked.jpg')];

    expect(imagePayload(slots)).toEqual([{ file_id: 4, is_primary: true }, { image_url: 'https://example.com/linked.jpg' }]);
    expect(imagePayload([slots[1], slots[0]])).toEqual([
      { image_url: 'https://example.com/linked.jpg', is_primary: true },
      { file_id: 4 }
    ]);
    expect(imagePayload([])).toEqual([]);
  });

  it('leaves unsettled tiles out of the payload', () => {
    const pending: UploadSlot = { key: 'a', fileId: '', url: 'blob:preview-1', status: 'uploading' };
    const failed: UploadSlot = { key: 'b', fileId: '', url: 'blob:preview-2', status: 'failed', error: 'Upload failed.' };

    expect(imagePayload([pending, failed, readySlot('4', 'https://cdn.example.com/4.webp')])).toEqual([
      { file_id: 4, is_primary: true }
    ]);
    expect(hasPendingUpload([pending])).toBe(true);
    expect(hasPendingUpload([failed])).toBe(false);
    expect(hasFailedUpload([failed])).toBe(true);
    expect(hasFailedUpload([pending])).toBe(false);
  });
});

/** Stateful wrapper, because the uploader is controlled by its parent form. */
function UploaderHarness({ max, onValue }: { max?: number; onValue?: (slots: UploadSlot[]) => void }) {
  const [value, setValue] = useState<UploadSlot[]>([]);
  return (
    <ImageUploader
      max={max}
      value={value}
      onChange={(next) => {
        setValue(next);
        onValue?.(next);
      }}
    />
  );
}

describe('ImageUploader', () => {
  let urls = stubObjectUrls();

  /* jsdom has no object-URL implementation, so each case installs counted
     doubles and puts the originals back afterwards. */
  const install = () => {
    urls.restore();
    urls = stubObjectUrls();
    return urls;
  };

  afterEach(() => urls.restore());

  it('previews the picked file and swaps in the stored address once it lands', async () => {
    const objectUrls = install();
    const upload = vi.spyOn(api, 'uploadImage').mockResolvedValue(mediaFixture(3));

    renderScreen(<UploaderHarness />);

    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('desk.jpg'));

    expect(upload).toHaveBeenCalledTimes(1);
    await waitFor(() => expect(screen.getByAltText('Photo 1')).toHaveAttribute('src', mediaFixture(3).url));
    /* The preview is freed as soon as the stored address replaces it. */
    expect(objectUrls.revoked).toEqual([objectUrls.created[0]]);
  });

  it('refuses an oversized file without calling the API', async () => {
    install();
    const upload = vi.spyOn(api, 'uploadImage');

    renderScreen(<UploaderHarness />);

    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('huge.jpg', { size: 6 * 1024 * 1024 }));

    expect(await screen.findByText('huge.jpg is 6.0 MB, over the 5.0 MB limit.')).toBeInTheDocument();
    expect(upload).not.toHaveBeenCalled();
    expect(screen.queryByAltText('Photo 1')).not.toBeInTheDocument();
  });

  it('refuses a dropped file that is not a supported image', async () => {
    install();
    const upload = vi.spyOn(api, 'uploadImage');

    /* The file input's `accept` attribute already filters the picker, so the
       type check is exercised through the drop zone, which the browser does
       not filter for us. */
    const view = renderScreen(<UploaderHarness />);
    const grid = view.container.querySelector('.upload-grid') as HTMLElement;
    fireEvent.drop(grid, { dataTransfer: { files: [imageFile('notes.txt', { type: 'text/plain' })] } });

    expect(await screen.findByText('notes.txt is not a JPEG, PNG or WebP image.')).toBeInTheDocument();
    expect(upload).not.toHaveBeenCalled();
    expect(screen.queryByAltText('Photo 1')).not.toBeInTheDocument();
  });

  it('accepts a photo dropped onto the grid', async () => {
    install();
    const upload = vi.spyOn(api, 'uploadImage').mockResolvedValue(mediaFixture(5));

    const view = renderScreen(<UploaderHarness />);
    const grid = view.container.querySelector('.upload-grid') as HTMLElement;
    fireEvent.dragOver(grid, { dataTransfer: { files: [] } });
    fireEvent.drop(grid, { dataTransfer: { files: [imageFile('dropped.jpg')] } });

    await waitFor(() => expect(screen.getByAltText('Photo 1')).toHaveAttribute('src', mediaFixture(5).url));
    expect(upload).toHaveBeenCalledTimes(1);
  });

  it('reorders tiles with the arrows and promotes one to the cover', async () => {
    install();
    let file = 0;
    vi.spyOn(api, 'uploadImage').mockImplementation(async () => mediaFixture((file += 1)));
    const values: UploadSlot[][] = [];

    renderScreen(<UploaderHarness onValue={(next) => values.push(next)} />);

    await userEvent.upload(screen.getByLabelText('Add photos'), [
      imageFile('one.jpg'),
      imageFile('two.jpg'),
      imageFile('three.jpg')
    ]);
    await waitFor(() => expect(imagePayload(values[values.length - 1])).toHaveLength(3));

    await userEvent.click(screen.getByRole('button', { name: 'Move photo 1 later' }));
    expect(imagePayload(values[values.length - 1])).toEqual([
      { file_id: 2, is_primary: true },
      { file_id: 1 },
      { file_id: 3 }
    ]);

    await userEvent.click(screen.getByRole('button', { name: 'Set photo 3 as cover' }));
    expect(imagePayload(values[values.length - 1])).toEqual([
      { file_id: 3, is_primary: true },
      { file_id: 2 },
      { file_id: 1 }
    ]);

    expect(screen.getByRole('button', { name: 'Move photo 1 earlier' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Move photo 3 later' })).toBeDisabled();
  });

  it('frees the preview when a tile is removed and when the picker unmounts', async () => {
    const objectUrls = install();
    /* An upload that never settles leaves the preview in place, which is what
       makes the unmount path observable. */
    vi.spyOn(api, 'uploadImage').mockReturnValue(new Promise(() => {}));

    const view = renderScreen(<UploaderHarness />);

    await userEvent.upload(screen.getByLabelText('Add photos'), [imageFile('one.jpg'), imageFile('two.jpg')]);
    expect(objectUrls.created).toHaveLength(2);

    await userEvent.click(screen.getByRole('button', { name: 'Remove photo 1' }));
    expect(objectUrls.revoked).toEqual([objectUrls.created[0]]);

    view.unmount();
    expect(objectUrls.revoked).toEqual(objectUrls.created);
  });

  it('stops at the limit of eight photos and says so on the picker', async () => {
    install();
    let file = 0;
    vi.spyOn(api, 'uploadImage').mockImplementation(async () => mediaFixture((file += 1)));

    renderScreen(<UploaderHarness />);

    await userEvent.upload(
      screen.getByLabelText('Add photos'),
      Array.from({ length: 9 }, (_, index) => imageFile(`photo-${index + 1}.jpg`))
    );

    expect(await screen.findByText('photo-9.jpg was not added because the limit of 8 is reached.')).toBeInTheDocument();
    await waitFor(() => expect(screen.getAllByRole('img')).toHaveLength(8));
    expect(screen.getByLabelText('Limit of 8 reached')).toBeDisabled();
  });

  it('keeps a failed tile on screen and retries it on request', async () => {
    install();
    const upload = vi
      .spyOn(api, 'uploadImage')
      .mockRejectedValueOnce(apiFailure(502, 'Storage is unavailable.'))
      .mockResolvedValueOnce(mediaFixture(6));
    const values: UploadSlot[][] = [];

    renderScreen(<UploaderHarness onValue={(next) => values.push(next)} />);

    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('desk.jpg'));

    expect(await screen.findByText('Storage is unavailable.')).toBeInTheDocument();
    expect(hasFailedUpload(values[values.length - 1])).toBe(true);
    expect(imagePayload(values[values.length - 1])).toEqual([]);

    await userEvent.click(screen.getByRole('button', { name: 'Retry uploading photo 1' }));

    await waitFor(() => expect(imagePayload(values[values.length - 1])).toEqual([{ file_id: 6, is_primary: true }]));
    expect(upload).toHaveBeenCalledTimes(2);
    expect(screen.queryByText('Storage is unavailable.')).not.toBeInTheDocument();
  });

  it('replaces the only tile when the picker holds a single image', async () => {
    const objectUrls = install();
    let file = 0;
    vi.spyOn(api, 'uploadImage').mockImplementation(async () => mediaFixture((file += 1)));
    const values: UploadSlot[][] = [];

    renderScreen(<UploaderHarness max={1} onValue={(next) => values.push(next)} />);

    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('first.jpg'));
    await waitFor(() => expect(imagePayload(values[values.length - 1])).toEqual([{ file_id: 1, is_primary: true }]));

    await userEvent.upload(screen.getByLabelText('Add photos'), imageFile('second.jpg'));
    await waitFor(() => expect(imagePayload(values[values.length - 1])).toEqual([{ file_id: 2, is_primary: true }]));

    /* One tile at a time, and the reorder controls are pointless with one. */
    expect(screen.getAllByRole('img')).toHaveLength(1);
    expect(screen.queryByRole('button', { name: /Move photo/ })).not.toBeInTheDocument();
    expect(objectUrls.revoked).toEqual(objectUrls.created);
  });
});

describe('PersonalDetailsPage avatar', () => {
  it('sends the handle of a newly picked photo and clears both sources on removal', () => {
    const linked = { fileId: '', url: 'https://example.com/me.jpg' };
    const uploaded = { fileId: '4', url: 'http://localhost:8000/media/uploads/4.webp' };

    expect(avatarChange([], { fileId: '', url: '' })).toEqual({});
    expect(avatarChange([readySlot('4', uploaded.url)], uploaded)).toEqual({});
    expect(avatarChange([readySlot('7', 'http://localhost:8000/media/uploads/7.webp')], uploaded)).toEqual({
      avatar_file_id: 7
    });
    expect(avatarChange([readySlot('7', 'x')], linked)).toEqual({ avatar_file_id: 7 });
    expect(avatarChange([], uploaded)).toEqual({ avatar_file_id: null, avatar_url: '' });
    expect(avatarChange([], linked)).toEqual({ avatar_url: '' });
    /* A tile still uploading has no handle yet, so nothing is sent for it. */
    expect(avatarChange([{ key: 'a', fileId: '', url: 'blob:preview-1', status: 'uploading' }], uploaded)).toEqual({
      avatar_file_id: null,
      avatar_url: ''
    });
  });

  it('uploads a photo and saves its handle with the rest of the details', async () => {
    const urls = stubObjectUrls();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    vi.spyOn(api, 'uploadImage').mockResolvedValue(mediaFixture(4));
    const update = vi.spyOn(api, 'updateProfile').mockResolvedValue(MEMBER);

    renderScreen(<PersonalDetailsPage />, { route: '/account/details' });

    await waitFor(() => expect(screen.getByLabelText('Display name')).toHaveValue('Alice A.'));
    await userEvent.upload(screen.getByLabelText('Add photo'), imageFile('me.jpg'));
    await waitFor(() => expect(screen.getByAltText('Photo 1')).toHaveAttribute('src', mediaFixture(4).url));

    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => expect(update).toHaveBeenCalledWith({ avatar_file_id: 4 }));
    urls.restore();
  });

  it('shows the stored photo and clears it when the member removes it', async () => {
    const withAvatar = {
      ...MEMBER,
      profile: { ...MEMBER.profile, avatar: mediaFixture(4).url, avatar_file_id: 4 }
    };
    vi.spyOn(api, 'me').mockResolvedValue(withAvatar);
    const update = vi.spyOn(api, 'updateProfile').mockResolvedValue(withAvatar);

    renderScreen(<PersonalDetailsPage />, { route: '/account/details' });

    await waitFor(() => expect(screen.getByAltText('Photo 1')).toHaveAttribute('src', mediaFixture(4).url));
    expect(screen.getByLabelText('Replace')).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Remove photo 1' }));
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await waitFor(() => expect(update).toHaveBeenCalledWith({ avatar_file_id: null, avatar_url: '' }));
  });

  it('refuses to save while the photo is still uploading', async () => {
    const urls = stubObjectUrls();
    vi.spyOn(api, 'me').mockResolvedValue(MEMBER);
    vi.spyOn(api, 'uploadImage').mockReturnValue(new Promise(() => {}));
    const update = vi.spyOn(api, 'updateProfile');

    renderScreen(<PersonalDetailsPage />, { route: '/account/details' });

    await waitFor(() => expect(screen.getByLabelText('Display name')).toHaveValue('Alice A.'));
    await userEvent.upload(screen.getByLabelText('Add photo'), imageFile('me.jpg'));
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Your photo is still uploading.');
    expect(update).not.toHaveBeenCalled();
    urls.restore();
  });
});
