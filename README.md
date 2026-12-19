<p align="center">
  <a href="https://github.com/leafeep-ai/addressee">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/leafeep-ai/addressee/main/assets/logo-dark.svg">
      <img src="https://raw.githubusercontent.com/leafeep-ai/addressee/main/assets/logo-light.svg" alt="addressee" width="300">
    </picture>
  </a>
</p>

<p align="center">
  <strong>Speak when spoken to.</strong><br>
  Decides which AI agent, if any, should answer a message nobody tagged.
</p>

<p align="center">
  <a href="https://github.com/leafeep-ai/addressee/actions/workflows/ci.yml"><img src="https://github.com/leafeep-ai/addressee/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%20%E2%80%93%203.14-3776AB" alt="Python 3.10 to 3.14">
  <img src="https://img.shields.io/badge/dependencies-0-2EA043" alt="Zero dependencies">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-0E1116" alt="MIT license"></a>
</p>

---

Agents that answer only when @mentioned feel like commands. Agents that read everything
talk over each other, and over people. `addressee` answers one question per message:
**who is this for, one of the agents or nobody?**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/leafeep-ai/addressee/main/assets/decisions-dark.svg">
    <img src="https://raw.githubusercontent.com/leafeep-ai/addressee/main/assets/decisions-light.svg" alt="A thread of five messages. A mention goes to Ada by rule. Ada's own reply is for nobody by rule. A follow-up question goes to Ada, small talk between people goes to nobody, and a request about a stuck deploy goes to Bolt, each decided by one model call." width="820">
  </picture>
</p>

## Use it

```sh
pip install "git+https://github.com/leafeep-ai/addressee@v0.1.0"
```

```python
from addressee import Agent, Router

router = Router(
    [Agent("Ada", "Calendar and scheduling."), Agent("Bolt", "Deploys and CI.")],
    judge,  # any function that calls any model, see below
)

thread = [("Mina", "@Ada when is the design review?"), ("Ada", "Thursday at 3pm.")]

router.route("can you move it to Friday?", sender="Mina", history=thread, last="Ada").agent  # 'Ada'
router.route("Joon, want to grab lunch?", sender="Mina", history=thread, last="Ada").agent  # None
router.route("@Bolt is staging up?", sender="Mina", mentions=["Bolt"]).agent  # 'Bolt', no model call
```

Not on PyPI by design. Install from a tag, or copy [`src/addressee/`](src/addressee) into
your project: it is under 400 lines and has no dependencies.

## Three steps, in order of certainty

1. **Rules.** DMs, @mentions, bot loops and muted threads are settled in plain code.
2. **Judge.** One model call for what is left. The answer is an agent's name or `nobody`.
3. **Fallback.** If the judge fails or names someone off the roster, the last speaker keeps
   the thread. The chat never blocks.

## Any model

There is no model client inside. A judge is a function, sync or async:

```python
def judge(ask):
    return my_model(system=ask.system, prompt=ask.user, json_schema=ask.schema)
```

`ask.system` is identical for every message in a room, so it caches. Return whatever the
model says: the router parses it and checks it against the roster.
[`examples/anthropic_judge.py`](examples/anthropic_judge.py) is a complete judge to copy.

## Any rule

A rule is a function too. It decides, or returns `None` to pass:

```python
from addressee import DEFAULT_RULES, Decision


def after_hours(turn):
    if office_is_closed():
        return Decision.nobody()


router = Router(agents, judge, rules=[after_hours, *DEFAULT_RULES])
```

The prompt, its examples, the fallback and an `on_decision` hook swap in the same way.
Nothing to subclass.

## Does it work?

On [46 labeled messages](evals/cases.json), a small model as the judge got **44 right**
(one run, Claude Haiku 5.5): about 740 input tokens per call, 648 of them cached, and a
median of 0.8 s. Both misses were messages that talk *about* an agent instead of *to* it.
Score your own judge:

```sh
python evals/run.py your_module:your_judge
```

## More

- [Reference](docs/reference.md): every field, rule and extension point.
- [Design notes](docs/design.md): why it is built this way, and related work.
- [Examples](examples): a Claude judge, a provider-free judge, custom rules, a Slack sketch.
- [Contributing](CONTRIBUTING.md) and [security](SECURITY.md).

Made by [Leafeep](https://www.leafeep.com), where this routes the AI teammates we run in
Slack. [MIT](LICENSE) licensed.
