const REFRESH_KEY = "chainscope.refresh";
const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

// The access token stays in memory. The refresh token has to survive a reload,
// so it lives in sessionStorage, which the browser drops with the tab.
let accessToken: string | null = null;
let workspaceId: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onSignedOut: () => void = () => {};

export function setWorkspace(id: string | null) {
  workspaceId = id;
}

export function onSessionEnd(callback: () => void) {
  onSignedOut = callback;
}

export function hasSession() {
  return accessToken !== null || sessionStorage.getItem(REFRESH_KEY) !== null;
}

interface Tokens {
  access_token: string;
  refresh_token: string;
}

function store(tokens: Tokens) {
  accessToken = tokens.access_token;
  sessionStorage.setItem(REFRESH_KEY, tokens.refresh_token);
}

function clear() {
  accessToken = null;
  workspaceId = null;
  sessionStorage.removeItem(REFRESH_KEY);
}

export function messageFrom(status: number, body: unknown): string {
  if (body && typeof body === "object") {
    const { detail, error } = body as { detail?: unknown; error?: { message?: string } };
    if (error?.message) return error.message;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  if (status === 429) return "Too many requests. Wait a minute and try again.";
  if (status >= 500) return "The API did not answer. Check that it is running and try again.";
  return `The request failed (${status}).`;
}

function send(path: string, method: string, body?: unknown) {
  const headers: Record<string, string> = {};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  if (workspaceId) headers["X-Workspace-Id"] = workspaceId;
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  return fetch(BASE + path, {
    method,
    headers,
    body: body === undefined || isForm ? body : JSON.stringify(body),
  });
}

// A refresh token works once, so parallel requests must share one refresh.
function refresh(): Promise<boolean> {
  refreshing ??= (async () => {
    const token = sessionStorage.getItem(REFRESH_KEY);
    if (!token) return false;
    const response = await send("/auth/refresh", "POST", { refresh_token: token });
    if (!response.ok) return false;
    store(await response.json());
    return true;
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  if (!accessToken) await refresh();
  let response = await send(path, method, body);
  if (response.status === 401) {
    if (await refresh()) response = await send(path, method, body);
    if (response.status === 401) {
      clear();
      onSignedOut();
    }
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, messageFrom(response.status, data));
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body: unknown = {}) => request<T>("POST", path, body),
  delete: <T>(path: string) => request<T>("DELETE", path),
};

export async function signIn(email: string, password: string) {
  const response = await send("/auth/login", "POST", { email, password });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, messageFrom(response.status, data));
  store(data);
}

export async function signOut() {
  const token = sessionStorage.getItem(REFRESH_KEY);
  if (token) await send("/auth/logout", "POST", { refresh_token: token }).catch(() => {});
  clear();
  onSignedOut();
}
