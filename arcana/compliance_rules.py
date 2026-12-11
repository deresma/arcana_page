"""License and budget rules (Specification pattern).

- ComplianceRule is the abstract rule contract.
- LicenseRule and BudgetRule implement the same check() method differently (Polymorphism).
- BudgetGuard keeps the budget limit private; it cannot be changed from outside (Encapsulation).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class RuleResult:
    passed: bool
    rule: str
    reason: str


class BudgetExceededError(Exception):
    pass


class BudgetGuard:
    """Protects the reader's budget. The limit is set only in the constructor."""

    def __init__(self, limit_try: float):
        if limit_try <= 0:
            raise ValueError("The budget must be greater than zero.")
        self.__limit = float(limit_try)
        self.__spent = 0.0

    @property
    def limit(self) -> float:
        return self.__limit

    @property
    def remaining(self) -> float:
        return self.__limit - self.__spent

    def reserve(self, amount: float) -> None:
        if amount <= 0:
            raise ValueError("The amount must be positive.")
        if amount > self.remaining:
            raise BudgetExceededError(
                f"{amount:.0f} TRY exceeds the remaining budget ({self.remaining:.0f} TRY)")
        self.__spent += amount


class ComplianceRule(ABC):
    name: str = "rule"

    @abstractmethod
    def check(self, series: dict) -> RuleResult:
        """Evaluates a series against the rule."""


class LicenseRule(ComplianceRule):
    name = "license"

    def __init__(self, today: date | None = None, required_format: str = "ebook"):
        self._today = today or date.today()
        self._format = required_format

    def check(self, series: dict) -> RuleResult:
        lic = series["license"]
        if lic["status"] != "active":
            return RuleResult(False, self.name, f"license status is '{lic['status']}' (not active)")
        if date.fromisoformat(lic["valid_until"]) < self._today:
            return RuleResult(False, self.name, f"license expired on {lic['valid_until']}")
        if self._format not in lic["formats"]:
            return RuleResult(False, self.name, f"license does not cover the '{self._format}' format")
        return RuleResult(True, self.name, f"license active (until {lic['valid_until']})")


class BudgetRule(ComplianceRule):
    name = "budget"

    def __init__(self, guard: BudgetGuard):
        self._guard = guard

    def check(self, series: dict) -> RuleResult:
        price = series["price_try"]
        try:
            self._guard.reserve(price)
        except BudgetExceededError as exc:
            return RuleResult(False, self.name, str(exc))
        return RuleResult(True, self.name,
                          f"{price} TRY reserved, {self._guard.remaining:.0f} TRY left")
