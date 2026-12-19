# Notes for coding agents

addressee decides which AI agent, if any, should react to a chat message. Read
`docs/design.md` before changing behaviour: several things that look like omissions are
decisions.

## Layout

- `src/addressee/core.py`: value types and `Router` (rules, then judge, then fallback).
- `src/addressee/rules.py`: the built-in rules. A rule is `Turn -> Decision | None`.
- `src/addressee/prompt.py`: `Prompt` renders a `Turn` into an `Ask`.
- `examples/`: copyable recipes. Not part of the package.
- `evals/`: labeled cases and a runner that scores any judge.

## Invariants

- The package has zero dependencies and imports no model SDK. Do not add either.
- It is distributed from GitHub tags, not PyPI. Do not add a publishing workflow.
- `route()` never raises because a judge failed. Failures become a fallback decision.
- `Ask.system` must not depend on the message, or prompt caching breaks.
- Public types are frozen dataclasses. There are no base classes to inherit from.

## Checks

```sh
ruff check . && ruff format --check . && mypy && pytest
```
