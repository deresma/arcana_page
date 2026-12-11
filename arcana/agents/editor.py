"""Content & Experience Editor - Sales, Marketing & Customer Relations (course role #34, Template Method)."""

from __future__ import annotations

from arcana.agents.base import Agent, AgentOutputError
from arcana.catalog import Catalog
from arcana.messages import Message, MessageType


class ContentEditor(Agent):
    ROLE = "Content & Experience Editor"
    DEPARTMENT = "Sales, Marketing & Customer Relations"
    PROMPT_FILE = "04_content_experience_editor.md"
    TEMPERATURE = 0.8

    def __init__(self, client, catalog: Catalog):
        super().__init__("Editor Ayca", client)
        self._catalog = catalog

    def act(self, message: Message) -> Message:
        brief = dict(message.get("brief"))
        approved = message.get("approved")
        # The Editor only sees public_view: spoiler notes and license details never reach it.
        items = [self._catalog.public_view(a["id"], brief["daily_pages"]) for a in approved]

        result = self._ask_llm({
            "reader_brief": brief,
            "approved_series": items,
            "total_try": message.get("total_try"),
            "budget_try": message.get("budget_try"),
        })

        allowed = {i["id"] for i in items}
        cards = [c for c in result.get("items", []) if c.get("id") in allowed]
        if not cards:
            raise AgentOutputError("The Editor produced no content for the approved series.")
        # The Editor cannot change the order or the books: cards follow the approved order.
        order = {i["id"]: n for n, i in enumerate(items)}
        cards.sort(key=lambda c: order[c["id"]])
        for c in cards:
            view = next(i for i in items if i["id"] == c["id"])
            c["series_title"] = view["series_title"]
            c["author"] = view["author"]
            c["price_try"] = view["price_try"]
            c["reading_plan"] = view["reading_plan"]
            c["tone"] = view["tone"]
            c["ending_weight"] = view["ending_weight"]

        return Message(MessageType.COLLECTION, self.name, {
            "brief": brief,
            "collection_title": result.get("collection_title", "Arcana & Page Collection"),
            "intro": result.get("intro", ""),
            "items": cards,
            "closing": result.get("closing", ""),
            "total_try": message.get("total_try"),
            "budget_try": message.get("budget_try"),
        })
