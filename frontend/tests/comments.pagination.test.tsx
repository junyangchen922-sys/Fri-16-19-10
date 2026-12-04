import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { api, API_BASE, type Comment } from '../src/api';
import { CommentThread } from '../src/features/comments/CommentThread';
import { renderScreen } from './renderScreen';
import { mockFetch } from './testUtils';

const comments: Comment[] = Array.from({ length: 26 }, (_, i) => ({
  comment_id: i + 1, sender: 'buyer', content: `Question ${i + 1}`,
  created_at: new Date(Date.UTC(2026, 0, 1, 0, i)).toISOString()
}));
const page = (number: number, count = 25) => ({
  count, next: number === 1 ? '/api/v1/listings/7/comments?page=2' : null,
  previous: null, results: comments.slice((number - 1) * 20, Math.min(number * 20, count))
});

describe('comment pagination', () => {
  it('preserves metadata and sends the requested page to the API', async () => {
    const { calls } = mockFetch([{ body: page(2) }]);
    await expect(api.comments('7', 2)).resolves.toEqual(page(2));
    expect(calls[0].url).toBe(`${API_BASE}/listings/7/comments?page=2`);
  });

  it('shows the total and loads all 25 comments in chronological order', async () => {
    const get = vi.spyOn(api, 'comments').mockImplementation(async (_id, n = 1) => page(n));
    const { container } = renderScreen(<CommentThread listingId="7" />);
    expect(await screen.findByText('Questions · 25')).toBeInTheDocument();
    expect(container.querySelectorAll('.comment')).toHaveLength(20);
    expect(screen.queryByText('Question 25')).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Load more questions' }));
    expect(await screen.findByText('Question 25')).toBeInTheDocument();
    expect(get).toHaveBeenLastCalledWith('7', 2);
    expect(Array.from(container.querySelectorAll('.comment-content p')).map(n => n.textContent))
      .toEqual(comments.slice(0, 25).map(c => c.content));
    expect(screen.queryByRole('button', { name: 'Load more questions' })).not.toBeInTheDocument();
  });

  it('keeps existing comments after a page failure and retries the same page', async () => {
    const get = vi.spyOn(api, 'comments').mockResolvedValueOnce(page(1))
      .mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(page(2));
    renderScreen(<CommentThread listingId="7" />);
    await userEvent.click(await screen.findByRole('button', { name: 'Load more questions' }));
    const retry = await screen.findByRole('button', { name: 'Retry loading more questions' });
    expect(screen.getByText('Question 1')).toBeInTheDocument();
    expect(screen.queryByText('No comments yet.')).not.toBeInTheDocument();
    await userEvent.click(retry);
    expect(await screen.findByText('Question 25')).toBeInTheDocument();
    expect(get.mock.calls.map(call => call[1])).toEqual([1, 2, 2]);
  });

  it('acknowledges a newly posted 26th comment without caching its text outside the thread', async () => {
    let count = 25;
    vi.spyOn(api, 'comments').mockImplementation(async (_id, n = 1) => page(n, count));
    vi.spyOn(api, 'addComment').mockImplementation(async () => {
      count = 26;
      return comments[25];
    });
    const { container } = renderScreen(<CommentThread listingId="7" />);
    await screen.findByText('Questions · 25');
    await userEvent.type(screen.getByLabelText('Ask the seller a question'), 'Question 26');
    await userEvent.click(screen.getByRole('button', { name: 'Post question' }));
    expect(await screen.findByText('Your question was posted.')).toBeInTheDocument();
    expect(screen.queryByText('Question 26')).not.toBeInTheDocument();
    await screen.findByText('Questions · 26');
    await userEvent.click(screen.getByRole('button', { name: 'Load more questions' }));
    await waitFor(() => expect(container.querySelectorAll('.comment')).toHaveLength(26));
    expect(screen.getAllByText('Question 26')).toHaveLength(1);
    expect(screen.queryByText('Your question was posted.')).not.toBeInTheDocument();
  });

  it('preserves the draft when posting fails', async () => {
    vi.spyOn(api, 'comments').mockResolvedValue(page(1));
    vi.spyOn(api, 'addComment').mockRejectedValue(new Error('offline'));
    renderScreen(<CommentThread listingId="7" />);
    await screen.findByText('Questions · 25');
    const input = screen.getByLabelText('Ask the seller a question');
    await userEvent.type(input, 'Please keep this draft');
    await userEvent.click(screen.getByRole('button', { name: 'Post question' }));
    expect(await screen.findByText('Unable to post your question. Please try again.')).toBeInTheDocument();
    expect(input).toHaveValue('Please keep this draft');
    expect(screen.queryByText('Your question was posted.')).not.toBeInTheDocument();
  });
});
