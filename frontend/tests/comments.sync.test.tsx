import { act, fireEvent, screen } from '@testing-library/react';
import { focusManager } from '@tanstack/react-query';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { api, type Comment } from '../src/api';
import { CommentThread } from '../src/features/comments/CommentThread';
import { renderScreen } from './renderScreen';

const question = (id: number): Comment => ({
  comment_id: id, sender: 'buyer', content: `Question ${id}`,
  created_at: '2026-01-01T00:00:00Z'
});
const tick = async (ms = 50) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };

describe('comment moderation synchronisation across sessions', () => {
  beforeEach(() => { vi.useFakeTimers(); focusManager.setFocused(true); });
  afterEach(() => { focusManager.setFocused(undefined); vi.useRealTimers(); });

  it('automatically hides and restores comments without losing the draft', async () => {
    let visible = [question(1), question(2)];
    vi.spyOn(api, 'comments').mockImplementation(async () => ({
      count: visible.length, next: null, previous: null, results: [...visible]
    }));
    const { unmount } = renderScreen(<CommentThread listingId="7" />);
    await tick();
    expect(screen.getByText('Question 1')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Ask the seller a question'), { target: { value: 'Unsaved draft' } });
    visible = [question(2)]; // Another session moderates on the server.
    await tick(3000);
    expect(screen.queryByText('Question 1')).not.toBeInTheDocument();
    expect(screen.getByText('Questions · 1')).toBeInTheDocument();
    expect(screen.getByLabelText('Ask the seller a question')).toHaveValue('Unsaved draft');
    visible = [question(1), question(2)];
    await tick(3000);
    expect(screen.getByText('Question 1')).toBeInTheDocument();
    expect(screen.getByText('Questions · 2')).toBeInTheDocument();
    unmount();
  });

  it('pauses in a hidden tab and fetches immediately when the tab becomes active', async () => {
    let visible = [question(1)];
    const get = vi.spyOn(api, 'comments').mockImplementation(async () => ({
      count: visible.length, next: null, previous: null, results: [...visible]
    }));
    const { unmount } = renderScreen(<CommentThread listingId="7" />);
    await tick();
    act(() => focusManager.setFocused(false));
    const previousCalls = get.mock.calls.length;
    visible = [];
    await tick(6000);
    expect(get).toHaveBeenCalledTimes(previousCalls);
    act(() => focusManager.setFocused(true));
    await tick();
    expect(screen.queryByText('Question 1')).not.toBeInTheDocument();
    expect(screen.getByText('No comments yet.')).toBeInTheDocument();
    unmount();
  });

  it('refreshes loaded pages without duplicates after moderation shifts page boundaries', async () => {
    let visible = Array.from({ length: 25 }, (_, i) => question(i + 1));
    vi.spyOn(api, 'comments').mockImplementation(async (_id, page = 1) => ({
      count: visible.length, next: page * 20 < visible.length ? 'next' : null,
      previous: null, results: visible.slice((page - 1) * 20, page * 20)
    }));
    const { container, unmount } = renderScreen(<CommentThread listingId="7" />);
    await tick();
    fireEvent.click(screen.getByRole('button', { name: 'Load more questions' }));
    await tick();
    expect(container.querySelectorAll('.comment')).toHaveLength(25);
    visible = visible.filter(c => c.comment_id !== 1 && c.comment_id !== 24);
    await tick(3000);
    expect(Array.from(container.querySelectorAll('.comment-content p')).map(n => n.textContent))
      .toEqual(visible.map(c => c.content));
    unmount();
  });

  it('never brings a newly posted question back through the acknowledgement after hiding', async () => {
    let visible: Comment[] = [];
    vi.spyOn(api, 'comments').mockImplementation(async () => ({
      count: visible.length, next: null, previous: null, results: [...visible]
    }));
    vi.spyOn(api, 'addComment').mockImplementation(async () => {
      visible = [question(1)];
      return visible[0];
    });
    const { unmount } = renderScreen(<CommentThread listingId="7" />);
    await tick();
    fireEvent.change(screen.getByLabelText('Ask the seller a question'), { target: { value: 'Question 1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Post question' }));
    await tick();
    expect(screen.getByText('Question 1')).toBeInTheDocument();
    visible = [];
    await tick(3000);
    expect(screen.queryByText('Question 1')).not.toBeInTheDocument();
    expect(screen.queryByText('Your question was posted.')).not.toBeInTheDocument();
    expect(screen.getByText('No comments yet.')).toBeInTheDocument();
    unmount();
  });
});
