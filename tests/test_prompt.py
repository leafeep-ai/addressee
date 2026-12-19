import pytest

from addressee import NOBODY, Agent, Example, JudgeError, Prompt, Router

AGENTS = [Agent("Ada", "Calendar and scheduling.", aliases=("ada-bot",)), Agent("Bolt")]


def ask_for(text="can you move it?", prompt=None, lines=8, **about):
    asks = []
    Router(AGENTS, lambda ask: asks.append(ask), prompt=prompt, lines=lines).route(text, **about)
    return asks[0]


def test_stable_half_and_changing_half_are_separate():
    a = ask_for("zebra", sender="Mina", last="Ada", history=["Mina: hi", ("Ada", "hello")])
    b = ask_for("quokka", sender="Joon", last="Bolt")
    assert a.system == b.system  # the cacheable half does not depend on the message
    assert "- Ada (also called ada-bot): Calendar and scheduling.\n- Bolt\n</agents>" in a.system
    assert a.user == (
        "<thread>\nMina: hi\nAda: hello\n</thread>\n\n"
        "Last agent to reply in this thread: Ada\n\n"
        '<message from="Mina">\nzebra\n</message>'
    )
    assert "zebra" not in a.system and "Mina" not in a.system


def test_history_is_capped_and_missing_parts_are_said_plainly():
    a = ask_for("", history=[f"Mina: {i}" for i in range(20)], lines=3)
    assert "<thread>\nMina: 17\nMina: 18\nMina: 19\n</thread>" in a.user
    assert "No agent has replied in this thread yet." in a.user
    assert "<message>\n(no text, attachment only)\n</message>" in a.user
    assert "<thread>" not in ask_for("x", history=["Mina: hi"], lines=0).user


def test_options_schema_and_hint_agree():
    a = ask_for()
    assert a.options == ("Ada", "Bolt", NOBODY)
    assert a.schema["properties"]["agent"]["enum"] == ["Ada", "Bolt", NOBODY]
    assert a.schema["required"] == ["agent"] and a.schema["additionalProperties"] is False
    assert a.hint.endswith("Ada, Bolt, nobody")
    assert a.turn.message.text == "can you move it?"


def test_parse_reads_json_or_a_bare_name():
    a = ask_for()
    assert a.parse('{"agent": "Bolt"}') == "Bolt"
    assert a.parse('```json\n{"agent": "nobody"}\n```') == "nobody"
    assert a.parse(' "Ada". ') == "Ada"
    for bad in ('{"who": "Ada"}', '{"agent": 3}', "{not json"):
        with pytest.raises(JudgeError):
            a.parse(bad)


def test_prompt_is_replaceable():
    prompt = Prompt("Pick who answers.", (Example("A", "hey B", "B"),))
    a = ask_for(prompt=prompt)
    assert a.system.startswith("Pick who answers.\n\n<examples>\nLast agent to reply: A / Message: hey B / Pick: B\n</examples>")
    assert "<examples>" not in ask_for(prompt=Prompt("Pick.", ())).system
