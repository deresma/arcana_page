"""Community & Reader Experience Specialist - Operations & Sector-Specific (course role #49 CX Researcher, Observer)."""

from __future__ import annotations

from arcana.agents.base import Agent
from arcana.messages import Message, MessageType


class ReaderExperienceSpecialist(Agent):
    ROLE = "Community & Reader Experience Specialist"
    DEPARTMENT = "Operations & Sector-Specific"
    PROMPT_FILE = "05_reader_experience_specialist.md"
    TEMPERATURE = 0.0

    def __init__(self, client):
        super().__init__("Reader Experience Specialist Mert", client)

    def act(self, message: Message) -> Message:
        previous = message.get("previous_collection")
        shown = [{"position": n + 1, "id": i["id"], "series_title": i["series_title"],
                  "tone": i.get("tone"), "ending_weight": i.get("ending_weight")}
                 for n, i in enumerate(previous["items"])]
        result = self._ask_llm({
            "reader_feedback": message.get("feedback"),
            "previous_collection": shown,
        })

        exclude = self._resolve_affected(shown, result)

        return Message(MessageType.REVISION_REQUEST, self.name, {
            "previous_brief": dict(previous["brief"]),
            "revision": {
                "sentiment": result.get("sentiment"),
                "issue_type": result.get("issue_type"),
                "keep": result.get("keep", []),
                "change": result.get("change", []),
                "request": result.get("revision_request", ""),
            },
            "exclude_ids": exclude,
            "excluded_titles": [s["series_title"] for s in shown if s["id"] in exclude],
        })

    @staticmethod
    def _resolve_affected(shown: list[dict], result: dict) -> list[str]:
        """Determines exactly which series the reader rejected.

        The model reports two things: direct ids (affected_ids) and the traits the
        reader rejected (rejected_traits). Code then matches which series actually
        have those traits, using the real collection data. So even when the reader
        describes a series as "the one with the bittersweet ending", the right series
        are found reliably.
        """
        shown_ids = {s["id"] for s in shown}
        ids = {sid for sid in result.get("affected_ids", []) if sid in shown_ids}
        traits = result.get("rejected_traits") or {}
        bad_endings = set(traits.get("ending_weight", []))
        bad_tones = set(traits.get("tone", []))
        for item in shown:
            if item["ending_weight"] in bad_endings or item["tone"] in bad_tones:
                ids.add(item["id"])
        return [s["id"] for s in shown if s["id"] in ids]   # keep the collection order
