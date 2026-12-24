import { useQueries, useQuery } from "@tanstack/react-query";
import { useMemo } from "react";
import { api } from "./api";
import type { Watchlist, WatchlistEntry } from "./types";

export function useWatchlists() {
  return useQuery({ queryKey: ["watchlists"], queryFn: () => api.get<Watchlist[]>("/watchlists") });
}

export const entriesQuery = (id: string) => ({
  queryKey: ["watchlists", id, "entries"],
  queryFn: () => api.get<WatchlistEntry[]>(`/watchlists/${id}/entries`),
});

/** Every address of this network that is on a watchlist of the workspace. */
export function useWatchedAddresses(networkId: string): ReadonlySet<string> {
  const { data: lists = [] } = useWatchlists();
  const results = useQueries({ queries: lists.map((list) => entriesQuery(list.id)) });
  const key = results
    .flatMap((r) => r.data ?? [])
    .filter((entry) => entry.network_id === networkId)
    .map((entry) => entry.address)
    .join();
  return useMemo(() => new Set(key ? key.split(",") : []), [key]);
}
