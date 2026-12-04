import { useInfiniteQuery } from '@tanstack/react-query';
import { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, idFor } from '../../api';
import { ListingCard } from '../../components/ListingCard';
import { EmptyState, ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useFavouriteToggle } from '../favourites/useFavourite';
import { AccountHead } from './AccountLayout';

/**
 * Listings the member has saved. Each card carries an explicit remove control
 * so the list can be cleared without opening the listing first.
 */
export function SavedItemsPage() {
  const navigate = useNavigate();
  const toggle = useFavouriteToggle();

  const favourites = useInfiniteQuery({
    queryKey: ['favourites'],
    queryFn: ({ pageParam }) => api.favourites(pageParam),
    initialPageParam: 1,
    retry: false,
    getNextPageParam: (lastPage, allPages) => (lastPage.next ? allPages.length + 1 : undefined)
  });

  const items = useMemo(() => favourites.data?.pages.flatMap((page) => page.results) ?? [], [favourites.data]);
  const total = favourites.data?.pages[0]?.count ?? 0;

  return (
    <section className="account-main">
      <AccountHead
        title="Saved items"
        description="Keep the pieces you are not ready to miss."
        action={
          <button className="btn btn-outline" type="button" onClick={() => navigate('/marketplace')}>
            Back to explore
          </button>
        }
      />

      <div className="saved-toolbar">
        <span>
          {favourites.data ? `${total} saved item${total === 1 ? '' : 's'}` : 'Saved items'}
        </span>
      </div>

      {favourites.isLoading ? <LoadingBlock label="Loading saved items…" /> : null}
      {favourites.isError && !favourites.isFetchNextPageError ? (
        <div>
          <ErrorBlock label="Unable to load saved items. Please try again." />
          <button className="btn btn-outline" type="button"
            disabled={favourites.isFetching || favourites.isPaused} onClick={() => favourites.refetch()}>
            {favourites.isFetching ? 'Retrying…' : 'Retry saved items'}
          </button>
        </div>
      ) : null}
      {favourites.isSuccess && !items.length ? (
        <EmptyState
          title="No available favourite listings."
          hint="Save a listing from the marketplace and it will wait for you here."
          action={
            <button className="btn btn-primary" type="button" onClick={() => navigate('/marketplace')}>
              Explore listings
            </button>
          }
        />
      ) : null}

      {items.length ? (
        <div className="product-grid">
          {items.map((listing) => {
            const id = idFor(listing);
            return (
              <ListingCard
                key={id}
                listing={listing}
                showFavourite={false}
                actions={
                  <button
                    className="btn btn-outline"
                    type="button"
                    disabled={toggle.isPending}
                    onClick={() => toggle.mutate({ id, saved: true })}
                  >
                    Remove
                  </button>
                }
              />
            );
          })}
        </div>
      ) : null}

      {favourites.isFetchNextPageError ? (
        <ErrorBlock label="Unable to load more saved items. Your loaded items are still available." />
      ) : null}
      {favourites.hasNextPage ? (
        <div className="load-more">
          <button className="btn btn-outline" type="button" disabled={favourites.isFetching || favourites.isPaused} onClick={() => favourites.fetchNextPage()}>
            {favourites.isFetchingNextPage ? 'Loading…' : favourites.isFetchNextPageError ? 'Retry loading more' : 'Load more'}
          </button>
        </div>
      ) : null}
    </section>
  );
}
