import { useQuery } from "@tanstack/react-query";
import { Navigate } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { useSession } from "../session";
import type { Summary } from "../types";

/** Opens on the address that needs attention most, instead of an empty canvas. */
export function Explore() {
  const { network } = useSession();
  const { data, error } = useQuery({
    queryKey: ["summary", network.network_id, "last_7d"],
    queryFn: () =>
      api.post<Summary>("/analytics/summary", { network_id: network.network_id, range: "last_7d" }),
  });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  const first = data.riskiest_addresses[0];
  if (first) return <Navigate to={`/address/${first.address}`} replace />;
  return <Empty>No address has matched a rule yet. Search for one to see where its funds went.</Empty>;
}
