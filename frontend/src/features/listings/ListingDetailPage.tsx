import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Heart, HeartOff, Pencil, ShoppingBag, Star, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { api, categoryName, mediaUrl, memberAvatar, sellerName, sellerRating, sellerReviewCount, userId, type Listing, type ApiError } from '../../api';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { avatarFor, conditionLabel, fallbackImage, formatDate, formatPrice, listingStatusLabel, PLACEHOLDER_IMAGE } from '../../lib/format';
import { useSession } from '../auth/session';
import { CommentThread } from '../comments/CommentThread';
import { useFavouriteToggle } from '../favourites/useFavourite';
import { CheckoutDialog } from '../orders/CheckoutDialog';

/** Primary image first, then the seller's declared order. */
function galleryFor(listing: Listing): string[] {
  const urls = (listing.images ?? [])
    .slice()
    .sort((left, right) => {
      if (left.is_primary !== right.is_primary) return left.is_primary ? -1 : 1;
      return (left.display_order ?? 0) - (right.display_order ?? 0);
    })
    .map((image) => mediaUrl(image.url || image.image_url || ''))
    .filter(Boolean);
  if (!urls.length && listing.image_url) urls.push(mediaUrl(listing.image_url));
  return urls;
}

/** Identifier of the member who owns the listing, when the API nests one. */
function sellerIdOf(listing: Listing): string {
  if (listing.seller && typeof listing.seller === 'object') return userId(listing.seller);
  return listing.seller_id ? String(listing.seller_id) : '';
}

export function ListingDetailPage() {
  const { listingId = '' } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const marketplaceFrom = location.state?.marketplaceFrom;
  const exploreUrl = typeof marketplaceFrom === 'string'
    && (marketplaceFrom === '/marketplace' || marketplaceFrom.startsWith('/marketplace?'))
    ? marketplaceFrom : '/marketplace';
  const queryClient = useQueryClient();
  const toast = useToast();
  const { user } = useSession();
  const toggle = useFavouriteToggle();
  const [active, setActive] = useState(0);
  const [confirming, setConfirming] = useState(false);
  const [buying, setBuying] = useState(false);

  const listing = useQuery({
    queryKey: ['listing', listingId],
    queryFn: () => api.listing(listingId),
    enabled: Boolean(listingId),
    // Let the user retry explicitly; missing or forbidden items will not
    // become available by repeating the same request automatically.
    retry: false
  });

  const remove = useMutation({
    mutationFn: () => api.deleteListing(listingId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['listings'] });
      queryClient.invalidateQueries({ queryKey: ['my-listings'] });
      queryClient.invalidateQueries({ queryKey: ['favourites'] });
      toast('Listing deleted');
      navigate('/account/for-sale', { replace: true });
    },
    onError: () => {
      setConfirming(false);
      toast('Unable to delete this listing. Please try again.');
    }
  });

  if (listing.isLoading) {
    return (
      <main className="page-wrap detail-page">
        <LoadingBlock label="Loading listing…" />
      </main>
    );
  }

  if (listing.isError || !listing.data) {
    const status = (listing.error as ApiError | null)?.status;
    const unavailable = status === 404 || status === 410;
    const signInRequired = status === 401;
    const forbidden = status === 403;
    const canRetry = !unavailable && !signInRequired && !forbidden;
    const message = unavailable ? 'This listing is unavailable'
      : signInRequired ? 'Please sign in again to view this listing.'
      : forbidden ? 'You do not have permission to view this listing.'
      : status === undefined ? 'Unable to connect. Check your connection and try again.'
      : 'Unable to load this listing. Please try again.';
    const retrying = listing.isFetching || listing.fetchStatus === 'paused';
    return (
      <main className="page-wrap detail-page">
        <Link className="back-link" to={exploreUrl}>
          <ArrowLeft size={14} strokeWidth={1.8} aria-hidden="true" /> Back to explore
        </Link>
        <ErrorBlock label={message} />
        {canRetry ? (
          <button className="btn btn-primary" type="button" disabled={retrying} onClick={() => listing.refetch()}>
            {retrying ? 'Retrying…' : 'Retry loading listing'}
          </button>
        ) : null}
        {signInRequired ? (
          <Link className="btn btn-primary" to="/login" state={{ from: `/listings/${listingId}` }}>Sign in</Link>
        ) : null}
      </main>
    );
  }

  const item = listing.data;
  const gallery = galleryFor(item);
  const cover = gallery[active] || gallery[0] || PLACEHOLDER_IMAGE;
  const saved = Boolean(item.is_favourite ?? item.favorited);
  const owner = Boolean(user) && sellerIdOf(item) === userId(user);
  const rating = sellerRating(item);
  const reviews = sellerReviewCount(item);
  const status = item.status ?? 'active';
  const forSale = status === 'active' && !item.moderation_hidden;

  return (
    <main className="page-wrap detail-page">
      <Link className="back-link" to={exploreUrl}>
        <ArrowLeft size={14} strokeWidth={1.8} aria-hidden="true" /> Back to explore
      </Link>

      <div className="detail-grid">
        <section>
          <div className="gallery-card">
            <div className="gallery-main">
              <img src={cover} alt={item.title} onError={fallbackImage} />
            </div>
            {gallery.length > 1 ? (
              <div className="gallery-thumbs">
                {gallery.map((image, index) => (
                  <button
                    key={image}
                    type="button"
                    className={index === active ? 'thumb active' : 'thumb'}
                    aria-label={`Show image ${index + 1}`}
                    onClick={() => setActive(index)}
                  >
                    <img src={image} alt="" onError={fallbackImage} />
                  </button>
                ))}
              </div>
            ) : null}
          </div>

          <div className="seller-card">
            <img className="avatar" src={memberAvatar(item.seller) || avatarFor(sellerName(item))} alt="" onError={fallbackImage} />
            <div className="seller-main">
              <div className="seller-name">{sellerName(item)}</div>
              <div className="seller-info">
                {categoryName(item)} · Listed {formatDate(item.created_at)}
              </div>
              <div className="seller-info">
                {rating === null ? (
                  'No reviews yet'
                ) : (
                  <>
                    <Star size={13} strokeWidth={1.8} aria-hidden="true" /> {rating.toFixed(1)} · {reviews} review{reviews === 1 ? '' : 's'}
                  </>
                )}
              </div>
            </div>
          </div>
        </section>

        <section>
          <div className="detail-info">
            <div className="tag-row">
              <span className="pill hot">{categoryName(item)}</span>
              <span className="pill">{conditionLabel(item.item_condition)}</span>
            </div>
            <h1 className="detail-title">{item.title}</h1>
            {item.moderation_hidden ? <p className="form-alert" role="status">Removed by moderation: {item.moderation_reason}. Editing does not restore this listing.</p> : null}
            <p className="detail-desc">{item.description}</p>
            <div className="detail-price">
              <strong>{formatPrice(item.price)}</strong>
            </div>
            <div className="detail-facts">
              <div className="fact">
                <b>Category</b>
                <span>{categoryName(item)}</span>
              </div>
              <div className="fact">
                <b>Condition</b>
                <span>{conditionLabel(item.item_condition)}</span>
              </div>
              <div className="fact">
                <b>Posted</b>
                <span>{formatDate(item.created_at)}</span>
              </div>
            </div>

            <div className="detail-actions">
              {owner ? (
                <>
                  <button className="btn btn-outline" type="button" onClick={() => navigate(`/listings/${listingId}/edit`)}>
                    <Pencil size={16} strokeWidth={1.8} aria-hidden="true" /> Edit listing
                  </button>
                  <button className="btn btn-primary" type="button" onClick={() => setConfirming(true)}>
                    <Trash2 size={16} strokeWidth={1.8} aria-hidden="true" /> Delete listing
                  </button>
                </>
              ) : (
                <>
                  <button
                    className="btn btn-outline"
                    type="button"
                    aria-pressed={saved}
                    disabled={toggle.isPending}
                    onClick={() => toggle.mutate({ id: listingId, saved })}
                  >
                    {saved ? (
                      <HeartOff size={16} strokeWidth={1.8} aria-hidden="true" />
                    ) : (
                      <Heart size={16} strokeWidth={1.8} aria-hidden="true" />
                    )}{' '}
                    {saved ? 'Saved' : 'Save'}
                  </button>
                  <button className="btn btn-primary" type="button" disabled={!forSale} onClick={() => setBuying(true)}>
                    <ShoppingBag size={16} strokeWidth={1.8} aria-hidden="true" />{' '}
                    {forSale ? 'Buy now' : `${listingStatusLabel(status)} — unavailable`}
                  </button>
                </>
              )}
            </div>
          </div>
        </section>
      </div>

      {!item.moderation_hidden ? <CommentThread listingId={listingId} /> : null}

      {buying ? <CheckoutDialog listing={item} listingId={listingId} onCancel={() => setBuying(false)} /> : null}

      {confirming ? (
        <ConfirmDialog
          title="Delete this listing?"
          message="The listing and its questions will be removed for everyone. This cannot be undone."
          confirmLabel="Delete listing"
          busy={remove.isPending}
          onConfirm={() => remove.mutate()}
          onCancel={() => setConfirming(false)}
        />
      ) : null}
    </main>
  );
}
