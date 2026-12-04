import { Heart, Home, PlusCircle, UserRound } from 'lucide-react';
import { useLocation, useNavigate } from 'react-router-dom';

/** Bottom navigation shown below 720px, mirroring the prototype's four tabs. */
export function MobileNav() {
  const navigate = useNavigate();
  const { pathname } = useLocation();

  return (
    <nav className="mobile-nav">
      <button type="button" className={pathname === '/marketplace' ? 'active' : ''} onClick={() => navigate('/marketplace')}>
        <Home size={19} strokeWidth={1.8} aria-hidden="true" />
        <span>Home</span>
      </button>
      <button type="button" className={pathname === '/account/saved' ? 'active' : ''} onClick={() => navigate('/account/saved')}>
        <Heart size={19} strokeWidth={1.8} aria-hidden="true" />
        <span>Saved</span>
      </button>
      <button type="button" className={pathname === '/listings/new' ? 'active' : ''} onClick={() => navigate('/listings/new')}>
        <PlusCircle size={22} strokeWidth={1.8} aria-hidden="true" />
        <span>Post</span>
      </button>
      <button type="button" className={pathname === '/account' ? 'active' : ''} onClick={() => navigate('/account')}>
        <UserRound size={19} strokeWidth={1.8} aria-hidden="true" />
        <span>Profile</span>
      </button>
    </nav>
  );
}
