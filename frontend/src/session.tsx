import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, type FormEvent, type ReactNode, use, useState } from "react";
import { api, setWorkspace } from "./api";
import { ErrorNote, Loading } from "./components/Feedback";
import type { Network, User, Workspace } from "./types";

interface Session {
  user: User;
  workspace: Workspace;
  network: Network;
  networks: Network[];
  setNetwork: (id: string) => void;
}

const SessionContext = createContext<Session | null>(null);

export function useSession(): Session {
  const session = use(SessionContext);
  if (!session) throw new Error("useSession needs a SessionProvider");
  return session;
}

async function loadSession() {
  const [user, workspaces, networks] = await Promise.all([
    api.get<User>("/auth/me"),
    api.get<Workspace[]>("/workspaces"),
    api.get<Network[]>("/networks"),
  ]);
  // Every later request is about this workspace.
  setWorkspace(workspaces[0]?.id ?? null);
  return { user, workspace: workspaces[0], networks: networks.filter((n) => n.enabled) };
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [networkId, setNetwork] = useState<string | null>(null);
  const { data, error } = useQuery({ queryKey: ["session"], queryFn: loadSession, staleTime: Infinity });

  if (error) return <ErrorNote error={error} />;
  if (!data) return <Loading />;
  if (!data.workspace) return <FirstWorkspace />;
  const network = data.networks.find((n) => n.network_id === networkId) ?? data.networks[0];
  if (!network) return <ErrorNote error={new Error("No network is enabled in the API configuration.")} />;

  return (
    <SessionContext
      value={{ user: data.user, workspace: data.workspace, networks: data.networks, network, setNetwork }}
    >
      {children}
    </SessionContext>
  );
}

function FirstWorkspace() {
  const queryClient = useQueryClient();
  const create = useMutation({
    mutationFn: (name: string) => api.post("/workspaces", { name }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["session"] }),
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    create.mutate(String(new FormData(event.currentTarget).get("name")));
  };
  return (
    <main className="signin">
      <form onSubmit={submit}>
        <h1>Name your workspace</h1>
        <p className="muted">Watchlists, alerts and investigations belong to a workspace.</p>
        <label>
          Workspace name
          <input name="name" required maxLength={160} />
        </label>
        <button className="primary" disabled={create.isPending}>
          Create workspace
        </button>
        {create.error && <ErrorNote error={create.error} />}
      </form>
    </main>
  );
}
