"""Catalog & Recommendation Engineer - IT, Data & Product (course roles #16 Data Scientist, #17 DBA)."""

from __future__ import annotations

from arcana.agents.base import Agent, AgentOutputError
from arcana.catalog import Catalog
from arcana.messages import Message, MessageType


class CatalogEngineer(Agent):
    ROLE = "Catalog & Recommendation Engineer"
    DEPARTMENT = "IT, Data & Product"
    PROMPT_FILE = "02_catalog_recommendation_engineer.md"
    TEMPERATURE = 0.0

    def __init__(self, client, catalog: Catalog):
        super().__init__("Engineer Deniz", client)
        self._catalog = catalog

    def act(self, message: Message) -> Message:
        brief = dict(message.get("brief"))
        exclude = set(message.get("exclude_ids", []))

        # 1) Code pre-filters: the model may only choose from this list (guards against hallucination).
        shortlist = self._catalog.search(brief, exclude_ids=exclude)
        if not shortlist:
            raise AgentOutputError("No series in the catalog matches the brief.")
        options = []
        for c in shortlist:
            view = self._catalog.public_view(c["id"], brief["daily_pages"])
            options.append({k: view[k] for k in ("id", "series_title", "tropes", "tone",
                                                  "ending_weight", "pace", "price_try")}
                           | {"total_days": view["reading_plan"]["total_days"],
                              "match_score": c["match_score"]})

        # 2) The model ranks and justifies.
        result = self._ask_llm({"brief": brief, "options": options})

        # 3) Code validates: an ID that is not on the list is rejected.
        allowed = {o["id"] for o in options}
        picks, seen = [], set()
        for item in result.get("selections", []):
            sid = item.get("id")
            if sid in allowed and sid not in seen:
                title = next(o["series_title"] for o in options if o["id"] == sid)
                picks.append({"id": sid, "series_title": title, "reason": item.get("reason", "")})
                seen.add(sid)
            elif sid not in allowed:
                self._log.warning("     \033[33m⚠ The model suggested an ID outside the catalog; "
                                  "rejected by code: %s\033[0m", sid)
        if not picks:
            raise AgentOutputError("The Engineer did not select a valid candidate.")

        return Message(MessageType.CANDIDATES, self.name, {
            "brief": brief,
            "candidates": picks[:5],
            "exclude_ids": sorted(exclude),
        })
