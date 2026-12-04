import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useSearchParams } from 'react-router-dom';
import { ShieldCheck, RefreshCw } from 'lucide-react';
import { api, mediaUrl, sellerName, type ApiError } from '../../api';
import { LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { formatPrice } from '../../lib/format';
import { SESSION_KEY, useSession } from '../auth/session';
import './management.css';

type Kind = 'listings' | 'comments' | 'history';
type Target = { kind: 'listings' | 'comments'; id: number; title: string; hidden: boolean };

function AccessDenied() {
  return <main className="page-wrap management"><section className="management-empty" role="alert">
    <ShieldCheck size={36} /><h1>Management access required</h1>
    <p>Your account does not have content moderation permission.</p>
    <Link className="btn btn-outline" to="/marketplace">Back to marketplace</Link>
  </section></main>;
}

export function ManagementPage() {
  const { user, isLoading } = useSession();
  if (isLoading) return <LoadingBlock label="Checking moderation access…" />;
  if (!user) return <Navigate to="/login" replace state={{ from: '/management' }} />;
  if (!user.can_moderate) return <AccessDenied />;
  return <ManagementWorkspace />;
}

function DecisionDialog({ target, busy, error, onClose, onConfirm }: {
  target: Target; busy: boolean; error: string; onClose: () => void; onConfirm: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [validation, setValidation] = useState('');
  const panel = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const verb = target.hidden ? 'Restore' : target.kind === 'listings' ? 'Remove' : 'Hide';
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    field.current?.focus();
    return () => previous?.focus();
  }, []);
  return <div className="dialog-backdrop">
    <div className="dialog-card management-dialog" ref={panel} role="dialog" aria-modal="true" aria-labelledby="decision-title"
      onKeyDown={(event) => {
        if (event.key === 'Escape' && !busy) onClose();
        if (event.key === 'Tab') {
          const nodes = panel.current?.querySelectorAll<HTMLElement>('textarea, button:not(:disabled)');
          if (!nodes?.length) return;
          const first = nodes[0], last = nodes[nodes.length - 1];
          if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
          if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
        }
      }}>
      <h2 id="decision-title">{verb} {target.kind === 'listings' ? 'listing' : 'comment'}?</h2>
      <p className="management-target">{target.title}</p>
      <p>{target.kind === 'listings'
        ? 'This changes marketplace visibility. Existing orders and trading status are preserved.'
        : 'This changes visibility in the public question thread. The original comment is retained.'}</p>
      <form onSubmit={(event) => {
        event.preventDefault();
        if (!reason.trim()) { setValidation('Please enter a reason.'); return; }
        onConfirm(reason.trim());
      }}>
        <label htmlFor="moderation-reason">Reason (required)</label>
        <textarea id="moderation-reason" ref={field} value={reason} maxLength={500} rows={4} disabled={busy}
          onChange={(event) => { setReason(event.target.value); setValidation(''); }} aria-describedby="reason-help" />
        <p id="reason-help" className="management-muted">Recorded with your username and the time. Listing reasons are also visible to the seller.</p>
        {validation || error ? <p className="form-alert" role="alert">{validation || error}</p> : null}
        <div className="dialog-actions">
          <button type="button" className="btn btn-outline" disabled={busy} onClick={onClose}>Cancel</button>
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? 'Saving…' : 'Confirm decision'}</button>
        </div>
      </form>
    </div>
  </div>;
}

function Visibility({ hidden }: { hidden: boolean }) {
  return <span className={`management-badge ${hidden ? 'is-hidden' : ''}`}>{hidden ? 'Hidden' : 'Not hidden'}</span>;
}

function ManagementWorkspace() {
  const [params, setParams] = useSearchParams();
  const raw = params.get('tab');
  const kind: Kind = raw === 'comments' || raw === 'history' ? raw : 'listings';
  const [term, setTerm] = useState('');
  const [search, setSearch] = useState('');
  const [visibility, setVisibility] = useState('all');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [target, setTarget] = useState<Target | null>(null);
  const [failure, setFailure] = useState('');
  const queryClient = useQueryClient();
  const toast = useToast();
  const query = { q: search, visibility, status: kind === 'listings' ? status : '', page };
  const listings = useQuery({ queryKey: ['management', 'listings', query], queryFn: () => api.managementListings(query), enabled: kind === 'listings' });
  const comments = useQuery({ queryKey: ['management', 'comments', query], queryFn: () => api.managementComments(query), enabled: kind === 'comments' });
  const history = useQuery({ queryKey: ['management', 'history', page], queryFn: () => api.managementHistory(page), enabled: kind === 'history' });
  const current = kind === 'listings' ? listings : kind === 'comments' ? comments : history;
  const decision = useMutation({
    mutationFn: ({ item, reason }: { item: Target; reason: string }) => api.moderate(item.kind, item.id, item.hidden ? 'restore' : 'hide', reason),
    onSuccess: () => {
      setTarget(null);
      queryClient.invalidateQueries();
      toast('Moderation decision saved');
    },
    onError: (error: ApiError) => {
      setFailure(error.message);
      queryClient.invalidateQueries({ queryKey: ['management'] });
    }
  });
  const error = current.error as ApiError | null;
  useEffect(() => {
    // A 401 invalidates the cached identity even while /auth/me is still fresh.
    // Otherwise LoginPage sees the stale moderator and redirects to the marketplace.
    if (error?.status === 401) queryClient.setQueryData(SESSION_KEY, null);
  }, [error?.status, queryClient]);
  if (error?.status === 401) return <Navigate to="/login" replace state={{ from: '/management' }} />;
  if (error?.status === 403) return <AccessDenied />;

  const selectTab = (tab: Kind) => {
    setParams({ tab }); setPage(1); setTerm(''); setSearch(''); setVisibility('all'); setStatus(''); setTarget(null);
  };
  const choose = (item: Target) => { setFailure(''); setTarget(item); };

  return <main className="page-wrap management">
    <header className="management-heading">
      <div><span className="card-kicker">CONTENT MODERATION</span><h1>Management</h1>
        <p>Review listings and questions. Keep the marketplace useful and respectful.</p></div>
      <button type="button" className="btn btn-outline" disabled={current.isFetching} onClick={() => current.refetch()}>
        <RefreshCw size={15} aria-hidden="true" /> Refresh
      </button>
    </header>
    <div className="management-scope"><ShieldCheck size={19} aria-hidden="true" />
      Limited moderator access · Content decisions only · Every change is recorded
    </div>
    <nav className="management-tabs" aria-label="Management sections">
      {(['listings', 'comments', 'history'] as Kind[]).map((tab) => <button key={tab} type="button" aria-current={kind === tab ? 'page' : undefined}
        onClick={() => selectTab(tab)}>{tab === 'listings' ? 'Listings' : tab === 'comments' ? 'Comments' : 'Activity log'}</button>)}
    </nav>
    {kind !== 'history' ? <form className="management-filters" onSubmit={(event) => { event.preventDefault(); setSearch(term.trim()); setPage(1); }}>
      <div className="management-search"><label htmlFor="management-search">{kind === 'listings' ? 'Title or seller' : 'Comment, author or listing'}</label>
        <input id="management-search" value={term} onChange={(event) => setTerm(event.target.value)} placeholder="Search content…" /></div>
      <div><label htmlFor="management-visibility">Moderation</label>
        <select id="management-visibility" value={visibility} onChange={(event) => { setVisibility(event.target.value); setPage(1); }}>
          <option value="all">All content</option><option value="visible">Not hidden</option><option value="hidden">Hidden</option>
        </select></div>
      {kind === 'listings' ? <div><label htmlFor="management-status">Trading status</label>
        <select id="management-status" value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }}>
          <option value="">All statuses</option><option value="active">Active</option><option value="draft">Draft</option>
          <option value="reserved">Reserved</option><option value="sold">Sold</option>
        </select></div> : null}
      <button className="btn btn-primary" type="submit">Search</button>
      <button className="btn btn-outline" type="button" onClick={() => { setTerm(''); setSearch(''); setVisibility('all'); setStatus(''); setPage(1); }}>Clear</button>
    </form> : null}
    <p className="management-muted">{kind === 'listings' ? 'Not hidden does not mean available to buy: drafts, reserved and sold items retain their trading status.'
      : kind === 'comments' ? 'Moderate product questions here. Transaction reviews are managed separately and are not included.'
      : 'Read-only history of removals and restorations, newest first.'}</p>
    {current.isLoading ? <LoadingBlock label="Loading moderation content…" /> : null}
    {current.isError ? <section className="management-empty" role="alert"><p>{error?.message || 'Unable to load content.'}</p>
      <button className="btn btn-outline" type="button" onClick={() => current.refetch()}>Retry</button></section> : null}
    {current.isSuccess ? <>
      <p className="management-count" aria-live="polite">{current.data.count} result{current.data.count === 1 ? '' : 's'} · Page {page}</p>
      {!current.data.results.length ? <div className="management-empty"><h2>No matching content</h2><p>Try another search or filter.</p></div> : null}
      <div className="management-list">
        {kind === 'listings' ? listings.data?.results.map((item) => <article className="management-card" key={item.listing_id}>
          <div className="management-card-heading"><div><span className="card-kicker">LISTING #{item.listing_id} · {item.status}</span><h2>{item.title}</h2>
            <p>{sellerName(item)} · {formatPrice(item.price)}</p></div><Visibility hidden={item.moderation_hidden} /></div>
          <details><summary>Review description and photos</summary><p className="management-content">{item.description}</p>
            <div className="management-photos">{item.images?.map((photo, index) => <a key={index} href={mediaUrl(photo.url || photo.image_url || '')} target="_blank" rel="noreferrer">
              <img src={mediaUrl(photo.url || photo.image_url || '')} alt={`${item.title}, photo ${index + 1}`} loading="lazy" /></a>)}</div>
          </details>
          {item.moderation_reason ? <p className="management-reason">Last decision: {item.moderation_reason}</p> : null}
          <div className="management-card-actions"><button type="button" className={item.moderation_hidden ? 'btn btn-outline' : 'btn btn-primary'}
            onClick={() => choose({ kind: 'listings', id: item.listing_id, title: item.title, hidden: item.moderation_hidden })}>
            {item.moderation_hidden ? 'Restore listing' : 'Remove listing'}</button></div>
        </article>) : null}
        {kind === 'comments' ? comments.data?.results.map((item) => <article className="management-card" key={item.comment_id}>
          <div className="management-card-heading"><div><span className="card-kicker">COMMENT #{item.comment_id} · {item.sender_name}</span><h2>{item.listing_title}</h2>
            <p>Listing #{item.listing_id}{item.listing_hidden ? ' · Listing removed from marketplace' : ''}</p></div><Visibility hidden={item.moderation_hidden} /></div>
          <p className="management-content">{item.content}</p>
          {item.moderation_reason ? <p className="management-reason">Last decision: {item.moderation_reason}</p> : null}
          <div className="management-card-actions"><button type="button" className={item.moderation_hidden ? 'btn btn-outline' : 'btn btn-primary'}
            onClick={() => choose({ kind: 'comments', id: item.comment_id, title: item.content, hidden: item.moderation_hidden })}>
            {item.moderation_hidden ? 'Restore comment' : 'Hide comment'}</button></div>
        </article>) : null}
        {kind === 'history' ? history.data?.results.map((item) => <article className="management-card" key={item.id}>
          <div className="management-card-heading"><div><span className="card-kicker">{item.target_type} #{item.target_id}</span><h2>{item.target_label}</h2></div>
            <span className="management-badge">{item.action === 'hide' ? 'Hidden' : 'Restored'}</span></div>
          <p className="management-content">{item.reason}</p><p className="management-muted">{item.actor_name} · {new Date(item.created_at).toLocaleString()}</p>
        </article>) : null}
      </div>
      <div className="management-pagination"><button type="button" className="btn btn-outline" disabled={!current.data.previous || current.isFetching} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page}</span><button type="button" className="btn btn-outline" disabled={!current.data.next || current.isFetching} onClick={() => setPage(page + 1)}>Next</button></div>
    </> : null}
    {target ? <DecisionDialog target={target} busy={decision.isPending} error={failure} onClose={() => setTarget(null)}
      onConfirm={(reason) => { setFailure(''); decision.mutate({ item: target, reason }); }} /> : null}
  </main>;
}
