import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Agent, SessionData, SessionSummary } from "./lib/types";
import { listSessions, loadSession, makeDemo, mode } from "./lib/api";
import { buildWarp } from "./lib/warp";
import { fmtDate, fmtDur, fmtTok } from "./lib/format";
import { replay, stopReplay, sweep } from "./lib/signal";
import { Sidebar } from "./components/Sidebar";
import { Inspector } from "./components/Inspector";
import { Palette } from "./components/Palette";
import { Brand, Icon, Ring, Tooltip, type Tip } from "./components/ui";
import { SkyView } from "./views/SkyView";
import { GalaxyView } from "./views/GalaxyView";
import { TimelineView } from "./views/TimelineView";
import { ReportView } from "./views/ReportView";

type View = "sky" | "galaxy" | "timeline" | "report";
const VIEWS: { id: View; label: string; icon: keyof typeof Icon }[] = [
  { id: "sky", label: "Sky", icon: "sky" },
  { id: "galaxy", label: "3D", icon: "cube" },
  { id: "timeline", label: "Timeline", icon: "rows" },
  { id: "report", label: "Report", icon: "check" },
];

const params = new URLSearchParams(location.search);
const STILL = params.has("still");

export default function App() {
  const [sessions, setSessions] = useState<SessionSummary[] | null>(null);
  const [current, setCurrent] = useState<string | null>(params.get("s"));
  const [data, setData] = useState<SessionData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [view, setView] = useState<View>((params.get("v") as View) || "sky");
  const [selected, setSelected] = useState<string | null>(params.get("a"));
  const [hover, setHover] = useState<string | null>(null);
  const [tip, setTip] = useState<Tip>(null);
  const [hidden, setHidden] = useState<Set<number>>(new Set());
  const [compress, setCompress] = useState(true);
  const [autoRotate, setAutoRotate] = useState(!STILL);
  const [resetKey, setResetKey] = useState(0);
  const [palette, setPalette] = useState(false);
  const [version, setVersion] = useState("");
  const searchRef = useRef<HTMLInputElement>(null);

  // sessions, refreshed so new and live sessions appear on their own
  useEffect(() => {
    let alive = true;
    const load = () => listSessions().then((s) => alive && setSessions(s)).catch((e) => alive && setError(String(e)));
    load();
    const t = mode === "server" ? setInterval(load, 6000) : 0;
    if (mode === "server") fetch("/api/info", { headers: { "X-Constellation-Token": sessionStorage.getItem("constellation-token") ?? "" } })
      .then((r) => r.json()).then((i) => alive && setVersion(i.version)).catch(() => {});
    return () => { alive = false; if (t) clearInterval(t); };
  }, []);
  useEffect(() => {
    if (!current && sessions && sessions.length) setCurrent(sessions[0].id);
  }, [sessions, current]);

  // the open session, polled while it is still being written
  useEffect(() => {
    if (!current) return;
    let alive = true, mtime = 0;
    setError(null);
    const load = (first: boolean) =>
      loadSession(current).then((d) => {
        if (!alive || (!first && d.mtime === mtime)) return;
        mtime = d.mtime ?? 0;
        setData(d);
        if (first) { if (!STILL) replay(d.agents.length); else { stopReplay(); if (params.has("at")) sweep.set(Number(params.get("at"))); } }
      }).catch((e) => alive && setError(String(e)));
    setData(null);
    load(true);
    const t = setInterval(() => { if (mode === "server") load(false); }, 4000);
    return () => { alive = false; clearInterval(t); };
  }, [current]);

  useEffect(() => { if (data) setVersion((v) => v || data.generator.version); }, [data]);

  // keep the address bar shareable within this machine
  useEffect(() => {
    const q = new URLSearchParams();
    if (current) q.set("s", current);
    if (view !== "sky") q.set("v", view);
    if (selected) q.set("a", selected);
    if (STILL) q.set("still", "");
    history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q.toString().replace(/=(&|$)/g, "$1") : ""));
  }, [current, view, selected]);

  const agents = useMemo(() => (data ? data.agents.filter((a) => !hidden.has(a.slot)) : []), [data, hidden]);
  const warp = useMemo(() => (data ? buildWarp(data.session.start, data.session.end, data.agents, compress) : null), [data, compress]);
  const agent = data && selected ? data.agents.find((a) => a.id === selected) ?? null : null;

  const onHover = useCallback((a: Agent | null, e?: { clientX: number; clientY: number }) => {
    setHover(a ? a.id : null);
    setTip(a && e ? { agent: a, x: e.clientX, y: e.clientY } : null);
  }, []);
  const onSelect = useCallback((id: string | null) => { setSelected(id); setTip(null); }, []);
  const pick = useCallback((id: string) => { setCurrent(id); setSelected(null); setHidden(new Set()); }, []);
  const toggleSlot = useCallback((slot: number) => setHidden((h) => { const n = new Set(h); n.has(slot) ? n.delete(slot) : n.add(slot); return n; }), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setPalette(true); return; }
      if ((e.target as HTMLElement).closest("input, textarea")) return;
      if (e.key === "/") { e.preventDefault(); searchRef.current?.focus(); }
      else if (e.key === " " && data) { e.preventDefault(); replay(data.agents.length); }
      else if (e.key === "Escape") setSelected(null);
      else if (["1", "2", "3", "4"].includes(e.key)) setView(VIEWS[Number(e.key) - 1].id);
      else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && agents.length) {
        const i = agents.findIndex((a) => a.id === selected);
        const n = e.key === "ArrowRight" ? (i + 1) % agents.length : i <= 0 ? agents.length - 1 : i - 1;
        setSelected(agents[n].id);
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, [data, agents, selected]);

  const S = data?.session, R = data?.report;
  const noSessions = sessions !== null && sessions.length === 0;

  return (
    <div className="app">
      <Sidebar sessions={sessions} current={current} onPick={pick} version={version} searchRef={searchRef} />
      <main className="main">
        {noSessions ? (
          <div className="empty">
            <div>
              <span className="brand-mark" style={{ width: 44, height: 44, borderRadius: 12, margin: "0 auto" }}><Brand /></span>
              <h3>No sessions with subagents yet</h3>
              <p>Once Claude Code runs a session that spawns subagents, it shows up here by itself. Until then, open an invented session to look around.</p>
              {mode === "server" && <button className="btn primary" onClick={() => makeDemo().then((id) => { listSessions().then(setSessions); pick(id); })}>Open the demo session</button>}
            </div>
          </div>
        ) : (
          <>
            <header className="topbar">
              <div className="topbar-title">
                <div className="eyebrow">
                  <span>{S ? fmtDate(S.start) : "Loading"}</span>
                  {data?.live && <span className="pill-live"><span className="live-dot" />Live</span>}
                  {data?.demo && <span className="pill-demo">Demo session</span>}
                  {mode === "static" && <span className="pill-demo">Invented demo data</span>}
                </div>
                <h1 className="title" title={S?.title}>{S ? S.title : <span className="skeleton" style={{ display: "inline-block", width: 420, height: 22 }} />}</h1>
                {S && R && (
                  <div className="stats">
                    <div className="stat"><small>Duration</small><b>{fmtDur(S.duration)}</b></div>
                    <div className="stat"><small>Subagents</small><b>{S.agent_count}</b></div>
                    <div className="stat"><small>Peak parallel</small><b>{R.peak}</b></div>
                    <div className="stat"><small>Tokens</small><b>{fmtTok(S.total_tokens)}</b></div>
                    <div className="stat"><small>Files written</small><b>{data!.agents.reduce((n, a) => n + a.writes.length, 0)}</b></div>
                  </div>
                )}
              </div>
              {R && (
                <button className="score" onClick={() => setView("report")} title="Open the delegation report">
                  <Ring score={R.score} size={50} label={R.grade} stroke={8} />
                  <span><small>Delegation</small><strong>{R.score == null ? "–" : Math.round(R.score * 100) + "%"}</strong></span>
                </button>
              )}
            </header>
            <div className="toolbar">
              <div className="segmented" role="tablist">
                {VIEWS.map((v) => (
                  <button key={v.id} role="tab" aria-selected={view === v.id} onClick={() => setView(v.id)}>{Icon[v.icon]}{v.label}</button>
                ))}
              </div>
              <span className="spacer" />
              {(view === "sky" || view === "galaxy") && (
                <button className="btn primary" onClick={() => data && replay(data.agents.length)}>{Icon.play}Replay</button>
              )}
              {view === "galaxy" && (
                <>
                  <button className="btn" aria-pressed={autoRotate} onClick={() => setAutoRotate((v) => !v)}>{Icon.orbit}Auto-rotate</button>
                  <button className="btn" onClick={() => setResetKey((k) => k + 1)}>{Icon.reset}Reset view</button>
                </>
              )}
              {view !== "report" && (
                <button className="btn" aria-pressed={compress} onClick={() => setCompress((v) => !v)} title="Squeeze long stretches with no subagents">{Icon.squeeze}Compress idle</button>
              )}
            </div>
            <section className="stage">
              {error && <div className="panel"><div className="empty"><div><h3>Could not load this session</h3><p>{error}</p></div></div></div>}
              {!error && (!data || !warp) && <div className="panel skeleton" />}
              {!error && data && warp && (
                data.agents.length === 0 ? (
                  <div className="panel"><div className="empty"><div><h3>No subagents in this session</h3><p>It ran on the main thread alone.</p></div></div></div>
                ) : view === "sky" ? (
                  <SkyView data={data} agents={agents} warp={warp} selected={selected} hover={hover} onHover={onHover} onSelect={onSelect} />
                ) : view === "galaxy" ? (
                  <GalaxyView data={data} agents={agents} warp={warp} selected={selected} hover={hover} autoRotate={autoRotate}
                    onAutoRotate={setAutoRotate} onHover={onHover} onSelect={onSelect} resetKey={resetKey} />
                ) : view === "timeline" ? (
                  <TimelineView data={data} agents={agents} warp={warp} selected={selected} onHover={onHover} onSelect={onSelect} />
                ) : (
                  <ReportView data={data} />
                )
              )}
            </section>
          </>
        )}
      </main>
      {data ? <Inspector data={data} agent={agent} hidden={hidden} onToggleSlot={toggleSlot} onSelect={onSelect} /> : <aside className="inspector" />}
      <Tooltip tip={tip} />
      {palette && sessions && <Palette sessions={sessions} onPick={pick} onClose={() => setPalette(false)} />}
    </div>
  );
}
