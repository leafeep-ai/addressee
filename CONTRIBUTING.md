# Contributing

Thanks for taking the time. addressee is small on purpose, and contributions that keep it
that way are the easiest to merge.

## Setup

```sh
git clone https://github.com/leafeep-ai/addressee
cd addressee
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Before you open a pull request

```sh
ruff check . && ruff format --check .
mypy
pytest
```

All three run in CI on Python 3.10 through 3.14.

## What fits

- **Bug fixes**, with a test that fails without the fix.
- **Eval cases.** A real message that was routed wrong is the most useful thing you can
  send. Add it to `evals/cases.json` with the answer you can defend.
- **Rules** that are general enough for most rooms. Rules specific to one product are
  better kept in your own code, which is exactly what the `rules=` argument is for.
- **Recipes** in `examples/` for wiring up a model or a chat platform, as long as you have
  run them.

## What does not fit

- **Model clients inside the package.** The library ships no provider code and has no
  dependencies. Judges live in `examples/` as recipes, or in your project.
- **State.** addressee does not store threads, users or history.
- **Deciding what an agent says.** The library answers "who", never "what".

If you are unsure whether an idea fits, open an issue first and describe the situation it
came from.

## Prompt changes

A change to `INSTRUCTIONS` or `EXAMPLES` changes behaviour for everyone. Include the output
of `python evals/run.py <your judge>` before and after, and say which model you ran.

## Releases

addressee is distributed from GitHub and is not published to PyPI. Maintainers bump
`__version__` in `src/addressee/__init__.py`, add a section to `CHANGELOG.md`, update the
tag in the README's install commands, tag `vX.Y.Z` and publish a GitHub release.
