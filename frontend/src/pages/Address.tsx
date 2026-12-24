import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { AddressLink } from "../components/AddressLink";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { FlowGraph } from "../components/FlowGraph";
import { Pager } from "../components/Pager";
import { Dot, Risk, toneOf } from "../components/Risk";
import { dateTime, describeEvidence, etherToWei, formatEther, shortHex, timeAgo } from "../format";
import { useWatchedAddresses, useWatchlists } from "../hooks";
import { useSession } from "../session";
import type {
  AddressProfile,
  Finding,
  Graph,
  Investigation,
  Page,
  RiskLevel,
  RiskRule,
  Transaction,
} from "../types";

const TIMES: Record<string, { name: string; hours: number | null }> = {
  day: { name: "Last 24 hours", hours: 24 },
  week: { name: "Last 7 days", hours: 24 * 7 },
  month: { name: "Last 30 days", hours: 24 * 30 },
  all: { name: "All time", hours: null },
};
const PAGE_SIZE = 15;

export function AddressPage() {
  const address = useParams().address!.toLowerCase();
  const { network } = useSession();
  const [params, setParams] = useSearchParams();
  const steps = params.get("steps") ?? "2";
  const time = params.get("time") ?? "week";
  const min = params.get("min") ?? "0";
  const tokens = params.get("tokens") === "yes";
  const set = (key: string, value: string) =>
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        next.set(key, value);
        return next;
      },
      { replace: true },
    );

  const base = `/addresses/${network.network_id}/${address}`;
  const profile = useQuery({ queryKey: ["address", base], queryFn: () => api.get<AddressProfile>(base) });
  const findings = useFindings(address);
  const watched = useWatchedAddresses(network.network_id);
  const graph = useQuery({
    queryKey: ["graph", base, steps, time, min, tokens],
    queryFn: () => {
      const hours = TIMES[time]?.hours;
      return api.post<Graph>(`${base}/graph`, {
        network_id: network.network_id,
        address,
        depth: Number(steps),
        // 1 wei leaves out contract calls that move nothing.
        min_transfer_value: min === "0" ? "1" : etherToWei(Number(min)),
        include_tokens: tokens,
        start_time: hours ? new Date(Date.now() - hours * 3_600_000).toISOString() : null,
      });
    },
  });
  const circle = useMemo(() => {
    const path = findings.find((f) => f.rule?.category === "circular_transfer_pattern")?.evidence.path;
    return Array.isArray(path) ? (path as string[]) : [];
  }, [findings]);
  const risks = useMemo(
    () => new Map(graph.data?.nodes.map((n) => [n.address, n.risk_level ?? "minimal"])),
    [graph.data],
  );

  if (profile.error) return <ErrorNote error={profile.error} />;

  return (
    <div className="explore">
      <section className="canvas" aria-label="Flow of funds">
        <div className="filters">
          <select aria-label="Steps" value={steps} onChange={(e) => set("steps", e.target.value)}>
            <option value="1">1 step from address</option>
            <option value="2">2 steps from address</option>
            <option value="3">3 steps from address</option>
          </select>
          <select aria-label="Time" value={time} onChange={(e) => set("time", e.target.value)}>
            {Object.entries(TIMES).map(([value, { name }]) => (
              <option key={value} value={value}>
                {name}
              </option>
            ))}
          </select>
          <select aria-label="Smallest transfer" value={min} onChange={(e) => set("min", e.target.value)}>
            <option value="0">Any amount</option>
            {[1, 10, 100].map((value) => (
              <option key={value} value={value}>
                {value} {network.native_currency_symbol} or more
              </option>
            ))}
          </select>
          <label className="check">
            <input
              type="checkbox"
              checked={tokens}
              onChange={(e) => set("tokens", e.target.checked ? "yes" : "no")}
            />
            Token transfers
          </label>
        </div>
        {graph.error ? (
          <ErrorNote error={graph.error} />
        ) : !graph.data ? (
          <Loading />
        ) : graph.data.edges.length === 0 ? (
          <Empty>No transfers match these filters. Try a longer time or a smaller amount.</Empty>
        ) : (
          <FlowGraph
            key={address}
            graph={graph.data}
            center={address}
            watched={watched}
            circle={circle}
            symbol={network.native_currency_symbol}
          />
        )}
      </section>

      <aside className="panel">
        {profile.data ? <Profile profile={profile.data} findings={findings} /> : <Loading />}
      </aside>

      <Transfers key={`${network.network_id}/${address}`} address={address} risks={risks} />
    </div>
  );
}

function useFindings(address: string) {
  const { network } = useSession();
  const findings = useQuery({
    queryKey: ["findings", network.network_id, address],
    queryFn: () => api.get<Finding[]>(`/risk/findings/${network.network_id}/${address}`),
  });
  const rules = useQuery({ queryKey: ["rules"], queryFn: () => api.get<RiskRule[]>("/risk/rules") });
  return useMemo(() => {
    const byId = new Map(rules.data?.map((rule) => [rule.id, rule]));
    const newest = [...(findings.data ?? [])].sort((a, b) => b.occurred_at.localeCompare(a.occurred_at));
    const seen = new Set<string>();
    const order = ["critical", "high", "medium", "low", "informational"];
    return newest
      .filter((f) => !seen.has(f.rule_id) && seen.add(f.rule_id))
      .map((f) => ({ ...f, rule: byId.get(f.rule_id) }))
      .sort((a, b) => order.indexOf(a.severity) - order.indexOf(b.severity));
  }, [findings.data, rules.data]);
}

function Profile({
  profile,
  findings,
}: {
  profile: AddressProfile;
  findings: ReturnType<typeof useFindings>;
}) {
  const { network } = useSession();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [copied, setCopied] = useState(false);
  const symbol = network.native_currency_symbol;
  const label = profile.labels[0]?.label;

  const investigate = useMutation({
    mutationFn: () =>
      api.post<Investigation>("/investigations", {
        title: `Review ${label ?? shortHex(profile.address)}`,
        related_addresses: [profile.address],
      }),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ["investigations"] });
      navigate(`/investigations/${created.id}`);
    },
  });
  const copy = async () => {
    await navigator.clipboard.writeText(profile.address);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <>
      <h1 className="address-title">{label ?? shortHex(profile.address)}</h1>
      <p className="muted full-address">
        {profile.address}{" "}
        <button className="link" onClick={() => void copy()}>
          {copied ? "Copied" : "Copy"}
        </button>
      </p>
      <p className="muted">
        {profile.first_activity_at
          ? `First seen ${timeAgo(profile.first_activity_at)}`
          : "Not seen on this network yet"}
        {profile.is_watchlisted && ", on a watchlist"}
      </p>

      <p className="big-score">
        <span style={{ color: toneOf(profile.current_risk_level) }}>{profile.current_risk_score}</span> of
        100, {profile.current_risk_level} risk
      </p>

      <h2>Why this score</h2>
      {findings.length === 0 ? (
        <p className="muted">No rule has matched this address.</p>
      ) : (
        <ul className="reasons">
          {findings.map((finding) => (
            <li key={finding.id}>
              <Dot level={finding.severity} />
              <div>
                {finding.rule?.name ?? "Deleted rule"}
                <span className="muted">
                  {(finding.rule && describeEvidence(finding.rule.category, finding.evidence)) ??
                    finding.rule?.description}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}

      <dl className="totals">
        <div>
          <dt>Received</dt>
          <dd>{formatEther(profile.native_received, symbol)}</dd>
        </div>
        <div>
          <dt>Sent</dt>
          <dd>{formatEther(profile.native_sent, symbol)}</dd>
        </div>
        <div>
          <dt>Transactions</dt>
          <dd>{(profile.incoming_tx_count + profile.outgoing_tx_count).toLocaleString("en")}</dd>
        </div>
        <div>
          <dt>Counterparties</dt>
          <dd>{profile.unique_counterparty_count.toLocaleString("en")}</dd>
        </div>
      </dl>

      <button className="primary" onClick={() => investigate.mutate()} disabled={investigate.isPending}>
        Open investigation
      </button>
      {adding ? (
        <AddToWatchlist address={profile.address} onDone={() => setAdding(false)} />
      ) : (
        !profile.is_watchlisted && <button onClick={() => setAdding(true)}>Add to watchlist</button>
      )}
      {investigate.error && <ErrorNote error={investigate.error} />}
    </>
  );
}

function AddToWatchlist({ address, onDone }: { address: string; onDone: () => void }) {
  const { network } = useSession();
  const queryClient = useQueryClient();
  const lists = useWatchlists();
  const add = useMutation({
    mutationFn: ({ list, reason }: { list: string; reason: string }) =>
      api.post(`/watchlists/${list}/entries`, {
        network_id: network.network_id,
        address,
        reason: reason || null,
      }),
    onSuccess: async () => {
      await Promise.all(
        ["watchlists", "address"].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
      );
      onDone();
    },
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    add.mutate({ list: String(form.get("list")), reason: String(form.get("reason")).trim() });
  };
  if (lists.data?.length === 0) {
    return (
      <p className="muted">
        You have no watchlist yet. <Link to="/watchlists">Create one</Link>
      </p>
    );
  }
  return (
    <form className="stack" onSubmit={submit}>
      <label>
        Watchlist
        <select name="list">
          {lists.data?.map((list) => (
            <option key={list.id} value={list.id}>
              {list.name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Reason
        <input name="reason" maxLength={500} />
      </label>
      <div className="row">
        <button className="primary" disabled={add.isPending}>
          Add to watchlist
        </button>
        <button type="button" onClick={onDone}>
          Cancel
        </button>
      </div>
      {add.error && <ErrorNote error={add.error} />}
    </form>
  );
}

function Transfers({ address, risks }: { address: string; risks: Map<string, RiskLevel> }) {
  const { network } = useSession();
  const [page, setPage] = useState(1);
  const { data, error } = useQuery({
    queryKey: ["transactions", network.network_id, address, page],
    queryFn: () =>
      api.get<Page<Transaction>>(
        `/transactions?network_id=${network.network_id}&address=${address}&page=${page}&page_size=${PAGE_SIZE}`,
      ),
    placeholderData: keepPreviousData,
  });
  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  if (data.total === 0) return <Empty>This address has no transactions on {network.display_name}.</Empty>;

  return (
    <section className="transfers" aria-label="Transactions">
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>Direction</th>
              <th>Address</th>
              <th className="num">Amount</th>
              <th>Risk</th>
              <th>Transaction</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((tx) => {
              const out = tx.from_address === address;
              const other = out ? tx.to_address : tx.from_address;
              const risk = other && risks.get(other);
              return (
                <tr key={tx.tx_hash}>
                  <td title={timeAgo(tx.occurred_at)}>{dateTime(tx.occurred_at)}</td>
                  <td>{out ? "Out" : "In"}</td>
                  <td>{other ? <AddressLink address={other} /> : "New contract"}</td>
                  <td className="num">{formatEther(tx.value, network.native_currency_symbol)}</td>
                  <td>{risk ? <Risk level={risk} /> : <span className="muted">Not in graph</span>}</td>
                  <td>
                    <Link to={`/tx/${tx.tx_hash}`} className="hex">
                      {shortHex(tx.tx_hash)}
                    </Link>
                    {tx.failed && <span className="failed"> Failed</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <Pager page={page} total={data.total} size={PAGE_SIZE} onChange={setPage} />
    </section>
  );
}
