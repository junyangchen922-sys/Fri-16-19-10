import { api } from '../../api';
import { OrderListPanel } from './OrderListPanel';
import type { OrderTab } from './OrderTabs';

const TABS: OrderTab[] = [
  { slug: 'all', label: 'All' },
  { slug: 'completed', label: 'Completed', status: 'completed' },
  { slug: 'refund-requests', label: 'Refund requested', status: 'refund_requested' },
  { slug: 'refunded', label: 'Refunded', status: 'refunded' }
];

/** Orders against the member's own listings, with the seller's transitions. */
export function SoldPage() {
  return (
    <OrderListPanel
      title="Sold orders"
      description="Keep track of every item that found a new home."
      tabs={TABS}
      role="seller"
      cacheKey="sales"
      load={api.sales}
    />
  );
}
