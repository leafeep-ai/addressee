# Design notes

addressee answers one question per message: which agent should react, if any. This page
records the decisions behind the code and the reasons for them, so you can tell which parts
are load-bearing before you change them.

## Rules come before the model

Most messages in a real workspace are not ambiguous. A DM is for the agent it was sent to.
An @mention names its target. A message written by a bot with no mention is not an
invitation for another bot. Asking a model about these costs money and latency and, worse,
adds a chance of getting an obvious case wrong.

So the pipeline is ordered by certainty. Rules are plain functions that either decide or
pass, and the model is only asked about what is left: an untagged message from a person, in
a thread where agents take part. Research on addressee recognition reports that LLMs are
sensitive to how the conversation is presented to them, which is another reason to keep the
clear cases away from the model.

## "Nobody" is an answer

A router that must always pick someone will make agents interrupt people. In addressee,
nobody is a regular outcome with the same standing as an agent's name: it is one of the
options the judge chooses from, rules can return it, and `Decision` is falsy when it holds.

## The reply is an enum, and it is checked anyway

The judge is asked to choose from `ask.options`, the candidates' names plus `nobody`. With
structured output, `ask.schema` makes any other reply impossible. The router still does not
trust the reply: it parses it, matches it against names and aliases, and sends anything else
to the fallback.

This has a security consequence. The text of a chat message is untrusted input that ends up
in a prompt. The worst a hostile message can do here is change which name comes back, and
that name must be on the roster. Nothing a message says can reach your chat through this
library.

## The prompt has a stable half and a changing half

`ask.system` contains the instructions, the examples and the roster. It is byte-for-byte
identical for every message in a room until the roster changes. `ask.user` contains
everything that varies: recent lines, who replied last, the message. Provider-side prompt
caches work on prefixes, so this split is what lets a judge cache most of its input. In the
run reported in the README, 648 of about 740 input tokens per call were cache reads.

Keep volatile data out of `Prompt.instructions` and `Agent.about` (no timestamps, no
per-user text), or the cache stops matching.

## A failing judge never blocks the chat

Model APIs time out, rate-limit and occasionally return nonsense. `route()` does not raise
for any of that. The exception is caught, attached to the decision as `error`, and the
fallback decides. The default fallback keeps the thread with the agent that replied last,
on the reasoning that an agent already in the conversation can still choose to stay quiet,
while a dropped message is silent failure. If you prefer silence, pass `fallback=stay_quiet`.

## State stays with you

addressee stores nothing. Who replied last, whether a thread is muted, which agents are in
a channel: you already keep these somewhere, and a second copy would only drift. Every call
is a pure function of what you pass in, which also makes decisions easy to log, replay and
test.

## No provider inside

The package imports no model SDK and has no dependencies. The judge is a function you pass
in. This is not minimalism for its own sake: model APIs change faster than a routing rule
does, and a library that wraps one inherits every one of its breaking changes. The contract
(`Ask` in, a name out) is small enough to implement in a few lines against anything, and the
`examples/` folder has recipes you can copy and own.

## Agents cannot loop

An untagged message written by an agent is for nobody (`agents_stay_out`). Agents can still
hand work to each other by mentioning one another, so a conversation between agents lasts
exactly as long as they keep tagging, and ends by itself when one of them does not. If you
want a hard cap on agent-to-agent turns as well, it is a three-line rule.

## What it does not decide

addressee decides who is being addressed. It does not decide what that agent should do
about it. "Thanks, Ada!" is addressed to Ada, and the right reaction is probably nothing.
That call belongs to the agent, which has the context to make it. The labeled eval set
leaves such cases out for the same reason: their label depends on the agent, not on the
routing.

It also does not resolve mentions. Turning `<@U123>` into an agent's name is specific to
your platform, so `Message.mentions` takes names you have already resolved.

## Related work

The research name for this problem is *addressee recognition* in multi-party conversation.

- Le et al., [Who Is Speaking to Whom? Learning to Identify Utterance Addressee in Multi-Party Conversations](https://aclanthology.org/D19-1199/) (EMNLP-IJCNLP 2019)
- Penzo et al., [Do LLMs suffer from Multi-Party Hangover? A Diagnostic Approach to Addressee Recognition and Response Selection in Conversations](https://arxiv.org/abs/2409.18602) (EMNLP 2024)
- Bhagtani et al., [Speak or Stay Silent: Context-Aware Turn-Taking in Multi-Party Dialogue](https://arxiv.org/abs/2603.11409) (2026)

Neighbouring tools worth knowing: [nunchi](https://github.com/mentatzoe/nunchi) decides
whether one agent should speak now, [Group Sense](https://github.com/gradion-ai/group-sense)
is a multi-party conversation layer for existing agents, and
[semantic-router](https://github.com/aurelio-labs/semantic-router) routes a query to one of
several routes with embeddings. Agent frameworks such as AutoGen, LangGraph and the OpenAI
Agents SDK choose the next speaker inside their own runtime. addressee is the narrow piece
on its own: a roster, a message, and one name or nobody, for whatever stack you already run.
