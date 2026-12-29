import type { SessionData } from "../lib/types";
import { Ring, StatusPill } from "../components/ui";

const ORDER = { fail: 0, warn: 1, pass: 2, skip: 3 } as const;

export function ReportView({ data }: { data: SessionData }) {
  const R = data.report;
  const counts = { pass: 0, warn: 0, fail: 0, skip: 0 };
  R.checks.forEach((c) => counts[c.status]++);
  const pct = R.score == null ? "–" : Math.round(R.score * 100) + "%";
  const verdict = R.score == null ? "Not enough delegation to grade" : R.score >= 0.85 ? "Well-run delegation" : R.score >= 0.6 ? "Solid, with things worth a look" : "The split of work needs attention";
  return (
    <div className="panel scroll">
      <div className="report">
        <div className="report-head">
          <Ring score={R.score} size={104} label={R.grade} stroke={6} />
          <div>
            <h2>{verdict}</h2>
            <p>{counts.pass} pass · {counts.warn} worth a look · {counts.fail} fail · {counts.skip} not applicable · {pct} of the checks that apply</p>
          </div>
        </div>
        {[...R.checks].sort((a, b) => ORDER[a.status] - ORDER[b.status]).map((c) => (
          <div className="card check" key={c.key}>
            <div className="check-top">
              <StatusPill status={c.status} />
              <div>
                <h4>{c.title}</h4>
                <p className="sum">{c.summary}</p>
                <p className="why">{c.why}</p>
              </div>
            </div>
            {c.evidence.length > 0 && (
              <details>
                <summary>Evidence ({c.evidence.length})</summary>
                <ul>{c.evidence.map((e, i) => <li key={i}>{e}</li>)}</ul>
              </details>
            )}
          </div>
        ))}
        <p className="note">These checks read how the work was split, not whether the work is right. Each is a heuristic over the transcript, so read its evidence before you trust or dismiss it.</p>
      </div>
    </div>
  );
}
