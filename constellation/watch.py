"""Follow a session in the terminal while Claude Code is still writing it.

`serve` already refreshes the browser app. This is the same idea without a
browser: one line per subagent as it is dispatched and as it returns, which
is what you want on a second monitor while a long run is going.
"""

from __future__ import annotations

import time
from datetime import datetime

from .parse import load_session, resolve


def _clock(epoch: float | None) -> str:
    return datetime.fromtimestamp(epoch).strftime("%H:%M:%S") if epoch else "--:--:--"


def snapshot(session) -> dict:
    """The state we diff against: which agents exist, and which have returned."""
    return {
        agent.id: {
            "type": agent.type,
            "description": agent.description,
            "dispatched": agent.start,
            "returned": agent.end if agent.finished else None,
            "finished": bool(agent.finished),
            "tokens": agent.activity.tokens.total,
        }
        for agent in session.agents
    }


def diff(before: dict, after: dict) -> list:
    """Events between two snapshots, oldest first.

    Only two things are worth announcing: an agent appearing, and an agent
    finishing. Token counts change constantly and would drown both.
    """
    events = []
    for agent_id, now in after.items():
        was = before.get(agent_id)
        if was is None:
            events.append({"kind": "dispatch", "id": agent_id, **now})
        elif not was["finished"] and now["finished"]:
            events.append({"kind": "return", "id": agent_id, **now})
    events.sort(key=lambda e: e.get("returned") or e.get("dispatched") or 0)
    return events


def follow(
    target: str,
    root=None,
    interval: float = 2.0,
    once: bool = False,
    emit=print,
    sleep=time.sleep,
    now=time.time,
    idle_timeout: float | None = None,
):
    """Print events until the session goes quiet.

    `sleep` and `now` are injected so a test can run this without waiting.
    Returns the number of events printed.
    """
    path = resolve(target, root)
    session = load_session(path)
    state = snapshot(session)

    live = sum(1 for a in state.values() if not a["finished"])
    emit(f"watching {session.id[:8]}  {session.title[:60]}")
    emit(f"{len(state)} subagents so far, {live} still running")

    printed = 0
    last_change = now()
    last_size = path.stat().st_size if path.exists() else 0

    while True:
        if once:
            return printed
        sleep(interval)

        try:
            size = path.stat().st_size
        except OSError:
            emit("the transcript went away")
            return printed

        # Re-parsing a large transcript is not cheap, so only do it when the
        # file has actually grown.
        if size != last_size:
            last_size = size
            try:
                session = load_session(path)
            except (OSError, ValueError):
                continue
            latest = snapshot(session)
            for event in diff(state, latest):
                printed += 1
                last_change = now()
                emit(_line(event))
            state = latest

        if idle_timeout is not None and now() - last_change > idle_timeout:
            emit(f"nothing for {idle_timeout:.0f}s; stopping")
            return printed


def _line(event: dict) -> str:
    name = event["description"] or event["type"]
    if event["kind"] == "dispatch":
        return f"  {_clock(event['dispatched'])}  ->  {event['type']:<18} {name[:48]}"
    took = ""
    if event["dispatched"] and event["returned"]:
        took = f"  {event['returned'] - event['dispatched']:.0f}s"
    return (
        f"  {_clock(event['returned'])}  <-  {event['type']:<18} "
        f"{name[:40]}{took}  {event['tokens']:,} tokens"
    )
