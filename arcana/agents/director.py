"""Curation & Strategy Director - Executive Management & Strategy (course role #07, Strategy)."""

from __future__ import annotations

from arcana.agents.base import Agent, AgentOutputError
from arcana.messages import Message, MessageType

LINES = {"light", "balanced", "dark", "slow_burn"}
ENDINGS = {"light", "medium", "heavy"}


class CurationDirector(Agent):
    ROLE = "Curation & Strategy Director"
    DEPARTMENT = "Executive Management & Strategy"
    PROMPT_FILE = "01_curation_strategy_director.md"
    TEMPERATURE = 0.0

    def __init__(self, client, trope_labels: dict):
        super().__init__("Director Lale", client)
        self._trope_labels = dict(trope_labels)

    def act(self, message: Message) -> Message:
        # The same agent handles two kinds of work with its own strategy: first brief or revision.
        if message.msg_type is MessageType.READER_REQUEST:
            task = {
                "task": "FIRST_BRIEF",
                "reader_request": message.get("text"),
                "allowed_tropes": self._trope_labels,
            }
        elif message.msg_type is MessageType.REVISION_REQUEST:
            task = {
                "task": "BRIEF_REVISION",
                "previous_brief": message.get("previous_brief"),
                "revision_request": message.get("revision"),
                "allowed_tropes": self._trope_labels,
            }
        else:
            raise AgentOutputError(f"{self.name} does not handle this message type: {message.msg_type}")

        brief = self._validate(self._ask_llm(task), message)
        payload = {"brief": brief}
        if message.msg_type is MessageType.REVISION_REQUEST:
            payload["exclude_ids"] = list(message.get("exclude_ids", []))
        return Message(MessageType.BRIEF, self.name, payload)

    def _validate(self, brief: dict, message: Message) -> dict:
        """Makes the model's brief follow the contract; cleans up undefined values."""
        valid = set(self._trope_labels)
        brief["preferred_tropes"] = [t for t in brief.get("preferred_tropes", []) if t in valid]
        brief["avoid_tropes"] = [t for t in brief.get("avoid_tropes", []) if t in valid]
        if brief.get("collection_line") not in LINES:
            brief["collection_line"] = "balanced"
        if brief.get("max_ending_weight") not in ENDINGS:
            brief["max_ending_weight"] = "medium"
        try:
            brief["daily_pages"] = max(5, int(brief.get("daily_pages") or 30))
        except (TypeError, ValueError):
            brief["daily_pages"] = 30
        try:
            brief["budget_try"] = float(brief.get("budget_try") or 0)
        except (TypeError, ValueError):
            brief["budget_try"] = 0.0
        if brief["budget_try"] <= 0:
            prev = message.get("previous_brief") or {}
            brief["budget_try"] = float(prev.get("budget_try", 300))
        if not brief["preferred_tropes"]:
            raise AgentOutputError("The Director's brief contains no valid trope.")
        return brief
