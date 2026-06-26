import { useCallback, useEffect, useState } from "react";

export interface BoardState {
  q: string;
  field: string;
  page: number;
  pageSize: number;
  mode: "text" | "json";
  jsonFilter: string;
}

const DEFAULTS: BoardState = {
  q: "",
  field: "all",
  page: 1,
  pageSize: 20,
  mode: "text",
  jsonFilter: "",
};

function readFromUrl(): BoardState {
  const params = new URLSearchParams(window.location.search);
  const mode = params.get("mode") === "json" ? "json" : "text";
  return {
    q: params.get("q") ?? DEFAULTS.q,
    field: params.get("field") ?? DEFAULTS.field,
    page: Number(params.get("page") ?? DEFAULTS.page) || DEFAULTS.page,
    pageSize: Number(params.get("page_size") ?? DEFAULTS.pageSize) || DEFAULTS.pageSize,
    mode,
    jsonFilter: mode === "json" ? (params.get("filter") ?? "") : "",
  };
}

function writeToUrl(state: BoardState): void {
  const params = new URLSearchParams();
  if (state.mode === "json") {
    params.set("mode", "json");
    if (state.jsonFilter) params.set("filter", state.jsonFilter);
  } else {
    if (state.q) params.set("q", state.q);
    if (state.field && state.field !== "all") params.set("field", state.field);
  }
  if (state.page !== 1) params.set("page", String(state.page));
  if (state.pageSize !== DEFAULTS.pageSize) params.set("page_size", String(state.pageSize));
  const qs = params.toString();
  const url = qs ? `?${qs}` : window.location.pathname;
  window.history.replaceState(null, "", url);
}

// Board state mirrored into the URL query params, for shareable ops handoff links.
export function useUrlState() {
  const [state, setState] = useState<BoardState>(() => readFromUrl());

  useEffect(() => {
    writeToUrl(state);
  }, [state]);

  const update = useCallback((patch: Partial<BoardState>) => {
    setState((prev) => {
      const next = { ...prev, ...patch };
      // Mode switch clears the other mode's value and resets to page 1.
      if (patch.mode !== undefined && patch.mode !== prev.mode) {
        next.page = 1;
        if (patch.mode === "json") {
          next.q = "";
        } else {
          next.jsonFilter = "";
        }
        return next;
      }
      // Any change other than an explicit page change resets to page 1.
      if (
        patch.page === undefined &&
        (patch.q !== undefined ||
          patch.field !== undefined ||
          patch.pageSize !== undefined ||
          patch.jsonFilter !== undefined)
      ) {
        next.page = 1;
      }
      return next;
    });
  }, []);

  return { state, update };
}
