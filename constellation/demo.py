"""Write a made-up Claude Code session in the on-disk transcript format.

Used by ``constellation demo``, the test suite and the published demo page,
so none of them ever needs a real transcript. Every name, path and number
here is invented.
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

SESSION_ID = "5e55a0de-0000-4000-8000-00000000c0de"
PROJECT = "-home-dev-lumen"
T0 = datetime(2026, 12, 14, 9, 12, 0, tzinfo=timezone.utc)

PROMPT = (
    "Add passkey sign-in to Lumen. Keep password login working, store credentials "
    "per user, and make sure the existing auth tests still pass."
)

# id, type, description, start min, length min, parent, background, writes, brief extra, result
AGENTS = [
    ("a1explore", "Explore", "Map the auth module", 0.7, 4.2, "main", False, [],
     "Report every file under src/auth with what it exports and who calls it.",
     "src/auth has 6 files. Login goes through src/auth/session.ts:41 (createSession), called from src/routes/auth.ts:18 and :52. Passwords are checked in src/auth/password.ts:12 with argon2."),
    ("a2explore", "Explore", "Find session storage", 0.8, 3.1, "main", False, [],
     "Find where sessions are stored and how they expire. Report file:line for each.",
     "Sessions live in Redis via src/auth/store.ts:9, keyed sess:<id>, TTL 14 days (src/auth/store.ts:22). Cookies are signed in src/auth/session.ts:63."),
    ("a3fetch", "web-fetch", "Read the WebAuthn Level 3 spec", 1.0, 2.4, "main", False, [],
     "Read https://www.w3.org/TR/webauthn-3/ section 7 and summarise what a relying party must verify at registration and at assertion.",
     "Registration: check challenge, origin, rpIdHash, UP flag, attestation format. Assertion: also check signCount moves forward unless both are 0."),
    ("a4general", "general-purpose", "Summarise the auth docs", 1.2, 5.0, "main", False, [],
     "Read docs/auth/*.md and summarise the rules the docs set for login, sessions and lockout. Return the list.",
     "Docs set 5 rules: lockout after 10 failures, 14-day sessions, re-auth for email change, CSRF token on every POST, audit log on login."),
    ("a5plan", "Plan", "Plan the passkey rollout", 7.5, 4.0, "main", False, [],
     "Using the three reports quoted below, plan the change as independent pieces with one owner each. Return the pieces, their files and the interface between them.",
     "Three pieces. 1 server: src/auth/webauthn.ts + routes. 2 client: web/src/PasskeyButton.tsx + web/src/api.ts. 3 storage: migration + credential repo. Interface: POST /auth/passkey/{register,verify}/{options,finish}."),
    ("a6server", "general-purpose", "Server: WebAuthn endpoints", 12.0, 21.0, "main", True,
     ["src/auth/webauthn.ts", "src/routes/auth.ts", "src/auth/webauthn.test.ts"],
     "You own src/auth/webauthn.ts and the passkey routes in src/routes/auth.ts. Do not edit web/ or db/. Return the diff summary and the test output.",
     "Added 4 routes and src/auth/webauthn.ts (registration + assertion with signCount check). 9 new tests pass; the 41 existing auth tests pass."),
    ("a7client", "general-purpose", "Client: passkey button", 12.1, 16.5, "main", True,
     ["web/src/PasskeyButton.tsx", "web/src/api.ts", "web/src/PasskeyButton.test.tsx"],
     "You own web/src/PasskeyButton.tsx and web/src/api.ts only. Match the route interface quoted below. Return what you built and the test output.",
     "PasskeyButton handles register and sign-in, falls back to password when WebAuthn is missing. 6 tests pass."),
    ("a8storage", "general-purpose", "Storage: credentials table", 12.2, 14.0, "main", True,
     ["db/migrations/0042_passkeys.sql", "src/auth/credentials.ts", "src/routes/auth.ts"],
     "Add the credentials table and a repository for it. Return the migration and the repository API.",
     "Migration 0042 adds passkey_credentials (user_id, credential_id, public_key, sign_count). Repo in src/auth/credentials.ts. Also wired a lookup route in src/routes/auth.ts."),
    ("a9nested", "Explore", "Check how cookies are signed", 15.0, 2.0, "a6server", False, [],
     "Find how session cookies are signed so the passkey routes can issue the same cookie. Report file:line.",
     "Cookies are signed with HMAC-SHA256 in src/auth/session.ts:63 using SESSION_SECRET."),
    ("a10review", "code-review", "Review the passkey diff", 86.0, 6.5, "main", False, [],
     "Review the combined diff of the three writers against the plan quoted below. Report correctness bugs only, each with file:line. Do not edit files.",
     "2 findings. 1 src/routes/auth.ts:131 the storage agent's lookup route shadows /auth/passkey/verify/options. 2 src/auth/webauthn.ts:88 signCount of 0 on both sides is rejected; the spec allows it."),
    ("a11fix", "general-purpose", "Fix the review findings", 93.5, 7.0, "main", False,
     ["src/routes/auth.ts", "src/auth/webauthn.ts"],
     "Fix the two review findings quoted below. You own src/routes/auth.ts and src/auth/webauthn.ts only. Return the diff and test output.",
     "Removed the duplicate route and accepted signCount 0/0. All 56 auth tests pass."),
]

MAIN_COMMANDS = [(102.0, "npm test -- src/auth web/src"), (103.5, "npx tsc --noEmit"), (104.2, "git diff --stat")]
TOOL_MIX = {
    "Explore": ["Grep", "Read", "Read", "Glob", "Read"],
    "web-fetch": ["WebFetch"],
    "Plan": ["Read", "Read"],
    "code-review": ["Bash", "Read", "Read", "Grep", "Read"],
    "general-purpose": ["Read", "Bash", "Read", "Grep", "Bash"],
}


def _ts(minutes: float) -> str:
    return (T0 + timedelta(minutes=minutes)).isoformat().replace("+00:00", "Z")


class _Writer:
    def __init__(self, path: Path, session_id: str, agent_id: str | None = None):
        self.handle = path.open("w", encoding="utf-8")
        self.session_id = session_id
        self.agent_id = agent_id
        self.n = 0

    def put(self, record: dict) -> None:
        record.setdefault("sessionId", self.session_id)
        if self.agent_id:
            record.setdefault("agentId", self.agent_id)
            record.setdefault("isSidechain", True)
        self.handle.write(json.dumps(record) + "\n")

    def user(self, minutes: float, content) -> None:
        self.put({"type": "user", "timestamp": _ts(minutes), "message": {"role": "user", "content": content}})

    def assistant(self, minutes: float, blocks: list, usage: dict, model: str) -> None:
        self.n += 1
        mid = f"msg_{self.agent_id or 'main'}_{self.n}"
        for block in blocks:
            self.put({
                "type": "assistant",
                "timestamp": _ts(minutes),
                "message": {"id": mid, "role": "assistant", "model": model, "content": [block], "usage": usage},
            })

    def close(self) -> None:
        self.handle.close()


def _usage(rng: random.Random, scale: float) -> dict:
    return {
        "input_tokens": rng.randint(2, 40),
        "cache_read_input_tokens": int(rng.randint(9_000, 30_000) * scale),
        "cache_creation_input_tokens": int(rng.randint(300, 3_000) * scale),
        "output_tokens": int(rng.randint(150, 1_400) * scale),
    }


def write_demo(root: Path) -> Path:
    """Write the demo session under root/<project>/ and return its main transcript."""
    rng = random.Random(1214)
    project = Path(root) / PROJECT
    sub_dir = project / SESSION_ID / "subagents"
    sub_dir.mkdir(parents=True, exist_ok=True)
    main_path = project / f"{SESSION_ID}.jsonl"
    main = _Writer(main_path, SESSION_ID)
    main.user(0.0, PROMPT)

    agent_writers: dict = {}
    events = []  # (minute, writer, kind, payload)
    for spec in AGENTS:
        aid, atype, desc, start, length, parent, background, writes, extra, result = spec
        tool_id = f"toolu_demo_{aid}"
        brief = (
            f"You are working in the Lumen repository at /home/dev/lumen. Goal: {PROMPT} "
            f"Your part: {desc.lower()}. {extra}"
        )
        if parent == "main":
            events.append((start, "dispatch", (main, tool_id, atype, desc, brief, background)))
        else:
            events.append((start, "dispatch", (parent, tool_id, atype, desc, brief, background)))
        end = start + length
        if background:
            events.append((end + 0.05, "notify", (parent, tool_id, aid)))
        else:
            events.append((end + 0.05, "result", (parent, tool_id, result)))

        meta = {
            "agentType": atype,
            "description": desc,
            "toolUseId": tool_id,
            "spawnDepth": 1 if parent == "main" else 2,
            "requestShape": "background" if background else "foreground",
            "model": "claude-haiku-5-5" if atype in ("Explore", "web-fetch") else "claude-opus-5-5",
            "finished": True,
        }
        (sub_dir / f"agent-{aid}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
        writer = _Writer(sub_dir / f"agent-{aid}.jsonl", SESSION_ID, aid)
        agent_writers[aid] = writer
        writer.user(start + 0.02, brief)
        steps = max(3, int(length * 2.2))
        mix = TOOL_MIX.get(atype, TOOL_MIX["general-purpose"])
        if atype == "general-purpose" and not writes:
            mix = TOOL_MIX["Explore"]
        scale = 1.6 if atype == "general-purpose" else 0.7
        for i in range(steps):
            at = start + 0.05 + (length - 0.2) * (i / steps)
            name = mix[i % len(mix)]
            args = {"file_path": f"/home/dev/lumen/src/auth/file{i % 5}.ts"} if name == "Read" else {}
            if name == "Bash":
                args = {"command": "npm test -- src/auth" if i % 2 else "rg -n passkey src"}
            if name == "Grep":
                args = {"pattern": "session", "path": "/home/dev/lumen/src"}
            if name == "WebFetch":
                args = {"url": "https://www.w3.org/TR/webauthn-3/"}
            block = {"type": "tool_use", "id": f"toolu_{aid}_{i}", "name": name, "input": args}
            writer.assistant(at, [block], _usage(rng, scale), meta["model"])
            writer.user(at + 0.01, [{"type": "tool_result", "tool_use_id": f"toolu_{aid}_{i}", "content": "ok"}])
            if writes and i in (steps // 3, steps // 2, (2 * steps) // 3):
                target = writes[[steps // 3, steps // 2, (2 * steps) // 3].index(i) % len(writes)]
                wid = f"toolu_{aid}_w{i}"
                writer.assistant(at + 0.02, [{"type": "tool_use", "id": wid, "name": "Write",
                                              "input": {"file_path": f"/home/dev/lumen/{target}", "content": "..."}}],
                                 _usage(rng, scale), meta["model"])
                writer.user(at + 0.03, [{"type": "tool_result", "tool_use_id": wid, "content": "ok"}])
        handback = {"type": "tool_use", "id": f"toolu_{aid}_hb", "name": "SubagentHandback", "input": {"message": result}}
        writer.assistant(end, [{"type": "text", "text": result}, handback], _usage(rng, 0.4), meta["model"])

    for minute, command in MAIN_COMMANDS:
        events.append((minute, "bash", command))

    events.sort(key=lambda e: e[0])
    for minute, kind, payload in events:
        if kind == "dispatch":
            owner, tool_id, atype, desc, brief, background = payload
            target = main if owner is main else agent_writers[owner]
            args = {"description": desc, "subagent_type": atype, "prompt": brief}
            if background:
                args["run_in_background"] = "true"
            target.assistant(minute, [{"type": "tool_use", "id": tool_id, "name": "Agent", "input": args}],
                             _usage(rng, 0.5), "claude-opus-5-5")
            if background:
                target.user(minute + 0.01, [{"type": "tool_result", "tool_use_id": tool_id, "content": "Async agent launched."}])
        elif kind == "result":
            owner, tool_id, result = payload
            target = main if owner == "main" else agent_writers[owner]
            target.user(minute, [{"type": "tool_result", "tool_use_id": tool_id, "content": [{"type": "text", "text": result}]}])
        elif kind == "notify":
            owner, tool_id, aid = payload
            target = main if owner == "main" else agent_writers[owner]
            target.put({"type": "queue-operation", "operation": "enqueue", "timestamp": _ts(minute),
                        "content": f"<task-notification>\n<task-id>{aid}</task-id>\n<tool-use-id>{tool_id}</tool-use-id>\n<status>completed</status>\n</task-notification>"})
        elif kind == "bash":
            bid = f"toolu_main_bash_{int(minute * 10)}"
            main.assistant(minute, [{"type": "tool_use", "id": bid, "name": "Bash", "input": {"command": payload}}],
                           _usage(rng, 0.6), "claude-opus-5-5")
            main.user(minute + 0.2, [{"type": "tool_result", "tool_use_id": bid, "content": "56 passed"}])
    main.assistant(105.0, [{"type": "text", "text": "Passkey sign-in is in, review findings fixed, 56 auth tests pass."}],
                   _usage(rng, 0.5), "claude-opus-5-5")
    main.close()
    for writer in agent_writers.values():
        writer.close()
    return main_path


def demo_started() -> datetime:
    return T0
