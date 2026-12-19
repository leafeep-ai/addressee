# Evals

`cases.json` holds a three-agent roster and 46 labeled messages. `run.py` routes each one
through a `Router` with the judge you name and reports how many it got right.

```sh
python evals/run.py examples.anthropic_judge:claude_judge
python evals/run.py your_module:your_judge --only named_not_addressed
python evals/run.py your_module:your_judge --save evals/results/your-model.json
```

The script exits non-zero when any case misses, so it can gate a prompt change in CI.

## What is in the set

Every case is an untagged message from a person in a thread where an agent has already
replied. Those are the only messages a judge sees. Mentions, DMs and the other clear cases
are decided by rules and covered by the unit tests.

| category | cases | the question |
| --- | --- | --- |
| `called_by_name` | 8 | Does a name without an @ still reach its agent? |
| `continuing` | 8 | Does a follow-up stay with the agent that just replied? |
| `named_not_addressed` | 6 | Is an agent that is only talked about left alone? |
| `people_talking` | 10 | Do the agents stay out of conversations between people? |
| `switch_by_topic` | 6 | Does a request reach the agent whose job it is, when it is not the last speaker? |
| `other_languages` | 8 | Do the same situations work in Korean, Japanese and Spanish? |

## What is deliberately not in the set

Messages whose right answer depends on the agent, such as a bare "thanks!" after an agent's
reply. addressee decides who is addressed; whether that agent should say anything is the
agent's call (see [design notes](../docs/design.md)).

## Adding cases

A case is one JSON object: `id`, `category`, `history`, `last`, `sender`, `text`, `expect`.
Add cases you can defend to a skeptical reader, and prefer real situations that went wrong
over invented ones. If a case fails with a good judge, that is a result worth keeping, not a
reason to drop the case.

`results/` holds the saved run that the README reports.
