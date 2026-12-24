import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type ChangeEvent, type FormEvent, useState } from "react";
import { NavLink, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { AddressLink } from "../components/AddressLink";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { Risk } from "../components/Risk";
import { Select } from "../components/Select";
import { sentence } from "../format";
import { entriesQuery, useWatchlists } from "../hooks";
import { useSession } from "../session";
import type { CsvImport, Watchlist, WatchlistEntry } from "../types";

const SEVERITIES = ["low", "medium", "high", "critical"];

export function Watchlists() {
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const lists = useWatchlists();
  const create = useMutation({
    mutationFn: (name: string) => api.post<Watchlist>("/watchlists", { name }),
    onSuccess: async (list) => {
      await queryClient.invalidateQueries({ queryKey: ["watchlists"] });
      navigate(`/watchlists/${list.id}`);
    },
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    create.mutate(String(new FormData(event.currentTarget).get("name")).trim());
    event.currentTarget.reset();
  };

  if (lists.error) return <ErrorNote error={lists.error} />;
  if (!lists.data) return <Loading />;
  const current = lists.data.find((list) => list.id === id) ?? lists.data[0];

  return (
    <div className="with-side">
      <nav className="side" aria-label="Watchlists">
        <h1>Watchlists</h1>
        {lists.data.map((list) => (
          <NavLink
            key={list.id}
            to={`/watchlists/${list.id}`}
            className={list.id === current?.id ? "active" : undefined}
          >
            {list.name}
          </NavLink>
        ))}
        <form className="stack" onSubmit={submit}>
          <label>
            New watchlist
            <input name="name" required maxLength={160} placeholder="Name" />
          </label>
          <button disabled={create.isPending}>Create watchlist</button>
          {create.error && <ErrorNote error={create.error} />}
        </form>
      </nav>
      {current ? (
        <Entries key={current.id} list={current} />
      ) : (
        <Empty>Create a watchlist to be warned when a followed address moves funds.</Empty>
      )}
    </div>
  );
}

function Entries({ list }: { list: Watchlist }) {
  const { network } = useSession();
  const queryClient = useQueryClient();
  const entries = useQuery(entriesQuery(list.id));
  const [imported, setImported] = useState<CsvImport | null>(null);
  const refresh = () =>
    Promise.all(["watchlists", "address"].map((key) => queryClient.invalidateQueries({ queryKey: [key] })));

  const add = useMutation({
    mutationFn: (body: object) => api.post<WatchlistEntry>(`/watchlists/${list.id}/entries`, body),
    onSuccess: refresh,
  });
  const remove = useMutation({
    mutationFn: (entry: string) => api.delete(`/watchlists/${list.id}/entries/${entry}`),
    onSuccess: refresh,
  });
  const upload = useMutation({
    mutationFn: (file: File) => {
      const body = new FormData();
      body.set("file", file);
      return api.post<CsvImport>(`/watchlists/${list.id}/import`, body);
    },
    onSuccess: (result) => {
      setImported(result);
      return refresh();
    },
  });

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    add.mutate(
      {
        network_id: network.network_id,
        address: String(values.get("address")).trim(),
        reason: String(values.get("reason")).trim() || null,
        severity: values.get("severity"),
      },
      { onSuccess: () => form.reset() },
    );
  };
  const pick = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (file) upload.mutate(file);
    // Lets the same file be picked again after a correction.
    event.target.value = "";
  };
  const error = entries.error ?? add.error ?? remove.error ?? upload.error;

  return (
    <div className="page">
      <header className="title">
        <div>
          <h2 className="list-name">{list.name}</h2>
          {list.description && <p className="muted">{list.description}</p>}
        </div>
        <label className="button">
          Import CSV
          <input type="file" accept=".csv,text/csv" onChange={pick} />
        </label>
      </header>
      {error && <ErrorNote error={error} />}
      {imported && (
        <div className="note" role="status">
          Imported {imported.imported_rows} of {imported.total_rows} rows.
          {imported.row_results
            .filter((row) => !row.success)
            .slice(0, 5)
            .map((row) => (
              <div key={row.row_number}>
                Row {row.row_number}: {row.error}
              </div>
            ))}
        </div>
      )}

      <form className="inline" onSubmit={submit}>
        <label className="wide">
          Address
          <input
            name="address"
            required
            pattern="\s*0x[0-9a-fA-F]{40}\s*"
            title="0x and 40 hex digits"
            placeholder="0x…"
          />
        </label>
        <label className="wide">
          Reason
          <input name="reason" maxLength={500} />
        </label>
        <div className="field">
          Severity
          <Select
            label="Severity"
            name="severity"
            defaultValue="medium"
            options={SEVERITIES.map((s) => [s, sentence(s)])}
          />
        </div>
        <button className="primary" disabled={add.isPending}>
          Add address
        </button>
      </form>

      {!entries.data ? (
        <Loading />
      ) : entries.data.length === 0 ? (
        <Empty>This list is empty. Add an address above or import a CSV file.</Empty>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Address</th>
                <th>Reason</th>
                <th>Severity</th>
                <th>
                  <span className="hidden">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {entries.data.map((entry) => (
                <tr key={entry.id}>
                  <td>
                    <AddressLink address={entry.address} />
                  </td>
                  <td>{entry.reason}</td>
                  <td>{entry.severity && <Risk level={entry.severity} />}</td>
                  <td className="num">
                    <button
                      className="link"
                      onClick={() => remove.mutate(entry.id)}
                      disabled={remove.isPending}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
