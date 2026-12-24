import { beforeEach, expect, it, vi } from "vitest";

const saved = new Map<string, string>();
vi.stubGlobal("sessionStorage", {
  getItem: (key: string) => saved.get(key) ?? null,
  setItem: (key: string, value: string) => saved.set(key, value),
  removeItem: (key: string) => saved.delete(key),
});

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

beforeEach(() => {
  saved.clear();
  vi.resetModules();
});

it("refreshes an expired token once for parallel requests", async () => {
  saved.set("chainscope.refresh", "r1");
  const fetchMock = vi.fn(async (url: string, init: RequestInit) => {
    if (url.endsWith("/auth/refresh")) return json(200, { access_token: "new", refresh_token: "r2" });
    const auth = (init.headers as Record<string, string>).Authorization;
    return auth === "Bearer new" ? json(200, { ok: true }) : json(401, {});
  });
  vi.stubGlobal("fetch", fetchMock);
  const { api } = await import("./api");

  await Promise.all([api.get("/alerts"), api.get("/watchlists")]);

  expect(fetchMock.mock.calls.filter(([url]) => url.endsWith("/auth/refresh"))).toHaveLength(1);
  expect(saved.get("chainscope.refresh")).toBe("r2");
});

it("ends the session when the refresh token is rejected", async () => {
  saved.set("chainscope.refresh", "old");
  vi.stubGlobal("fetch", async () => json(401, { error: { message: "expired" } }));
  const { api, onSessionEnd } = await import("./api");
  const ended = vi.fn();
  onSessionEnd(ended);

  await expect(api.get("/alerts")).rejects.toThrow("expired");
  expect(ended).toHaveBeenCalled();
  expect(saved.size).toBe(0);
});
