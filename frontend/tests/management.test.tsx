import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api, type ManagedListing, type ManagedComment } from '../src/api';
import { ManagementPage } from '../src/features/management/ManagementPage';
import { apiFailure, pageOf, renderScreen } from './renderScreen';

const listing: ManagedListing = { listing_id: 5, title: 'Desk lamp', description: 'A useful lamp', price: '18.00', item_condition: 'good', status: 'active', moderation_hidden: false, moderation_reason: '', seller: { username: 'seller' } };
const comment: ManagedComment = { comment_id: 7, content: 'Sample spam', sender_name: 'buyer', listing_id: 5, listing_title: 'Desk lamp', listing_hidden: false, moderation_hidden: true, moderation_reason: 'Spam', created_at: '2026-10-11T00:00:00Z' };

function setup(tab = 'listings') {
  vi.spyOn(api, 'me').mockResolvedValue({ username: 'moderator', can_moderate: true });
  vi.spyOn(api, 'managementListings').mockResolvedValue(pageOf([listing]));
  vi.spyOn(api, 'managementComments').mockResolvedValue(pageOf([comment]));
  vi.spyOn(api, 'managementHistory').mockResolvedValue(pageOf([]));
  return () => renderScreen(<ManagementPage />, { route: `/management?tab=${tab}` });
}

describe('Content management', () => {
  it('blocks ordinary users before requesting management data', async () => {
    const render = setup();
    vi.mocked(api.me).mockResolvedValue({ username: 'buyer', can_moderate: false });
    render();
    expect(await screen.findByText('Management access required')).toBeInTheDocument();
    expect(api.managementListings).not.toHaveBeenCalled();
  });

  it('handles a backend permission revocation without displaying content', async () => {
    const render = setup();
    vi.mocked(api.managementListings).mockRejectedValue(apiFailure(403, 'Permission revoked'));
    render();
    expect(await screen.findByText('Management access required')).toBeInTheDocument();
    expect(screen.queryByText('Desk lamp')).not.toBeInTheDocument();
  });

  it('requires a reason, confirms removal and refreshes content', async () => {
    const render = setup();
    const action = vi.spyOn(api, 'moderate').mockImplementation(async () => {
      vi.mocked(api.managementListings).mockResolvedValue(pageOf([{ ...listing, moderation_hidden: true, moderation_reason: 'Misleading listing' }]));
      return { id: 1, actor_name: 'moderator', target_type: 'listing', target_id: 5, target_label: 'Desk lamp', action: 'hide', reason: 'Misleading listing', created_at: '' };
    });
    const user = userEvent.setup();
    render();
    await user.click(await screen.findByRole('button', { name: 'Remove listing' }));
    await user.click(screen.getByRole('button', { name: 'Confirm decision' }));
    expect(screen.getByText('Please enter a reason.')).toBeInTheDocument();
    expect(action).not.toHaveBeenCalled();
    await user.type(screen.getByLabelText('Reason (required)'), 'Misleading listing');
    await user.click(screen.getByRole('button', { name: 'Confirm decision' }));
    await waitFor(() => expect(action).toHaveBeenCalledWith('listings', 5, 'hide', 'Misleading listing'));
    expect(await screen.findByRole('button', { name: 'Restore listing' })).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('lets the moderator cancel without making changes', async () => {
    const render = setup();
    const action = vi.spyOn(api, 'moderate');
    const user = userEvent.setup();
    render();
    await user.click(await screen.findByRole('button', { name: 'Remove listing' }));
    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(action).not.toHaveBeenCalled();
  });

  it('shows conflicts and retains the reason for correction', async () => {
    const render = setup();
    vi.spyOn(api, 'moderate').mockRejectedValue(apiFailure(409, 'This content has already been hidden.'));
    const user = userEvent.setup(); render();
    await user.click(await screen.findByRole('button', { name: 'Remove listing' }));
    await user.type(screen.getByLabelText('Reason (required)'), 'Spam');
    await user.click(screen.getByRole('button', { name: 'Confirm decision' }));
    expect(await screen.findByText('This content has already been hidden.')).toBeInTheDocument();
    expect(screen.getByLabelText('Reason (required)')).toHaveValue('Spam');
  });

  it('restores a hidden comment through the comments endpoint', async () => {
    const render = setup('comments');
    const action = vi.spyOn(api, 'moderate').mockResolvedValue({ id: 1, actor_name: 'moderator', target_type: 'comment', target_id: 7, target_label: 'Sample spam', action: 'restore', reason: 'Reviewed', created_at: '' });
    const user = userEvent.setup(); render();
    await user.click(await screen.findByRole('button', { name: 'Restore comment' }));
    await user.type(screen.getByLabelText('Reason (required)'), 'Reviewed');
    await user.click(screen.getByRole('button', { name: 'Confirm decision' }));
    await waitFor(() => expect(action).toHaveBeenCalledWith('comments', 7, 'restore', 'Reviewed'));
  });

  it('sends search and independent trading/moderation filters', async () => {
    const render = setup(); const user = userEvent.setup(); render();
    await screen.findByText('Desk lamp');
    await user.type(screen.getByLabelText('Title or seller'), 'lamp');
    await user.click(screen.getByRole('button', { name: 'Search' }));
    await user.selectOptions(screen.getByLabelText('Moderation'), 'hidden');
    await user.selectOptions(screen.getByLabelText('Trading status'), 'sold');
    await waitFor(() => expect(api.managementListings).toHaveBeenLastCalledWith({ q: 'lamp', visibility: 'hidden', status: 'sold', page: 1 }));
  });

  it('renders a read-only audit trail', async () => {
    const render = setup('history');
    vi.mocked(api.managementHistory).mockResolvedValue(pageOf([{ id: 1, actor_name: 'moderator', target_type: 'listing', target_id: 5, target_label: 'Desk lamp', action: 'hide', reason: 'Spam detected', created_at: '2026-10-11T00:00:00Z' }]));
    render();
    expect(await screen.findByText('Spam detected')).toBeInTheDocument();
    expect(screen.getByText(/moderator ·/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Remove listing' })).not.toBeInTheDocument();
  });
});
