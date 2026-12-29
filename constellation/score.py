"""Delegation checks: how well a session split its work across subagents.

Each check is a heuristic over the transcript, not a verdict on the work
itself. It returns a status (pass, warn, fail, or skip when it does not
apply) and the evidence that decided it, so a reader can disagree.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime

from .parse import Agent, Session

REVIEW_WORDS = re.compile(r"\b(review|reviewer|audit|verify|verifier|critique|qa)\b", re.I)
REVIEW_TYPES = re.compile(r"review|verif|audit|qa", re.I)
CHECK_COMMAND = re.compile(
    r"\b(pytest|unittest|tox|nox|npm (run )?(test|lint|build|check)|pnpm (test|lint|build)|yarn (test|lint|build)"
    r"|vitest|jest|mocha|tsc|eslint|ruff|mypy|cargo (test|check|build|clippy)|go (test|vet|build)"
    r"|mvn|mvnw|gradle|gradlew|make( |$)|ctest|bazel (test|build)|lychee|shellcheck|rspec|phpunit)\b"
)
FENCE_WORDS = re.compile(
    r"\b(only (create|edit|write|touch|change)|do not (edit|touch|change|modify|write)|don't (edit|touch|change)"
    r"|must not|leave .{0,40} alone|nothing else|no other files?|you own|owns?\b)",
    re.I,
)
RETURN_WORDS = re.compile(
    r"\b(return|report|reply|respond|give me|tell me|list|summar|output|hand ?back|done when)\w*", re.I
)
WEIGHTS = {"pass": 1.0, "warn": 0.5, "fail": 0.0}
SHORT_BRIEF = 300


@dataclass
class Check:
    key: str
    title: str
    why: str
    status: str = "skip"
    summary: str = ""
    evidence: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "key": self.key,
            "title": self.title,
            "why": self.why,
            "status": self.status,
            "summary": self.summary,
            "evidence": self.evidence[:40],
        }


def _clock(ts: float | None) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "?"


def _name(agent: Agent) -> str:
    return f"{agent.description} ({agent.type})"


def _overlap(a: Agent, b: Agent) -> bool:
    if None in (a.start, a.end, b.start, b.end):
        return False
    return a.start < b.end and b.start < a.end


def is_writer(agent: Agent) -> bool:
    return bool(agent.activity.writes)


def is_reviewer(agent: Agent) -> bool:
    if REVIEW_TYPES.search(agent.type):
        return True
    return bool(REVIEW_WORDS.search(agent.description)) and not is_writer(agent)


def max_concurrency(agents: list) -> int:
    events = []
    for agent in agents:
        if agent.start is None or agent.end is None:
            continue
        events.append((agent.start, 1))
        events.append((max(agent.end, agent.start), -1))
    events.sort(key=lambda e: (e[0], e[1]))
    best = running = 0
    for _t, delta in events:
        running += delta
        best = max(best, running)
    return best


def check_parallel(session: Session) -> Check:
    c = Check(
        "parallel",
        "Independent work runs in parallel",
        "Subagents that do not depend on each other finish sooner side by side than one after another.",
    )
    agents = session.agents
    if len(agents) < 3:
        c.summary = "Fewer than three subagents, so there is nothing to fan out."
        return c
    peak = max_concurrency(agents)
    c.evidence = [f"Peak: {peak} subagents running at once out of {len(agents)}."]
    if peak >= 2:
        c.status, c.summary = "pass", f"Up to {peak} subagents ran at the same time."
    else:
        c.status, c.summary = "warn", "Every subagent ran alone. Check whether any of them could have overlapped."
    return c


def check_collisions(session: Session) -> Check:
    c = Check(
        "single-writer",
        "One writer per file at a time",
        "Two agents editing the same file while both are running can overwrite each other's work.",
    )
    writers = [a for a in session.agents if is_writer(a)]
    if len(writers) < 2:
        c.summary = "Fewer than two subagents wrote files."
        return c
    clashes = []
    for i, a in enumerate(writers):
        paths_a = {p for p, _t in a.activity.writes}
        for b in writers[i + 1 :]:
            if not _overlap(a, b):
                continue
            shared = sorted(paths_a & {p for p, _t in b.activity.writes})
            for path in shared:
                clashes.append(f"{path}: written by {_name(a)} and {_name(b)} while both were running.")
    if clashes:
        c.status, c.summary, c.evidence = "fail", f"{len(clashes)} file(s) had two writers at once.", clashes
    else:
        c.status = "pass"
        c.summary = f"{len(writers)} subagents wrote files and no file had two writers at once."
    return c


def check_briefs(session: Session) -> Check:
    c = Check(
        "briefs",
        "Briefs are self-contained",
        "A subagent starts with no memory of the conversation; its brief is all it knows.",
    )
    agents = [a for a in session.agents if a.brief]
    if not agents:
        c.summary = "No briefs were recorded."
        return c
    short = [a for a in agents if len(a.brief) < SHORT_BRIEF]
    no_return = [a for a in agents if not RETURN_WORDS.search(a.brief)]
    for a in short:
        c.evidence.append(f"{_name(a)}: brief is {len(a.brief)} characters.")
    for a in no_return:
        c.evidence.append(f"{_name(a)}: brief never says what to return.")
    flagged = len({a.id for a in short + no_return})
    if flagged == 0:
        c.status = "pass"
        c.summary = f"All {len(agents)} briefs are substantial and say what to bring back."
    elif flagged * 3 <= len(agents):
        c.status = "warn"
        c.summary = f"{flagged} of {len(agents)} briefs are thin or leave the return unstated."
    else:
        c.status = "fail"
        c.summary = f"{flagged} of {len(agents)} briefs are thin or leave the return unstated."
    return c


def check_fences(session: Session) -> Check:
    c = Check(
        "ownership",
        "Writers are told what they own",
        "A writer that knows what it may not touch stays out of other agents' files.",
    )
    writers = [
        a
        for a in session.agents
        if is_writer(a) and a.brief and any(_overlap(a, b) for b in session.agents if b is not a)
    ]
    if not writers:
        c.summary = "No writing subagent ran alongside another agent."
        return c
    unfenced = [a for a in writers if not FENCE_WORDS.search(a.brief)]
    c.evidence = [f"{_name(a)}: brief sets no limit on what it may change." for a in unfenced]
    if not unfenced:
        c.status, c.summary = "pass", f"All {len(writers)} writing briefs say what is theirs to change."
    elif len(unfenced) < len(writers):
        c.status, c.summary = "warn", f"{len(unfenced)} of {len(writers)} writing briefs set no limits."
    else:
        c.status, c.summary = "fail", "No writing brief says what the subagent may change."
    return c


def check_review(session: Session) -> Check:
    c = Check(
        "review",
        "Written work gets a second look",
        "A reviewer that did not write the change catches what the writer cannot see.",
    )
    writers = [a for a in session.agents if is_writer(a)]
    if not writers:
        c.summary = "No subagent wrote files."
        return c
    reviewers = [a for a in session.agents if is_reviewer(a)]
    unreviewed = []
    for w in writers:
        if any((r.start or 0) >= (w.end or 0) - 1 for r in reviewers):
            continue  # a review started after this writer finished
        if any((w.start or 0) >= (r.end or 0) - 1 for r in reviewers):
            continue  # a fix-up written after a review came back
        unreviewed.append(w)
    if not reviewers:
        c.status, c.summary = "warn", "No review subagent looked at the written work."
    elif not unreviewed:
        c.status = "pass"
        c.summary = f"{len(reviewers)} review subagent(s) ran after the writers they cover finished."
        c.evidence = [f"{_name(r)} started at {_clock(r.start)}." for r in reviewers]
    else:
        c.status = "warn"
        c.summary = f"{len(unreviewed)} writer(s) finished after the last review started."
        c.evidence = [f"{_name(w)} ran {_clock(w.start)}-{_clock(w.end)} with no review after it." for w in unreviewed]
    return c


def check_verification(session: Session) -> Check:
    c = Check(
        "verified",
        "Merged results are checked",
        "Each piece passing alone does not mean they pass together; something should run on the combined result.",
    )
    writers = [a for a in session.agents if is_writer(a)]
    if not writers:
        c.summary = "No subagent wrote files."
        return c
    after = max(a.end or 0 for a in writers)
    ran = [(cmd, ts) for cmd, ts in session.main.commands if ts and ts >= after and CHECK_COMMAND.search(cmd)]
    for agent in session.agents:
        if (agent.start or 0) >= after:
            ran += [(cmd, ts) for cmd, ts in agent.activity.commands if CHECK_COMMAND.search(cmd)]
    if ran:
        c.status = "pass"
        c.summary = f"{len(ran)} build, test or lint command(s) ran after the last writer finished."
        c.evidence = [f"{_clock(ts)}  {cmd.splitlines()[0][:140]}" for cmd, ts in ran[:8]]
    else:
        c.status = "warn"
        c.summary = "No build, test or lint command ran after the writers finished."
    return c


def check_fit(session: Session) -> Check:
    c = Check(
        "fit",
        "Each subagent type fits its job",
        "A read-only question is cheaper and safer on a read-only agent type.",
    )
    general = [a for a in session.agents if a.type == "general-purpose"]
    if not general:
        c.summary = "No general-purpose subagents ran."
        return c
    readers = [
        a
        for a in general
        if not a.activity.writes
        and not a.activity.commands
        and not a.activity.dispatches
        and sum(a.activity.tools.values()) > 0
    ]
    c.evidence = [f"{_name(a)} only read and searched; a read-only type would do." for a in readers]
    if not readers:
        c.status, c.summary = "pass", "Every general-purpose subagent wrote or ran something."
    else:
        c.status, c.summary = "warn", f"{len(readers)} general-purpose subagent(s) never changed or ran anything."
    return c


def check_returns(session: Session) -> Check:
    c = Check(
        "returns",
        "Every subagent comes back",
        "A subagent that never returns leaves its work unmerged and its result unread.",
    )
    if not session.agents:
        c.summary = "No subagents ran."
        return c
    lost = [a for a in session.agents if a.finished is False or not a.result.strip()]
    c.evidence = [f"{_name(a)}: {'did not finish' if a.finished is False else 'returned nothing'}." for a in lost]
    if not lost:
        c.status, c.summary = "pass", f"All {len(session.agents)} subagents returned a result."
    elif len(lost) * 4 <= len(session.agents):
        c.status, c.summary = "warn", f"{len(lost)} subagent(s) returned nothing."
    else:
        c.status, c.summary = "fail", f"{len(lost)} of {len(session.agents)} subagents returned nothing."
    return c


CHECKS = [
    check_parallel,
    check_collisions,
    check_briefs,
    check_fences,
    check_review,
    check_verification,
    check_fit,
    check_returns,
]


def grade(score: float | None) -> str:
    if score is None:
        return "-"
    for cut, letter in ((0.93, "A+"), (0.85, "A"), (0.75, "B"), (0.6, "C"), (0.45, "D")):
        if score >= cut:
            return letter
    return "E"


def report(session: Session) -> dict:
    checks = [fn(session) for fn in CHECKS]
    scored = [WEIGHTS[c.status] for c in checks if c.status in WEIGHTS]
    score = sum(scored) / len(scored) if scored else None
    return {
        "score": score,
        "grade": grade(score),
        "checks": [c.as_dict() for c in checks],
        "peak": max_concurrency(session.agents),
    }
