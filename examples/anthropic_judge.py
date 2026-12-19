"""A judge backed by Claude. Copy this file into your project and change what you need.

addressee ships no model client. This is a recipe, not part of the package: it shows the
three things a good judge does with whatever API it talks to.

1. Cache the stable half. ``ask.system`` (instructions, examples, roster) is the same for
   every message in a room, so it goes in a cached system block.
2. Constrain the reply. ``ask.schema`` only allows the candidate names and "nobody", so the
   model cannot answer with anything else.
3. Keep it small. No thinking, a few output tokens: this is a classification.

    pip install anthropic
    export ANTHROPIC_API_KEY=...
    python examples/anthropic_judge.py
"""

from __future__ import annotations

import anthropic

from addressee import Agent, Ask, JudgeError, Router

client = anthropic.Anthropic()


def claude_judge(ask: Ask) -> str:
    response = client.messages.create(
        model="claude-haiku-5-5",
        max_tokens=64,
        thinking={"type": "disabled"},
        system=[{"type": "text", "text": ask.system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": ask.user}],
        output_config={"format": {"type": "json_schema", "schema": ask.schema}},
    )
    text = next((block.text for block in response.content if block.type == "text"), None)
    if text is None:
        raise JudgeError(f"no text in the response (stop_reason={response.stop_reason!r})")
    return text  # '{"agent": "Ada"}': the router parses and checks it


if __name__ == "__main__":
    router = Router(
        [
            Agent("Ada", "Calendar, scheduling and meeting notes."),
            Agent("Bolt", "Deploys, CI and incident response."),
        ],
        judge=claude_judge,
    )
    thread = [("Mina", "@Ada when is the design review?"), ("Ada", "Thursday at 3pm.")]
    for text in ("can you move it to Friday?", "Joon, are you joining that one?", "also the staging deploy looks stuck"):
        decision = router.route(text, sender="Mina", history=thread, last="Ada")
        print(f"{text!r:45} -> {decision.agent or 'nobody'}  (by {decision.by})")
