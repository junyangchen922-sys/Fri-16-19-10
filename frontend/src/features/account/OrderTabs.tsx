import { SlidersHorizontal } from 'lucide-react';
import { useSearchParams } from 'react-router-dom';

/**
 * One tab of an order list. `status` is what the backend `?status=` filter
 * receives; the `All` tab leaves it out.
 */
export type OrderTab = { slug: string; label: string; status?: string };

/**
 * Keeps the selected tab in the query string so a reload and the browser back
 * button both land on the same list. An unknown slug falls back to the first
 * tab rather than showing an empty list for a filter that does not exist.
 */
export function useOrderTab(tabs: OrderTab[]): { tab: OrderTab; select: (slug: string) => void } {
  const [params, setParams] = useSearchParams();
  const requested = params.get('tab') || '';
  const tab = tabs.find((candidate) => candidate.slug === requested) ?? tabs[0];

  const select = (slug: string) => {
    const next = new URLSearchParams(params);
    if (slug === tabs[0].slug) next.delete('tab');
    else next.set('tab', slug);
    setParams(next, { replace: true });
  };

  return { tab, select };
}

/** The prototype's `.order-tabs` row. */
export function OrderTabs({ tabs, active, onSelect }: { tabs: OrderTab[]; active: string; onSelect: (slug: string) => void }) {
  return (
    <div className="order-tabs" role="tablist">
      {tabs.map((tab) => (
        <button
          key={tab.slug}
          type="button"
          role="tab"
          aria-selected={tab.slug === active}
          className={tab.slug === active ? 'order-tab active' : 'order-tab'}
          onClick={() => onSelect(tab.slug)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

/** The count line under the tabs, matching the prototype's `.order-summary`. */
export function OrderSummaryRow({ count, label = 'order' }: { count: number; label?: string }) {
  return (
    <div className="order-summary">
      <span>
        {count} {label}
        {count === 1 ? '' : 's'} shown
      </span>
      <span className="summary-filter">
        <SlidersHorizontal size={14} strokeWidth={1.8} aria-hidden="true" /> Newest first
      </span>
    </div>
  );
}
