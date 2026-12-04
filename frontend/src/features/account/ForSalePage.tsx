import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { Plus } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, idFor } from '../../api';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { ListingCard } from '../../components/ListingCard';
import { EmptyState, ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { AccountHead, SUMMARY_KEY } from './AccountLayout';
import { OrderSummaryRow, OrderTabs, useOrderTab, type OrderTab } from './OrderTabs';

/**
 * Tabs from the prototype's `for-sale` panel. Each one maps to the listing
 * status the backend filters on, so the server returns the subset rather than
 * the screen hiding rows from a page it already paid to fetch.
 */
const TABS: OrderTab[] = [
  { slug: 'all', label: 'All' },
  { slug: 'active', label: 'Active', status: 'active' },
  { slug: 'reserved', label: 'Reserved', status: 'reserved' },
  { slug: 'drafts', label: 'Drafts', status: 'draft' }
];

/**
 * Listings the signed-in member has published, with the edit and delete
 * controls that used to live on `MyListingsPage`. A reserved or sold listing
 * still shows both controls: the backend decides what may change, and it
 * answers with a readable message when an edit is refused.
 */
export function ForSalePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();
  const { tab, select } = useOrderTab(TABS);
  const [pendingDelete, setPendingDelete] = useState('');

  const listings = useInfiniteQuery({
    queryKey: ['my-listings', tab.status ?? 'all'],
    queryFn: ({ pageParam }) => api.myListings(pageParam, tab.status ?? ''),
    initialPageParam: 1,
    getNextPageParam: (lastPage, allPages) => (lastPage.next ? allPages.length + 1 : undefined)
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.deleteListing(id),
    onSuccess: () => {
      setPendingDelete('');
      queryClient.invalidateQueries({ queryKey: ['my-listings'] });
      queryClient.invalidateQueries({ queryKey: ['listings'] });
      queryClient.invalidateQueries({ queryKey: SUMMARY_KEY });
      toast('Listing deleted');
    },
    onError: () => {
      setPendingDelete('');
      toast('Unable to delete this listing. Please try again.');
    }
  });

  const items = useMemo(() => listings.data?.pages.flatMap((page) => page.results) ?? [], [listings.data]);
  const total = listings.data?.pages[0]?.count ?? items.length;

  return (
    <section className="account-main">
      <AccountHead
        title="For sale"
        description="Everything you have published, newest first."
        action={
          <button className="btn btn-primary" type="button" onClick={() => navigate('/listings/new')}>
            <Plus size={16} strokeWidth={1.8} aria-hidden="true" /> Post an item
          </button>
        }
      />

      <OrderTabs tabs={TABS} active={tab.slug} onSelect={select} />
      <OrderSummaryRow count={total} label="listing" />

      {listings.isLoading ? <LoadingBlock label="Loading your listings…" /> : null}
      {listings.isError ? <ErrorBlock label="Unable to load your listings. Please try again." /> : null}
      {listings.isSuccess && !items.length ? (
        <EmptyState
          title="You have no published listings."
          hint="Post your first item and it will show up here."
          action={
            <button className="btn btn-primary" type="button" onClick={() => navigate('/listings/new')}>
              Post an item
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
                  <>
                    <button className="btn btn-outline" type="button" onClick={() => navigate(`/listings/${id}/edit`)}>
                      Edit
                    </button>
                    <button className="btn btn-outline" type="button" onClick={() => setPendingDelete(id)}>
                      Delete
                    </button>
                  </>
                }
              />
            );
          })}
        </div>
      ) : null}

      {listings.hasNextPage ? (
        <div className="load-more">
          <button className="btn btn-outline" type="button" disabled={listings.isFetchingNextPage} onClick={() => listings.fetchNextPage()}>
            {listings.isFetchingNextPage ? 'Loading…' : 'Load more'}
          </button>
        </div>
      ) : null}

      {pendingDelete ? (
        <ConfirmDialog
          title="Delete this listing?"
          message="The listing and its questions will be removed for everyone. This cannot be undone."
          confirmLabel="Delete listing"
          busy={remove.isPending}
          onConfirm={() => remove.mutate(pendingDelete)}
          onCancel={() => setPendingDelete('')}
        />
      ) : null}
    </section>
  );
}
