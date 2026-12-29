# Changelog

Notable changes to Agent Constellation.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `constellation cost` — what a session cost, per subagent and per model,
  from the token counts already in the transcript. Prices are a dated table
  with a link to their source and a `~/.config/agent-constellation/pricing.json`
  override. Cache reads are billed separately, which is where a long
  session's money actually goes.
- `constellation compare A B` — two sessions side by side: grade, the checks
  that moved, cost, duration and which subagent types appeared or vanished.
  For answering whether a change to CLAUDE.md helped.
- `constellation stats` — every session at once: spend over time, the checks
  you fail most often ranked by failure rate, and the subagent types you
  reach for.
- `constellation search` — find a session by what it said, wrote or ran.
  Substring by default, regex with `-e`, restrictable to one field.
- `constellation watch` — follow a running session in the terminal, one line
  per subagent dispatched and returned.
- `constellation score --markdown` — the delegation report as markdown, for
  pasting into a pull request.
- `CONTRIBUTING.md`, `SECURITY.md`, issue and pull request templates.
- A `Dockerfile`, for running the CLI against a mounted transcripts folder.

### Notes

- Cost figures assume 5-minute cache writes, because a transcript records
  how many cache-creation tokens were used but not which TTL bought them.
  `--cache-ttl 1h` prices the other way.
- Haiku 5.5 bills a higher rate above a 100,000-token prompt; the lower tier
  is used, so sessions with long Haiku prompts are under-counted.

## [0.2.0] - 2026-12-29

### Added

- The local app: every session in one browser view, live-refreshing while
  Claude Code writes, with a sidebar, the 2D sky, the 3D helix, a timeline
  and an inspector.

## [0.1.0] - 2026-12-29

### Added

- First release. Parse a Claude Code transcript, draw its subagents as a
  constellation, and grade how the work was split.

[Unreleased]: https://github.com/Dhairya-007/agent-constellation/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Dhairya-007/agent-constellation/releases/tag/v0.2.0
[0.1.0]: https://github.com/Dhairya-007/agent-constellation/releases/tag/v0.1.0
