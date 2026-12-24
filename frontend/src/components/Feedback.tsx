import type { ReactNode } from "react";

export function Loading() {
  return (
    <p className="note" role="status">
      Loading…
    </p>
  );
}

export function ErrorNote({ error }: { error: Error }) {
  return (
    <p className="note error" role="alert">
      {error.message}
    </p>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="note">{children}</p>;
}
