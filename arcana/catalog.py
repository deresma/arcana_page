"""Fictional book catalog (Repository).

Catalog data is exposed read-only. Internal fields such as spoiler notes stay
inside this class and are never part of the view sent to the Editor (Encapsulation).
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

ENDING_ORDER = {"light": 0, "medium": 1, "heavy": 2}
LINE_TONES = {
    "light": {"light"},
    "balanced": {"light", "balanced"},
    "dark": {"balanced", "dark"},
    "slow_burn": {"light", "balanced", "dark"},
}


class Catalog:
    def __init__(self, path: Path):
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        self.__series = {s["id"]: s for s in raw["series"]}
        self.__trope_labels = dict(raw["trope_labels"])

    # --- read-only access ---
    @property
    def trope_labels(self) -> dict:
        return dict(self.__trope_labels)

    def exists(self, series_id: str) -> bool:
        return series_id in self.__series

    def get(self, series_id: str) -> dict:
        """Full record for compliance checks (returns a copy; the original cannot be changed)."""
        return copy.deepcopy(self.__series[series_id])

    def public_view(self, series_id: str, daily_pages: int) -> dict:
        """Reader-safe view: no spoiler notes and no license details."""
        s = self.__series[series_id]
        return {
            "id": s["id"],
            "series_title": s["series_title"],
            "author": s["author"],
            "publisher": s["publisher"],
            "premise": s["premise"],
            "tropes": [self.__trope_labels.get(t, t) for t in s["tropes"]],
            "tone": s["tone"],
            "ending_weight": s["ending_weight"],
            "pace": s["pace"],
            "price_try": s["price_try"],
            "reading_plan": self.reading_plan(series_id, daily_pages),
        }

    # --- business logic ---
    def reading_plan(self, series_id: str, daily_pages: int) -> dict:
        """Reading time is calculated by code, not by the model: pages / daily pace."""
        daily_pages = max(1, int(daily_pages))
        books = []
        for b in self.__series[series_id]["books"]:
            books.append({"title": b["title"], "pages": b["pages"],
                          "days": math.ceil(b["pages"] / daily_pages)})
        return {"daily_pages": daily_pages, "books": books,
                "total_days": sum(b["days"] for b in books)}

    def search(self, brief: dict, exclude_ids: set[str] | None = None, limit: int = 8) -> list[dict]:
        """Pre-filters and scores against the brief. License and price are deliberately
        not checked here: that is the Compliance Officer's job."""
        exclude_ids = exclude_ids or set()
        prefer = set(brief.get("preferred_tropes", []))
        avoid = set(brief.get("avoid_tropes", []))
        max_end = ENDING_ORDER.get(brief.get("max_ending_weight", "heavy"), 2)
        line = brief.get("collection_line", "balanced")
        tones = LINE_TONES.get(line, LINE_TONES["balanced"])

        scored = []
        for s in self.__series.values():
            if s["id"] in exclude_ids:
                continue
            if ENDING_ORDER[s["ending_weight"]] > max_end:
                continue
            if avoid & set(s["tropes"]):
                continue
            score = 3 * len(prefer & set(s["tropes"]))
            score += 2 if s["tone"] in tones else 0
            if line == "slow_burn" and s["pace"] == "slow":
                score += 2
            if score > 0:
                scored.append((score, s["id"]))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [{"id": sid, "match_score": sc} for sc, sid in scored[:limit]]
