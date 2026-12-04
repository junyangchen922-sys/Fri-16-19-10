import { Navigate, Route, Routes } from 'react-router-dom';
import { ManagementPage } from './features/management/ManagementPage';
import { AppShell } from './components/AppShell';
import { AccountLayout } from './features/account/AccountLayout';
import { AccountSecurityPage } from './features/account/AccountSecurityPage';
import { AddressesPage } from './features/account/AddressesPage';
import { ForSalePage } from './features/account/ForSalePage';
import { PersonalDetailsPage } from './features/account/PersonalDetailsPage';
import { ProfileOverviewPage } from './features/account/ProfileOverviewPage';
import { PurchasedPage } from './features/account/PurchasedPage';
import { SavedItemsPage } from './features/account/SavedItemsPage';
import { SoldPage } from './features/account/SoldPage';
import { LoginPage } from './features/auth/LoginPage';
import { RegisterPage } from './features/auth/RegisterPage';
import { ListingDetailPage } from './features/listings/ListingDetailPage';
import { ListingFormPage } from './features/listings/ListingFormPage';
import { MarketplacePage } from './features/listings/MarketplacePage';

/**
 * Route table for the application.
 *
 * Authentication screens stand on their own, every other screen renders inside
 * `AppShell`, which supplies the prototype chrome and refuses anonymous
 * visitors. Unknown paths fall back to the marketplace so a stale bookmark
 * never lands on a blank page.
 */
export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route element={<AppShell />}>
        <Route path="/management" element={<ManagementPage />} />
        <Route path="/marketplace" element={<MarketplacePage />} />
        <Route path="/listings/new" element={<ListingFormPage />} />
        <Route path="/listings/:listingId" element={<ListingDetailPage />} />
        <Route path="/listings/:listingId/edit" element={<ListingFormPage />} />
        <Route path="/account" element={<AccountLayout />}>
          <Route index element={<ProfileOverviewPage />} />
          <Route path="for-sale" element={<ForSalePage />} />
          <Route path="sold" element={<SoldPage />} />
          <Route path="purchased" element={<PurchasedPage />} />
          <Route path="saved" element={<SavedItemsPage />} />
          <Route path="details" element={<PersonalDetailsPage />} />
          <Route path="security" element={<AccountSecurityPage />} />
          <Route path="addresses" element={<AddressesPage />} />
          {/* The account centre used to open on the seller's own listings, so
              the old address is kept as a redirect for stale bookmarks. */}
          <Route path="listings" element={<Navigate to="/account/for-sale" replace />} />
        </Route>
      </Route>
      <Route path="/" element={<Navigate to="/marketplace" replace />} />
      <Route path="*" element={<Navigate to="/marketplace" replace />} />
    </Routes>
  );
}
