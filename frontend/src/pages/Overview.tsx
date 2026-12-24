import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ActivityChart } from "../components/ActivityChart";
import { AddressLink } from "../components/AddressLink";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Dot, Risk } from "../components/Risk";
import { timeAgo } from "../format";
import { useSession } from "../session";
import type { Alert, IndexerStatus, Page, Summary } from "../types";

const RANGES = [
  { value: "last_24h", name: "Last 24 hours", slots: 24, hourly: true },
  { value: "last_7d", name: "Last 7 days", slots: 7, hourly: false },
  { value: "last_30d", name: "Last 30 days", slots: 30, hourly: false },
];

export function Overview() {
  const { network } = useSession();
  const [range, setRange] = useState(RANGES[1]!);
  const id = network.network_id;
  const summary = useQuery({
    queryKey: ["summary", id, range.value],
    queryFn: () => api.post<Summary>("/analytics/summary", { network_id: id, range: range.value }),
  });
  const indexer = useQuery({
    queryKey: ["indexer", id],
    queryFn: () => api.get<IndexerStatus>(`/indexer/${id}/status`),
    refetchInterval: 15_000,
  });
  const alerts = useQuery({
    queryKey: ["alerts", "open", 1],
    queryFn: () => api.get<Page<Alert>>("/alerts?state=open&page_size=50"),
  });

  if (summary.error) return <ErrorNote error={summary.error} />;
  if (!summary.data) return <Loading />;
  const { data } = summary;
  const urgent = [...(alerts.data?.items ?? [])].sort((a, b) => rank(b) - rank(a)).slice(0, 6);

  return (
    <div className="page">
      <header className="title">
        <h1>Overview</h1>
        <select
          aria-label="Time range"
          value={range.value}
          onChange={(e) => setRange(RANGES.find((r) => r.value === e.target.value)!)}
        >
          {RANGES.map((r) => (
            <option key={r.value} value={r.value}>
              {r.name}
            </option>
          ))}
        </select>
      </header>

      <div className="split">
        <section>
          <h2>Riskiest addresses</h2>
          {data.riskiest_addresses.length === 0 && <Empty>No address has matched a rule yet.</Empty>}
          <ol className="scores">
            {data.riskiest_addresses.slice(0, 6).map((item) => (
              <li key={item.address}>
                <span className="score">{item.risk_score}</span>
                <AddressLink address={item.address} />
                <Risk level={item.risk_level} />
              </li>
            ))}
          </ol>
        </section>
        <section>
          <h2>
            Open alerts <span className="muted">{alerts.data?.total}</span>
          </h2>
          {alerts.data?.total === 0 && <Empty>Nothing is waiting for you.</Empty>}
          <ul className="lines">
            {urgent.map((alert) => (
              <li key={alert.id}>
                <Dot level={alert.severity} />
                <Link to={`/alerts?id=${alert.id}`}>{alert.explanation}</Link>
                {alert.related_address && <AddressLink address={alert.related_address} />}
                <span className="muted">{timeAgo(alert.created_at)}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section>
        <h2>Network activity</h2>
        <div className="activity">
          <ActivityChart buckets={data.activity} hourly={range.hourly} slots={range.slots} />
          <dl className="facts">
            <div>
              <dt>Transactions</dt>
              <dd>{data.indexed_transaction_count.toLocaleString("en")}</dd>
            </div>
            <div>
              <dt>Active addresses</dt>
              <dd>{data.unique_observed_addresses.toLocaleString("en")}</dd>
            </div>
            <div>
              <dt>Token transfers</dt>
              <dd>{data.token_transfer_count.toLocaleString("en")}</dd>
            </div>
            <div>
              <dt>Failed</dt>
              <dd>{data.failed_transaction_percentage.toFixed(1)}%</dd>
            </div>
            {indexer.data && (
              <div>
                <dt>Last indexed block</dt>
                <dd>
                  {indexer.data.latest_indexed_block.toLocaleString("en")}
                  <small>
                    {indexer.data.degraded
                      ? (indexer.data.degraded_reason ?? "The indexer has a problem")
                      : indexer.data.indexer_lag === 0
                        ? "Up to date"
                        : `${indexer.data.indexer_lag.toLocaleString("en")} blocks behind`}
                  </small>
                </dd>
              </div>
            )}
          </dl>
        </div>
      </section>
    </div>
  );
}

function rank(alert: Alert) {
  return ["informational", "low", "medium", "high", "critical"].indexOf(alert.severity);
}
