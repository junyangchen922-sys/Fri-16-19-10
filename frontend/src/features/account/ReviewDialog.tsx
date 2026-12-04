import { Star } from 'lucide-react';
import { useEffect, useState } from 'react';

/**
 * Rating step that closes an order. The buyer picks one to five stars and may
 * add a comment; posting the review moves the order to `completed`.
 */
export function ReviewDialog({
  title,
  busy = false,
  error = '',
  onSubmit,
  onCancel
}: {
  title: string;
  busy?: boolean;
  error?: string;
  onSubmit: (rating: number, comment: string) => void;
  onCancel: () => void;
}) {
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onCancel();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [onCancel]);

  return (
    <div className="dialog-backdrop" role="presentation" onClick={onCancel}>
      <div className="dialog-card" role="dialog" aria-modal="true" aria-label="Leave a review" onClick={(event) => event.stopPropagation()}>
        <h2>Leave a review</h2>
        <p>How was buying “{title}”?</p>

        <div className="star-row" role="radiogroup" aria-label="Rating">
          {[1, 2, 3, 4, 5].map((value) => (
            <button
              key={value}
              type="button"
              role="radio"
              aria-checked={rating === value}
              aria-label={`${value} star${value === 1 ? '' : 's'}`}
              className={value <= rating ? 'star-btn on' : 'star-btn'}
              onClick={() => setRating(value)}
            >
              <Star size={20} strokeWidth={1.8} aria-hidden="true" />
            </button>
          ))}
        </div>

        <label className="review-comment">
          Comment
          <textarea rows={3} value={comment} onChange={(event) => setComment(event.target.value)} />
        </label>

        {error ? <p className="form-alert">{error}</p> : null}

        <div className="dialog-actions">
          <button type="button" className="btn btn-outline" onClick={onCancel}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary" disabled={busy} onClick={() => onSubmit(rating, comment.trim())}>
            {busy ? 'Working…' : 'Post review'}
          </button>
        </div>
      </div>
    </div>
  );
}
