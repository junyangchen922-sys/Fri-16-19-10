import { useQuery } from '@tanstack/react-query';
import { ArrowRight, ArrowUpRight, Pencil } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { api, orderId } from '../../api';
import { AccountHead, useAccountContext } from './AccountLayout';
import { OrderCard } from './OrderCard';

/** Reader-facing names for the profile fields the backend counts as complete. */
const FIELD_LABELS: Record<string, string> = {
  display_name: 'a display name',
  phone: 'a phone number',
  location: 'your location',
  bio: 'a profile bio',
  avatar_url: 'a profile photo'
};

/**
 * Turns the summary's `missing_fields` list into the prototype's sentence.
 * The list comes from the backend rather than being inferred here, so the
 * percentage and the advice can never disagree.
 */
export function completenessHint(missing: string[]): string {
  const names = missing.map((field) => FIELD_LABELS[field] ?? field.replace(/_/g, ' '));
  if (!names.length) return 'Your profile is complete, so buyers see everything they need.';
  const listed = names.length === 1 ? names[0] : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
  return `Add ${listed} to make your account feel complete.`;
}

/** Heading over the progress bar, which the prototype hard-coded to 82%. */
function completenessTitle(percent: number): string {
  if (percent >= 100) return 'All set';
  if (percent >= 60) return 'Almost there';
  return 'Getting started';
}

/**
 * The account landing screen: profile completeness, two activity counters and
 * the two most recent purchases. Every number comes from the summary the
 * layout already fetched, so opening the account centre costs one extra request
 * for the recent orders and nothing else.
 */
export function ProfileOverviewPage() {
  const navigate = useNavigate();
  const { summary, isLoading } = useAccountContext();

  const recent = useQuery({ queryKey: ['purchases', 'recent'], queryFn: () => api.purchases({}) });
  const orders = (recent.data?.results ?? []).slice(0, 2);

  const percent = summary?.completeness ?? 0;
  const pending = isLoading || !summary;

  return (
    <section className="account-main">
      <AccountHead
        title="My profile"
        description="A quiet place to manage your details, activity and delivery preferences."
        action={
          <button className="btn btn-primary" type="button" onClick={() => navigate('/account/details')}>
            <Pencil size={16} strokeWidth={1.8} aria-hidden="true" /> Edit profile
          </button>
        }
      />

      <div className="overview-grid">
        <article className="overview-card overview-card-wide">
          <div className="overview-card-head">
            <div>
              <span className="card-kicker">PROFILE COMPLETENESS</span>
              <h2>{pending ? 'Checking your profile' : completenessTitle(percent)}</h2>
            </div>
            {pending ? null : <strong>{percent}%</strong>}
          </div>
          <div className="progress-track">
            <span style={{ width: `${pending ? 0 : percent}%` }} />
          </div>
          <p>{pending ? 'Loading your profile details…' : completenessHint(summary.missing)}</p>
          <Link className="text-action" to="/account/details">
            Complete profile <ArrowUpRight size={14} strokeWidth={1.8} aria-hidden="true" />
          </Link>
        </article>

        <article className="overview-card">
          <span className="card-kicker">THIS MONTH</span>
          <strong className="overview-number">{pending ? '—' : summary.sold_this_month}</strong>
          <p>items given a second story</p>
          <Link className="text-action" to="/account/sold">
            View sold items <ArrowUpRight size={14} strokeWidth={1.8} aria-hidden="true" />
          </Link>
        </article>

        <article className="overview-card">
          <span className="card-kicker">SAVED FOR LATER</span>
          <strong className="overview-number">{pending ? '—' : summary.saved}</strong>
          <p>finds waiting in your saved list</p>
          <Link className="text-action" to="/account/saved">
            Open saved items <ArrowUpRight size={14} strokeWidth={1.8} aria-hidden="true" />
          </Link>
        </article>
      </div>

      <div className="recent-section">
        <div className="recent-head">
          <h2>Recent orders</h2>
          <Link className="text-action" to="/account/purchased">
            View all <ArrowRight size={14} strokeWidth={1.8} aria-hidden="true" />
          </Link>
        </div>
        {orders.length ? (
          orders.map((order) => <OrderCard key={orderId(order)} order={order} role="buyer" />)
        ) : (
          <p className="thread-empty">No orders yet. Anything you buy will show up here.</p>
        )}
      </div>
    </section>
  );
}
