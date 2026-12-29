"""Command line: list sessions, open one as a constellation, or score it."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
import webbrowser
from datetime import datetime
from pathlib import Path

from . import __version__
from .parse import default_root, find_sessions, load_session, resolve
from .compare import compare
from .pricing import PRICES_AS_OF, load_prices, money, session_cost
from .render import markdown_report, session_data, write_html
from .score import report
from .search import FIELDS, group, search
from .stats import collect, weakest_checks
from .watch import follow

MARK = {"pass": "\u2713", "warn": "!", "fail": "\u2717", "skip": "-"}
ASCII_MARK = {"pass": "+", "warn": "!", "fail": "x", "skip": "-"}


def _marks() -> dict:
    """Check marks the console can print; Windows consoles may use cp1252."""
    try:
        "".join(MARK.values()).encode(sys.stdout.encoding or "ascii")
        return MARK
    except (UnicodeEncodeError, LookupError):
        return ASCII_MARK
COLOR = {"pass": "32", "warn": "33", "fail": "31", "skip": "90"}


def _paint(text: str, code: str, enabled: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if enabled else text


def _encodable(text: str) -> bool:
    """Whether stdout can print this. Windows consoles may still be cp1252."""
    try:
        text.encode(sys.stdout.encoding or "ascii")
        return True
    except (UnicodeEncodeError, LookupError):
        return False


#: Block and dot, with ASCII that survives a cp1252 console.
BAR_GLYPHS = ("\u2588", "\u00b7")
ASCII_BAR_GLYPHS = ("#", ".")


def _duration(seconds: float | None) -> str:
    if not seconds or seconds < 0:
        return "-"
    minutes, sec = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    if minutes:
        return f"{minutes}m{sec:02d}s"
    return f"{sec}s"


def cmd_list(args) -> int:
    sessions = find_sessions(args.root)
    if not sessions:
        print("No Claude Code sessions with subagents were found under", args.root or default_root())
        return 1
    print(f"{'SESSION':<10} {'WHEN':<17} {'AGENTS':>6}  {'GRADE':<5} TITLE")
    for path, count, mtime in sessions[: args.limit]:
        when = datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M")
        grade = "  "
        title = ""
        if not args.fast:
            session = load_session(path)
            grade = report(session)["grade"]
            title = session.title
        print(f"{path.stem[:8]:<10} {when:<17} {count:>6}  {grade:<5} {title[:70]}")
    if len(sessions) > args.limit:
        print(f"... {len(sessions) - args.limit} more; use --limit to see them")
    return 0


def cmd_view(args) -> int:
    path = resolve(args.session, args.root)
    session = load_session(path)
    if args.out:
        out = Path(args.out)
    else:
        out = Path(tempfile.gettempdir()) / "agent-constellation" / f"{session.id}.html"
    write_html(session, out, redact=args.redact)
    print(f"Wrote {out}  ({len(session.agents)} subagents, grade {report(session)['grade']})")
    if not args.redact:
        print("This file holds the full briefs and returns. Use --redact before sharing it.")
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())
    return 0


def cmd_score(args) -> int:
    path = resolve(args.session, args.root)
    session = load_session(path)
    if args.json:
        data = session_data(session, redact=args.redact)
        print(json.dumps(data if args.full else data["report"], indent=2))
        return 0
    if args.markdown:
        text = markdown_report(session, redact=args.redact, evidence=args.evidence)
        # The emoji belong in the markdown; a cp1252 console does not have
        # them. Falling back keeps the command usable where piping to a file
        # would have worked but printing would have raised.
        print(text if _encodable(text) else markdown_report(
            session, redact=args.redact, evidence=args.evidence, ascii_marks=True
        ))
        return 0
    rep = report(session)
    tty = sys.stdout.isatty() and not args.no_color
    score = "-" if rep["score"] is None else f"{rep['score'] * 100:.0f}%"
    print(f"{session.title}")
    print(
        f"{len(session.agents)} subagents, peak {rep['peak']} at once, "
        f"{_duration((session.end or 0) - (session.start or 0))}  ->  "
        f"grade {_paint(rep['grade'], '1', tty)} ({score})\n"
    )
    marks = _marks()
    for check in rep["checks"]:
        status = check["status"]
        print(f" {_paint(marks[status], COLOR[status], tty)} {check['title']}: {check['summary']}")
        for line in check["evidence"][: args.evidence]:
            print(f"     {_paint(line, '90', tty)}")
    if args.min is not None and rep["score"] is not None and rep["score"] * 100 < args.min:
        return 2
    return 0


def cmd_cost(args) -> int:
    path = resolve(args.session, args.root)
    session = load_session(path)
    data = session_cost(session, cache_ttl=args.cache_ttl, table=load_prices())

    if args.json:
        print(json.dumps(data, indent=2))
        return 0

    tty = sys.stdout.isatty() and not args.no_color
    print(f"{session.title}")
    print(f"{money(data['total'])} across {len(session.agents)} subagents\n")

    print(f"  {'':<4} {'COST':>9}  {'TOKENS':>10}  AGENT")
    print(f"  {'main':<4} {money(data['main']):>9}  {session.main.tokens.total:>10,}  the main thread")
    for row in data["agents"][: args.limit]:
        name = row["description"] or row["type"]
        print(
            f"  {'':<4} {money(row['cost']):>9}  {row['tokens']:>10,}  "
            f"{_paint(row['type'], '36', tty)} {name[:46]}"
        )
    if len(data["agents"]) > args.limit:
        rest = sum(r["cost"] for r in data["agents"][args.limit :])
        print(f"  {'':<4} {money(rest):>9}  {'':>10}  ... {len(data['agents']) - args.limit} more")

    if len(data["models"]) > 1:
        print("\n  by model")
        for model, row in sorted(data["models"].items(), key=lambda kv: -kv[1]["cost"]):
            shown = money(row["cost"]) if row["priced"] else "unpriced"
            print(f"  {'':<4} {shown:>9}  {row['tokens']:>10,}  {model}")

    notes = [f"prices as of {data['as_of']}, {args.cache_ttl} cache writes"]
    if data["estimated"]:
        notes.append("an agent used more than one model, so its tokens were split by message count")
    if data["unpriced"]:
        notes.append("no price for " + ", ".join(data["unpriced"]))
    print("\n  " + _paint("; ".join(notes), "90", tty))
    print(_paint(f"  {data['source']}", "90", tty))
    return 0


def _delta(metric, tty) -> str:
    """A signed change, coloured green when it went the right way."""
    if metric["delta"] is None or not metric["delta"]:
        return _paint("unchanged", "90", tty)
    key, delta = metric["key"], metric["delta"]
    if key == "score":
        text = f"{delta * 100:+.0f} points"
    elif key == "cost":
        text = ("+" if delta > 0 else "-") + money(abs(delta)).lstrip("$").join(("$", ""))
    elif key == "duration":
        text = ("+" if delta > 0 else "-") + _duration(abs(delta))
    elif key == "tokens":
        text = f"{delta:+,}"
    else:
        text = f"{delta:+d}"
    colour = {"better": "32", "worse": "31"}.get(metric["verdict"], "0")
    return _paint(text, colour, tty)


def cmd_compare(args) -> int:
    before = load_session(resolve(args.before, args.root))
    after = load_session(resolve(args.after, args.root))
    data = compare(before, after, cache_ttl=args.cache_ttl)

    if args.json:
        print(json.dumps(data, indent=2, default=str))
        return 0

    tty = sys.stdout.isatty() and not args.no_color
    a, b = data["before"], data["after"]
    print(f"before  {a['id'][:8]}  {a['title'][:60]}")
    print(f"after   {b['id'][:8]}  {b['title'][:60]}\n")

    def show(value, key):
        if value is None:
            return "-"
        if key == "score":
            return f"{value * 100:.0f}%"
        if key == "cost":
            return money(value)
        if key == "duration":
            return _duration(value)
        if key == "tokens":
            return f"{value:,}"
        return str(value)

    print(f"  {'':<10} {'BEFORE':>13} {'AFTER':>13}   CHANGE")
    for metric in data["metrics"]:
        key = metric["key"]
        print(
            f"  {key:<10} {show(metric['before'], key):>13} "
            f"{show(metric['after'], key):>13}   {_delta(metric, tty)}"
        )

    if data["checks"]:
        print("\n  checks that moved")
        for check in data["checks"]:
            colour = {"better": "32", "worse": "31"}.get(check["verdict"], "90")
            move = _paint(f"{check['before']} -> {check['after']}", colour, tty)
            print(f"    {check['title']}: {move}")
            print(f"      {_paint(check['summary'][:88], '90', tty)}")
    else:
        print("\n  " + _paint("no check changed status", "90", tty))

    if data["types"]:
        print("\n  subagent types")
        for row in data["types"]:
            print(f"    {row['type']:<24} {row['before']:>3} -> {row['after']:<3} ({row['delta']:+d})")

    print(
        "\n  "
        + _paint(
            "two runs are not a measurement: task, codebase and luck all differ between them",
            "90",
            tty,
        )
    )
    return 0


def _bar(fraction: float, width: int = 18) -> str:
    full, empty = BAR_GLYPHS if _encodable("".join(BAR_GLYPHS)) else ASCII_BAR_GLYPHS
    filled = int(round(max(0.0, min(1.0, fraction)) * width))
    return full * filled + empty * (width - filled)


def cmd_stats(args) -> int:
    data = collect(args.root, limit=args.limit, cache_ttl=args.cache_ttl, by=args.by)
    if args.json:
        print(json.dumps(data, indent=2, default=str))
        return 0
    if not data["count"]:
        print("No sessions with subagents were found under", args.root or default_root())
        return 1

    tty = sys.stdout.isatty() and not args.no_color
    mean = data["mean_score"]
    print(
        f"{data['count']} sessions, {data['agents']} subagents, "
        f"{data['tokens']:,} tokens, {money(data['cost'])}"
    )
    if mean is not None:
        print(f"mean delegation score {mean * 100:.0f}%\n")
    else:
        print()

    print(f"  {'PERIOD':<10} {'SESSIONS':>8} {'AGENTS':>7} {'COST':>9}  SCORE")
    for period in data["periods"]:
        score = period["score"]
        bar = _bar(score) if score is not None else ""
        shown = f"{score * 100:3.0f}%" if score is not None else "   -"
        print(
            f"  {period['period']:<10} {period['sessions']:>8} {period['agents']:>7} "
            f"{money(period['cost']):>9}  {shown} {_paint(bar, '36', tty)}"
        )

    weak = [row for row in weakest_checks(data) if row["fail"] or row["warn"]]
    if weak:
        print("\n  checks you fail most often")
        for row in weak:
            print(
                f"    {row['title'][:46]:<46} "
                f"{row['fail']} fail, {row['warn']} warn of {row['applied']}"
            )
    else:
        print("\n  " + _paint("no check has failed in these sessions", "90", tty))

    if data["types"]:
        print("\n  subagent types you reach for")
        top = data["types"].most_common(args.top)
        widest = max(n for _, n in top)
        for name, n in top:
            print(f"    {name[:26]:<26} {n:>4}  {_paint(_bar(n / widest, 24), '35', tty)}")

    if data["skipped"]:
        print(
            "\n  "
            + _paint(f"{len(data['skipped'])} session(s) could not be read", "33", tty)
        )
    print(
        "\n  "
        + _paint(f"prices as of {PRICES_AS_OF}, {args.cache_ttl} cache writes", "90", tty)
    )
    return 0


def cmd_search(args) -> int:
    hits = search(
        args.pattern,
        args.root,
        regex=args.regex,
        ignore_case=not args.case_sensitive,
        fields=args.field or FIELDS,
        limit=args.limit,
    )
    if args.json:
        print(json.dumps([h.__dict__ for h in hits], indent=2))
        return 0
    if not hits:
        print(f"No session mentions {args.pattern!r}")
        return 1

    tty = sys.stdout.isatty() and not args.no_color
    sessions = group(hits)
    for entry in sessions:
        when = datetime.fromtimestamp(entry["when"]).strftime("%Y-%m-%d %H:%M")
        print(f"\n{_paint(entry['id'][:8], '1', tty)}  {when}  {entry['title'][:58]}")
        for hit in entry["hits"][: args.per_session]:
            where = _paint(f"{hit.field:<7}", "36", tty)
            who = f"{hit.agent[:24]:<24}" if hit.agent else " " * 24
            print(f"  {where} {who} {hit.line}")
        if len(entry["hits"]) > args.per_session:
            print(f"  {'':<7} {'':<24} ... {len(entry['hits']) - args.per_session} more here")
    print(
        f"\n{len(hits)} hit(s) in {len(sessions)} session(s)"
    )
    return 0


def cmd_watch(args) -> int:
    try:
        follow(args.session, args.root, interval=args.interval, idle_timeout=args.idle_timeout)
    except KeyboardInterrupt:
        print()
    return 0


def cmd_demo(args) -> int:
    from .demo import write_demo

    root = Path(tempfile.mkdtemp(prefix="constellation-demo-"))
    path = write_demo(root)
    session = load_session(path)
    out = Path(args.out) if args.out else root / "demo.html"
    write_html(session, out)
    print(f"Wrote {out}  (a made-up session; no real transcript was read)")
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())
    return 0


def cmd_serve(args) -> int:
    from .server import serve

    return serve(args.root, port=args.port, open_browser=not args.no_open)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="constellation",
        description="See how a Claude Code session delegated its work to subagents.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--root", type=Path, help="transcripts folder (default ~/.claude/projects)")
    sub = parser.add_subparsers(dest="command")

    p = sub.add_parser("serve", help="open the app: every session, live, in your browser (the default)")
    p.add_argument("--port", type=int, default=0, help="port on 127.0.0.1 (default: any free port)")
    p.add_argument("--no-open", action="store_true", help="start the server without opening a browser")
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("list", help="list sessions that spawned subagents, newest first")
    p.add_argument("-n", "--limit", type=int, default=15)
    p.add_argument("--fast", action="store_true", help="skip grading, just list")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("view", help="export one session as a single self-contained HTML file")
    p.add_argument("session", nargs="?", default="latest", help="'latest', a session id prefix, or a .jsonl path")
    p.add_argument("-o", "--out", help="where to write the HTML file")
    p.add_argument("--redact", action="store_true", help="drop briefs, returns and full paths, for sharing")
    p.add_argument("--no-open", action="store_true", help="write the file without opening a browser")
    p.set_defaults(func=cmd_view)

    p = sub.add_parser("score", help="print the delegation report in the terminal")
    p.add_argument("session", nargs="?", default="latest")
    p.add_argument("--json", action="store_true", help="print the report as JSON")
    p.add_argument(
        "--markdown", action="store_true", help="print the report as markdown, for a PR comment"
    )
    p.add_argument("--full", action="store_true", help="with --json, print every agent too")
    p.add_argument("--redact", action="store_true")
    p.add_argument("--evidence", type=int, default=3, help="evidence lines per check (default 3)")
    p.add_argument("--min", type=float, help="exit 2 when the score is below this percentage")
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("cost", help="what a session cost, per subagent and per model")
    p.add_argument("session", nargs="?", default="latest")
    p.add_argument("--json", action="store_true", help="print the breakdown as JSON")
    p.add_argument("-n", "--limit", type=int, default=12, help="agents to list (default 12)")
    p.add_argument(
        "--cache-ttl",
        choices=("5m", "1h"),
        default="5m",
        help="which cache-write rate to use; a transcript does not record it (default 5m)",
    )
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_cost)

    p = sub.add_parser("compare", help="two sessions side by side: grade, checks, cost")
    p.add_argument("before", help="'latest', a session id prefix, or a .jsonl path")
    p.add_argument("after", help="'latest', a session id prefix, or a .jsonl path")
    p.add_argument("--json", action="store_true")
    p.add_argument("--cache-ttl", choices=("5m", "1h"), default="5m")
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("stats", help="every session at once: spend, grades and habits over time")
    p.add_argument("-n", "--limit", type=int, help="only the N newest sessions")
    p.add_argument("--by", choices=("day", "week", "month"), default="week")
    p.add_argument("--top", type=int, default=8, help="subagent types to list (default 8)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--cache-ttl", choices=("5m", "1h"), default="5m")
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_stats)

    p = sub.add_parser("search", help="find a session by what it said, wrote or ran")
    p.add_argument("pattern")
    p.add_argument("-e", "--regex", action="store_true", help="treat the pattern as a regex")
    p.add_argument("-s", "--case-sensitive", action="store_true")
    p.add_argument(
        "-f",
        "--field",
        action="append",
        choices=FIELDS,
        help="only search this field; repeatable (default: all)",
    )
    p.add_argument("-n", "--limit", type=int, help="stop after N matching sessions")
    p.add_argument("--per-session", type=int, default=6, help="hits to show per session")
    p.add_argument("--json", action="store_true")
    p.add_argument("--no-color", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("watch", help="follow a running session in the terminal")
    p.add_argument("session", nargs="?", default="latest")
    p.add_argument("--interval", type=float, default=2.0, help="seconds between checks")
    p.add_argument(
        "--idle-timeout",
        type=float,
        default=900.0,
        help="stop after this many quiet seconds (default 900; 0 to never stop)",
    )
    p.set_defaults(func=cmd_watch)

    p = sub.add_parser("demo", help="draw a made-up session, to see what the viewer does")
    p.add_argument("-o", "--out")
    p.add_argument("--no-open", action="store_true")
    p.set_defaults(func=cmd_demo)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        args = parser.parse_args([*(argv if argv is not None else sys.argv[1:]), "serve"])
    try:
        return args.func(args)
    except LookupError as err:
        print(f"constellation: {err}", file=sys.stderr)
        return 1
    except BrokenPipeError:
        return 0
