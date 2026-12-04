import { useQuery } from '@tanstack/react-query';
import { ChevronRight, Compass, Heart, LogOut, PackageCheck, PlusCircle, Repeat2, Search, ShoppingBag } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { api, avatarSource, categoryId, categoryLabel, userLabel } from '../api';
import { SUMMARY_KEY } from '../features/account/AccountLayout';
import { useSession, useSignOut } from '../features/auth/session';
import { avatarFor, fallbackImage } from '../lib/format';

/** Popover counter, left blank until the summary lands so no wrong number shows. */
function Count({ value }: { value: number | undefined }) {
  return <b>{value === undefined ? '' : value}</b>;
}

/**
 * Application header: brand, global search, primary navigation and the profile
 * popover. The popover opens on hover or keyboard focus through the prototype
 * stylesheet, so no open/closed state is tracked here.
 */
export function TopBar() {
  const navigate = useNavigate();
  const location = useLocation();
  const [params] = useSearchParams();
  const { user } = useSession();
  const signOut = useSignOut();

  const onExplore = location.pathname === '/marketplace';
  const activeQuery = onExplore ? params.get('q') || '' : '';
  const [term, setTerm] = useState(activeQuery);
  useEffect(() => setTerm(activeQuery), [activeQuery]);

  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: 300_000, enabled: Boolean(user) });
  /* The same summary the account centre reads, so the popover counters and the
     sidebar badges can never disagree and only one request pays for both. */
  const summary = useQuery({ queryKey: SUMMARY_KEY, queryFn: api.summary, staleTime: 30_000, enabled: Boolean(user) });

  const submitSearch = () => {
    const trimmed = term.trim();
    // Search within the current marketplace selection; other screens start fresh.
    const next = new URLSearchParams(onExplore ? params : undefined);
    if (trimmed) next.set('q', trimmed);
    else next.delete('q');
    const search = next.toString();
    navigate(search ? `/marketplace?${search}` : '/marketplace');
  };

  const name = userLabel(user);
  /* An uploaded photo when there is one, otherwise the generated placeholder. */
  const avatar = avatarSource(user);
  const counts = summary.data;

  return (
    <header className="topbar">
      <button className="brand" type="button" onClick={() => navigate('/marketplace')}>
        <span className="brand-mark">
          <Repeat2 size={19} strokeWidth={1.8} aria-hidden="true" />
        </span>
        <span>
          Second Story<small>SECONDHAND, BETTER</small>
        </span>
      </button>

      <div className="search-wrap">
        <Search size={17} strokeWidth={1.8} aria-hidden="true" />
        <input
          id="global-search"
          aria-label="Search listings"
          placeholder="Search for a great find"
          value={term}
          onChange={(event) => setTerm(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') submitSearch();
          }}
        />
        <button className="search-btn" type="button" onClick={submitSearch}>
          Search
        </button>
        <div className="quick-links">
          {(categories.data || []).slice(0, 5).map((category) => (
            <a
              key={categoryId(category)}
              href={`/marketplace?category=${categoryId(category)}`}
              onClick={(event) => {
                event.preventDefault();
                navigate(`/marketplace?category=${categoryId(category)}`);
              }}
            >
              {categoryLabel(category)}
            </a>
          ))}
        </div>
      </div>

      <nav className="top-actions">
        <button
          type="button"
          className={`top-link ${onExplore || location.pathname.startsWith('/listings/') ? 'active' : ''}`}
          onClick={() => navigate('/marketplace')}
        >
          <Compass size={16} strokeWidth={1.8} aria-hidden="true" />
          <span>Explore</span>
        </button>
        <button
          type="button"
          className={`top-link ${location.pathname === '/listings/new' ? 'active' : ''}`}
          onClick={() => navigate('/listings/new')}
        >
          <PlusCircle size={16} strokeWidth={1.8} aria-hidden="true" />
          <span>Sell</span>
        </button>

        <div className="profile-menu">
          <button className="user-menu" type="button" aria-haspopup="true" onClick={() => navigate('/account')}>
            <img className="avatar" src={avatar || avatarFor(user?.username, 120)} alt="" onError={fallbackImage} />
            <span>{name}</span>
          </button>
          <div className="profile-popover" role="dialog" aria-label="Profile quick menu">
            <div className="popover-profile">
              <img className="popover-avatar" src={avatar || avatarFor(user?.username, 180)} alt="" onError={fallbackImage} />
              <div>
                <strong>{name}</strong>
                <p>
                  <span>{user?.username ? `@${user.username}` : 'Member'}</span>
                  <i />
                  <span>{user?.profile?.location || 'Sydney'}</span>
                </p>
              </div>
            </div>
            <div className="popover-links">
              {user?.can_moderate ? (
                <button type="button" onClick={() => navigate('/management')}>
                  <PackageCheck size={17} aria-hidden="true" /><span>Management</span><ChevronRight size={16} aria-hidden="true" />
                </button>
              ) : null}
              <button type="button" onClick={() => navigate('/account/purchased')}>
                <ShoppingBag size={17} strokeWidth={1.8} aria-hidden="true" />
                <span>Purchased</span>
                <Count value={counts?.purchased} />
                <ChevronRight size={16} strokeWidth={1.8} aria-hidden="true" />
              </button>
              <button type="button" onClick={() => navigate('/account/sold')}>
                <PackageCheck size={17} strokeWidth={1.8} aria-hidden="true" />
                <span>Sold</span>
                <Count value={counts?.sold} />
                <ChevronRight size={16} strokeWidth={1.8} aria-hidden="true" />
              </button>
              <button type="button" onClick={() => navigate('/account/saved')}>
                <Heart size={17} strokeWidth={1.8} aria-hidden="true" />
                <span>Saved items</span>
                <Count value={counts?.saved} />
                <ChevronRight size={16} strokeWidth={1.8} aria-hidden="true" />
              </button>
            </div>
            <div className="popover-footer">
              <button type="button" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
                <LogOut size={17} strokeWidth={1.8} aria-hidden="true" />
                <span>Sign out</span>
              </button>
              <span className="card-kicker">{user?.email || ''}</span>
            </div>
          </div>
        </div>
      </nav>
    </header>
  );
}
