"""Find the session you are thinking of.

`constellation list` shows the newest fifteen. The one you want is usually
remembered by what it touched -- a filename, a phrase from a brief, the name
of an agent type -- not by when it ran.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .parse import find_sessions, load_session

#: Where a hit was found, in the order a reader wants them.
FIELDS = ("title", "brief", "result", "file", "command", "type")


@dataclass
class Hit:
    session: str
    when: float
    title: str
    field: str
    agent: str
    line: str


def _matcher(pattern: str, regex: bool, ignore_case: bool):
    """A function from text to the index of the first match, or -1.

    Returning the position rather than a boolean is what lets a hit print the
    text around itself instead of the first 90 characters of the field.
    """
    if regex:
        compiled = re.compile(pattern, re.I if ignore_case else 0)

        def find(text: str) -> int:
            found = compiled.search(text)
            return found.start() if found else -1

        return find

    if ignore_case:
        needle = pattern.lower()
        return lambda text: text.lower().find(needle)
    return lambda text: text.find(pattern)


def _excerpt(text: str, matches, width: int = 90, lead: int = 30) -> str:
    """One line around the match, so a hit shows its context."""
    flat = " ".join(text.split())
    at = matches(flat)
    if at > lead:
        flat = "..." + flat[at - lead :]
    return flat[:width]


def search(
    pattern: str,
    root=None,
    regex: bool = False,
    ignore_case: bool = True,
    fields=FIELDS,
    limit: int | None = None,
) -> list:
    """Every place `pattern` appears, across every session with subagents."""
    matches = _matcher(pattern, regex, ignore_case)
    wanted = set(fields)
    hits = []

    for path, _count, mtime in find_sessions(root):
        try:
            session = load_session(path)
        except (OSError, ValueError):
            continue

        def add(field: str, agent: str, text: str) -> None:
            if text and field in wanted and matches(text) >= 0:
                hits.append(
                    Hit(session.id, mtime, session.title, field, agent, _excerpt(text, matches))
                )

        add("title", "", session.title)
        for path_written, _ in session.main.writes:
            add("file", "main", path_written)
        for command, _ in session.main.commands:
            add("command", "main", command)

        for agent in session.agents:
            name = agent.description or agent.type
            add("type", name, agent.type)
            add("brief", name, agent.brief)
            add("result", name, agent.result)
            for path_written, _ in agent.activity.writes:
                add("file", name, path_written)
            for command, _ in agent.activity.commands:
                add("command", name, command)

        if limit and len({h.session for h in hits}) >= limit:
            break

    order = {field: i for i, field in enumerate(FIELDS)}
    hits.sort(key=lambda h: (-h.when, order.get(h.field, 99)))
    return hits


def group(hits: list) -> list:
    """Hits folded by session, newest first, for printing."""
    sessions: dict = {}
    for hit in hits:
        entry = sessions.setdefault(
            hit.session, {"id": hit.session, "when": hit.when, "title": hit.title, "hits": []}
        )
        entry["hits"].append(hit)
    return sorted(sessions.values(), key=lambda s: -s["when"])
