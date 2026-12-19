"""Rules are plain functions. Runs as is: ``python examples/custom_rules.py``.

Anything you can decide without a model belongs in a rule: budgets, office hours, opt-outs,
a cap on how long agents may talk to each other. Rules run in order, first decision wins.
"""

from __future__ import annotations

from addressee import DEFAULT_RULES, Agent, Decision, Router, Turn, rules

SPENT_TODAY = {"usd": 4.80}
DAILY_BUDGET_USD = 5.00


def over_budget(turn: Turn) -> Decision | None:
    """Past the daily budget, stop asking the judge: whoever spoke last keeps the thread."""
    if SPENT_TODAY["usd"] < DAILY_BUDGET_USD:
        return None
    last = turn.find(turn.thread.last)
    return Decision.to(last.name, note="over budget") if last else Decision.nobody(note="over budget")


def thanks(turn: Turn) -> Decision | None:
    """Nobody needs to answer a thank-you."""
    if turn.message.text.strip().lower().rstrip("!. ") in {"thanks", "thank you", "ty", "thx"}:
        return Decision.nobody()
    return None


if __name__ == "__main__":
    router = Router(
        [Agent("Ada", "Calendar and scheduling."), Agent("Bolt", "Deploys and CI.")],
        judge=lambda ask: "Bolt",  # pretend model
        rules=[*DEFAULT_RULES, thanks, over_budget, rules.sole_candidate],
    )
    for text in ("thanks!", "is the build green?"):
        d = router.route(text, sender="Mina", last="Ada")
        print(f"{text!r:24} -> {d.agent or 'nobody':7} by {d.by}")
    SPENT_TODAY["usd"] = 5.10
    d = router.route("is the build green?", sender="Mina", last="Ada")
    print(f"{'(over budget)':24} -> {d.agent or 'nobody':7} by {d.by}")
