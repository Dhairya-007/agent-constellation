<div align="center">

# ✦ Agent Constellation

**Your coding agent just ran eleven subagents. What did they actually do?**

Agent Constellation is a local app for your Claude Code sessions. Every subagent becomes a star: on a 2D sky, in a 3D tower of light you can fly around, and on a timeline. A graded report shows how well the work was split.

[![CI](https://github.com/Dhairya-007/agent-constellation/actions/workflows/ci.yml/badge.svg)](https://github.com/Dhairya-007/agent-constellation/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-338ced)
![No Python dependencies](https://img.shields.io/badge/python%20deps-0-0aac23)
![Runs offline](https://img.shields.io/badge/network-localhost%20only-9887ef)
[![License: MIT](https://img.shields.io/badge/license-MIT-5e6ad2)](LICENSE)

[**Live demo**](https://dhairya-007.github.io/agent-constellation/) · [Install](#install) · [The delegation report](#the-delegation-report) · [Privacy](#privacy)

<img src="docs/img/sky.png" alt="The Agent Constellation app: a sidebar of sessions with grades, a header with duration, subagent count, peak parallelism and tokens, the 2D sky in the middle and a session overview on the right">

</div>

## Why

Subagents make a coding agent faster. They also make it opaque. Several things happen out of sight:
- The parent writes a brief you never read.
- A child works for twenty minutes in a context you never see.
- Two children edit the same file at once, and one quietly wins.
- A review runs before the code it reviews is finished.

The transcripts are already on your disk. Agent Constellation reads them and shows you:

- **When** each subagent ran, and which ones ran side by side
- **What** each one was told, what it did, what it wrote and what it said back
- **How well** the work was split, as eight checks with the evidence for each

## Install

```bash
pipx install git+https://github.com/Dhairya-007/agent-constellation
constellation
```

That opens the app in your browser. It lists every session that used subagents, newest first, and keeps refreshing a session while Claude Code is still writing it. No Node, no build step and no Python packages: the app ships prebuilt inside the package.

No sessions yet? The app offers an invented one to look around. You can also try the [live demo](https://dhairya-007.github.io/agent-constellation/).

## The app

| | |
|---|---|
| **Sidebar** | Every session with its grade, agent count and tokens. A green dot marks a live session. Search, or press <kbd>⌘K</kbd> to jump. |
| **Sky** | Time runs clockwise. Each subagent is an arc from dispatch to return. Parallel agents get their own orbits, and long idle stretches are squeezed. |
| **3D** | A tower of light rendered in WebGL with bloom. Drag to orbit, scroll to zoom, right-drag to pan. Click a star and the camera flies to it. |
| **Timeline** | The same agents as rows. A red dot marks two writers on one file at the same time. |
| **Report** | Eight checks, worst first, each with its evidence. |
| **Inspector** | Any agent's brief and return, token breakdown, tool calls and the files it wrote. |

<kbd>1</kbd>–<kbd>4</kbd> switch views, <kbd>Space</kbd> replays the session, <kbd>←</kbd> <kbd>→</kbd> step through agents, <kbd>Esc</kbd> clears.

## The commands

The app is the default. These are for the terminal.

| | |
|---|---|
| `constellation cost` | What a session cost, per subagent and per model. Cache reads are billed separately, which is where a long session's money actually goes. |
| `constellation compare A B` | Two sessions side by side: grade, the checks that moved, cost, duration, which subagent types appeared. For "did that CLAUDE.md change help?" |
| `constellation stats` | Every session at once: spend over time, the checks you fail most often, the subagent types you reach for. |
| `constellation search PATTERN` | Find a session by what it said, wrote or ran. `-e` for regex, `-f` to pick a field. |
| `constellation watch` | Follow a running session in the terminal, a line per subagent out and back. |
| `constellation score --markdown` | The delegation report as markdown, for pasting into a pull request. Add `--redact` first. |

```console
$ constellation cost
             COST      TOKENS  AGENT
  main       $109  185,858,670  the main thread
           $0.024     364,872  web-fetch Research Zalando RESTful guidelines
           $0.015     162,635  web-fetch Research Twilio API conventions

  prices as of 2026-12-29, 5m cache writes
```

Prices are a dated table with a link to their source. Override any row in
`~/.config/agent-constellation/pricing.json`. Two things a transcript cannot
tell you, and the output says so rather than hiding them: it records how many
cache-creation tokens were used but not whether a 5-minute or 1-hour cache
bought them (`--cache-ttl 1h` prices the other way), and Haiku 5.5 bills more
above a 100,000-token prompt than the lower tier used here.

<table>
<tr>
<td width="50%"><img src="docs/img/replay.gif" alt="A replay in the sky view: a sweep moves clockwise and lights up each subagent arc as it is dispatched"></td>
<td width="50%"><img src="docs/img/galaxy.gif" alt="The 3D view orbiting slowly: subagent arcs spiral up a glowing spine, the parallel writers climbing side by side"></td>
</tr>
<tr><td align="center">Replay</td><td align="center">3D</td></tr>
</table>

<img src="docs/img/agent.png" alt="One writer selected: the other agents fade, and the inspector shows its model, timing, tokens, tools, the three files it wrote and its brief">

<img src="docs/img/timeline.png" alt="The timeline: eleven rows, two overlapping writers marked with red dots, and the review agent selected">

<img src="docs/img/report.png" alt="The delegation report: grade B with one fail, two checks worth a look and five passes">

## The delegation report

| Check | Looks for | Why it matters |
|---|---|---|
| **Independent work runs in parallel** | More than one subagent running at once, when there are three or more | Independent pieces finish sooner side by side |
| **One writer per file at a time** | Two subagents writing the same file while both are running | One quietly overwrites the other |
| **Briefs are self-contained** | Briefs under 300 characters, or briefs that never say what to bring back | A subagent knows only its brief |
| **Writers are told what they own** | Parallel writers whose brief sets no limit on what they may change | Fences keep writers out of each other's files |
| **Written work gets a second look** | A review subagent that starts after the writers it covers have finished | A reviewer that wrote nothing sees what the writer cannot |
| **Merged results are checked** | A build, test or lint command after the last writer finishes | Pieces that pass alone can still fail together |
| **Each subagent type fits its job** | General-purpose subagents that only read and searched | A read-only question is cheaper and safer on a read-only type |
| **Every subagent comes back** | Subagents that never finished or returned nothing | Unreturned work is unmerged work |

Each check scores pass (1), look (½) or fail (0). A check that doesn't apply is left out. The grade is the average.

These are heuristics over the transcript. They read how the work was split, not whether the work is right. That's why every finding carries its evidence: read it before you trust it or dismiss it.

## In the terminal

```console
$ constellation score
Add passkey sign-in to Lumen. Keep password login working, store credentials...
11 subagents, peak 4 at once, 1h45m  ->  grade B (75%)

 ✓ Independent work runs in parallel: Up to 4 subagents ran at the same time.
 ✗ One writer per file at a time: 1 file(s) had two writers at once.
     /home/dev/lumen/src/routes/auth.ts: written by Server: WebAuthn endpoints
     (general-purpose) and Storage: credentials table (general-purpose) while both were running.
 ✓ Briefs are self-contained: All 11 briefs are substantial and say what to bring back.
 ! Writers are told what they own: 1 of 3 writing briefs set no limits.
 ✓ Written work gets a second look: 1 review subagent(s) ran after the writers they cover finished.
 ✓ Merged results are checked: 2 build, test or lint command(s) ran after the last writer finished.
 ! Each subagent type fits its job: 1 general-purpose subagent(s) never changed or ran anything.
 ✓ Every subagent comes back: All 11 subagents returned a result.
```

| Command | What it does |
|---|---|
| `constellation` | Opens the app (same as `constellation serve`) |
| `constellation serve --port 7477 --no-open` | Starts the app on a fixed port without opening a browser |
| `constellation list` | Sessions that used subagents, newest first, with their grades |
| `constellation view [SESSION]` | Exports one session as a single self-contained HTML file. `SESSION` is `latest`, an id prefix such as `5e55a0de`, or a path to a `.jsonl` file |
| `constellation view -o sky.html --no-open` | Writes the page somewhere specific, without opening a browser |
| `constellation view --redact` | Leaves out every brief, return, command and full path, for sharing |
| `constellation score [SESSION]` | The report in the terminal. `--json` for machines, `--min 80` exits 2 below 80% |
| `constellation demo` | A made-up session, to see the viewer without a transcript of your own |

`--root DIR` points any command at a different transcripts folder (default `~/.claude/projects`).

## Privacy

- **This machine only.** The app's server listens on `127.0.0.1`. Every data request must carry a random token that is minted at start-up and passed in the URL fragment, so it never reaches a log or a referrer. Requests that name any other host are refused, which blocks DNS-rebinding pages. No CORS headers are sent, so other sites can't read the data.
- **No network.** It makes no outside calls. The app ships with no external scripts, fonts or trackers, and a strict Content Security Policy enforces that.
- **Your words stay yours.** Briefs and returns are shown in full, because that's the point. Treat an exported file like the transcript it came from.
- **Redact before you share.** `constellation view --redact` keeps the shape of a session (timing, types, tokens, tools, grades). It replaces each brief and return with its length and a short hash, cuts paths to their last part, and leaves out the title and commands.

## How it reads a session

Claude Code keeps each session as `~/.claude/projects/<project>/<session-id>.jsonl`. Each subagent gets `<session-id>/subagents/agent-<id>.jsonl` and a small `.meta.json` with its type, description and the id of the tool call that launched it. Agent Constellation:

- matches each subagent to its dispatch, which holds the brief
- takes the return time from the tool result, or from the completion notice for background agents
- follows the parent session when a continued session keeps subagents from an earlier transcript
- reads the parent chain of nested subagents
- counts the tokens of each API message once, even when it is written as several records

This file layout is not a published contract. Every field is read as optional: a record it does not understand is skipped, never fatal. If a Claude Code update breaks something, please [open an issue](https://github.com/Dhairya-007/agent-constellation/issues) with the version from `claude --version`.

## Develop

```bash
git clone https://github.com/Dhairya-007/agent-constellation
cd agent-constellation
python -m unittest discover -s tests -t .      # parser, checks, CLI and server
cd web && npm install && npm run dev            # the app with hot reload
python -m constellation serve --port 7477       # in another terminal: the API it talks to
./scripts/build-demo.sh                         # rebuild the packaged app and the live demo
```

The app is React, TypeScript and Three.js, built with Vite into `constellation/web/`. CI checks that the committed build matches the source. The tests, screenshots and live demo all run on `constellation/demo.py`, which writes an invented session in the real on-disk format. No real transcript is in this repository.

## License

[MIT](LICENSE)
