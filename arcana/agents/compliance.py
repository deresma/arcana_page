"""License & Budget Compliance Officer - Finance, Legal & HR (course roles #29 Compliance, #03 CFO budget guard).

Key design decision: Python rules make the approve/reject decision.
The language model only writes the explanation of those decisions for the reader and the team.
"""

from __future__ import annotations

from arcana.agents.base import Agent
from arcana.catalog import Catalog
from arcana.compliance_rules import BudgetGuard, BudgetRule, ComplianceRule, LicenseRule
from arcana.messages import Message, MessageType


class ComplianceOfficer(Agent):
    ROLE = "License & Budget Compliance Officer"
    DEPARTMENT = "Finance, Legal & HR"
    PROMPT_FILE = "03_license_budget_compliance_officer.md"
    TEMPERATURE = 0.0

    def __init__(self, client, catalog: Catalog):
        super().__init__("Compliance Officer Kerem", client)
        self._catalog = catalog

    def act(self, message: Message) -> Message:
        brief = dict(message.get("brief"))
        guard = BudgetGuard(brief["budget_try"])
        rules: list[ComplianceRule] = [LicenseRule(), BudgetRule(guard)]

        approved, rejected, decisions = [], [], []
        for cand in message.get("candidates"):
            series = self._catalog.get(cand["id"])
            results = []
            for rule in rules:                 # same command, different rule (polymorphism)
                res = rule.check(series)
                results.append(res)
                if not res.passed:
                    break                      # stop at the first failed rule; no budget is reserved
            ok = all(r.passed for r in results)
            entry = {"id": series["id"], "series_title": series["series_title"],
                     "price_try": series["price_try"], "approved": ok,
                     "checks": [{"rule": r.rule, "passed": r.passed, "reason": r.reason} for r in results]}
            decisions.append(entry)
            (approved if ok else rejected).append({**cand, "series_title": series["series_title"],
                                                   "price_try": series["price_try"],
                                                   "reason_code": results[-1].reason})

        notes = self._ask_llm({
            "budget_limit_try": guard.limit,
            "remaining_budget_try": guard.remaining,
            "decisions": decisions,
        })

        return Message(MessageType.COMPLIANCE_REPORT, self.name, {
            "brief": brief,
            "approved": approved,
            "rejected": rejected,
            "total_try": guard.limit - guard.remaining,
            "budget_try": guard.limit,
            "summary": notes.get("summary", ""),
            "notes": notes.get("notes", []),
            "exclude_ids": list(message.get("exclude_ids", [])),
        })
