"""Messages to send and timers to set after an event is handled — to the sender and to
anyone else (buyers in a negotiation, the owner). Collected during handling, flushed at the end."""

from __future__ import annotations

from dataclasses import dataclass, field

from .channels.base import ChannelUserRef, Reply
from .db.models import User


@dataclass
class Out:
    to: ChannelUserRef
    lang: str
    reply: Reply
    user_id: object | None = None  # for the voice policy at flush time


@dataclass
class Job:
    name: str
    delay_s: float
    key: str  # idempotency key: the same key is scheduled once
    kwargs: dict[str, str]


@dataclass
class Outbox:
    items: list[Out] = field(default_factory=list)
    jobs: list[Job] = field(default_factory=list)

    def add(self, user: User, reply: Reply) -> None:
        self.items.append(Out(ChannelUserRef(user.channel, user.channel_user_id), user.preferred_language, reply,
                              user.id))

    def schedule(self, name: str, delay_s: float, key: str, **kwargs: str) -> None:
        self.jobs.append(Job(name, max(delay_s, 0.0), key, kwargs))
