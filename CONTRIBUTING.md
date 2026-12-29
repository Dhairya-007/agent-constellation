# Contributing

Thanks for looking. This is a small codebase with two firm constraints, and
knowing them up front saves a rejected pull request.

## The two constraints

**No Python dependencies.** `pyproject.toml` has an empty `dependencies` list
and it stays that way. The tool reads a local file and renders HTML; anything
needed beyond the standard library is almost certainly a sign the feature is
too big. The web viewer is built separately and committed prebuilt, so the
package installs with no Node and no build step.

**Nothing leaves the machine.** No telemetry, no update check, no remote
fetch. The server binds `127.0.0.1` and nothing else. A change that opens a
socket to anywhere is a change that needs a very good reason in its commit
message.

## Running it

```bash
git clone https://github.com/Dhairya-007/agent-constellation
cd agent-constellation
python -m constellation demo          # a made-up session, no transcripts read
python -m unittest discover -s tests -t .
```

Python 3.10 or newer. CI runs 3.10 through 3.14 on Linux, plus macOS and
Windows on 3.13, so avoid anything newer than 3.10 can parse.

The tests use `write_demo()`, which builds a synthetic transcript in a
temporary directory. **No test may read `~/.claude`.** A test that depends on
the machine it runs on is a test that fails for the next person.

## The web viewer

`web/` is TypeScript built with Vite into `constellation/web/`, which is
committed. If you change `web/src`, rebuild and commit both:

```bash
cd web && npm ci && npm run build
```

CI fails if the committed build does not match the source.

## What a good change looks like

- **One thing per pull request.** Two features are two pull requests.
- **A test that fails before and passes after.** For a parsing change, add a
  case to the demo transcript.
- **A commit message that says why, not what.** The diff says what.

## Checks on the delegation report

`score.py` holds heuristics over a transcript, not verdicts on the work. Each
returns a status and the evidence that decided it, so a reader can disagree.
A new check needs all three: the rule, the evidence it cites, and the case in
the demo session that exercises it.

Be wary of a check that is right about your own habits and wrong about
everyone else's. If it cannot cite evidence from the transcript, it is an
opinion rather than a check.

## Prices

`pricing.py` carries a table of USD per million tokens with the date it was
read and a link to the source. When you update it, update `PRICES_AS_OF` in
the same commit. Do not add a row from memory — open the pricing page.
