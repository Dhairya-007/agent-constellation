"""Two sessions, side by side.

The question this answers is "did that change help?" -- a new CLAUDE.md, a
different set of subagents, a prompt rewritten. One session's grade tells you
very little; the delta between two tells you something, as long as it is
honest about how little two runs prove.
"""

from __future__ import annotations

from .parse import Session
from .pricing import load_prices, session_cost
from .score import max_concurrency, report


def _duration(session: Session) -> float:
    if session.start is None or session.end is None:
        return 0.0
    return max(0.0, session.end - session.start)


def _agent_types(session: Session) -> dict:
    counts: dict = {}
    for agent in session.agents:
        counts[agent.type] = counts.get(agent.type, 0) + 1
    return counts


def summarize(session: Session, cache_ttl: str = "5m", table: dict | None = None) -> dict:
    """The handful of numbers worth comparing between two runs."""
    rep = report(session)
    cost = session_cost(session, cache_ttl=cache_ttl, table=table)
    tokens = session.main.tokens.total + sum(a.activity.tokens.total for a in session.agents)
    return {
        "id": session.id,
        "title": session.title,
        "grade": rep["grade"],
        "score": rep["score"],
        "checks": {check["key"]: check for check in rep["checks"]},
        "agents": len(session.agents),
        "peak": max_concurrency(session.agents),
        "duration": _duration(session),
        "tokens": tokens,
        "cost": cost["total"],
        "types": _agent_types(session),
        "unpriced": cost["unpriced"],
    }


#: For each metric, whether a larger number is the better outcome. Duration,
#: tokens and cost are costs; the rest are not obviously either, so they are
#: reported as changed without a verdict.
BETTER_WHEN_HIGHER = {
    "score": True,
    "peak": None,
    "agents": None,
    "duration": False,
    "tokens": False,
    "cost": False,
}

STATUS_RANK = {"fail": 0, "warn": 1, "pass": 2, "skip": 3}


def compare(before: Session, after: Session, cache_ttl: str = "5m") -> dict:
    """What changed between two sessions."""
    table = load_prices()
    a = summarize(before, cache_ttl, table)
    b = summarize(after, cache_ttl, table)

    metrics = []
    for key, higher_is_better in BETTER_WHEN_HIGHER.items():
        old, new = a[key], b[key]
        if old is None or new is None:
            metrics.append({"key": key, "before": old, "after": new, "delta": None, "verdict": None})
            continue
        delta = new - old
        verdict = None
        if delta and higher_is_better is not None:
            verdict = "better" if (delta > 0) == higher_is_better else "worse"
        metrics.append({"key": key, "before": old, "after": new, "delta": delta, "verdict": verdict})

    checks = []
    for key in sorted(set(a["checks"]) | set(b["checks"])):
        old = a["checks"].get(key)
        new = b["checks"].get(key)
        old_status = old["status"] if old else "skip"
        new_status = new["status"] if new else "skip"
        if old_status == new_status:
            continue
        moved = STATUS_RANK[new_status] - STATUS_RANK[old_status]
        checks.append(
            {
                "key": key,
                "title": (new or old)["title"],
                "before": old_status,
                "after": new_status,
                # A move to or from "skip" means the check stopped applying,
                # which is a change but not an improvement either way.
                "verdict": None
                if "skip" in (old_status, new_status)
                else ("better" if moved > 0 else "worse"),
                "summary": (new or old)["summary"],
            }
        )

    types = []
    for name in sorted(set(a["types"]) | set(b["types"])):
        old = a["types"].get(name, 0)
        new = b["types"].get(name, 0)
        if old != new:
            types.append({"type": name, "before": old, "after": new, "delta": new - old})

    return {"before": a, "after": b, "metrics": metrics, "checks": checks, "types": types}
