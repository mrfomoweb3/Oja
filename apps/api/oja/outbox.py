"""Messages to send after an event is handled — to the sender and to anyone else
(buyers in a negotiation, the owner). Collected during handling, sent at the end."""

from __future__ import annotations

from dataclasses import dataclass, field

from .channels.base import ChannelUserRef, Reply
from .db.models import User


@dataclass
class Out:
    to: ChannelUserRef
    lang: str
    reply: Reply


@dataclass
class Outbox:
    items: list[Out] = field(default_factory=list)

    def add(self, user: User, reply: Reply) -> None:
        self.items.append(Out(ChannelUserRef(user.channel, user.channel_user_id), user.preferred_language, reply))
