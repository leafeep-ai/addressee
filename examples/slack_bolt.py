"""Sketch: wiring addressee into a Slack app built with Bolt for Python.

This file shows where each fact comes from in a Slack event. It is not a complete app: you
bring the judge, the agents that write the replies, and somewhere to keep thread state.
One Slack app is one bot user, so a team of agents is usually several apps that share one
router. This sketch is the app for a single agent, "Ada", and knows its teammates' bot IDs.

    pip install slack-bolt
"""

from __future__ import annotations

import os
import re
from collections import defaultdict

from slack_bolt import App

from addressee import Agent, Message, Router, Thread

app = App(token=os.environ["SLACK_BOT_TOKEN"], signing_secret=os.environ["SLACK_SIGNING_SECRET"])

ME = "Ada"
AGENTS = [Agent("Ada", "Calendar and scheduling."), Agent("Bolt", "Deploys and CI.")]
BOT_USER = {"U0ADA": "Ada", "U0BOLT": "Bolt"}  # each agent's Slack bot user ID


def my_judge(ask):  # see examples/anthropic_judge.py and examples/any_model.py
    raise NotImplementedError


router = Router(AGENTS, my_judge)

# Thread state lives with you. Dicts are enough for a sketch; use your database in production.
last_speaker: dict[str, str] = {}
history: dict[str, list[tuple[str, str]]] = defaultdict(list)
muted: set[str] = set()


@app.event("message")
def on_message(event, say):
    key = event.get("thread_ts") or event["ts"]
    author = event.get("user", "")
    text = event.get("text", "")
    sender = BOT_USER.get(author, author)

    message = Message(
        text=text,
        sender=sender,
        mentions=tuple(BOT_USER[u] for u in re.findall(r"<@(\w+)>", text) if u in BOT_USER),
        direct_to=ME if event.get("channel_type") == "im" else None,  # a DM to this app is a DM to Ada
        from_agent="bot_id" in event,
    )
    thread = Thread(
        history=tuple(history[key]),
        last=last_speaker.get(key),
        engaged=key in last_speaker,  # an agent has replied in this thread before
        muted=key in muted,
    )

    decision = router.route(message, thread)
    history[key].append((sender, text))

    if ME in decision.agents:  # every app runs the same router; each one answers only for itself
        reply = "(Ada's answer goes here)"  # run your agent and post what it says
        say(text=reply, thread_ts=key)
        history[key].append((ME, reply))
        last_speaker[key] = ME
