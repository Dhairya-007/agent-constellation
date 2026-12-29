<div align="center">

# ✦ Agent Constellation

**Your coding agent just ran eleven subagents. What did they actually do?**

Agent Constellation turns a Claude Code session into a night sky you can fly through, in 2D or 3D. Every subagent is a star on its own orbit. Its arc runs from the moment it was dispatched to the moment it returned. Underneath is a graded report on how well the work was split.

[![CI](https://github.com/Dhairya-007/agent-constellation/actions/workflows/ci.yml/badge.svg)](https://github.com/Dhairya-007/agent-constellation/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-338ced)
![Zero dependencies](https://img.shields.io/badge/dependencies-0-0aac23)
![Runs offline](https://img.shields.io/badge/network-none-9887ef)
[![License: MIT](https://img.shields.io/badge/license-MIT-f3d48a)](LICENSE)

[**Live demo**](https://dhairya-007.github.io/agent-constellation/) · [Install](#install) · [The delegation report](#the-delegation-report) · [Privacy](#privacy)

<img src="docs/img/replay.gif" width="560" alt="A replay: a gold hand sweeps clockwise and subagent arcs light up as they are dispatched, three explorers in parallel, a planner, three writers side by side, then a reviewer after a long gap">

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

One command, no install beyond Python, and nothing leaves your machine.

## Install

```bash
pipx install git+https://github.com/Dhairya-007/agent-constellation
```

or run it without installing:

```bash
uvx --from git+https://github.com/Dhairya-007/agent-constellation constellation
```

Then:

```bash
constellation            # opens your latest session that used subagents
constellation demo       # opens a made-up session, if you have none yet
```

## Four views of one session

### Sky

Time runs clockwise from the top.
- **Arcs:** each arc is one subagent, from its dispatch (the shape) to its return (the ring).
- **Orbits:** agents that overlap in time get separate orbits, so parallel work fans out and serial work stays on one ring.
- **Nesting:** a subagent spawned by another subagent orbits further out, tied to its parent.
- **Idle time:** long stretches with no subagents are squeezed, so the busy parts get the room. One click turns this off.

Click any star to read its brief and its return.

<img src="docs/img/agent.png" alt="The sky view with one writer selected; the side panel shows its model, timing, token breakdown, tool calls, the three files it wrote, and its full brief">

### 3D

The same session as a tower of light you can fly around. Time spirals upward: one full turn is the whole session. The main thread is the spine, and each subagent climbs its own orbit beside the others that ran with it. A replay raises a gold disc through the tower and lights each agent as it starts.

- **Drag** to orbit, with inertia. **Scroll** to zoom. **Double-click** to reset.
- **Hover** a star to see what it did. **Click** it and the camera flies round to face it while the rest fade back.
- It's plain canvas: no WebGL library and no dependency. It turns slowly on its own until you touch it, and stays still under reduced motion.

<img src="docs/img/galaxy.gif" width="480" alt="The 3D view turning slowly: a vertical gold spine with subagent arcs spiralling up around it, three parallel writers climbing side by side, a reviewer and a fix-up near the top">

### Timeline

The same agents as rows, with durations and token counts. A red dot marks a writer that shared a file with another writer running at the same time.

<img src="docs/img/timeline.png" alt="A Gantt-style timeline of eleven subagents; the review agent is selected and its brief and return show in the side panel">

### Delegation report

Eight checks, sorted worst first. Each one says what it found and why it matters, and lists the evidence.

<img src="docs/img/report.png" alt="The delegation report: grade B, one fail for two writers on one file, two checks worth a look, and five passes">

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
| `constellation` | Same as `constellation view latest` |
| `constellation list` | Sessions that used subagents, newest first, with their grades |
| `constellation view [SESSION]` | Writes the interactive page and opens it. `SESSION` is `latest`, an id prefix such as `5e55a0de`, or a path to a `.jsonl` file |
| `constellation view -o sky.html --no-open` | Writes the page somewhere specific, without opening a browser |
| `constellation view --redact` | Leaves out every brief, return, command and full path, for sharing |
| `constellation score [SESSION]` | The report in the terminal. `--json` for machines, `--min 80` exits 2 below 80% |
| `constellation demo` | A made-up session, to see the viewer without a transcript of your own |

`--root DIR` points any command at a different transcripts folder (default `~/.claude/projects`).

## Privacy

- **Local only.** It reads files on your disk and makes no network calls. The page it writes is one self-contained HTML file with no external scripts, fonts or trackers.
- **Your words stay in the file.** Briefs and returns are embedded in the page so you can read them. Treat the file like the transcript it came from.
- **Redact before you share.** `--redact` keeps the shape of the session (timing, types, tokens, tools, grades) and replaces each brief and return with its length and a short hash. It cuts file paths to their last part and leaves out the session title and commands.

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
python -m unittest discover -s tests -t .
python -m constellation demo
```

The tests and the live demo run on `constellation/demo.py`, which writes an invented session in the real on-disk format. No real transcript is in this repository.

## License

[MIT](LICENSE)
