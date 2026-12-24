import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { AddressLink } from "../components/AddressLink";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import type { SearchResult } from "../types";

export function Search() {
  const query = useSearchParams()[0].get("q") ?? "";
  const { data, error } = useQuery({
    queryKey: ["search", query],
    queryFn: () => api.get<SearchResult>(`/search?q=${encodeURIComponent(query)}`),
    enabled: query !== "",
  });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;

  const groups: [string, ReactNode[]][] = [
    [
      "Addresses",
      data.labels.map((l) => (
        <>
          {l.label} <AddressLink address={l.address} />
        </>
      )),
    ],
    ["Blocks", data.blocks.map((b) => `Block ${b.block_number.toLocaleString("en")}`)],
    ["Alerts", data.alerts.map((a) => <Link to={`/alerts?id=${a.id}`}>{a.explanation}</Link>)],
    ["Watchlists", data.watchlists.map((w) => <Link to={`/watchlists/${w.id}`}>{w.name}</Link>)],
    ["Investigations", data.investigations.map((i) => <Link to={`/investigations/${i.id}`}>{i.title}</Link>)],
  ];
  const found = groups.filter(([, items]) => items.length > 0);

  return (
    <div className="page narrow">
      <h1>Results for “{query}”</h1>
      {found.length === 0 && (
        <Empty>Nothing matches. Try a full address, a transaction hash or a label.</Empty>
      )}
      {found.map(([name, items]) => (
        <section key={name}>
          <h2>{name}</h2>
          <ul className="lines">
            {items.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
