import { useInfiniteQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { api, orderId, orderListing, type Order, type OrderAction, type Page, type StatusQuery } from '../../api';
import { EmptyState, ErrorBlock, LoadingBlock } from '../../components/StateBlock';
import { useToast } from '../../components/ToastProvider';
import { AccountHead, SUMMARY_KEY } from './AccountLayout';
import { OrderCard, type OrderRole } from './OrderCard';
import { OrderSummaryRow, OrderTabs, useOrderTab, type OrderTab } from './OrderTabs';
import { ReviewDialog } from './ReviewDialog';

/** Confirmation copy for each transition, shown once the request succeeds. */
const DONE: Record<OrderAction, string> = {
  pay: 'Payment recorded',
  ship: 'Marked as shipped',
  confirm: 'Delivery confirmed',
  cancel: 'Order cancelled',
  refund: 'Refund requested',
  approve_refund: 'Refund approved'
};

/**
 * Shared body of the Purchased and Sold screens: the tab row, the paginated
 * list and the transition buttons each card offers. Both screens read the same
 * order shape, so only the collection, the tabs and the copy differ.
 */
export function OrderListPanel({
  title,
  description,
  tabs,
  role,
  cacheKey,
  load
}: {
  title: string;
  description: string;
  tabs: OrderTab[];
  role: OrderRole;
  cacheKey: string;
  load: (query: StatusQuery) => Promise<Page<Order>>;
}) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const { tab, select } = useOrderTab(tabs);
  const [reviewing, setReviewing] = useState<Order | null>(null);
  const [reviewError, setReviewError] = useState('');

  const orders = useInfiniteQuery({
    queryKey: [cacheKey, tab.status ?? 'all'],
    queryFn: ({ pageParam }) => load({ status: tab.status, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (lastPage, allPages) => (lastPage.next ? allPages.length + 1 : undefined)
  });

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: [cacheKey] });
    queryClient.invalidateQueries({ queryKey: SUMMARY_KEY });
    queryClient.invalidateQueries({ queryKey: ['listings'] });
    queryClient.invalidateQueries({ queryKey: ['my-listings'] });
  };

  const transition = useMutation({
    mutationFn: ({ id, action }: { id: string; action: OrderAction }) => api.transitionOrder(id, action),
    onSuccess: (_result, variables) => {
      refresh();
      toast(DONE[variables.action]);
    },
    onError: (error: Error & { status?: number }) =>
      toast(error.status === 409 ? error.message || 'This order has already moved on.' : 'Unable to update this order. Please try again.')
  });

  const review = useMutation({
    mutationFn: ({ id, rating, comment }: { id: string; rating: number; comment: string }) => api.reviewOrder(id, rating, comment),
    onSuccess: () => {
      setReviewing(null);
      setReviewError('');
      refresh();
      toast('Review posted');
    },
    onError: (error: Error) => setReviewError(error.message || 'Unable to post this review. Please try again.')
  });

  const items = useMemo(() => orders.data?.pages.flatMap((page) => page.results) ?? [], [orders.data]);
  const total = orders.data?.pages[0]?.count ?? items.length;

  return (
    <section className="account-main">
      <AccountHead title={title} description={description} />

      <OrderTabs tabs={tabs} active={tab.slug} onSelect={select} />
      <OrderSummaryRow count={total} />

      {orders.isLoading ? <LoadingBlock label="Loading orders…" /> : null}
      {orders.isError ? <ErrorBlock label="Unable to load orders. Please try again." /> : null}
      {orders.isSuccess && !items.length ? (
        <EmptyState title="Nothing here yet" hint="New activity will appear here when it is ready." />
      ) : null}

      {items.length ? (
        <div className="order-list">
          {items.map((order) => (
            <OrderCard
              key={orderId(order)}
              order={order}
              role={role}
              busy={transition.isPending}
              onAction={(action, target) => {
                if (action === 'review') {
                  setReviewError('');
                  setReviewing(target);
                  return;
                }
                transition.mutate({ id: orderId(target), action });
              }}
            />
          ))}
        </div>
      ) : null}

      {orders.hasNextPage ? (
        <div className="load-more">
          <button className="btn btn-outline" type="button" disabled={orders.isFetchingNextPage} onClick={() => orders.fetchNextPage()}>
            {orders.isFetchingNextPage ? 'Loading…' : 'Load more'}
          </button>
        </div>
      ) : null}

      {reviewing ? (
        <ReviewDialog
          title={orderListing(reviewing)?.title || 'this order'}
          busy={review.isPending}
          error={reviewError}
          onSubmit={(rating, comment) => review.mutate({ id: orderId(reviewing), rating, comment })}
          onCancel={() => {
            setReviewing(null);
            setReviewError('');
          }}
        />
      ) : null}
    </section>
  );
}
