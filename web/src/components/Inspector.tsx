import { useState } from "react";
import type { Agent, SessionData } from "../lib/types";
import { SLOT_HEX } from "../lib/palette";
import { fmtClock, fmtDate, fmtDur, fmtTok } from "../lib/format";
import { Glyph, Icon } from "./ui";

type Props = {
  data: SessionData;
  agent: Agent | null;
  hidden: Set<number>;
  onToggleSlot: (slot: number) => void;
  onSelect: (id: string | null) => void;
};

function Bars({ entries, color }: { entries: [string, number][]; color: string }) {
  const max = Math.max(1, ...entries.map((e) => e[1]));
  if (!entries.length) return <p className="hint" style={{ padding: 12, margin: 0 }}>No tool calls.</p>;
  return (
    <div className="bars">
      {entries.map(([n, v]) => (
        <div className="bar" key={n}>
          <span title={n}>{n}</span>
          <span className="track"><span className="fill" style={{ width: `${(v / max) * 100}%`, background: color }} /></span>
          <span>{v}</span>
        </div>
      ))}
    </div>
  );
}

function Copy({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <button className="copy" onClick={() => { navigator.clipboard?.writeText(text); setDone(true); setTimeout(() => setDone(false), 1200); }}>
      {done ? "Copied" : "Copy"}
    </button>
  );
}

export function Inspector({ data, agent, hidden, onToggleSlot, onSelect }: Props) {
  const [tab, setTab] = useState<"brief" | "result">("brief");
  const S = data.session;
  if (!agent) {
    const slots: Record<number, { n: number; types: Set<string> }> = {};
    for (const a of data.agents) (slots[a.slot] ??= { n: 0, types: new Set() }).n++, slots[a.slot].types.add(a.type);
    const sub = data.agents.reduce((s, a) => s + a.tokens.total, 0);
    return (
      <aside className="inspector">
        <div className="inspector-inner">
          <div className="eyebrow">Session</div>
          <h2 style={{ margin: "6px 0 14px", font: "600 18px/1.3 var(--display)", letterSpacing: "-0.3px" }}>Overview</h2>
          <div className="card kv">
            <div className="k">Started</div><div className="v">{fmtDate(S.start)} · {fmtClock(S.start)}</div>
            <div className="k">Ended</div><div className="v">{fmtClock(S.end)}</div>
            <div className="k">Duration</div><div className="v">{fmtDur(S.duration)}</div>
            <div className="k">Subagents</div><div className="v">{S.agent_count}, up to {data.report.peak} at once</div>
            <div className="k">Tokens</div><div className="v">{fmtTok(S.tokens.total)} main · {fmtTok(sub)} subagents</div>
          </div>
          <div className="section">
            <div className="section-label">Agent types</div>
            <div className="card legend-list">
              {Object.keys(slots).map(Number).sort().map((slot) => (
                <button key={slot} className="legend-row" aria-pressed={!hidden.has(slot)} onClick={() => onToggleSlot(slot)} title="Show or hide this type">
                  <Glyph slot={slot} size={13} />
                  <span>{[...slots[slot].types].join(", ")}</span>
                  <span className="n">{slots[slot].n}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="section">
            <div className="section-label">Subagents</div>
            <div className="card agent-list">
              {data.agents.map((a) => (
                <button key={a.id} className="agent-row" onClick={() => onSelect(a.id)}>
                  <Glyph slot={a.slot} size={11} />
                  <span>{a.description}</span>
                  <span className="n">{fmtDur(a.end - a.start)}</span>
                </button>
              ))}
            </div>
          </div>
          <div className="section">
            <div className="section-label">Main thread tools</div>
            <div className="card"><Bars entries={Object.entries(S.tools).slice(0, 8)} color="#5e6ad2" /></div>
          </div>
          <p className="hint" style={{ marginTop: 18 }}>
            <span className="kbd">1</span> <span className="kbd">2</span> <span className="kbd">3</span> <span className="kbd">4</span> switch views ·{" "}
            <span className="kbd">Space</span> replays · <span className="kbd">←</span> <span className="kbd">→</span> step through agents · <span className="kbd">Esc</span> clears
          </p>
        </div>
      </aside>
    );
  }
  const a = agent, tk = a.tokens, tt = Math.max(1, tk.total);
  const parts: [string, number, string][] = [["Input", tk.input, "#9887ef"], ["Cache read", tk.cache_read, "#338ced"], ["Cache write", tk.cache_write, "#00a888"], ["Output", tk.output, "#d28e05"]];
  const parent = a.parent === "main" ? "Main thread" : data.agents.find((x) => x.id === a.parent)?.description ?? a.parent;
  const text = tab === "brief" ? a.brief : a.result;
  return (
    <aside className="inspector">
      <div className="inspector-inner">
        <div className="insp-head">
          <div style={{ minWidth: 0 }}>
            <span className="type-badge"><Glyph slot={a.slot} size={11} />{a.type}{a.background ? " · background" : ""}</span>
            <h2>{a.description}</h2>
          </div>
          <button className="icon-btn" onClick={() => onSelect(null)} aria-label="Close">{Icon.close}</button>
        </div>
        <div className="section">
          <div className="card kv">
            <div className="k">Model</div><div className="v">{a.model || "–"}</div>
            <div className="k">Parent</div><div className="v">{parent}</div>
            <div className="k">Ran</div><div className="v">{fmtClock(a.start)} → {fmtClock(a.end)} · {fmtDur(a.end - a.start)}</div>
            <div className="k">Turns</div><div className="v">{a.turns}{a.errors ? ` · ${a.errors} tool error${a.errors > 1 ? "s" : ""}` : ""}</div>
            <div className="k">Status</div><div className="v">{a.finished === false ? "Did not finish" : a.result_chars ? "Returned" : "No return recorded"}</div>
          </div>
        </div>
        <div className="section">
          <div className="section-label"><span>Tokens</span><span style={{ color: "var(--ink)" }}>{fmtTok(tk.total)}</span></div>
          <div className="card">
            <div className="stack">{parts.filter((p) => p[1]).map(([n, v, c]) => <i key={n} title={n} style={{ width: `${(v / tt) * 100}%`, background: c }} />)}</div>
            <div className="stack-legend">{parts.map(([n, v, c]) => <span key={n}><span className="swatch" style={{ background: c }} />{n} <b>{fmtTok(v)}</b></span>)}</div>
          </div>
        </div>
        <div className="section">
          <div className="section-label">Tools</div>
          <div className="card"><Bars entries={Object.entries(a.tools).slice(0, 10)} color={SLOT_HEX[a.slot]} /></div>
        </div>
        {a.writes.length > 0 && (
          <div className="section">
            <div className="section-label"><span>Files written</span><span>{a.writes.length}</span></div>
            <div className="card">
              <ul className="files">
                {a.writes.slice(0, 40).map((f) => <li key={f} title={f}><bdi>{f}</bdi></li>)}
                {a.writes.length > 40 && <li>… and {a.writes.length - 40} more</li>}
              </ul>
            </div>
          </div>
        )}
        <div className="section">
          <div className="section-label">
            <span className="tabs-mini" role="tablist">
              <button role="tab" aria-selected={tab === "brief"} onClick={() => setTab("brief")}>Brief · {a.brief_chars.toLocaleString()}</button>
              <button role="tab" aria-selected={tab === "result"} onClick={() => setTab("result")}>Return · {a.result_chars.toLocaleString()}</button>
            </span>
            <Copy text={text} />
          </div>
          <div className="card"><pre className="text">{text || "–"}</pre></div>
        </div>
      </div>
    </aside>
  );
}
