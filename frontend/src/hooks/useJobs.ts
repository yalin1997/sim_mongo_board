import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { BoardState } from "./useUrlState";

// Paginated job list OR search results depending on whether `q` is set.
export function useJobs(state: BoardState) {
  const isJsonMode = state.mode === "json" && state.jsonFilter.trim().length > 0;
  const searching = !isJsonMode && state.q.trim().length > 0;

  return useQuery({
    queryKey: ["jobs", state.mode, state.q, state.field, state.jsonFilter, state.page, state.pageSize],
    queryFn: () => {
      if (isJsonMode) {
        try {
          return api.filterJobs(JSON.parse(state.jsonFilter), state.page, state.pageSize);
        } catch {
          return Promise.reject(new Error("Invalid JSON"));
        }
      }
      return searching
        ? api.searchJobs(state.q, state.field, state.page, state.pageSize)
        : api.listJobs(state.page, state.pageSize);
    },
    placeholderData: keepPreviousData,
  });
}

export function useAudit(jobId: string | null) {
  return useQuery({
    queryKey: ["audit", jobId],
    queryFn: () => api.getAudit(jobId as string),
    enabled: !!jobId,
  });
}
