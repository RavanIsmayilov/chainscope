import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { Empty, ErrorNote, Loading } from "../components/Feedback";
import { sentence, timeAgo } from "../format";
import type { Investigation, Page } from "../types";

export const PRIORITIES: Record<number, string> = { 1: "Low", 2: "Normal", 3: "High", 4: "Urgent" };

export function Investigations() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [creating, setCreating] = useState(false);
  const { data, error } = useQuery({
    queryKey: ["investigations"],
    queryFn: () => api.get<Page<Investigation>>("/investigations?page_size=100"),
  });
  const create = useMutation({
    mutationFn: (body: object) => api.post<Investigation>("/investigations", body),
    onSuccess: (created) => {
      void queryClient.invalidateQueries({ queryKey: ["investigations"] });
      navigate(`/investigations/${created.id}`);
    },
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    create.mutate({
      title: form.get("title"),
      description: String(form.get("description")).trim() || null,
      priority: Number(form.get("priority")),
    });
  };

  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;

  return (
    <div className="page">
      <header className="title">
        <h1>Investigations</h1>
        {!creating && (
          <button className="primary" onClick={() => setCreating(true)}>
            New investigation
          </button>
        )}
      </header>
      {creating && (
        <form className="stack card" onSubmit={submit}>
          <label>
            Title
            <input name="title" required maxLength={200} autoFocus />
          </label>
          <label>
            What do you want to find out?
            <textarea name="description" rows={3} maxLength={4000} />
          </label>
          <label>
            Priority
            <select name="priority" defaultValue={2}>
              {Object.entries(PRIORITIES).map(([value, name]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <div className="row">
            <button className="primary" disabled={create.isPending}>
              Create investigation
            </button>
            <button type="button" onClick={() => setCreating(false)}>
              Cancel
            </button>
          </div>
          {create.error && <ErrorNote error={create.error} />}
        </form>
      )}
      {data.items.length === 0 ? (
        <Empty>No investigations yet. Open one here or from an address.</Empty>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Status</th>
                <th>Priority</th>
                <th className="num">Addresses</th>
                <th>Opened</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.id}>
                  <td>
                    <Link to={`/investigations/${item.id}`}>{item.title}</Link>
                  </td>
                  <td>{sentence(item.status)}</td>
                  <td>{PRIORITIES[item.priority]}</td>
                  <td className="num">{item.related_addresses.length}</td>
                  <td>{timeAgo(item.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
