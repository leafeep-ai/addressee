"""The whole pipeline: rules first, one small model call only when they can't tell.

    message ──▶ rules ──▶ judge ──▶ fallback
                 │          │          │
                 └──────────┴──────────┴──▶ Decision

Everything a caller touches lives here: the four value types (``Agent``, ``Message``,
``Thread``, ``Decision``), the ``Turn`` handed to rules, and the ``Router`` that runs them.
"""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass, fields
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .prompt import Ask, Prompt

NOBODY = "nobody"
"""The answer that means "no agent should react". It is a first-class outcome, not an error."""

Line = str | tuple[str, str]
"""One earlier line of the thread: ``"Mina: hello"`` or ``("Mina", "hello")``."""


class JudgeError(RuntimeError):
    """A judge got a reply it cannot read. Raise it from your own judges too."""


@dataclass(frozen=True, slots=True)
class Agent:
    """Someone the router can pick.

    ``about`` is one line the judge reads to tell agents apart. ``aliases`` are other names
    people use for the agent (a nickname, a handle, the name in another language).
    """

    name: str
    about: str = ""
    aliases: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("an agent needs a name")
        if isinstance(self.aliases, str):
            object.__setattr__(self, "aliases", (self.aliases,))
        else:
            object.__setattr__(self, "aliases", tuple(self.aliases))


@dataclass(frozen=True, slots=True)
class Message:
    """The message being routed.

    ``mentions`` holds the agents that were explicitly @mentioned, already resolved by your
    platform (Slack user IDs, Discord mentions) to agent names or aliases. ``direct_to`` is
    set when the message arrived in a one-to-one channel with that agent. ``from_agent`` is
    true when an agent or any other bot wrote it.
    """

    text: str
    sender: str = ""
    mentions: tuple[str, ...] = ()
    direct_to: str | None = None
    from_agent: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.mentions, str):
            object.__setattr__(self, "mentions", (self.mentions,))
        else:
            object.__setattr__(self, "mentions", tuple(self.mentions))


@dataclass(frozen=True, slots=True)
class Thread:
    """What you know about the conversation the message landed in. You own this state.

    ``history`` is the recent lines, oldest first. ``last`` is the agent that replied most
    recently. ``engaged`` is false while no agent has taken part in the thread yet.
    ``present`` narrows the candidates to the agents that can actually speak here (for
    example, the bots that are members of this channel); ``None`` means all of them.
    """

    history: tuple[Line, ...] = ()
    last: str | None = None
    engaged: bool = True
    muted: bool = False
    present: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "history", tuple(self.history))
        if self.present is not None:
            object.__setattr__(self, "present", tuple(self.present))


@dataclass(frozen=True, slots=True)
class Decision:
    """Who should react, and what decided it.

    ``agents`` is empty when nobody should react, and holds several names when several
    agents were mentioned at once. ``by`` names the step that decided: a rule's name,
    ``"judge"`` or ``"fallback"``. ``error`` carries the exception when the judge failed.
    A decision is truthy when at least one agent should react.
    """

    agents: tuple[str, ...] = ()
    by: str = ""
    note: str = ""
    error: BaseException | None = None

    @classmethod
    def to(cls, *agents: str, by: str = "", note: str = "") -> Decision:
        """These agents should react, in this order."""
        return cls(tuple(agents), by, note)

    @classmethod
    def nobody(cls, by: str = "", note: str = "") -> Decision:
        """No agent should react."""
        return cls((), by, note)

    @property
    def agent(self) -> str | None:
        """The first agent that should react, or ``None``."""
        return self.agents[0] if self.agents else None

    def __bool__(self) -> bool:
        return bool(self.agents)


@dataclass(frozen=True, slots=True)
class Turn:
    """One routing question: this message, in this thread, with these candidates.

    Rules, judges and fallbacks all receive the same ``Turn``.
    """

    message: Message
    thread: Thread
    agents: tuple[Agent, ...]

    @property
    def names(self) -> tuple[str, ...]:
        """The candidates' names, in roster order."""
        return tuple(a.name for a in self.agents)

    def find(self, name: str | None) -> Agent | None:
        """The candidate called ``name`` (name or alias, case-insensitive), or ``None``."""
        if not name:
            return None
        key = name.strip().casefold()
        for a in self.agents:
            if key == a.name.casefold() or any(key == x.casefold() for x in a.aliases):
                return a
        return None


Rule = Callable[[Turn], "Decision | None"]
"""A rule looks at a turn and either decides or passes (returns ``None``)."""

Judge = Callable[["Ask"], "str | None | Awaitable[str | None]"]
"""A judge reads an ``Ask`` and returns one of ``ask.options``: an agent name or ``NOBODY``.

This is the only place a model is involved, and the library does not know or care which
one. Any function with this shape is a judge, sync or async."""

Fallback = Callable[[Turn], Decision]
"""A fallback decides when there is no judge, or when the judge failed."""


def last_speaker(turn: Turn) -> Decision:
    """Default fallback: the agent that replied last keeps the thread, otherwise nobody."""
    agent = turn.find(turn.thread.last)
    return Decision.to(agent.name) if agent else Decision.nobody()


def stay_quiet(turn: Turn) -> Decision:
    """Fallback that never guesses: when in doubt, nobody reacts."""
    return Decision.nobody()


_MESSAGE_FIELDS = frozenset(f.name for f in fields(Message)) - {"text"}
_THREAD_FIELDS = frozenset(f.name for f in fields(Thread))


class Router:
    """Decides which agent, if any, should react to a message.

    ::

        router = Router([Agent("Ada", "Calendar"), Agent("Bolt", "Deploys")], judge=my_judge)
        router.route("can you move the 3pm?", sender="Mina", last="Ada").agent  # "Ada"

    ``judge`` is any function that takes an ``Ask`` and returns an agent name or
    ``"nobody"``. Which model answers, and through which API, is yours to choose.

    ``rules`` run in order and the first one that decides wins. When none decides, the
    ``judge`` is asked once. When there is no judge, or it raises or answers with something
    that is not a candidate, the ``fallback`` decides. ``lines`` caps how much of the thread
    history the judge sees. ``on_decision`` is called with every turn and its decision.
    """

    def __init__(
        self,
        agents: Iterable[Agent | str],
        judge: Judge | None = None,
        *,
        rules: Sequence[Rule] | None = None,
        prompt: Prompt | None = None,
        fallback: Fallback = last_speaker,
        lines: int = 8,
        on_decision: Callable[[Turn, Decision], None] | None = None,
    ) -> None:
        from .prompt import Prompt as _Prompt
        from .rules import DEFAULT_RULES

        self.agents: tuple[Agent, ...] = tuple(a if isinstance(a, Agent) else Agent(a) for a in agents)
        seen: set[str] = set()
        for a in self.agents:
            for label in (a.name, *a.aliases):
                key = label.strip().casefold()
                if key == NOBODY:
                    raise ValueError(f"an agent cannot be called {NOBODY!r}: that word is the 'no agent' answer")
                if key in seen:
                    raise ValueError(f"two agents share the name or alias {label!r}")
                seen.add(key)
        self.judge = judge
        self.rules: tuple[Rule, ...] = tuple(DEFAULT_RULES if rules is None else rules)
        self.prompt: Prompt = prompt or _Prompt()
        self.fallback = fallback
        self.lines = lines
        self.on_decision = on_decision

    def route(self, message: Message | str, thread: Thread | None = None, /, **about: Any) -> Decision:
        """Decide who reacts to ``message``.

        Pass a ``Message`` and a ``Thread``, or pass the text and describe the rest with
        keywords: ``route("hi", sender="Mina", last="Ada", history=[...])``.
        """
        turn = self._turn(message, thread, about)
        decision = self._rules(turn)
        if decision is None:
            ask = self._ask(turn)
            decision = self._fall(turn) if ask is None else self._judged(turn, ask, self._call(ask))
        return self._done(turn, decision)

    async def aroute(self, message: Message | str, thread: Thread | None = None, /, **about: Any) -> Decision:
        """``route`` for async code. A sync judge runs in a worker thread; an async judge is awaited."""
        turn = self._turn(message, thread, about)
        decision = self._rules(turn)
        if decision is None:
            ask = self._ask(turn)
            decision = self._fall(turn) if ask is None else self._judged(turn, ask, await self._acall(ask))
        return self._done(turn, decision)

    # ── steps ────────────────────────────────────────────────────────────────────────────

    def _turn(self, message: Message | str, thread: Thread | None, about: dict[str, Any]) -> Turn:
        unknown = set(about) - _MESSAGE_FIELDS - _THREAD_FIELDS
        if unknown:
            raise TypeError(f"route() got unexpected keyword(s): {', '.join(sorted(unknown))}")
        about_message = {k: v for k, v in about.items() if k in _MESSAGE_FIELDS}
        about_thread = {k: v for k, v in about.items() if k in _THREAD_FIELDS}
        if isinstance(message, Message):
            if about_message:
                raise TypeError(f"pass {', '.join(sorted(about_message))} on the Message itself")
        else:
            message = Message(message, **about_message)
        if thread is None:
            thread = Thread(**about_thread)
        elif about_thread:
            raise TypeError(f"pass {', '.join(sorted(about_thread))} on the Thread itself")
        agents = self.agents
        if thread.present is not None:
            here = Turn(message, thread, self.agents)
            present = {a.name for a in (here.find(n) for n in thread.present) if a is not None}
            agents = tuple(a for a in self.agents if a.name in present)
        return Turn(message, thread, agents)

    def _rules(self, turn: Turn) -> Decision | None:
        for rule in self.rules:
            decision = rule(turn)
            if decision is not None:
                if decision.by:
                    return decision
                return Decision(decision.agents, getattr(rule, "__name__", "rule"), decision.note, decision.error)
        if not turn.agents:
            return Decision.nobody(by="no_candidates")
        return None

    def _ask(self, turn: Turn) -> Ask | None:
        return None if self.judge is None else self.prompt.render(turn, lines=self.lines)

    def _call(self, ask: Ask) -> str | None | BaseException:
        assert self.judge is not None
        try:
            answer = self.judge(ask)
            if inspect.isawaitable(answer):
                if inspect.iscoroutine(answer):
                    answer.close()
                raise TypeError("this judge is async: use `await router.aroute(...)`")
            return answer
        except Exception as e:  # noqa: BLE001 - a failing judge must never take the chat down
            return e

    async def _acall(self, ask: Ask) -> str | None | BaseException:
        assert self.judge is not None
        try:
            call = getattr(self.judge, "__call__", self.judge)  # noqa: B004 - reach the method of callable objects
            if inspect.iscoroutinefunction(self.judge) or inspect.iscoroutinefunction(call):
                answer = self.judge(ask)
            else:
                answer = await asyncio.to_thread(self.judge, ask)
            if inspect.isawaitable(answer):
                answer = await answer
            return answer
        except Exception as e:  # noqa: BLE001
            return e

    def _judged(self, turn: Turn, ask: Ask, answer: str | None | BaseException) -> Decision:
        if isinstance(answer, BaseException):
            return self._fall(turn, note=f"judge failed: {answer!r}", error=answer)
        if answer is None:
            return Decision.nobody(by="judge")
        if not isinstance(answer, str):
            return self._fall(turn, note=f"judge answered {answer!r}, which is not a name")
        try:
            answer = ask.parse(answer)
        except JudgeError as e:
            return self._fall(turn, note=f"judge failed: {e!r}", error=e)
        if answer.casefold() == NOBODY:
            return Decision.nobody(by="judge")
        agent = turn.find(answer)
        if agent is None:
            return self._fall(turn, note=f"judge answered {answer!r}, which is not a candidate")
        return Decision.to(agent.name, by="judge")

    def _fall(self, turn: Turn, note: str = "", error: BaseException | None = None) -> Decision:
        d = self.fallback(turn)
        return Decision(d.agents, "fallback", note or d.note, error)

    def _done(self, turn: Turn, decision: Decision) -> Decision:
        if self.on_decision is not None:
            self.on_decision(turn, decision)
        return decision
