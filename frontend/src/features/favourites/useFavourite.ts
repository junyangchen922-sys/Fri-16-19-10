import { useMutation, useQueryClient, type InfiniteData } from '@tanstack/react-query';
import { api, idFor, type Listing, type Page } from '../../api';
import { useToast } from '../../components/ToastProvider';
import { SUMMARY_KEY } from '../account/AccountLayout';

/**
 * Saves or unsaves a listing. Every list and counter that can show the heart
 * state is invalidated so the marketplace, detail view, saved items and
 * account sidebar stay in step.
 */
export function useFavouriteToggle() {
  const queryClient = useQueryClient();
  const toast = useToast();

  return useMutation({
    mutationFn: ({ id, saved }: { id: string; saved: boolean }) => (saved ? api.unfavourite(id) : api.favourite(id)),
    onSuccess: async (_result, variables) => {
      // Apply only confirmed writes, after cancelling older reads that could
      // overwrite them. A failed refresh must not undo a successful action.
      await Promise.all(['listings', 'listing', 'favourites'].map(key =>
        queryClient.cancelQueries({ queryKey: [key] })
      ));
      const update = (item: Listing) => idFor(item) === variables.id
        ? { ...item, is_favourite: !variables.saved, favorited: !variables.saved } : item;
      queryClient.setQueriesData<Listing>({ queryKey: ['listing'] }, old => old ? update(old) : old);
      queryClient.setQueriesData<InfiniteData<Page<Listing>>>({ queryKey: ['listings'] }, old => old ? {
        ...old, pages: old.pages.map(page => ({ ...page, results: page.results.map(update) }))
      } : old);
      if (variables.saved) {
        queryClient.setQueriesData<InfiniteData<Page<Listing>>>({ queryKey: ['favourites'] }, old => {
          if (!old) return old;
          const contained = old.pages.some(page => page.results.some(item => idFor(item) === variables.id));
          return { ...old, pages: old.pages.map(page => ({
            ...page,
            count: Math.max(0, page.count - (contained ? 1 : 0)),
            results: page.results.filter(item => idFor(item) !== variables.id)
          })) };
        });
      }
      queryClient.invalidateQueries({ queryKey: ['listings'] });
      queryClient.invalidateQueries({ queryKey: ['listing'] });
      queryClient.invalidateQueries({ queryKey: ['favourites'] });
      queryClient.invalidateQueries({ queryKey: SUMMARY_KEY });
      toast(variables.saved ? 'Removed from saved items' : 'Saved to your list');
    },
    onError: () => toast('Unable to update saved items. Please try again.')
  });
}
