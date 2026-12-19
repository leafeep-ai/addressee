"""The judge contract, shown without any provider. Runs as is: ``python examples/any_model.py``.

A judge is a function. It gets an ``Ask`` and returns the model's reply. Which model, which
SDK, which cloud: addressee never finds out. Replace ``complete`` with one call to whatever
you use and you are done.
"""

from __future__ import annotations

from addressee import Agent, Ask, Router


def complete(system: str, user: str) -> str:
    """Stand-in for your model call. Swap the body for your client of choice."""
    # A toy "model" so this file runs offline: it picks whoever is named in the message.
    message = user.rsplit("<message", 1)[-1].split("</message>")[0].lower()
    for name in ("ada", "bolt"):
        if name in message:
            return name
    return "nobody"


def text_judge(ask: Ask) -> str:
    """For any API that returns plain text: add ``ask.hint`` and return what comes back."""
    return complete(ask.system, f"{ask.user}\n\n{ask.hint}")


async def async_judge(ask: Ask) -> str:
    """Async clients work the same way. Use ``await router.aroute(...)``."""
    return complete(ask.system, f"{ask.user}\n\n{ask.hint}")


def keyword_judge(ask: Ask) -> str | None:
    """A judge does not have to be a language model. ``ask.turn`` has the raw turn."""
    text = ask.turn.message.text.lower()
    return next((a.name for a in ask.turn.agents if a.name.lower() in text), None)


if __name__ == "__main__":
    agents = [Agent("Ada", "Calendar and scheduling."), Agent("Bolt", "Deploys and CI.")]
    for judge in (text_judge, keyword_judge):
        router = Router(agents, judge)
        for text in ("bolt, is the build green?", "Sam, lunch?"):
            decision = router.route(text, sender="Mina", last="Ada")
            print(f"{judge.__name__:14} {text!r:28} -> {decision.agent or 'nobody'}")
