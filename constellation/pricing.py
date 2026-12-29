"""What a session cost, from the token counts already in the transcript.

Prices are USD per million tokens, copied from Anthropic's pricing page on the
date in PRICES_AS_OF. They change. `constellation cost` prints that date, and
an override file replaces any row:

    ~/.config/agent-constellation/pricing.json
    {"claude-opus-5-5": {"input": 4, "cache_write_5m": 5,
                         "cache_write_1h": 8, "cache_read": 0.20, "output": 20}}

Three things this cannot know from a transcript, each handled explicitly
rather than guessed:

* **Cache TTL.** A transcript records `cache_creation_input_tokens` but not
  whether the write was a 5-minute or 1-hour cache. The 5-minute rate is the
  default because it is the API's; `--cache-ttl 1h` prices the other way.
* **Haiku 5.5 tiers.** It bills one rate up to a 100,000-token prompt and
  roughly five times that above it. The lower tier is used, so a session with
  very long Haiku prompts is under-counted.
* **Unknown models.** A model with no row is reported as unpriced, never
  priced at zero. A missing row should look like a gap, not like free work.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from .parse import Tokens

#: Where the numbers below came from, and when they were read.
PRICES_SOURCE = "https://platform.claude.com/docs/en/about-claude/pricing"
PRICES_AS_OF = "2026-12-29"

#: Models whose usage is recorded but which are not billed as model tokens.
UNBILLED = frozenset({"<synthetic>"})


@dataclass(frozen=True)
class Price:
    """USD per million tokens."""

    input: float
    cache_write_5m: float
    cache_write_1h: float
    cache_read: float
    output: float


PRICES: dict = {
    # Fable / Mythos
    "claude-fable-5-2": Price(8, 10, 16, 0.20, 40),
    "claude-mythos-5-2": Price(8, 10, 16, 0.20, 40),
    "claude-fable-5-1": Price(10, 12.50, 20, 0.25, 50),
    "claude-mythos-5-1": Price(10, 12.50, 20, 0.25, 50),
    "claude-fable-5": Price(10, 12.50, 20, 1, 50),
    "claude-mythos-5": Price(10, 12.50, 20, 1, 50),
    # Opus
    "claude-opus-5-6": Price(4, 5, 8, 0.20, 20),
    "claude-opus-5-5": Price(4, 5, 8, 0.20, 20),
    "claude-opus-5": Price(5, 6.25, 10, 0.50, 25),
    "claude-opus-4-8": Price(5, 6.25, 10, 0.50, 25),
    "claude-opus-4-7": Price(5, 6.25, 10, 0.50, 25),
    "claude-opus-4-6": Price(5, 6.25, 10, 0.50, 25),
    "claude-opus-4-5": Price(5, 6.25, 10, 0.50, 25),
    # Sonnet
    "claude-sonnet-5-6": Price(2, 2.50, 4, 0.10, 10),
    "claude-sonnet-5-5": Price(2, 2.50, 4, 0.10, 10),
    "claude-sonnet-5": Price(2, 2.50, 4, 0.20, 10),
    "claude-sonnet-4-6": Price(3, 3.75, 6, 0.30, 15),
    # Haiku. The 5.5 row is the rate for prompts up to 100,000 tokens; above
    # that it is $0.50 / $0.625 / $1 / $0.05 / $2.50, which a transcript does
    # not let us distinguish per request.
    "claude-haiku-5-5": Price(0.10, 0.125, 0.20, 0.01, 0.50),
    "claude-haiku-4-5": Price(1, 1.25, 2, 0.10, 5),
}


def _override_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "agent-constellation" / "pricing.json"


def load_prices(path: Path | None = None) -> dict:
    """The built-in table, with any rows the user overrode on top."""
    table = dict(PRICES)
    path = path or _override_path()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return table
    if not isinstance(raw, dict):
        return table
    for model, row in raw.items():
        if not isinstance(row, dict):
            continue
        try:
            base = table.get(model)
            table[model] = Price(
                input=float(row.get("input", base.input if base else 0)),
                cache_write_5m=float(row.get("cache_write_5m", base.cache_write_5m if base else 0)),
                cache_write_1h=float(row.get("cache_write_1h", base.cache_write_1h if base else 0)),
                cache_read=float(row.get("cache_read", base.cache_read if base else 0)),
                output=float(row.get("output", base.output if base else 0)),
            )
        except (TypeError, ValueError):
            continue
    return table


def price_for(model: str, table: dict | None = None) -> Price | None:
    """The row for a model id, or None when there is no row for it."""
    if not model or model in UNBILLED:
        return None
    return (table if table is not None else PRICES).get(model)


def cost_of(tokens: Tokens, price: Price, cache_ttl: str = "5m") -> float:
    """USD for one bucket of tokens at one model's rates."""
    write_rate = price.cache_write_1h if cache_ttl == "1h" else price.cache_write_5m
    return (
        tokens.input * price.input
        + tokens.cache_write * write_rate
        + tokens.cache_read * price.cache_read
        + tokens.output * price.output
    ) / 1_000_000


def _blend(models, tokens: Tokens, table: dict, cache_ttl: str) -> dict:
    """Cost for one activity, split across the models it used.

    A transcript counts tokens for the whole activity but names a model per
    message, so there is no per-token attribution. Where one activity used
    several models the tokens are split in proportion to their message counts
    -- an estimate, and reported as one.

    Returns `cost`, `per_model` (model id -> {cost, tokens}), `unpriced` and
    `estimated`.
    """
    counts = {m: n for m, n in models.items() if n and m not in UNBILLED}
    if not counts:
        return {"cost": 0.0, "per_model": {}, "unpriced": [], "estimated": False}

    total_messages = sum(counts.values())
    cost = 0.0
    per_model: dict = {}
    unpriced = []
    for model, messages in counts.items():
        share = messages / total_messages
        slice_ = Tokens(
            input=tokens.input * share,
            cache_read=tokens.cache_read * share,
            cache_write=tokens.cache_write * share,
            output=tokens.output * share,
        )
        price = price_for(model, table)
        if price is None:
            unpriced.append(model)
            per_model[model] = {"cost": None, "tokens": slice_.total}
            continue
        model_cost = cost_of(slice_, price, cache_ttl)
        cost += model_cost
        per_model[model] = {"cost": model_cost, "tokens": slice_.total}
    return {
        "cost": cost,
        "per_model": per_model,
        "unpriced": unpriced,
        "estimated": len(counts) > 1,
    }


def session_cost(session, cache_ttl: str = "5m", table: dict | None = None) -> dict:
    """Cost of a session, broken down by agent and by model.

    Returns `total`, `main`, `agents` (one row each, largest first), `models`
    (totals per model id), `unpriced` (model ids with no row) and `estimated`
    (true when any activity blended several models).
    """
    table = table if table is not None else load_prices()
    unpriced: set = set()
    estimated = False
    by_model: dict = {}

    def absorb(part: dict) -> None:
        nonlocal estimated
        unpriced.update(part["unpriced"])
        estimated = estimated or part["estimated"]
        for model, row in part["per_model"].items():
            entry = by_model.setdefault(model, {"cost": 0.0, "tokens": 0, "priced": True})
            if row["cost"] is None:
                entry["priced"] = False
            else:
                entry["cost"] += row["cost"]
            entry["tokens"] += int(row["tokens"])

    main = _blend(session.main.models, session.main.tokens, table, cache_ttl)
    absorb(main)

    rows = []
    for agent in session.agents:
        part = _blend(agent.activity.models, agent.activity.tokens, table, cache_ttl)
        absorb(part)
        rows.append(
            {
                "id": agent.id,
                "type": agent.type,
                "description": agent.description,
                "model": agent.model,
                "tokens": agent.activity.tokens.total,
                "cost": part["cost"],
            }
        )
    rows.sort(key=lambda row: row["cost"], reverse=True)
    main_cost = main["cost"]

    return {
        "total": main_cost + sum(row["cost"] for row in rows),
        "main": main_cost,
        "agents": rows,
        "models": by_model,
        "unpriced": sorted(unpriced),
        "estimated": estimated,
        "cache_ttl": cache_ttl,
        "as_of": PRICES_AS_OF,
        "source": PRICES_SOURCE,
    }


def money(amount: float) -> str:
    """Dollars, at a precision that does not pretend to more than it knows."""
    if amount >= 100:
        return f"${amount:,.0f}"
    if amount >= 1:
        return f"${amount:.2f}"
    if amount >= 0.01:
        return f"${amount:.3f}"
    return f"${amount:.4f}"
