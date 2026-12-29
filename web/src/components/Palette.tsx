import { useEffect, useMemo, useState } from "react";
import type { SessionSummary } from "../lib/types";
import { fmtAgo } from "../lib/format";

export function Palette({ sessions, onPick, onClose }: { sessions: SessionSummary[]; onPick: (id: string) => void; onClose: () => void }) {
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const list = useMemo(() => {
    const t = q.trim().toLowerCase();
    return sessions.filter((s) => !t || s.title.toLowerCase().includes(t) || s.id.startsWith(t)).slice(0, 40);
  }, [sessions, q]);
  useEffect(() => setI(0), [q]);
  return (
    <div className="palette-scrim" onMouseDown={onClose}>
      <div className="palette" role="dialog" aria-label="Jump to a session" onMouseDown={(e) => e.stopPropagation()}>
        <input autoFocus value={q} placeholder="Jump to a session…" onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setI((v) => Math.min(list.length - 1, v + 1)); }
            else if (e.key === "ArrowUp") { e.preventDefault(); setI((v) => Math.max(0, v - 1)); }
            else if (e.key === "Enter" && list[i]) { onPick(list[i].id); onClose(); }
            else if (e.key === "Escape") onClose();
          }} />
        <div className="palette-list">
          {list.map((s, k) => (
            <button key={s.id} className="palette-item" aria-selected={k === i} onMouseEnter={() => setI(k)} onClick={() => { onPick(s.id); onClose(); }}>
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{s.title}</span>
              <small>{s.grade} · {s.agents} agents · {s.demo ? "demo" : fmtAgo(s.mtime)}</small>
            </button>
          ))}
          {list.length === 0 && <p className="hint" style={{ padding: 12 }}>Nothing matches.</p>}
        </div>
      </div>
    </div>
  );
}
