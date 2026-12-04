import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactElement, ReactNode } from 'react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { ToastProvider } from '../src/components/ToastProvider';

type Options = {
  /** Initial history entry, including any query string the screen reads. */
  route?: string;
  /** Route pattern to mount the screen under when it reads path params. */
  path?: string;
  /** History state, used by screens that read a notice handed over on redirect. */
  state?: unknown;
};

/**
 * Mounts an arbitrary router subtree with the application providers. Screen
 * tests use `renderScreen`; shell and navigation tests pass their own routes.
 */
export function renderTree(node: ReactNode, { route = '/', state }: Omit<Options, 'path'> = {}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } }
  });

  const [pathname, search] = route.split('?');
  const entry = { pathname, search: search ? `?${search}` : '', state };

  const view = render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[entry]}>
        <ToastProvider>{node}</ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );

  return { ...view, queryClient };
}

/** Prints the current location so navigation assertions can read it. */
export function LocationProbe() {
  const location = useLocation();
  return <span data-testid="location">{location.pathname + location.search}</span>;
}

/**
 * Mounts a screen with the same providers the real application supplies:
 * a throwaway query client with retries disabled, a memory router and the
 * toast surface every mutation writes to.
 */
export function renderScreen(element: ReactElement, { route = '/', path, state }: Options = {}) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, gcTime: 0 }, mutations: { retry: false } }
  });

  const [pathname, search] = route.split('?');
  const entry = { pathname, search: search ? `?${search}` : '', state };

  const view = render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter
        initialEntries={[entry]}

      >
        <ToastProvider>
          {path ? (
            <Routes>
              <Route path={path} element={element} />
              {/* Absorbs post-mutation redirects so they do not warn about unmatched routes. */}
              <Route path="*" element={<span data-testid="navigated-away" />} />
            </Routes>
          ) : (
            element
          )}
        </ToastProvider>
      </MemoryRouter>
    </QueryClientProvider>
  );

  return { ...view, queryClient };
}

/** Builds the paginated envelope every list endpoint returns. */
export function pageOf<T>(results: T[], next: string | null = null) {
  return { count: results.length, next, previous: null, results };
}

/** Empty first page, used to assert the report's empty-state copy. */
export function emptyPage<T>() {
  return pageOf<T>([]);
}

/** Rejection shaped like a failed request so error branches can be exercised. */
export function apiFailure(status: number, message = 'Request failed') {
  return Object.assign(new Error(message), { status, fields: {} });
}
