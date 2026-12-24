import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { useParams } from "react-router-dom";
import { api } from "../api";
import { AddressLink } from "../components/AddressLink";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Risk } from "../components/Risk";
import { dateTime, formatEther, sentence, timeAgo } from "../format";
import { useSession } from "../session";
import type { AddressProfile, Investigation, InvestigationStatus, Note } from "../types";
import { PRIORITIES } from "./Investigations";

const STATUSES: InvestigationStatus[] = ["open", "in_progress", "pending_review", "closed", "archived"];

export function InvestigationPage() {
  const { id } = useParams();
  const { network } = useSession();
  const queryClient = useQueryClient();
  const path = `/investigations/${id}`;
  const item = useQuery({ queryKey: ["investigations", id], queryFn: () => api.get<Investigation>(path) });
  const notes = useQuery({
    queryKey: ["investigations", id, "notes"],
    queryFn: () => api.get<Note[]>(`${path}/notes`),
  });
  const profiles = useQueries({
    queries: (item.data?.related_addresses ?? []).map((address) => {
      const url = `/addresses/${network.network_id}/${address}`;
      return { queryKey: ["address", url], queryFn: () => api.get<AddressProfile>(url) };
    }),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["investigations"] });
  const setStatus = useMutation({
    mutationFn: (status: string) => api.post(`${path}/status`, { status }),
    onSuccess: refresh,
  });
  const addNote = useMutation({
    mutationFn: (body: string) => api.post(`${path}/notes`, { body }),
    onSuccess: refresh,
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    addNote.mutate(String(new FormData(form).get("body")).trim(), { onSuccess: () => form.reset() });
  };

  if (item.error) return <ErrorNote error={item.error} />;
  if (!item.data) return <Loading />;
  const { data } = item;

  return (
    <div className="page">
      <header className="title">
        <div>
          <h1>{data.title}</h1>
          <p className="muted">
            Opened {timeAgo(data.created_at)}, {PRIORITIES[data.priority]?.toLowerCase()} priority
          </p>
        </div>
        <select aria-label="Status" value={data.status} onChange={(e) => setStatus.mutate(e.target.value)}>
          {STATUSES.map((status) => (
            <option key={status} value={status}>
              {sentence(status)}
            </option>
          ))}
        </select>
      </header>
      {setStatus.error && <ErrorNote error={setStatus.error} />}
      {data.description && <p className="lead">{data.description}</p>}

      <div className="split">
        <section>
          <h2>Notes</h2>
          {notes.error && <ErrorNote error={notes.error} />}
          {notes.data?.length === 0 && <Empty>No notes yet.</Empty>}
          <ol className="history">
            {notes.data?.map((note) => (
              <li key={note.id}>
                <span className="muted">{dateTime(note.created_at)}</span>
                <p>{note.body}</p>
              </li>
            ))}
          </ol>
          <form className="stack" onSubmit={submit}>
            <label>
              New note
              <textarea name="body" required rows={3} maxLength={8000} />
            </label>
            <button disabled={addNote.isPending}>Add note</button>
            {addNote.error && <ErrorNote error={addNote.error} />}
          </form>
        </section>
        <section>
          <h2>Addresses</h2>
          {profiles.length === 0 ? (
            <Empty>Open an investigation from an address to list it here.</Empty>
          ) : (
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Address</th>
                    <th>Risk</th>
                    <th className="num">Received</th>
                    <th className="num">Sent</th>
                  </tr>
                </thead>
                <tbody>
                  {profiles.map(({ data: p }, i) => {
                    const address = data.related_addresses[i]!;
                    return (
                      <tr key={address}>
                        <td>
                          <AddressLink address={address} />
                          {p?.labels[0] && <small>{p.labels[0].label}</small>}
                        </td>
                        <td>{p && <Risk level={p.current_risk_level} />}</td>
                        <td className="num">
                          {p && formatEther(p.native_received, network.native_currency_symbol)}
                        </td>
                        <td className="num">
                          {p && formatEther(p.native_sent, network.native_currency_symbol)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
