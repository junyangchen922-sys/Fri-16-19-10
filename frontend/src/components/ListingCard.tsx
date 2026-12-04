import { Heart } from 'lucide-react';
import type { ReactNode } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { categoryName, idFor, imageFor, memberAvatar, sellerName, type Listing } from '../api';
import { useFavouriteToggle } from '../features/favourites/useFavourite';
import { avatarFor, conditionLabel, fallbackImage, formatPrice, PLACEHOLDER_IMAGE, relativeTime } from '../lib/format';

/**
 * Marketplace tile. The card itself is the link to the listing; the heart and
 * any owner actions stop propagation so they do not navigate away.
 */
export function ListingCard({
  listing,
  actions,
  showFavourite = true
}: {
  listing: Listing;
  actions?: ReactNode;
  showFavourite?: boolean;
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const toggle = useFavouriteToggle();
  const id = idFor(listing);
  const saved = Boolean(listing.is_favourite ?? listing.favorited);
  const open = () => navigate(`/listings/${id}`, {
    state: location.pathname === '/marketplace'
      ? { marketplaceFrom: location.pathname + location.search }
      : undefined
  });

  return (
    <article className="product-card">
      <div
        role="link"
        tabIndex={0}
        aria-label={listing.title}
        onClick={open}
        onKeyDown={(event) => {
          // Nested buttons handle their own keyboard activation.
          if (event.target !== event.currentTarget) return;
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            open();
          }
        }}
      >
        <div className="product-image-wrap">
          <img src={imageFor(listing) || PLACEHOLDER_IMAGE} alt={listing.title} loading="lazy" onError={fallbackImage} />
          <span className="image-tag">{categoryName(listing)}</span>
          {showFavourite ? (
            <button
              type="button"
              className={saved ? 'heart-btn saved' : 'heart-btn'}
              aria-label={saved ? 'Remove from saved items' : 'Save listing'}
              aria-pressed={saved}
              disabled={toggle.isPending}
              onClick={(event) => {
                event.stopPropagation();
                toggle.mutate({ id, saved });
              }}
            >
              <Heart size={15} strokeWidth={1.8} aria-hidden="true" />
            </button>
          ) : null}
        </div>
        <div className="product-body">
          <h3 className="product-title">{listing.title}</h3>
          {listing.moderation_hidden ? <p className="form-alert">Removed by moderation: {listing.moderation_reason}</p> : null}
          <div className="product-meta">
            <span>{conditionLabel(listing.item_condition)}</span>
            {listing.created_at ? <span>{relativeTime(listing.created_at)}</span> : null}
          </div>
          <div className="product-foot">
            <div>
              <span className="price">{formatPrice(listing.price)}</span>
            </div>
            <div className="seller-line">
              <img src={memberAvatar(listing.seller) || avatarFor(sellerName(listing), 80)} alt="" onError={fallbackImage} />
              <span>{sellerName(listing)}</span>
            </div>
          </div>
        </div>
      </div>
      {actions ? <div className="card-actions">{actions}</div> : null}
    </article>
  );
}
