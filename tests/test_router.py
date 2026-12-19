import asyncio

import pytest

from addressee import NOBODY, Agent, Decision, JudgeError, Message, Router, Thread, rules, stay_quiet

ADA = Agent("Ada", "Calendar and scheduling.", aliases=("ada-bot",))
BOLT = Agent("Bolt", "Deploys and CI.")


class Scripted:
    """A judge that answers from a script and remembers what it was asked."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.asks = []

    def __call__(self, ask):
        self.asks.append(ask)
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer


def router(*answers, **kw):
    judge = Scripted(*answers)
    return Router([ADA, BOLT], judge, **kw), judge


# ── rules decide without the judge ───────────────────────────────────────────────────────


def test_direct_message_goes_to_its_agent():
    r, judge = router()
    d = r.route("hello", direct_to="Bolt")
    assert (d.agents, d.by) == (("Bolt",), "direct") and not judge.asks


def test_mentions_react_in_order_and_resolve_aliases():
    r, judge = router()
    d = r.route("you two, sync up", mentions=["bolt", "ada-bot", "Bolt", "someone-else"])
    assert (d.agents, d.by) == (("Bolt", "Ada"), "mentioned") and not judge.asks


def test_agent_does_not_react_to_its_own_mention():
    r, _ = router()
    d = r.route("note to self", sender="Ada", from_agent=True, mentions=["Ada", "Bolt"])
    assert d.agents == ("Bolt",)


def test_untagged_message_from_an_agent_is_for_nobody():
    r, judge = router()
    d = r.route("done, deployed", sender="Bolt", from_agent=True, last="Bolt")
    assert (d.agents, d.by, bool(d)) == ((), "agents_stay_out", False) and not judge.asks


def test_thread_without_agents_and_muted_thread_stay_quiet():
    r, judge = router()
    assert r.route("lunch?", engaged=False).by == "not_engaged"
    assert r.route("lunch?", muted=True).by == "muted"
    assert r.route("lunch?", muted=True, mentions=["Ada"]).agent == "Ada"  # a mention still gets through
    assert not judge.asks


def test_no_candidates_present():
    r, judge = router()
    d = r.route("anyone?", present=[])
    assert (d.agents, d.by) == ((), "no_candidates") and not judge.asks


# ── the judge decides the rest ───────────────────────────────────────────────────────────


def test_judge_picks_an_agent_or_nobody():
    r, judge = router("Bolt", NOBODY, None)
    assert r.route("is the build green?", last="Ada") == Decision(("Bolt",), "judge")
    assert r.route("Sam, lunch?", last="Ada") == Decision((), "judge")
    assert r.route("ok thanks Sam", last="Ada") == Decision((), "judge")
    assert len(judge.asks) == 3


def test_judge_answer_is_read_leniently_but_checked():
    r, _ = router('{"agent": "Ada"}', " ada-bot. ", '"BOLT"', "Zed")
    assert r.route("a", last="Bolt").agent == "Ada"
    assert r.route("b", last="Bolt").agent == "Ada"  # alias, any case, stray punctuation
    assert r.route("c", last="Ada").agent == "Bolt"
    d = r.route("d", last="Ada")  # not a candidate: the fallback decides
    assert (d.agents, d.by) == (("Ada",), "fallback") and "Zed" in d.note


def test_only_present_agents_are_candidates():
    r, judge = router("Bolt")
    d = r.route("ship it", last="Bolt", present=["Ada"])
    assert judge.asks[0].options == ("Ada", NOBODY)
    assert (d.agents, d.by) == ((), "fallback")  # Bolt is not here, and neither is the last speaker


def test_failing_judge_falls_back_and_keeps_the_error():
    boom = RuntimeError("rate limited")
    r, _ = router(boom, JudgeError("garbled"), '{"who": "Ada"}', 42)
    d = r.route("hm", last="Bolt")
    assert (d.agents, d.by, d.error) == (("Bolt",), "fallback", boom)
    assert r.route("hm").agents == ()  # nobody replied before: nobody reacts
    assert isinstance(r.route("hm", last="Ada").error, JudgeError)  # JSON without an "agent"
    assert r.route("hm", last="Ada").by == "fallback"  # not a string at all


def test_without_a_judge_the_fallback_decides():
    r = Router([ADA, BOLT])
    assert r.route("and then?", last="Ada") == Decision(("Ada",), "fallback")
    assert Router([ADA, BOLT], fallback=stay_quiet).route("and then?", last="Ada").agents == ()


# ── extension points ─────────────────────────────────────────────────────────────────────


def test_custom_rules_run_in_order_and_are_named():
    def closed(turn):
        return Decision.nobody(note="office closed") if "after hours" in turn.message.text else None

    r, judge = router("Ada", rules=[closed, *rules.DEFAULT_RULES, rules.sole_candidate])
    d = r.route("after hours question", last="Ada")
    assert (d.agents, d.by, d.note) == ((), "closed", "office closed")
    assert r.route("hi", present=["Bolt"]).by == "sole_candidate" and not judge.asks
    assert r.route("hi", last="Ada").by == "judge"


def test_on_decision_sees_every_turn():
    seen = []
    r, _ = router("Ada", on_decision=lambda turn, d: seen.append((turn.message.text, d.by)))
    r.route("one", mentions=["Bolt"])
    r.route("two", last="Ada")
    assert seen == [("one", "mentioned"), ("two", "judge")]


def test_message_and_thread_objects_or_keywords():
    r, judge = router("Ada", "Ada")
    a = r.route(Message("move it", sender="Mina"), Thread(history=[("Mina", "hi")], last="Ada"))
    b = r.route("move it", sender="Mina", history=[("Mina", "hi")], last="Ada")
    assert a == b and judge.asks[0].user == judge.asks[1].user
    with pytest.raises(TypeError, match="colour"):
        r.route("x", colour="red")
    with pytest.raises(TypeError, match="sender"):
        r.route(Message("x"), sender="Mina")


def test_roster_is_validated():
    assert Router(["Ada", "Bolt"]).agents == (Agent("Ada"), Agent("Bolt"))
    with pytest.raises(ValueError, match="share"):
        Router([Agent("Ada"), Agent("Bolt", aliases=("ada",))])
    with pytest.raises(ValueError, match="nobody"):
        Router(["Nobody"])
    with pytest.raises(ValueError, match="needs a name"):
        Agent(" ")


# ── async ────────────────────────────────────────────────────────────────────────────────


def test_aroute_awaits_async_judges_and_threads_sync_ones():
    async def slow(ask):
        await asyncio.sleep(0)
        return "Bolt"

    class Callable_:
        async def __call__(self, ask):
            return "Ada"

    async def main():
        assert (await Router([ADA, BOLT], slow).aroute("go", last="Ada")).agent == "Bolt"
        assert (await Router([ADA, BOLT], Callable_()).aroute("go")).agent == "Ada"
        assert (await Router([ADA, BOLT], lambda ask: "Bolt").aroute("go")).agent == "Bolt"
        assert (await Router([ADA, BOLT], slow).aroute("hey", mentions=["Ada"])).by == "mentioned"

    asyncio.run(main())


def test_route_refuses_an_async_judge_instead_of_guessing():
    async def slow(ask):
        return "Bolt"

    d = Router([ADA, BOLT], slow).route("go", last="Ada")
    assert (d.agents, d.by) == (("Ada",), "fallback") and "aroute" in d.note
