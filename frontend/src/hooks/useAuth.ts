import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";

export const AUTH_QUERY_KEY = ["auth", "me"] as const;

/**
 * Resolve the current session via `GET /api/auth/me`.
 *
 * - SSO mode (`FALLBACK_AUTH_ENABLED=false`): the proxy sets `X-Actor`, so
 *   `me` always returns an actor and `isAuthenticated` is always `true`.
 * - Fallback mode with no valid cookie: `me` returns `401`, which we treat as
 *   "not authenticated" (not a hard error) so the login page renders.
 */
export function useAuth() {
  const query = useQuery({
    queryKey: AUTH_QUERY_KEY,
    queryFn: () => api.me(),
    retry: false, // a 401 means "log in", not "retry"
    staleTime: 5 * 60_000,
  });

  return {
    actor: query.data?.actor ?? null,
    isAuthenticated: Boolean(query.data?.actor),
    isLoading: query.isLoading,
  };
}
