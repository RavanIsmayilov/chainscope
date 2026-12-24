import { useMutation } from "@tanstack/react-query";
import type { FormEvent } from "react";
import { signIn } from "../api";
import { ErrorNote } from "../components/Feedback";

const DOTS: [number, number, number, string][] = [
  [90, 150, 15, "none"],
  [60, 330, 11, "low"],
  [130, 520, 13, "none"],
  [290, 240, 20, "low"],
  [300, 440, 24, "high"],
  [500, 340, 36, "critical"],
  [690, 180, 26, "none"],
  [720, 480, 18, "medium"],
];
const LINES: [number, number, number, string][] = [
  [0, 3, 2, ""],
  [1, 3, 1.5, ""],
  [1, 4, 2, ""],
  [2, 4, 3, ""],
  [3, 5, 3, ""],
  [4, 5, 7, "watched"],
  [5, 6, 5, ""],
  [5, 7, 2.5, ""],
];

// The shared account of the public demo. The data is fictional and resets every day.
const DEMO = { email: "demo.analyst@example.com", password: "ChangeMe1234!" };

export function SignIn({ onSignedIn }: { onSignedIn: () => void }) {
  const isDemo = import.meta.env.VITE_DEMO === "true";
  const login = useMutation({
    mutationFn: ({ email, password }: { email: string; password: string }) => signIn(email, password),
    onSuccess: onSignedIn,
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    login.mutate({ email: String(form.get("email")), password: String(form.get("password")) });
  };

  return (
    <main className="signin">
      <form onSubmit={submit}>
        <p className="brand">ChainScope</p>
        <h1>See where the money went</h1>
        <p className="muted">
          Follow funds between Ethereum addresses, and see which rules make an address risky.
        </p>
        {isDemo && (
          <>
            <button
              type="button"
              className="primary"
              disabled={login.isPending}
              onClick={() => login.mutate(DEMO)}
            >
              {login.isPending ? "Opening…" : "View demo"}
            </button>
            <p className="muted">Fictional data, shared by all visitors and reset every day.</p>
          </>
        )}
        <label>
          Email
          <input name="email" type="email" autoComplete="username" required autoFocus={!isDemo} />
        </label>
        <label>
          Password
          <input name="password" type="password" autoComplete="current-password" required />
        </label>
        <button className={isDemo ? "" : "primary"} disabled={login.isPending}>
          {login.isPending && !isDemo ? "Signing in…" : "Sign in"}
        </button>
        {login.error && <ErrorNote error={login.error} />}
      </form>
      <svg viewBox="0 0 800 660" aria-hidden className="flow-art">
        {LINES.map(([a, b, width, kind]) => {
          const [x1, y1] = DOTS[a]!;
          const [x2, y2] = DOTS[b]!;
          return (
            <path
              key={`${a}-${b}`}
              className={`edge ${kind}`}
              strokeWidth={width}
              d={`M${x1},${y1}Q${(x1 + x2) / 2 - (y2 - y1) * 0.13},${(y1 + y2) / 2 + (x2 - x1) * 0.13} ${x2},${y2}`}
            />
          );
        })}
        {DOTS.map(([x, y, r, tone]) => (
          <circle key={`${x}-${y}`} cx={x} cy={y} r={r} style={{ stroke: `var(--risk-${tone})` }} />
        ))}
      </svg>
    </main>
  );
}
