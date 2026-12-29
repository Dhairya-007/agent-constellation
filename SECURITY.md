# Security

## What this tool can see

Agent Constellation reads Claude Code transcripts from `~/.claude/projects`.
Those files contain the full text of your sessions: prompts, file contents an
agent read or wrote, shell commands, and anything you pasted. Assume a
transcript holds secrets, because sooner or later one will.

## What it does with them

- **Reads, never writes.** It opens transcripts read-only. It never modifies
  or deletes one.
- **Stays on the machine.** No telemetry, no update check, no remote request
  of any kind. The package has no Python dependencies, so there is no
  third-party code in the path either.
- **Binds localhost only.** `constellation serve` listens on `127.0.0.1` on a
  free port. It is not reachable from your network.

## The sharp edge: exported HTML

`constellation view` writes a self-contained HTML file. **By default that file
contains the full briefs, returns and absolute paths** from the session,
because that is what makes it useful to you.

It is not safe to share as-is. Use `--redact`, which drops briefs, returns and
full paths:

```bash
constellation view latest --redact -o share.html
```

`score --markdown --redact` does the same for a report you are pasting into a
pull request. Both say in their output which way they went, so you can tell
from the artefact rather than having to remember.

Redaction is a blunt instrument. It removes the fields most likely to carry
secrets; it cannot find a key you pasted into a filename. **Read what you are
about to share.**

## Reporting a vulnerability

Open a [security advisory](https://github.com/Dhairya-007/agent-constellation/security/advisories/new),
which is private, rather than a public issue.

Things worth reporting, in rough order of how much they would worry me:

- Anything that sends transcript content off the machine.
- A path where `--redact` leaves sensitive data in the output.
- The local server being reachable from another host, or serving a file from
  outside the transcripts folder.
- HTML or script injection into the viewer from transcript content — a
  transcript is untrusted input, since anything you pasted into a session
  ends up in one.

This is a personal project with no paid maintainer, so there is no response
SLA. I will acknowledge a report when I see it.
