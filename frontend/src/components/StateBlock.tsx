import { Inbox, SearchX } from 'lucide-react';
import type { ReactNode } from 'react';

/** Neutral placeholder used while a list or detail request is in flight. */
export function LoadingBlock({ label }: { label: string }) {
  return (
    <div className="state-block" role="status" aria-live="polite">
      {label}
    </div>
  );
}

/** Failure placeholder that keeps the surrounding layout intact. */
export function ErrorBlock({ label }: { label: string }) {
  return (
    <div className="state-block" role="alert">
      {label}
    </div>
  );
}

/**
 * Account-centre empty state, matching the prototype `.empty-state` block.
 * The heading text is prescribed by the report, so callers pass it verbatim.
 */
export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="empty-state">
      <span>
        <Inbox size={22} strokeWidth={1.8} aria-hidden="true" />
      </span>
      <strong>{title}</strong>
      {hint ? <p>{hint}</p> : null}
      {action}
    </div>
  );
}

/** Marketplace empty state, matching the prototype `.search-empty` block. */
export function SearchEmpty({ title, hint, action }: { title: string; hint?: string; action?: ReactNode }) {
  return (
    <div className="search-empty">
      <span>
        <SearchX size={22} strokeWidth={1.8} aria-hidden="true" />
      </span>
      <strong>{title}</strong>
      {hint ? <p>{hint}</p> : null}
      {action}
    </div>
  );
}
