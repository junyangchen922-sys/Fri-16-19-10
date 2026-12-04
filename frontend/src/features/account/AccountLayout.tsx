import { useQuery } from '@tanstack/react-query';
import { Heart, IdCard, MapPin, PackageCheck, ShieldCheck, ShoppingBag, Tag, UserRound } from 'lucide-react';
import type { ReactNode } from 'react';
import { NavLink, Outlet, useOutletContext } from 'react-router-dom';
import { api, avatarSource, userLabel, type AccountSummary } from '../../api';
import { avatarFor, fallbackImage } from '../../lib/format';
import { useSession } from '../auth/session';

/** Cache key for the sidebar counters, shared by the header popover. */
export const SUMMARY_KEY = ['account-summary'] as const;

/** Heading block shared by the account panels, matching the prototype layout. */
export function AccountHead({ title, description, action }: { title: string; description: string; action?: ReactNode }) {
  return (
    <div className="account-main-head">
      <div>
        <div className="eyebrow">ACCOUNT CENTER</div>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action}
    </div>
  );
}

/** What the layout hands to its children so they need no request of their own. */
export type AccountContext = { summary: AccountSummary | null; isLoading: boolean };

/**
 * Reads the shared summary. The panels are also mounted on their own in tests
 * and the context is absent then, so a missing provider resolves to "no counts
 * yet" instead of throwing.
 */
export function useAccountContext(): AccountContext {
  return useOutletContext<AccountContext>() ?? { summary: null, isLoading: false };
}

/** Sidebar counter. Nothing is printed until the summary lands, because a `0`
 * that later turns into `36` reads as a wrong answer rather than a pending one. */
function Badge({ value, loading }: { value: number | undefined; loading: boolean }) {
  if (loading || value === undefined) return null;
  return <b>{value}</b>;
}

const navClass = ({ isActive }: { isActive: boolean }) => (isActive ? 'account-nav-item active' : 'account-nav-item');

/**
 * Account centre chrome: the prototype's eight destinations in their three
 * groups, with the counters coming from one `GET /me/summary` request that
 * every child panel reuses through the outlet context.
 */
export function AccountLayout() {
  const { user } = useSession();
  const summary = useQuery({ queryKey: SUMMARY_KEY, queryFn: api.summary, staleTime: 30_000 });
  const name = userLabel(user);
  const counts = summary.data;
  const loading = summary.isLoading;
  // A display name is editable in Personal details. Seed the generated fallback
  // with the stable username so saving contact changes cannot swap its face.
  const avatar = avatarSource(user) || avatarFor(user?.username, 180);

  return (
    <main className="page-wrap account-page">
      <div className="account-layout">
        <aside className="account-sidebar">
          <div className="account-user">
            <img className="account-avatar" src={avatar} alt="" onError={fallbackImage} />
            <div>
              <strong>{name}</strong>
              <span>{user?.email || 'Member'}</span>
            </div>
          </div>
          <nav className="account-nav">
            <NavLink className={navClass} to="/account" end>
              <UserRound size={18} strokeWidth={1.8} aria-hidden="true" />
              <span>My profile</span>
            </NavLink>

            <div className="account-nav-section">
              <div className="account-nav-label">Activity</div>
              <NavLink className={navClass} to="/account/for-sale">
                <Tag size={18} strokeWidth={1.8} aria-hidden="true" />
                <span>For sale</span>
                <Badge value={counts?.for_sale} loading={loading} />
              </NavLink>
              <NavLink className={navClass} to="/account/sold">
                <PackageCheck size={18} strokeWidth={1.8} aria-hidden="true" />
                <span>Sold</span>
                <Badge value={counts?.sold} loading={loading} />
              </NavLink>
              <NavLink className={navClass} to="/account/purchased">
                <ShoppingBag size={18} strokeWidth={1.8} aria-hidden="true" />
                <span>Purchased</span>
                <Badge value={counts?.purchased} loading={loading} />
              </NavLink>
            </div>

            <NavLink className={navClass} to="/account/saved">
              <Heart size={18} strokeWidth={1.8} aria-hidden="true" />
              <span>Saved items</span>
              <Badge value={counts?.saved} loading={loading} />
            </NavLink>

            <div className="account-nav-section">
              <div className="account-nav-label">Account settings</div>
              <NavLink className={navClass} to="/account/details">
                <IdCard size={18} strokeWidth={1.8} aria-hidden="true" />
                <span>Personal details</span>
              </NavLink>
              <NavLink className={navClass} to="/account/security">
                <ShieldCheck size={18} strokeWidth={1.8} aria-hidden="true" />
                <span>Account &amp; security</span>
              </NavLink>
              <NavLink className={navClass} to="/account/addresses">
                <MapPin size={18} strokeWidth={1.8} aria-hidden="true" />
                <span>Addresses</span>
              </NavLink>
            </div>
          </nav>
        </aside>
        <Outlet context={{ summary: counts ?? null, isLoading: loading } satisfies AccountContext} />
      </div>
    </main>
  );
}
