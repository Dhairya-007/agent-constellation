"""Read Claude Code session transcripts into Session and Agent records.

Claude Code keeps one JSONL transcript per session under
``~/.claude/projects/<project>/<session-id>.jsonl``. Subagents a session
spawns get their own transcript and a small metadata file under
``<project>/<session-id>/subagents/agent-<id>.jsonl`` and ``.meta.json``.

The format is not a public contract, so every field read here is optional:
a record that lacks it is skipped, never fatal.
"""

from __future__ import annotations

import os

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

DISPATCH_TOOLS = {"Agent", "Task"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
READ_TOOLS = {"Read", "Grep", "Glob", "LS"}
HANDBACK_TOOL = "SubagentHandback"
TEXT_LIMIT = 24_000

_NOTIFICATION = re.compile(r"<tool-use-id>(toolu_[\w-]+)</tool-use-id>")


def parse_time(value) -> float | None:
    """ISO-8601 timestamp to epoch seconds, or None."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def clip(text: str, limit: int = TEXT_LIMIT) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n\n[... {len(text) - limit:,} more characters not shown]"


@dataclass
class Tokens:
    input: int = 0
    cache_read: int = 0
    cache_write: int = 0
    output: int = 0

    def add(self, usage: dict) -> None:
        self.input += int(usage.get("input_tokens") or 0)
        self.cache_read += int(usage.get("cache_read_input_tokens") or 0)
        self.cache_write += int(usage.get("cache_creation_input_tokens") or 0)
        self.output += int(usage.get("output_tokens") or 0)

    @property
    def total(self) -> int:
        return self.input + self.cache_read + self.cache_write + self.output

    def as_dict(self) -> dict:
        return {
            "input": self.input,
            "cache_read": self.cache_read,
            "cache_write": self.cache_write,
            "output": self.output,
            "total": self.total,
        }


@dataclass
class Activity:
    """What one transcript (the main thread or one subagent) did."""

    start: float | None = None
    end: float | None = None
    tokens: Tokens = field(default_factory=Tokens)
    tools: Counter = field(default_factory=Counter)
    writes: list = field(default_factory=list)  # (path, epoch)
    reads: set = field(default_factory=set)
    commands: list = field(default_factory=list)  # (command, epoch)
    dispatches: dict = field(default_factory=dict)  # tool_use_id -> dispatch
    results: dict = field(default_factory=dict)  # tool_use_id -> epoch
    notifications: dict = field(default_factory=dict)  # tool_use_id -> epoch
    errors: int = 0
    turns: int = 0
    first_prompt: str = ""
    last_text: str = ""
    handback: str = ""
    models: Counter = field(default_factory=Counter)
    session_id: str = ""

    def touch(self, ts: float | None) -> None:
        if ts is None:
            return
        self.start = ts if self.start is None else min(self.start, ts)
        self.end = ts if self.end is None else max(self.end, ts)


@dataclass
class Agent:
    id: str
    type: str
    description: str
    model: str
    depth: int
    parent: str  # "main" or another agent id
    tool_use_id: str
    background: bool
    finished: bool | None
    dispatched: float | None
    returned: float | None
    brief: str
    result: str
    activity: Activity

    @property
    def start(self) -> float | None:
        return self.dispatched if self.dispatched is not None else self.activity.start

    @property
    def end(self) -> float | None:
        ends = [t for t in (self.returned, self.activity.end) if t is not None]
        return max(ends) if ends else self.start


@dataclass
class Session:
    id: str
    project: str
    path: Path
    title: str
    main: Activity
    agents: list

    @property
    def start(self) -> float | None:
        times = [t for t in [self.main.start] + [a.start for a in self.agents] if t is not None]
        return min(times) if times else None

    @property
    def end(self) -> float | None:
        times = [t for t in [self.main.end] + [a.end for a in self.agents] if t is not None]
        return max(times) if times else None


def _records(path: Path) -> Iterator[dict]:
    try:
        handle = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    with handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield record


def _text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        return "\n".join(parts)
    return ""


def read_activity(path: Path) -> Activity:
    """Scan one transcript and summarise what it did."""
    act = Activity()
    seen_messages: set = set()
    for rec in _records(path):
        kind = rec.get("type")
        ts = parse_time(rec.get("timestamp"))
        if not act.session_id and isinstance(rec.get("sessionId"), str):
            act.session_id = rec["sessionId"]

        if kind in ("queue-operation", "attachment"):
            body = rec.get("content", "") if kind == "queue-operation" else (rec.get("attachment") or {}).get("prompt", "")
            match = _NOTIFICATION.search(str(body))
            if match and ts is not None:
                act.notifications.setdefault(match.group(1), ts)
            continue

        if kind not in ("user", "assistant"):
            continue
        message = rec.get("message")
        if not isinstance(message, dict):
            continue
        act.touch(ts)
        content = message.get("content")

        if kind == "user":
            if isinstance(content, str):
                if not act.first_prompt and not rec.get("isMeta"):
                    act.first_prompt = content
                match = _NOTIFICATION.search(content)
                if match and ts is not None:
                    act.notifications.setdefault(match.group(1), ts)
                continue
            for block in content or []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_result":
                    if block.get("is_error"):
                        act.errors += 1
                    tid = block.get("tool_use_id")
                    if tid and ts is not None:
                        act.results.setdefault(tid, ts)
                elif block.get("type") == "text" and not act.first_prompt and not rec.get("isMeta"):
                    act.first_prompt = str(block.get("text", ""))
            continue

        # assistant: Claude Code may write one record per content block, all
        # carrying the same message id and the same usage. Count usage once.
        mid = message.get("id")
        if mid not in seen_messages:
            seen_messages.add(mid)
            act.turns += 1
            if isinstance(message.get("usage"), dict):
                act.tokens.add(message["usage"])
            if message.get("model") and message["model"] != "<synthetic>":
                act.models[message["model"]] += 1
        for block in content or []:
            if not isinstance(block, dict):
                continue
            btype = block.get("type")
            if btype == "text" and block.get("text", "").strip():
                act.last_text = str(block["text"])
            if btype != "tool_use":
                continue
            name = str(block.get("name", "?"))
            args = block.get("input") if isinstance(block.get("input"), dict) else {}
            act.tools[name] += 1
            if name in WRITE_TOOLS:
                target = args.get("file_path") or args.get("notebook_path")
                if target:
                    act.writes.append((str(target), ts))
            elif name in READ_TOOLS:
                target = args.get("file_path") or args.get("path")
                if target:
                    act.reads.add(str(target))
            elif name == "Bash" and args.get("command"):
                act.commands.append((str(args["command"]), ts))
            elif name == HANDBACK_TOOL and args.get("message"):
                act.handback = str(args["message"])
            elif name in DISPATCH_TOOLS:
                act.dispatches[block.get("id", "")] = {
                    "time": ts,
                    "prompt": str(args.get("prompt", "")),
                    "description": str(args.get("description", "")),
                    "type": str(args.get("subagent_type") or "general-purpose"),
                    "background": str(args.get("run_in_background", "")).lower() == "true",
                }
    return act


_URL = re.compile(r"https?://\S+")
_REPO = re.compile(r"https?://(?:www\.)?github\.com/([\w.-]+/[\w.-]+)")


def _session_title(main: Activity) -> str:
    """A readable title from the first prompt: links become their repo name,
    shouting is calmed, and the length is capped at a word boundary."""
    prompt = re.sub(r"<[^>]+>", " ", main.first_prompt or "")
    repos = [m.group(1).rstrip(".") for m in _REPO.finditer(prompt)]
    prompt = _URL.sub(" ", prompt)
    prompt = " ".join(prompt.split()).strip(" -:,.")
    letters = [c for c in prompt if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.6:
        prompt = prompt.lower()
    if prompt:
        prompt = prompt[0].upper() + prompt[1:]
    if repos:
        prompt = f"{repos[0].split('/')[-1]}: {prompt}" if prompt else repos[0]
    if not prompt:
        return "Untitled session"
    if len(prompt) <= 90:
        return prompt
    cut = prompt[:90].rsplit(" ", 1)[0].rstrip(",;:.")
    return cut + "…"


def load_session(path: Path) -> Session:
    """Load a session from its main transcript path."""
    path = Path(path)
    main = read_activity(path)
    sub_dir = path.with_suffix("") / "subagents"

    loaded = []
    for transcript in sorted(sub_dir.glob("agent-*.jsonl")):
        meta_path = transcript.with_suffix(".meta.json")
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            meta = {}
        agent_id = transcript.stem.removeprefix("agent-")
        loaded.append((agent_id, meta, read_activity(transcript)))

    # Who dispatched each tool_use id: the main thread or another subagent.
    owners: dict = {tid: ("main", d) for tid, d in main.dispatches.items()}
    for agent_id, _meta, act in loaded:
        for tid, d in act.dispatches.items():
            owners.setdefault(tid, (agent_id, d))

    # A session continued after compaction can hold subagents that an earlier
    # transcript of the same project dispatched. Follow their sessionId there.
    siblings: dict = {}

    def sibling(session_id: str):
        if session_id not in siblings:
            other = path.parent / f"{session_id}.jsonl"
            siblings[session_id] = read_activity(other) if other.is_file() else None
        return siblings[session_id]

    agents = []
    for agent_id, meta, act in loaded:
        tid = str(meta.get("toolUseId", ""))
        parent, dispatch = owners.get(tid, ("main", {}))
        parent_act = main if parent == "main" else next(
            (a for i, _m, a in loaded if i == parent), main
        )
        if tid and tid not in owners and act.session_id and act.session_id != path.stem:
            other = sibling(act.session_id)
            if other is not None and tid in other.dispatches:
                dispatch, parent_act = other.dispatches[tid], other
        returned = parent_act.notifications.get(tid)
        background = bool(dispatch.get("background")) or meta.get("requestShape") == "background"
        if returned is None and not background:
            returned = parent_act.results.get(tid)
        model = str(meta.get("model") or (act.models.most_common(1)[0][0] if act.models else ""))
        agents.append(
            Agent(
                id=agent_id,
                type=str(meta.get("agentType") or dispatch.get("type") or "general-purpose"),
                description=str(meta.get("description") or dispatch.get("description") or agent_id),
                model=model,
                depth=int(meta.get("spawnDepth") or 1),
                parent=parent,
                tool_use_id=tid,
                background=background,
                finished=meta.get("finished"),
                dispatched=dispatch.get("time"),
                returned=returned,
                brief=clip(dispatch.get("prompt") or act.first_prompt),
                result=clip(act.handback or act.last_text),
                activity=act,
            )
        )
    agents.sort(key=lambda a: (a.start or 0, a.id))
    return Session(
        id=path.stem,
        project=path.parent.name,
        path=path,
        title=_session_title(main),
        main=main,
        agents=agents,
    )


def default_root() -> Path:
    """Where transcripts live.

    CONSTELLATION_ROOT overrides it, for a container that mounts them
    somewhere else or a machine that keeps ~/.claude elsewhere. --root still
    wins over both.
    """
    override = os.environ.get("CONSTELLATION_ROOT")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".claude" / "projects"


def find_sessions(root: Path | None = None, with_agents_only: bool = True) -> list:
    """Main transcripts under root, newest first."""
    root = Path(root) if root else default_root()
    found = []
    for transcript in root.glob("*/*.jsonl"):
        sub_dir = transcript.with_suffix("") / "subagents"
        count = len(list(sub_dir.glob("agent-*.jsonl"))) if sub_dir.is_dir() else 0
        if with_agents_only and count == 0:
            continue
        try:
            mtime = transcript.stat().st_mtime
        except OSError:
            continue
        found.append((mtime, transcript, count))
    found.sort(key=lambda item: item[0], reverse=True)
    return [(path, count, mtime) for mtime, path, count in found]


def resolve(target: str | None, root: Path | None = None) -> Path:
    """Turn 'latest', a session id (or its prefix), or a path into a transcript path."""
    if target and Path(target).expanduser().is_file():
        return Path(target).expanduser()
    if target and Path(target).expanduser().is_dir():
        candidate = Path(target).expanduser()
        if (candidate / "subagents").is_dir():
            return candidate.with_suffix(".jsonl")
    sessions = find_sessions(root)
    if not sessions:
        raise LookupError("no Claude Code session with subagents was found")
    if not target or target == "latest":
        return sessions[0][0]
    matches = [path for path, _c, _m in sessions if path.stem.startswith(target)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise LookupError(f"no session with subagents matches {target!r}")
    raise LookupError(f"{target!r} matches {len(matches)} sessions; give more of the id")


def iter_all(root: Path | None = None) -> Iterable[Session]:
    for path, _count, _mtime in find_sessions(root):
        yield load_session(path)
