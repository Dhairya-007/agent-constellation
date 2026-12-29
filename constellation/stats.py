"""Every session at once: what delegation habits look like over time.

One session is an anecdote. This reads them all and answers the questions a
single report cannot: which subagent types you actually reach for, which
checks you keep failing, what the whole thing has cost, and whether any of it
is moving.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime

from .parse import find_sessions, load_session
from .pricing import load_prices, session_cost
from .score import max_concurrency, report


def _bucket(epoch: float, by: str) -> str:
    stamp = datetime.fromtimestamp(epoch)
    if by == "day":
        return stamp.strftime("%Y-%m-%d")
    if by == "month":
        return stamp.strftime("%Y-%m")
    iso = stamp.isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def collect(root=None, limit: int | None = None, cache_ttl: str = "5m", by: str = "week") -> dict:
    """Walk every session with subagents and total up what they did."""
    table = load_prices()
    found = find_sessions(root)
    if limit:
        found = found[:limit]

    sessions = []
    # Built from what report() actually returns, so a new or renamed check
    # needs no change here.
    check_status: dict = {}
    check_titles: dict = {}
    types: Counter = Counter()
    models: Counter = Counter()
    buckets: dict = {}
    skipped = []

    for path, _count, mtime in found:
        try:
            session = load_session(path)
        except (OSError, ValueError) as err:  # a half-written or unreadable file
            skipped.append((path.stem[:8], str(err)[:60]))
            continue

        rep = report(session)
        cost = session_cost(session, cache_ttl=cache_ttl, table=table)
        tokens = session.main.tokens.total + sum(a.activity.tokens.total for a in session.agents)
        duration = 0.0
        if session.start is not None and session.end is not None:
            duration = max(0.0, session.end - session.start)

        row = {
            "id": session.id,
            "when": mtime,
            "title": session.title,
            "grade": rep["grade"],
            "score": rep["score"],
            "agents": len(session.agents),
            "peak": max_concurrency(session.agents),
            "duration": duration,
            "tokens": tokens,
            "cost": cost["total"],
        }
        sessions.append(row)

        for check in rep["checks"]:
            check_status.setdefault(check["key"], Counter())[check["status"]] += 1
            check_titles[check["key"]] = check["title"]
        for agent in session.agents:
            types[agent.type] += 1
        for activity in [session.main] + [a.activity for a in session.agents]:
            for model, n in activity.models.items():
                models[model] += n

        key = _bucket(mtime, by)
        bucket = buckets.setdefault(
            key, {"period": key, "sessions": 0, "agents": 0, "cost": 0.0, "scores": []}
        )
        bucket["sessions"] += 1
        bucket["agents"] += len(session.agents)
        bucket["cost"] += cost["total"]
        if rep["score"] is not None:
            bucket["scores"].append(rep["score"])

    for bucket in buckets.values():
        scores = bucket.pop("scores")
        bucket["score"] = sum(scores) / len(scores) if scores else None

    scored = [s["score"] for s in sessions if s["score"] is not None]
    return {
        "sessions": sessions,
        "count": len(sessions),
        "skipped": skipped,
        "cost": sum(s["cost"] for s in sessions),
        "tokens": sum(s["tokens"] for s in sessions),
        "agents": sum(s["agents"] for s in sessions),
        "mean_score": sum(scored) / len(scored) if scored else None,
        "checks": check_status,
        "check_titles": check_titles,
        "types": types,
        "models": models,
        "periods": [buckets[k] for k in sorted(buckets)],
        "cache_ttl": cache_ttl,
    }


def weakest_checks(data: dict, limit: int = 5) -> list:
    """The checks that fail most often, worst first.

    Ranked by failure rate over the sessions where the check applied, so a
    check that rarely applies does not outrank one that fails constantly.
    """
    rows = []
    for key, counts in data["checks"].items():
        applied = counts["pass"] + counts["warn"] + counts["fail"]
        if not applied:
            continue
        rows.append(
            {
                "key": key,
                "title": data.get("check_titles", {}).get(key, key),
                "applied": applied,
                "fail": counts["fail"],
                "warn": counts["warn"],
                "rate": (counts["fail"] + 0.5 * counts["warn"]) / applied,
            }
        )
    rows.sort(key=lambda row: (-row["rate"], -row["applied"]))
    return rows[:limit]
