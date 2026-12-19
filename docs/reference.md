# Reference

Everything public is importable from `addressee`. All value types are frozen dataclasses.

## Install

addressee is distributed from GitHub, not from PyPI.

```sh
pip install "git+https://github.com/leafeep-ai/addressee@v0.1.0"
```

In `requirements.txt` or `pyproject.toml`:

```
addressee @ git+https://github.com/leafeep-ai/addressee@v0.1.0
```

It has no dependencies, so vendoring works too: copy `src/addressee/` into your project and
keep the license with it.

## Router

```python
Router(agents, judge=None, *, rules=DEFAULT_RULES, prompt=Prompt(), fallback=last_speaker, lines=8, on_decision=None)
```

| argument | meaning |
| --- | --- |
| `agents` | The roster: `Agent` objects or plain names. Names and aliases must be unique, and none may be `"nobody"`. |
| `judge` | A function `Ask -> str`, sync or async. Without one, the fallback decides whatever the rules leave open. |
| `rules` | Functions `Turn -> Decision \| None`, run in order. The first decision wins. |
| `prompt` | The `Prompt` that renders a turn into an `Ask`. |
| `fallback` | A function `Turn -> Decision`, used when there is no judge or the judge fails. |
| `lines` | How many recent lines of history the judge sees. |
| `on_decision` | Called as `on_decision(turn, decision)` for every message. Logging and metrics go here. |

`router.route(message, thread)` takes a `Message` and a `Thread`, or the text plus keywords
for the fields below: `router.route("hi", sender="Mina", last="Ada")`. `await
router.aroute(...)` is the same for async code: async judges are awaited, sync ones run in
a worker thread. Neither raises because a judge failed.

## What you tell it

addressee keeps no state. You describe the message and the thread.

| `Message` | |
| --- | --- |
| `text`, `sender` | What was said, and the speaker's display name. |
| `mentions` | Agents that were @mentioned, resolved by your platform to names or aliases. |
| `direct_to` | The agent, when this is a one-to-one DM. |
| `from_agent` | True when an agent or another bot wrote it. |

| `Thread` | |
| --- | --- |
| `history` | Recent lines, oldest first: `("Mina", "hello")` or `"Mina: hello"`. |
| `last` | The agent that replied most recently. |
| `engaged` | False while no agent has taken part in the thread. Default true. |
| `muted` | True when someone asked the agents to stay out. |
| `present` | The agents that can speak here, when that is not all of them. |

`Agent(name, about="", aliases=())`: `about` is one line the judge reads to tell agents
apart, and `aliases` are other names people use for the agent.

## What you get back

| `Decision` | |
| --- | --- |
| `agents` | Who should react, in order. Empty when nobody should. Several when several were mentioned. |
| `agent` | The first of `agents`, or `None`. |
| `by` | What decided: a rule's name, `"judge"`, `"fallback"` or `"no_candidates"`. |
| `note`, `error` | Why the fallback was used, and the exception if the judge raised. |

A decision is truthy when someone should react. Build one in a rule with
`Decision.to("Ada")` or `Decision.nobody()`.

## Rules

| rule | when | result |
| --- | --- | --- |
| `direct` | the message is a DM to an agent | that agent |
| `mentioned` | agents are @mentioned | those agents, in order |
| `agents_stay_out` | an agent wrote the message and tagged no one | nobody |
| `not_engaged` | no agent has joined this thread yet | nobody |
| `muted` | the thread is muted | nobody |
| `sole_candidate` | opt-in: exactly one agent is a candidate | that agent, without a judge call |

The first five are `DEFAULT_RULES`. A rule receives a `Turn` with `message`, `thread`,
`agents` (the candidates), `names`, and `find(name)` to resolve a name or alias.

With a single agent, the default is still to ask the judge "this agent, or nobody?". If
your agent is good at staying quiet by itself, add `rules.sole_candidate` and skip the call.

## The judge and the `Ask`

| on the `Ask` | what it is |
| --- | --- |
| `system` | Instructions, examples and roster. Identical for every message in a room, so cache it. |
| `user` | The recent lines, who replied last, and the message. |
| `options` | The only valid answers: the candidates' names and `"nobody"`. |
| `schema` | JSON Schema for `{"agent": <one of options>}`, for APIs with structured output. |
| `hint` | One line to append instead, for APIs that only return text. |
| `turn` | The raw `Turn`, for judges that build their own prompt or are not a model at all. |
| `parse(reply)` | Reads `'{"agent": "Ada"}'` or `"Ada"`. The router calls it for you. |

```python
def json_judge(ask):  # an API with structured output
    return client.generate(system=ask.system, prompt=ask.user, schema=ask.schema)


def text_judge(ask):  # an API that returns plain text
    return client.generate(system=ask.system, prompt=f"{ask.user}\n\n{ask.hint}")


async def async_judge(ask):  # an async client, with `await router.aroute(...)`
    return await client.generate(system=ask.system, prompt=ask.user, schema=ask.schema)
```

A judge may return an agent's name, an alias, `"nobody"`, `None`, or the JSON object. Names
match in any case. Anything else goes to the fallback. Raise `JudgeError` (or any exception)
when the model's response is unusable.

## Prompt

```python
from addressee import EXAMPLES, Example, Prompt

prompt = Prompt(
    examples=(*EXAMPLES, Example("Ada", "anyone know when payroll runs?", "nobody", "a question for the people")),
)
router = Router(agents, judge, prompt=prompt)
```

`Prompt(instructions=INSTRUCTIONS, examples=EXAMPLES)`. An `Example` is
`(last, message, pick, why)`. Keep anything that changes per message out of the
instructions and out of `Agent.about`, or provider-side prompt caching stops matching.

## Fallbacks

- `last_speaker` (default): the agent that replied last keeps the thread, otherwise nobody.
- `stay_quiet`: nobody, always.
- Your own `Turn -> Decision` function.
