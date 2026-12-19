"""The question the judge is asked.

The prompt is split in two on purpose. ``system`` holds what stays the same between
messages (the instructions, the examples, the roster), so a provider can cache it.
``user`` holds what changes (the recent lines, who replied last, the message).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .core import NOBODY, JudgeError, Line, Turn

INSTRUCTIONS = (
    "You decide which AI agent on a team, if any, should react to a message that was posted in a "
    "group thread without @mentioning anyone. Reacting covers replying in the thread, quietly "
    "offering the speaker something the agent knows, and starting work the message asks for.\n"
    "If an agent should react, choose that agent. If the message is people talking among "
    f"themselves and no agent needs to react, choose '{NOBODY}'."
)


@dataclass(frozen=True, slots=True)
class Example:
    """One worked case shown to the judge."""

    last: str
    message: str
    pick: str
    why: str = ""

    def render(self) -> str:
        why = f" ({self.why})" if self.why else ""
        return f"Last agent to reply: {self.last} / Message: {self.message} / Pick: {self.pick}{why}"


EXAMPLES: tuple[Example, ...] = (
    Example("Juno", "have you ever worked with Priya?", "Juno", "a question for the agent they were already talking to"),
    Example("Juno", "so have you ever worked with Atlas then?", "Juno", "Atlas is talked about, not talked to"),
    Example("Atlas", "Juno, how is your day going?", "Juno", "called by name"),
    Example("Atlas", "Sam, want to grab lunch?", NOBODY, "people talking to each other"),
)
"""The default examples. The names in them are placeholders, not your agents."""


@dataclass(frozen=True, slots=True)
class Ask:
    """Everything a judge needs to answer one turn, in a shape any model API can take.

    Send ``system`` and ``user`` to a model and get back one of ``options``. How you hold
    the model to those options is up to what your API offers:

    * structured output: pass ``schema``, a JSON Schema for ``{"agent": <one of options>}``;
    * plain text: append ``hint`` to the prompt.

    Either way, return the raw reply. The router reads it with ``parse`` and checks it
    against the candidates, so a judge never has to validate anything. ``turn`` is there for
    judges that build their own prompt, or that are not a language model at all.
    """

    system: str
    user: str
    options: tuple[str, ...]
    turn: Turn

    @property
    def schema(self) -> dict[str, Any]:
        """JSON Schema for the reply: an object whose ``agent`` is one of ``options``."""
        return {
            "type": "object",
            "properties": {"agent": {"type": "string", "enum": list(self.options)}},
            "required": ["agent"],
            "additionalProperties": False,
        }

    @property
    def hint(self) -> str:
        """One line telling a model without structured output how to reply."""
        return "Reply with exactly one of the following and nothing else: " + ", ".join(self.options)

    def parse(self, reply: str) -> str:
        """Read a model's reply: the JSON object ``schema`` describes, or the bare name.

        Returns the name as the model wrote it, without quotes or trailing punctuation.
        Raises ``JudgeError`` when the reply is JSON that does not carry an ``agent``.
        """
        text = reply.strip()
        if text.startswith("```"):
            text = text.strip("`").removeprefix("json").strip()
        if text.startswith("{"):
            try:
                value = json.loads(text)["agent"]
            except (ValueError, KeyError, TypeError) as e:
                raise JudgeError(f"unreadable reply: {reply!r}") from e
            if not isinstance(value, str):
                raise JudgeError(f"unreadable reply: {reply!r}")
            text = value
        return text.strip().strip("\"'`.").strip()


@dataclass(frozen=True, slots=True)
class Prompt:
    """Renders a turn into an ``Ask``. Swap the instructions or the examples to fit your room."""

    instructions: str = INSTRUCTIONS
    examples: tuple[Example, ...] = EXAMPLES

    def render(self, turn: Turn, lines: int = 8) -> Ask:
        return Ask(self.system(turn), self.user(turn, lines), (*turn.names, NOBODY), turn)

    def system(self, turn: Turn) -> str:
        parts = [self.instructions.strip()]
        if self.examples:
            parts.append(_tag("examples", "\n".join(e.render() for e in self.examples)))
        roster = []
        for a in turn.agents:
            row = f"- {a.name}"
            if a.aliases:
                row += f" (also called {', '.join(a.aliases)})"
            if a.about:
                row += f": {a.about.strip()}"
            roster.append(row)
        parts.append(_tag("agents", "\n".join(roster)))
        return "\n\n".join(parts)

    def user(self, turn: Turn, lines: int = 8) -> str:
        parts = []
        recent = [_line(x) for x in turn.thread.history][-lines:] if lines > 0 else []
        if recent:
            parts.append(_tag("thread", "\n".join(recent)))
        last = turn.find(turn.thread.last)
        parts.append(f"Last agent to reply in this thread: {last.name}" if last else "No agent has replied in this thread yet.")
        sender = f' from="{turn.message.sender}"' if turn.message.sender else ""
        parts.append(f"<message{sender}>\n{turn.message.text or '(no text, attachment only)'}\n</message>")
        return "\n\n".join(parts)


def _tag(name: str, body: str) -> str:
    return f"<{name}>\n{body}\n</{name}>"


def _line(line: Line) -> str:
    if isinstance(line, str):
        return line
    speaker, text = line
    return f"{speaker}: {text}"
