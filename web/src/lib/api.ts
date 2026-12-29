import type { SessionData, SessionSummary } from "./types";

/* Two ways to get data:
   - "server": `constellation serve` hands a token in the URL hash; every API
     call carries it. The hash never reaches the server or a referrer.
   - "static": a published demo with JSON files next to the page. */

function readToken(): string | null {
  const m = location.hash.match(/token=([\w-]+)/);
  if (m) {
    sessionStorage.setItem("constellation-token", m[1]);
    history.replaceState(null, "", location.pathname + location.search);
    return m[1];
  }
  return sessionStorage.getItem("constellation-token");
}

const token = readToken();
export const mode: "server" | "static" = token ? "server" : "static";

async function get<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: token ? { "X-Constellation-Token": token } : {}, cache: "no-store" });
  if (!res.ok) throw new Error(`${res.status} ${(await res.text()).slice(0, 200)}`);
  return res.json() as Promise<T>;
}

export async function listSessions(): Promise<SessionSummary[]> {
  if (mode === "static") return (await get<{ sessions: SessionSummary[] }>("./data/sessions.json")).sessions;
  return (await get<{ sessions: SessionSummary[] }>("/api/sessions")).sessions;
}

export async function loadSession(id: string, redact = false): Promise<SessionData> {
  if (mode === "static") return get<SessionData>(`./data/${encodeURIComponent(id)}.json`);
  return get<SessionData>(`/api/session/${encodeURIComponent(id)}${redact ? "?redact=1" : ""}`);
}

export async function makeDemo(): Promise<string> {
  const res = await fetch("/api/demo", { method: "POST", headers: { "X-Constellation-Token": token ?? "" } });
  if (!res.ok) throw new Error(String(res.status));
  return ((await res.json()) as { id: string }).id;
}
