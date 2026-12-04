import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { api, memberAvatar, userLabel, type Comment } from '../../api';
import { avatarFor, fallbackImage, relativeTime } from '../../lib/format';
import { ErrorBlock, LoadingBlock } from '../../components/StateBlock';

/** Reads the author name from either the nested member object or a bare string. */
function authorName(comment: Comment): string {
  if (typeof comment.sender === 'string') return comment.sender;
  return userLabel(comment.sender);
}

/**
 * Public question thread for a listing. Blank submissions are rejected in the
 * browser so the seller never receives an empty question and the member sees
 * the message immediately.
 */
export function CommentThread({ listingId }: { listingId: string }) {
  return <ListingComments key={listingId} listingId={listingId} />;
}

function ListingComments({ listingId }: { listingId: string }) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState('');
  const [error, setError] = useState('');

  const [posted, setPosted] = useState<Comment | null>(null);
  const comments = useInfiniteQuery({
    queryKey: ['comments', listingId],
    queryFn: ({ pageParam }) => api.comments(listingId, pageParam),
    initialPageParam: 1,
    // Each browser session has its own cache: moderation in another session
    // must also reach an already open thread. Pause polling in hidden tabs.
    refetchInterval: 3000,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
    refetchOnReconnect: true,
    getNextPageParam: (lastPage, pages) => lastPage.next ? pages.length + 1 : undefined
  });

  useEffect(() => {
    if (posted && comments.data?.pages.some((page) => page.results.some((item) =>
      (item.comment_id ?? item.id) === (posted.comment_id ?? posted.id)
    ))) {
      setPosted(null);
    }
  }, [comments.data, posted]);

  const post = useMutation({
    mutationFn: (content: string) => api.addComment(listingId, content),
    onSuccess: (comment) => {
      setPosted(comment);
      setDraft('');
      setError('');
      queryClient.invalidateQueries({ queryKey: ['comments', listingId] });
    },
    onError: () => setError('Unable to post your question. Please try again.')
  });

  const submit = () => {
    if (!draft.trim()) {
      setError('Comment cannot be empty.');
      return;
    }
    post.mutate(draft.trim());
  };

  const items = comments.data?.pages.flatMap((page) => page.results) ?? [];
  const total = comments.data?.pages[0]?.count;
  // Keep the acknowledgement separate from the chronological thread until its
  // page is loaded. Never repeat locally cached comment text here: moderation
  // can hide it before that page is loaded.
  const showPosted = posted && !items.some((item) =>
    (item.comment_id ?? item.id) === (posted.comment_id ?? posted.id)
  );

  return (
    <section className="comments-card" id="comments">
      <div className="comments-head">
        <h2>Questions{total !== undefined ? ` · ${total}` : ''}</h2>
        <span>Keep it friendly and useful</span>
      </div>

      <div className="comment-form">
        <label className="visually-hidden" htmlFor="comment-input">
          Ask the seller a question
        </label>
        <textarea
          id="comment-input"
          value={draft}
          placeholder="Ask the seller a question..."
          onChange={(event) => {
            setDraft(event.target.value);
            if (error) setError('');
          }}
        />
        <button className="btn btn-primary" type="button" onClick={submit} disabled={post.isPending}>
          Post question
        </button>
      </div>
      {error ? <span className="field-error">{error}</span> : null}

      {comments.isLoading ? <LoadingBlock label="Loading questions…" /> : null}
      {comments.isError ? <ErrorBlock label="Unable to load questions. Please try again." /> : null}
      {comments.isSuccess && total === 0 && !posted ? <p className="thread-empty">No comments yet.</p> : null}

      {comments.isError && !comments.isFetchNextPageError ? (
        <button className="btn btn-outline" type="button" disabled={comments.isFetching} onClick={() => comments.refetch()}>
          Retry loading questions
        </button>
      ) : null}

      {items.map((comment) => (
        <div className="comment" key={comment.comment_id ?? comment.id}>
          <img src={memberAvatar(comment.sender) || avatarFor(authorName(comment), 80)} alt="" onError={fallbackImage} />
          <div className="comment-content">
            <div className="comment-top">
              <strong>{authorName(comment)}</strong>
              <span>{relativeTime(comment.created_at)}</span>
            </div>
            <p>{comment.content}</p>
          </div>
        </div>
      ))}
      {comments.hasNextPage ? (
        <div className="load-more">
          <button className="btn btn-outline" type="button" disabled={comments.isFetching}
            onClick={() => comments.fetchNextPage()}>
            {comments.isFetchingNextPage ? 'Loading…' : comments.isFetchNextPageError ? 'Retry loading more questions' : 'Load more questions'}
          </button>
        </div>
      ) : null}
      {showPosted ? (
        <div className="state-block" role="status">
          <strong>Your question was posted.</strong>
          <span>Questions update automatically. Load more to see later questions.</span>
        </div>
      ) : null}
    </section>
  );
}
