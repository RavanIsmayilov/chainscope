import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { AddressLink } from "../components/AddressLink";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Pager } from "../components/Pager";
import { Risk } from "../components/Risk";
import { dateTime, sentence, shortHex, timeAgo } from "../format";
import type { Alert, AlertState, AlertTransition, Page } from "../types";

const STATES: AlertState[] = ["open", "acknowledged", "investigating", "resolved", "dismissed"];
const PAGE_SIZE = 25;

// Same rules as the API, so that no button leads to an error.
const ACTIONS: Record<AlertState, { to: AlertState; name: string }[]> = {
  open: [
    { to: "acknowledged", name: "Acknowledge" },
    { to: "investigating", name: "Start investigating" },
    { to: "dismissed", name: "Dismiss" },
  ],
  acknowledged: [
    { to: "investigating", name: "Start investigating" },
    { to: "resolved", name: "Resolve" },
    { to: "dismissed", name: "Dismiss" },
  ],
  investigating: [
    { to: "resolved", name: "Resolve" },
    { to: "dismissed", name: "Dismiss" },
  ],
  resolved: [],
  dismissed: [],
};

export function Alerts() {
  const [params, setParams] = useSearchParams();
  const state = params.get("state") ?? "open";
  const page = Number(params.get("page") ?? 1);
  const selected = params.get("id");
  const { data, error } = useQuery({
    queryKey: ["alerts", state, page],
    queryFn: () =>
      api.get<Page<Alert>>(
        `/alerts?page=${page}&page_size=${PAGE_SIZE}${state === "all" ? "" : `&state=${state}`}`,
      ),
    placeholderData: keepPreviousData,
  });
  const select = (id: string) =>
    setParams((current) => {
      const next = new URLSearchParams(current);
      next.set("id", id);
      return next;
    });

  return (
    <div className="with-panel">
      <div className="page">
        <header className="title">
          <h1>Alerts</h1>
          <select aria-label="State" value={state} onChange={(e) => setParams({ state: e.target.value })}>
            <option value="all">All alerts</option>
            {STATES.map((s) => (
              <option key={s} value={s}>
                {sentence(s)}
              </option>
            ))}
          </select>
        </header>
        {error ? (
          <ErrorNote error={error} />
        ) : !data ? (
          <Loading />
        ) : data.items.length === 0 ? (
          <Empty>{state === "open" ? "Nothing is waiting for you." : "No alerts in this state."}</Empty>
        ) : (
          <>
            <div className="scroll">
              <table className="pick">
                <thead>
                  <tr>
                    <th>Severity</th>
                    <th>What happened</th>
                    <th>Address</th>
                    <th>State</th>
                    <th>Raised</th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((alert) => (
                    <tr key={alert.id} className={alert.id === selected ? "on" : undefined}>
                      <td>
                        <Risk level={alert.severity} />
                      </td>
                      <td>
                        <button className="cell" onClick={() => select(alert.id)}>
                          {alert.explanation}
                        </button>
                      </td>
                      <td>{alert.related_address && <AddressLink address={alert.related_address} />}</td>
                      <td>{sentence(alert.state)}</td>
                      <td>{timeAgo(alert.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager
              page={page}
              total={data.total}
              size={PAGE_SIZE}
              onChange={(next) => setParams({ state, page: String(next) })}
            />
          </>
        )}
      </div>
      <aside className="panel">
        {selected ? (
          <AlertDetail key={selected} id={selected} />
        ) : (
          <Empty>Pick an alert to see it here.</Empty>
        )}
      </aside>
    </div>
  );
}

function AlertDetail({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const alert = useQuery({ queryKey: ["alert", id], queryFn: () => api.get<Alert>(`/alerts/${id}`) });
  const history = useQuery({
    queryKey: ["alert", id, "transitions"],
    queryFn: () => api.get<AlertTransition[]>(`/alerts/${id}/transitions`),
  });
  const move = useMutation({
    mutationFn: ({ to, note }: { to: AlertState; note: string }) =>
      api.post(`/alerts/${id}/transitions`, { to_state: to, note: note || null }),
    onSuccess: () =>
      Promise.all(
        ["alert", "alerts", "summary"].map((key) => queryClient.invalidateQueries({ queryKey: [key] })),
      ),
  });
  if (alert.error) return <ErrorNote error={alert.error} />;
  if (!alert.data) return <Loading />;
  const { data } = alert;
  const actions = ACTIONS[data.state];

  return (
    <>
      <Risk level={data.severity} />
      <h2 className="panel-title">{data.explanation}</h2>
      <dl className="record">
        {data.related_address && (
          <div>
            <dt>Address</dt>
            <dd>
              <AddressLink address={data.related_address} />
            </dd>
          </div>
        )}
        {data.related_tx_hash && (
          <div>
            <dt>Transaction</dt>
            <dd>
              <Link to={`/tx/${data.related_tx_hash}`} className="hex">
                {shortHex(data.related_tx_hash)}
              </Link>
            </dd>
          </div>
        )}
        <div>
          <dt>State</dt>
          <dd>{sentence(data.state)}</dd>
        </div>
      </dl>

      {actions.length > 0 && (
        <form
          className="stack"
          onSubmit={(event) => {
            event.preventDefault();
            const { submitter } = event.nativeEvent as SubmitEvent;
            const note = String(new FormData(event.currentTarget).get("note")).trim();
            move.mutate({ to: (submitter as HTMLButtonElement).value as AlertState, note });
            event.currentTarget.reset();
          }}
        >
          <label>
            Note
            <input name="note" maxLength={500} />
          </label>
          {actions.map((action, i) => (
            <button
              key={action.to}
              value={action.to}
              className={i === 0 ? "primary" : undefined}
              disabled={move.isPending}
            >
              {action.name}
            </button>
          ))}
        </form>
      )}
      {move.error && <ErrorNote error={move.error} />}

      <h2>History</h2>
      <ol className="history">
        <li>
          Raised <span className="muted">{dateTime(data.created_at)}</span>
        </li>
        {history.data?.map((step) => (
          <li key={step.created_at}>
            {sentence(step.to_state)} <span className="muted">{dateTime(step.created_at)}</span>
            {step.note && <p>{step.note}</p>}
          </li>
        ))}
      </ol>
    </>
  );
}
