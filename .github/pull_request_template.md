## What this changes

<!-- And why. The diff already says what. -->

## Checks

- [ ] `python -m unittest discover -s tests -t .` passes
- [ ] A test fails before this change and passes after
- [ ] No new Python dependency (`pyproject.toml` stays empty)
- [ ] Nothing new reaches the network
- [ ] No test reads `~/.claude`
- [ ] If `web/src` changed, the rebuilt `constellation/web` is committed
