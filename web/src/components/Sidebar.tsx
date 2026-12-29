import { useMemo, useState } from "react";
import type { SessionSummary } from "../lib/types";
import { fmtAgo, fmtTok } from "../lib/format";
import { Brand, Icon, gradeColor } from "./ui";
import { mode } from "../lib/api";

type Props = { sessions: SessionSummary[] | null; current: string | null; onPick: (id: string) => void; version: string; searchRef: React.RefObject<HTMLInputElement | null> };

export function Sidebar({ sessions, current, onPick, version, searchRef }: Props) {
  const [q, setQ] = useState("");
  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    return (sessions ?? []).filter((s) => !t || s.title.toLowerCase().includes(t) || s.project.toLowerCase().includes(t) || s.id.startsWith(t));
  }, [sessions, q]);
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark"><Brand /></span>
        <b>Agent Constellation</b>
        <span>v{version}</span>
      </div>
      <label className="search">
        {Icon.search}
        <input ref={searchRef} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search sessions" aria-label="Search sessions" />
        <span className="kbd">⌘K</span>
      </label>
      <div className="side-label"><span>Sessions</span><span>{sessions ? list.length : ""}</span></div>
      <div className="session-list">
        {!sessions && Array.from({ length: 6 }, (_, i) => <div key={i} className="skeleton" style={{ height: 58, margin: "4px 2px" }} />)}
        {list.map((s) => (
          <button key={s.id} className={"session" + (s.id === current ? " active" : "")} onClick={() => onPick(s.id)}>
            <span className="session-title">{s.title}</span>
            <span className="grade-chip" style={{ color: gradeColor(s.score) }}>{s.grade}</span>
            <span className="session-meta">
              {s.live && <span className="live-dot" title="Changed in the last two minutes" />}
              <span>{s.demo ? "Demo" : fmtAgo(s.mtime)}</span><span className="dot" />
              <span>{s.agents} agents</span><span className="dot" />
              <span>{fmtTok(s.tokens)}</span>
            </span>
          </button>
        ))}
        {sessions && sessions.length > 0 && list.length === 0 && <p className="hint" style={{ padding: "8px 12px" }}>No session matches “{q}”.</p>}
      </div>
      <div className="side-foot">
        {Icon.lock}
        <span>{mode === "server" ? "Local only. Served to this machine, nothing uploaded." : "Demo data. Invented session, no real transcript."}</span>
      </div>
    </aside>
  );
}
