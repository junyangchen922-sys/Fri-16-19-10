import { useInfiniteQuery, useQuery } from '@tanstack/react-query';
import { Leaf, ShieldCheck, SlidersHorizontal, Sparkles, X } from 'lucide-react';
import { useMemo } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api, categoryId, categoryLabel, idFor } from '../../api';
import { CategoryIcon } from '../../components/CategoryIcon';
import { ListingCard } from '../../components/ListingCard';
import { ErrorBlock, LoadingBlock, SearchEmpty } from '../../components/StateBlock';

const TABS = [
  { id: 'all', label: 'All finds' },
  { id: 'latest', label: 'Latest drops' },
  { id: 'price', label: 'Low price' }
];

/**
 * Explore screen: hero, category rail and the paginated listing grid. Search
 * term, category filter and tab all live in the URL so a filtered view can be
 * shared or reloaded.
 */
export function MarketplacePage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const q = params.get('q') || '';
  const category = params.get('category') || '';
  const tab = params.get('tab') || 'all';
  const filtered = Boolean(q || category);
  const ordering = tab === 'price' ? 'price' : undefined;

  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories, staleTime: 300_000, retry: false });
  const listings = useInfiniteQuery({
    queryKey: ['listings', { q, category, ordering }],
    queryFn: ({ pageParam }) => api.listings({ q, category, ordering, page: pageParam }),
    initialPageParam: 1,
    retry: false,
    getNextPageParam: (lastPage, allPages) => (lastPage.next ? allPages.length + 1 : undefined)
  });

  const visible = useMemo(() => listings.data?.pages.flatMap((page) => page.results) ?? [], [listings.data]);
  const total = listings.data?.pages[0]?.count ?? 0;

  const update = (changes: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next);
  };

  return (
    <main className="page-wrap">
      <section className="home-intro">
        <div>
          <div className="eyebrow">TODAY'S SECONDHAND EDIT</div>
          <h1>
            Give your things
            <br />
            <span style={{ color: 'var(--accent)' }}>a second story.</span>
          </h1>
          <p>Good objects deserve a thoughtful next chapter.</p>
        </div>
        <div className="intro-note">
          <Leaf size={16} strokeWidth={1.8} aria-hidden="true" />
          {listings.data ? `${total} listing${total === 1 ? '' : 's'} looking for a new home` : 'Explore the marketplace'}
        </div>
      </section>

      <div className="home-layout">
        <aside className="category-rail">
          <p className="rail-title">BROWSE CATEGORIES</p>
          <button type="button" className={`category-item ${category ? '' : 'active'}`} onClick={() => update({ category: '' })}>
            <Sparkles size={16} strokeWidth={1.8} aria-hidden="true" />
            <span>Discover</span>
          </button>
          {categories.isLoading ? <LoadingBlock label="Loading categories…" /> : null}
          {categories.isError ? (
            <div>
              <ErrorBlock label="Unable to load categories. Please try again." />
              <button type="button" className="btn btn-outline" onClick={() => categories.refetch()}
                disabled={categories.isFetching || categories.isPaused}>
                {categories.isFetching ? 'Retrying…' : 'Retry categories'}
              </button>
            </div>
          ) : null}
          {(categories.data || []).map((item) => {
            const id = categoryId(item);
            const label = categoryLabel(item);
            return (
              <button
                key={id}
                type="button"
                className={`category-item ${category === id ? 'active' : ''}`}
                onClick={() => update({ category: id })}
              >
                <CategoryIcon name={label} />
                <span>{label}</span>
              </button>
            );
          })}
          <div className="rail-divider" />
          <div className="rail-foot">
            <ShieldCheck size={16} strokeWidth={1.8} aria-hidden="true" />
            Meet safely on campus and inspect before you buy
          </div>
        </aside>

        <section className="home-main">
          {q ? (
            <div className="search-summary">
              <div>
                <span className="card-kicker">SEARCH RESULTS</span>
                <strong>
                  {listings.data ? `${total} result${total === 1 ? '' : 's'} for “${q}”` : `Search for “${q}”`}
                </strong>
              </div>
              <button type="button" className="clear-search" onClick={() => update({ q: '' })}>
                <X size={14} strokeWidth={1.8} aria-hidden="true" /> Clear search
              </button>
            </div>
          ) : null}

          <div className="section-toolbar">
            <div className="tabs">
              {TABS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`tab ${tab === item.id ? 'active' : ''}`}
                  onClick={() => update({ tab: item.id === 'all' ? '' : item.id })}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <div className="sorter">
              <SlidersHorizontal size={14} strokeWidth={1.8} aria-hidden="true" /> Smart sort
            </div>
          </div>

          <div className="product-grid">
            {listings.isLoading ? <LoadingBlock label="Loading listings…" /> : null}
            {listings.isError && !listings.isFetchNextPageError ? (
              <div style={{ gridColumn: '1 / -1' }}>
                <ErrorBlock label="Unable to load listings. Please try again." />
                <button type="button" className="btn btn-outline" onClick={() => listings.refetch()}
                  disabled={listings.isFetching || listings.isPaused}>
                  {listings.isFetching ? 'Retrying…' : 'Retry listings'}
                </button>
              </div>
            ) : null}
            {!listings.isLoading && !listings.isError && visible.length === 0 ? (
              filtered ? (
                <SearchEmpty
                  title="No listings found."
                  hint="Try a broader keyword or browse every category."
                  action={
                    <button type="button" className="btn btn-outline" onClick={() => update({ q: '', category: '' })}>
                      Browse all listings
                    </button>
                  }
                />
              ) : (
                <SearchEmpty
                  title="No listings available."
                  hint="Be the first to give something a second story."
                  action={
                    <button type="button" className="btn btn-outline" onClick={() => navigate('/listings/new')}>
                      Post an item
                    </button>
                  }
                />
              )
            ) : null}
            {visible.map((listing) => (
              <ListingCard key={idFor(listing)} listing={listing} />
            ))}
          </div>

          {listings.isFetchNextPageError ? (
            <ErrorBlock label="Unable to load more listings. Your loaded listings are still available." />
          ) : null}
          {listings.hasNextPage ? (
            <div className="load-more">
              <button
                type="button"
                className="btn btn-outline"
                onClick={() => listings.fetchNextPage()}
                disabled={listings.isFetching || listings.isPaused}
              >
                {listings.isFetchingNextPage ? 'Loading…' : listings.isFetchNextPageError ? 'Retry loading more' : 'Load more listings'}
              </button>
            </div>
          ) : null}
        </section>
      </div>
    </main>
  );
}
