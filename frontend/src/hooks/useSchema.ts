import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";

// Fetch & cache the dynamic schema. job_id is always pinned first server-side.
export function useSchema() {
  return useQuery({
    queryKey: ["schema"],
    queryFn: () => api.getSchema(),
    staleTime: 60_000,
  });
}
