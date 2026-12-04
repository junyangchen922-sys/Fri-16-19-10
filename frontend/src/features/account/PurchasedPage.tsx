import { api } from '../../api';
import { OrderListPanel } from './OrderListPanel';
import type { OrderTab } from './OrderTabs';

/** Tabs from the prototype, each mapped to the backend `?status=` filter. */
const TABS: OrderTab[] = [
  { slug: 'all', label: 'All' },
  { slug: 'to-pay', label: 'To pay', status: 'to_pay' },
  { slug: 'to-ship', label: 'To ship', status: 'to_ship' },
  { slug: 'to-receive', label: 'To receive', status: 'to_receive' },
  { slug: 'to-review', label: 'To review', status: 'to_review' },
  { slug: 'refund-requests', label: 'Refund requested', status: 'refund_requested' },
  { slug: 'refunds', label: 'Refunded', status: 'refunded' }
];

/** Orders the signed-in member has placed, with the buyer's transitions. */
export function PurchasedPage() {
  return (
    <OrderListPanel
      title="Purchased orders"
      description="Track purchases, delivery and after-sales support."
      tabs={TABS}
      role="buyer"
      cacheKey="purchases"
      load={api.purchases}
    />
  );
}
