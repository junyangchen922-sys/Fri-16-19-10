import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { api, type ApiError } from '../../api';
import { useToast } from '../../components/ToastProvider';

/** Cache key for the signed-in member; cleared on sign-out. */
export const SESSION_KEY = ['session'] as const;

/**
 * Reads the current session. The API answers 401 when no session cookie is
 * present, which react-query surfaces as an error, so an absent user simply
 * means "not signed in" and must not be retried. Any failure is treated the
 * same way on first load. A later 401 also hides any previously cached user,
 * so a revoked session cannot keep the signed-in shell visible.
 */
export function useSession() {
  const query = useQuery({ queryKey: SESSION_KEY, queryFn: api.me, retry: false, staleTime: 30_000 });
  const failureStatus = (query.error as ApiError | null)?.status;
  return {
    user: query.isError && (failureStatus === 401 || failureStatus === 403) ? null : query.data ?? null,
    isLoading: query.isLoading,
    isResolved: query.isFetched
  };
}

/** Ends the session, drops every cached response and returns to sign-in. */
export function useSignOut() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  return useMutation({
    mutationFn: api.logout,
    onSuccess: () => {
      queryClient.clear();
      navigate('/login', { replace: true });
    },
    onError: (failure: ApiError) => {
      if (failure.status === 401) {
        queryClient.clear();
        navigate('/login', { replace: true });
        return;
      }
      toast(`Unable to sign out. ${failure.message || 'Please try again.'}`);
    }
  });
}
