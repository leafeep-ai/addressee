"""Rules: the cases that need no model.

A rule is a plain function. It takes a ``Turn`` and returns a ``Decision`` when it knows
the answer, or ``None`` to pass. ``Router`` runs rules in order and stops at the first
decision, so cheap and certain checks go first and the judge only sees what is left.

Write your own the same way::

    def after_hours(turn):
        if office_is_closed():
            return Decision.nobody(note="office closed")

    Router(agents, judge, rules=[after_hours, *DEFAULT_RULES])
"""

from __future__ import annotations

from .core import Decision, Rule, Turn


def direct(turn: Turn) -> Decision | None:
    """A one-to-one message goes to the agent it was sent to."""
    agent = turn.find(turn.message.direct_to)
    return Decision.to(agent.name) if agent else None


def mentioned(turn: Turn) -> Decision | None:
    """Explicitly @mentioned agents react, in the order they were mentioned.

    An agent never reacts to its own message, so a self-mention is dropped.
    """
    picked: list[str] = []
    for name in turn.message.mentions:
        agent = turn.find(name)
        if agent is None or agent.name in picked:
            continue
        if turn.message.from_agent and turn.find(turn.message.sender) is agent:
            continue
        picked.append(agent.name)
    return Decision.to(*picked) if picked else None


def agents_stay_out(turn: Turn) -> Decision | None:
    """An untagged message written by an agent is for nobody.

    Agents keep talking to each other only while they tag each other, so a conversation
    between agents ends by itself instead of looping.
    """
    return Decision.nobody() if turn.message.from_agent else None


def not_engaged(turn: Turn) -> Decision | None:
    """In a thread no agent has joined, untagged messages are people talking to people."""
    return None if turn.thread.engaged else Decision.nobody()


def muted(turn: Turn) -> Decision | None:
    """In a muted thread, agents react only when mentioned."""
    return Decision.nobody() if turn.thread.muted else None


def sole_candidate(turn: Turn) -> Decision | None:
    """Opt-in: with exactly one candidate, pick it without asking the judge.

    Use this when the agent itself is good at staying quiet and you would rather not pay
    for a judge call. It is not in ``DEFAULT_RULES``: by default the judge still decides
    between that one agent and nobody.
    """
    return Decision.to(turn.agents[0].name) if len(turn.agents) == 1 else None


DEFAULT_RULES: tuple[Rule, ...] = (direct, mentioned, agents_stay_out, not_engaged, muted)
"""The rules ``Router`` runs when you don't pass your own."""
