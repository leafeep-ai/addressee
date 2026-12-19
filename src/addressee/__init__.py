"""addressee: decide which agent, if any, should answer a message nobody tagged.

    from addressee import Agent, Router

    router = Router(
        [Agent("Ada", "Calendar and scheduling."), Agent("Bolt", "Deploys and CI.")],
        judge=my_judge,  # any function: Ask -> agent name or "nobody"
    )
    router.route("can you move the 3pm?", sender="Mina", last="Ada").agent  # "Ada"

The library ships no model client. Rules settle the clear cases; for the rest it hands
your judge a ready-made question and checks whatever comes back.
"""

from . import rules
from .core import (
    NOBODY,
    Agent,
    Decision,
    Fallback,
    Judge,
    JudgeError,
    Line,
    Message,
    Router,
    Rule,
    Thread,
    Turn,
    last_speaker,
    stay_quiet,
)
from .prompt import EXAMPLES, INSTRUCTIONS, Ask, Example, Prompt
from .rules import DEFAULT_RULES

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_RULES",
    "EXAMPLES",
    "INSTRUCTIONS",
    "NOBODY",
    "Agent",
    "Ask",
    "Decision",
    "Example",
    "Fallback",
    "Judge",
    "JudgeError",
    "Line",
    "Message",
    "Prompt",
    "Router",
    "Rule",
    "Thread",
    "Turn",
    "last_speaker",
    "rules",
    "stay_quiet",
]
