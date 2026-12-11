"""The communication contract between agents.

Agents never know each other; they only receive a Message and return a Message.
Message is a 'frozen' dataclass: once sent it cannot be changed (Encapsulation / Immutability).
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from types import MappingProxyType
from typing import Any, Mapping


class MessageType(Enum):
    READER_REQUEST = "READER_REQUEST"
    BRIEF = "BRIEF"
    CANDIDATES = "CANDIDATE_LIST"
    COMPLIANCE_REPORT = "COMPLIANCE_REPORT"
    APPROVED_LIST = "APPROVED_LIST"
    COLLECTION = "COLLECTION"
    FEEDBACK = "FEEDBACK"
    REVISION_REQUEST = "REVISION_REQUEST"


_counter = itertools.count(1)


@dataclass(frozen=True)
class Message:
    msg_type: MessageType
    sender: str
    payload: Mapping[str, Any]
    msg_id: int = field(default_factory=lambda: next(_counter))
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))

    def __post_init__(self):
        # Turn the payload into a read-only view: the receiving agent cannot modify the message.
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))

    def get(self, key: str, default: Any = None) -> Any:
        return self.payload.get(key, default)
