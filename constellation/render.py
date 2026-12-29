"""Turn a Session into the data the viewer draws, and write the HTML file."""

from __future__ import annotations

import hashlib
import json
import time
from importlib import resources
from pathlib import Path

from . import __version__
from .parse import Agent, Session
from .score import is_reviewer, is_writer, report

# Fixed slot per agent type: color follows the type, never its rank.
TYPE_SLOTS = {
    "general-purpose": 1,
    "Explore": 2,
    "explore": 2,
    "Plan": 3,
    "plan": 3,
    "web-fetch": 4,
    "code-review": 5,
    "security-review": 5,
    "task": 6,
    "claude-code-guide": 6,
}
OTHER_SLOT = 7


def slot_for(agent_type: str) -> int:
    if agent_type in TYPE_SLOTS:
        return TYPE_SLOTS[agent_type]
    if "review" in agent_type.lower():
        return 5
    return OTHER_SLOT


def assign_lanes(agents: list) -> dict:
    """Greedy interval packing per depth, so arcs on one orbit never overlap."""
    lanes: dict = {}
    by_depth: dict = {}
    for agent in agents:
        by_depth.setdefault(agent.depth, []).append(agent)
    for depth, group in by_depth.items():
        ends: list = []
        for agent in sorted(group, key=lambda a: (a.start or 0, a.id)):
            start = agent.start or 0
            for lane, lane_end in enumerate(ends):
                if lane_end <= start:
                    ends[lane] = agent.end or start
                    lanes[agent.id] = lane
                    break
            else:
                ends.append(agent.end or start)
                lanes[agent.id] = len(ends) - 1
    return lanes


def _hide(text: str) -> str:
    if not text:
        return ""
    digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:10]
    return f"[redacted: {len(text):,} characters, sha256 {digest}]"


def _short_path(path: str, redact: bool) -> str:
    if redact:
        parts = Path(path).parts
        return ("…/" + parts[-1]) if parts else "…"
    return path


def agent_data(agent: Agent, lane: int, redact: bool) -> dict:
    act = agent.activity
    writes = []
    for path, _ts in act.writes:
        shown = _short_path(path, redact)
        if shown not in writes:
            writes.append(shown)
    return {
        "id": agent.id,
        "type": agent.type,
        "slot": slot_for(agent.type),
        "description": agent.description,
        "model": agent.model,
        "depth": agent.depth,
        "parent": agent.parent,
        "background": agent.background,
        "finished": agent.finished,
        "start": agent.start,
        "end": agent.end,
        "dispatched": agent.dispatched,
        "returned": agent.returned,
        "brief": _hide(agent.brief) if redact else agent.brief,
        "result": _hide(agent.result) if redact else agent.result,
        "brief_chars": len(agent.brief),
        "result_chars": len(agent.result),
        "tools": dict(act.tools.most_common()),
        "writes": writes[:200],
        "write_count": len(act.writes),
        "read_count": len(act.reads),
        "command_count": len(act.commands),
        "tokens": act.tokens.as_dict(),
        "errors": act.errors,
        "turns": act.turns,
        "lane": lane,
        "writer": is_writer(agent),
        "reviewer": is_reviewer(agent),
    }


def session_data(session: Session, redact: bool = False) -> dict:
    lanes = assign_lanes(session.agents)
    agents = [agent_data(a, lanes.get(a.id, 0), redact) for a in session.agents]
    rep = report(session)
    if redact:
        for check in rep["checks"]:
            check["evidence"] = [_redact_line(line, session) for line in check["evidence"]]
    start, end = session.start, session.end
    total = session.main.tokens.total + sum(a["tokens"]["total"] for a in agents)
    return {
        "generator": {
            "name": "agent-constellation",
            "version": __version__,
            "generated": time.time(),
            "redacted": redact,
        },
        "session": {
            "id": session.id,
            "project": "" if redact else session.project,
            "title": "Redacted session" if redact else session.title,
            "start": start,
            "end": end,
            "duration": (end - start) if start and end else 0,
            "tokens": session.main.tokens.as_dict(),
            "tools": dict(session.main.tools.most_common()),
            "agent_count": len(agents),
            "total_tokens": total,
            "models": dict(session.main.models.most_common()),
        },
        "agents": agents,
        "report": rep,
    }


def _redact_line(line: str, session: Session) -> str:
    for agent in session.agents:
        for path, _ts in agent.activity.writes:
            line = line.replace(path, _short_path(path, True))
    for cmd, _ts in session.main.commands:
        first = cmd.splitlines()[0][:140] if cmd else ""
        if first and first in line:
            line = line.replace(first, "[command redacted]")
    return line


def template() -> str:
    return resources.files("constellation").joinpath("viewer.html").read_text(encoding="utf-8")


def render_html(data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("<!--", "<\\!--")
    title = data["session"]["title"]
    page = template()
    page = page.replace("__TITLE__", _escape(f"{title} · Agent Constellation"))
    return page.replace("/*__DATA__*/null", payload)


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def write_html(session: Session, out: Path, redact: bool = False) -> Path:
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_html(session_data(session, redact)), encoding="utf-8")
    return out


MARK_MD = {"pass": "\u2705", "warn": "\u26a0\ufe0f", "fail": "\u274c", "skip": "\u2796"}
MARK_MD_ASCII = {"pass": "pass", "warn": "warn", "fail": "FAIL", "skip": "n/a"}


def markdown_report(
    session, redact: bool = False, evidence: int = 2, ascii_marks: bool = False
) -> str:
    """The delegation report as markdown, for a pull request or an issue.

    Redacted by default is wrong here -- a report you paste somewhere is a
    report someone else reads -- but the caller decides, and the footer says
    which way it went.
    """
    from .pricing import load_prices, money, session_cost
    from .score import max_concurrency, report

    marks = MARK_MD_ASCII if ascii_marks else MARK_MD
    rep = report(session)
    cost = session_cost(session, table=load_prices())
    duration = 0.0
    if session.start is not None and session.end is not None:
        duration = max(0.0, session.end - session.start)

    score = "n/a" if rep["score"] is None else f"{rep['score'] * 100:.0f}%"
    out = [
        f"### Delegation report: {rep['grade']} ({score})",
        "",
        f"> {_escape(session.title)}" if not redact else "> (title redacted)",
        "",
        "| | |",
        "|---|---|",
        f"| Subagents | {len(session.agents)} |",
        f"| Peak parallelism | {max_concurrency(session.agents)} |",
        f"| Duration | {duration / 60:.0f} min |",
        f"| Cost | {money(cost['total'])} |",
        "",
        "| | Check | Finding |",
        "|---|---|---|",
    ]
    for check in rep["checks"]:
        summary = " ".join(check["summary"].split())
        out.append(f"| {marks[check['status']]} | {check['title']} | {summary} |")

    failing = [c for c in rep["checks"] if c["status"] in ("fail", "warn") and c["evidence"]]
    if failing:
        out += ["", "<details><summary>Evidence</summary>", ""]
        for check in failing:
            out.append(f"**{check['title']}**")
            out += [f"- {' '.join(line.split())}" for line in check["evidence"][:evidence]]
            out.append("")
        out.append("</details>")

    if cost["agents"]:
        out += ["", "<details><summary>Cost by subagent</summary>", ""]
        out += ["| Agent | Tokens | Cost |", "|---|---:|---:|"]
        out.append(f"| the main thread | {session.main.tokens.total:,} | {money(cost['main'])} |")
        for row in cost["agents"]:
            name = _escape(row["description"] or row["type"])
            out.append(f"| `{row['type']}` {name} | {row['tokens']:,} | {money(row['cost'])} |")
        out += ["", "</details>"]

    note = "redacted" if redact else "includes briefs and returns"
    out += [
        "",
        f"<sub>agent-constellation \u00b7 prices as of {cost['as_of']} \u00b7 {note}</sub>",
    ]
    return "\n".join(out)
