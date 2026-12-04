import { Heart, Plus } from 'lucide-react';
import { Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useSession } from '../features/auth/session';
import { MobileNav } from './MobileNav';
import { TopBar } from './TopBar';

/** Desktop shortcuts pinned to the bottom-right corner. */
function FloatingTools() {
  const navigate = useNavigate();
  return (
    <div className="floating-tools">
      <button className="float-btn sell" type="button" title="Post an item" aria-label="Post an item" onClick={() => navigate('/listings/new')}>
        <Plus size={19} strokeWidth={1.8} aria-hidden="true" />
      </button>
      <button className="float-btn" type="button" title="Saved items" aria-label="Saved items" onClick={() => navigate('/account/saved')}>
        <Heart size={19} strokeWidth={1.8} aria-hidden="true" />
      </button>
    </div>
  );
}

/**
 * Layout for every signed-in screen. Browsing requires a session, so the shell
 * also guards its routes and sends anonymous visitors to sign-in while
 * remembering where they were heading.
 */
export function AppShell() {
  const { user, isLoading } = useSession();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="app-shell">
        <main className="page-wrap">
          <div className="state-block" role="status" aria-live="polite">
            Loading your session…
          </div>
        </main>
      </div>
    );
  }

  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;

  return (
    <div className="app-shell">
      <TopBar />
      <Outlet />
      <FloatingTools />
      <MobileNav />
    </div>
  );
}
