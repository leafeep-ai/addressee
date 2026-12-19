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

Put two AI agents in a group chat and you hit the same wall every time. If they answer only
when @mentioned, talking to them feels like typing commands. If they read everything, they
all answer at once, or cut into a conversation between two people.

People solve this without thinking: they know when a message is for them. `addressee` gives
your agents the same sense. For every message it answers one question, **who is this for:
one of the agents, or nobody?**

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/leafeep-ai/addressee/main/assets/decisions-dark.svg">
    <img src="https://raw.githubusercontent.com/leafeep-ai/addressee/main/assets/decisions-light.svg" alt="A thread of five messages. A mention goes to Ada by rule. Ada's own reply is for nobody by rule. A follow-up question goes to Ada, small talk between people goes to nobody, and a request about a stuck deploy goes to Bolt, each decided by one model call." width="820">
  </picture>
</p>

- **Small.** Under 400 lines of code, zero dependencies, fully typed.
- **Rules first.** Mentions, DMs and bot loops are settled in plain code. A model is asked
  only when the message is genuinely ambiguous, and only once.
- **"Nobody" is an answer.** Staying out of a conversation between people is a result, not
  a failure.
- **No model inside.** The judge is a function you pass in. Any provider, any SDK, any
  model, or no model at all.
- **Never blocks the chat.** The judge's reply is checked against the candidates, and when
  the judge fails a fallback decides.

## Install

addressee is distributed from GitHub, not from PyPI. Install a tagged release:

```sh
pip install "git+https://github.com/leafeep-ai/addressee@v0.1.0"
```

Or pin it in `requirements.txt` or `pyproject.toml`:

```
addressee @ git+https://github.com/leafeep-ai/addressee@v0.1.0
```

It has no dependencies, so vendoring works too: copy [`src/addressee/`](src/addressee) into
your project and keep the [license](LICENSE) with it.

## Quick start

```python
from addressee import Agent, Router


def judge(ask):
    """One call to the model of your choice. Return its reply as is."""
    return my_model(system=ask.system, prompt=ask.user, json_schema=ask.schema)


router = Router(
    [
        Agent("Ada", "Calendar, scheduling and meeting notes."),
        Agent("Bolt", "Deploys, CI and incident response."),
    ],
    judge,
)

thread = [("Mina", "@Ada when is the design review?"), ("Ada", "Thursday at 3pm.")]

router.route("can you move it to Friday?", sender="Mina", history=thread, last="Ada").agent
# 'Ada'    the judge: a follow-up for the agent she was talking to

router.route("Joon, want to grab lunch?", sender="Mina", history=thread, last="Ada").agent
# None     the judge: people talking to each other

router.route("@Bolt is staging up?", sender="Mina", mentions=["Bolt"]).agent
# 'Bolt'   a rule: no model call at all
```

`route()` returns a `Decision`:

| field | meaning |
| --- | --- |
| `agents` | Who should react, in order. Empty when nobody should. Several when several were mentioned. |
| `agent` | The first of `agents`, or `None`. |
| `by` | What decided: a rule's name, `"judge"` or `"fallback"`. |
| `note`, `error` | Why the fallback was used, and the exception if the judge raised. |

A decision is truthy when someone should react, so `if decision:` reads the way it sounds.
In async code, use `await router.aroute(...)`: async judges are awaited, sync ones run in a
worker thread.

## How it works

```
message ──▶ rules ──▶ judge ──▶ fallback
             │          │          │
             └──────────┴──────────┴──▶ Decision
```

**1. Rules** run in order, and the first one that decides wins. These are the defaults:

| rule | when | result |
| --- | --- | --- |
| `direct` | the message is a DM to an agent | that agent |
| `mentioned` | agents are @mentioned | those agents, in order |
| `agents_stay_out` | an agent wrote the message and tagged no one | nobody |
| `not_engaged` | no agent has joined this thread yet | nobody |
| `muted` | the thread is muted | nobody |

**2. The judge** is asked once when no rule decides. It gets the roster, the last few lines
of the thread, who replied last, and the message, and must answer with one agent's name or
`nobody`.

**3. The fallback** decides when there is no judge, when the judge raises, or when it
answers with something that is not a candidate. By default the agent that replied last
keeps the thread.

## Bring your own model

addressee does not ship a model client, and it never will. A judge is any function that
takes an [`Ask`](src/addressee/prompt.py) and returns the model's reply:

| on the `Ask` | what it is |
| --- | --- |
| `system` | Instructions, examples and roster. Identical for every message in a room, so cache it. |
| `user` | The recent lines, who replied last, and the message. |
| `options` | The only valid answers: the candidates' names and `"nobody"`. |
| `schema` | JSON Schema for `{"agent": <one of options>}`, for APIs with structured output. |
| `hint` | One line to append instead, for APIs that only return text. |
| `turn` | The raw message, thread and candidates, for judges that build their own prompt. |

```python
def json_judge(ask):  # an API with structured output
    return client.generate(system=ask.system, prompt=ask.user, schema=ask.schema)


def text_judge(ask):  # an API that returns plain text
    return client.generate(system=ask.system, prompt=f"{ask.user}\n\n{ask.hint}")


async def async_judge(ask):  # an async client, with `await router.aroute(...)`
    return await client.generate(system=ask.system, prompt=ask.user, schema=ask.schema)
```

Return whatever comes back: `'{"agent": "Ada"}'`, `"Ada"` and `"nobody"` are all read
correctly. The router matches the reply against the candidates (names and aliases,
any case), so a judge never has to validate anything, and a reply that names no candidate
goes to the fallback instead of into your chat.

Working recipes to copy:

- [`examples/anthropic_judge.py`](examples/anthropic_judge.py): Claude, with prompt caching
  and structured output. This is the judge the evaluation below was run with.
- [`examples/any_model.py`](examples/any_model.py): the contract with no provider at all,
  including an async judge and a judge that is not a language model.

## Extend it

Everything is a plain function or a small frozen dataclass. There is nothing to subclass.

**Write a rule** for anything you can decide without a model: budgets, office hours,
opt-outs, a cap on agent-to-agent turns.

```python
from addressee import DEFAULT_RULES, Decision, Router


def over_budget(turn):
    if spent_today() < DAILY_BUDGET:
        return None  # pass to the next rule
    last = turn.find(turn.thread.last)
    return Decision.to(last.name) if last else Decision.nobody()


router = Router(agents, judge, rules=[*DEFAULT_RULES, over_budget])
```

With a single agent, the default is still to ask the judge "this agent, or nobody?". If your
agent is good at staying quiet by itself, add `rules.sole_candidate` and skip the call.

**Change the prompt.** Instructions and examples are data:

```python
from addressee import EXAMPLES, Example, Prompt

prompt = Prompt(examples=(*EXAMPLES, Example("Ada", "anyone know when payroll runs?", "nobody", "a question for the people")))
router = Router(agents, judge, prompt=prompt)
```

**Choose the fallback.** `last_speaker` (default) keeps the thread with whoever replied
last. `stay_quiet` never guesses. Or pass your own `Turn -> Decision` function.

**Observe everything.** `on_decision=lambda turn, decision: ...` is called once per message,
which is where logging and metrics go.

More in [`examples/custom_rules.py`](examples/custom_rules.py) and
[`examples/slack_bolt.py`](examples/slack_bolt.py).

## What you tell it

addressee keeps no state. You describe the message and the thread, and it decides.

| about the message | |
| --- | --- |
| `text`, `sender` | What was said, and the speaker's display name. |
| `mentions` | Agents that were @mentioned, resolved by your platform to names or aliases. |
| `direct_to` | The agent, when this is a one-to-one DM. |
| `from_agent` | True when an agent or another bot wrote it. |

| about the thread | |
| --- | --- |
| `history` | Recent lines, oldest first: `("Mina", "hello")` or `"Mina: hello"`. The judge sees the last 8 (`lines=`). |
| `last` | The agent that replied most recently. |
| `engaged` | False while no agent has taken part in the thread. |
| `muted` | True when someone asked the agents to stay out. |
| `present` | The agents that can speak here, when that is not all of them. |

Pass them as keywords to `route()`, or build a `Message` and a `Thread` yourself.

## Evaluation

[`evals/cases.json`](evals/cases.json) holds 46 labeled messages, all untagged, since those
are the only ones a judge ever sees. One run on 2026-12-19, with
[`examples/anthropic_judge.py`](examples/anthropic_judge.py) (Claude Haiku 5.5) as the judge:

| category | what it tests | correct |
| --- | --- | --- |
| `called_by_name` | "Bolt, is staging back up?" with no @ | 8 / 8 |
| `continuing` | a follow-up for the agent that just replied | 8 / 8 |
| `named_not_addressed` | another agent is talked about, not talked to | 4 / 6 |
| `people_talking` | people talking to each other | 10 / 10 |
| `switch_by_topic` | a request that belongs to a different agent | 6 / 6 |
| `other_languages` | the same situations in Korean, Japanese and Spanish | 8 / 8 |
| **total** | | **44 / 46** |

Both misses are in the hardest category: once the judge chose nobody, and once it chose the
agent that was only being talked about. Each judged message used about 740 input tokens, 648
of them read from the prompt cache, and 13 output tokens, with a median latency of 0.8 s.

This is a small set and a single run, so read it as a sanity check, not a benchmark. Score
your own judge with the same cases:

```sh
python evals/run.py your_module:your_judge
```

## Design notes

[`docs/design.md`](docs/design.md) explains the decisions behind the code: why rules come
before the model, why the reply is an enum that is checked anyway, why the prompt is split
in two, and what the library deliberately leaves to you.

## Related work

The research name for this problem is *addressee recognition* in multi-party conversation.

- Le et al., [Who Is Speaking to Whom? Learning to Identify Utterance Addressee in Multi-Party Conversations](https://aclanthology.org/D19-1199/) (EMNLP-IJCNLP 2019)
- Penzo et al., [Do LLMs suffer from Multi-Party Hangover? A Diagnostic Approach to Addressee Recognition and Response Selection in Conversations](https://arxiv.org/abs/2409.18602) (EMNLP 2024)
- Bhagtani et al., [Speak or Stay Silent: Context-Aware Turn-Taking in Multi-Party Dialogue](https://arxiv.org/abs/2603.11409) (2026)

Neighbouring tools worth knowing: [nunchi](https://github.com/mentatzoe/nunchi) decides
whether one agent should speak now, [Group Sense](https://github.com/gradion-ai/group-sense)
adapts single-user agents to group chats, and
[semantic-router](https://github.com/aurelio-labs/semantic-router) routes a query to one of
several routes with embeddings. Agent frameworks such as AutoGen, LangGraph and the OpenAI
Agents SDK choose the next speaker inside their own runtime. addressee is the narrow piece
on its own: a roster, a message, and one name or nobody, for whatever stack you already run.

## Where it comes from

addressee is the routing layer behind the AI teammates that [Leafeep](https://www.leafeep.com)
runs in Slack workspaces, taken out of the product and made provider-neutral.

## Contributing

Bug reports, eval cases and rules are all welcome. See [CONTRIBUTING.md](CONTRIBUTING.md),
and [SECURITY.md](SECURITY.md) for reporting vulnerabilities.

## License

[MIT](LICENSE)
