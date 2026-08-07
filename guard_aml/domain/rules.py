from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import timedelta
from decimal import Decimal
from typing import Iterable

from guard_aml.config import settings
from guard_aml.domain.models import Company, RuleResult, Transaction


class BaseAMLRule(ABC):
    name: str = "BASE"

    @abstractmethod
    def execute(self, company: Company, txns: Iterable[Transaction]) -> RuleResult: ...


class VelocityTransitRule(BaseAMLRule):
    name = "VELOCITY_TRANSIT_90_IN_48H"

    def execute(self, company: Company, txns: Iterable[Transaction]) -> RuleResult:
        txs = list(txns)
        inbound = sum((t.amount for t in txs if t.direction == "INBOUND"), Decimal("0"))
        outbound = sum((t.amount for t in txs if t.direction == "OUTBOUND"), Decimal("0"))
        if inbound <= 0:
            return RuleResult(rule_name=self.name, score=0, triggered=False, marker="no_inbound")
        ratio = outbound / inbound
        triggered = ratio >= Decimal(str(settings.velocity_threshold_pct))
        score = 60 if triggered else 0
        marker = f"out/in={ratio:.2%}"
        return RuleResult(rule_name=self.name, score=score, triggered=triggered, marker=marker)


class TaxStarvationRule(BaseAMLRule):
    name = "TAX_STARVATION_0.9_PCT"

    def execute(self, company: Company, txns: Iterable[Transaction]) -> RuleResult:
        total = sum((t.amount for t in txns), Decimal("0"))
        tax = getattr(company, "tax_paid_12m", Decimal("0"))
        if total <= 0:
            return RuleResult(rule_name=self.name, score=0, triggered=False, marker="no_turnover")
        ratio = tax / total
        triggered = ratio < Decimal(str(settings.tax_starvation_threshold_pct))
        score = 40 if triggered else 0
        marker = f"tax/turnover={ratio:.4f}"
        return RuleResult(rule_name=self.name, score=score, triggered=triggered, marker=marker)


class EODClearanceRule(BaseAMLRule):
    name = "EOD_CLEARANCE"

    def execute(self, company: Company, txns: Iterable[Transaction]) -> RuleResult:
        by_day: dict = {}
        for t in txns:
            d = t.ts.date().isoformat()
            delta = t.amount if t.direction == "INBOUND" else -t.amount
            by_day[d] = by_day.get(d, Decimal("0")) + delta
        if not by_day:
            return RuleResult(rule_name=self.name, score=0, triggered=False, marker="empty")
        inflow = sum((v for v in by_day.values() if v > 0), Decimal("0"))
        if inflow <= 0:
            return RuleResult(rule_name=self.name, score=0, triggered=False, marker="no_inflow")
        max_abs = max((abs(v) for v in by_day.values()), default=Decimal("0"))
        ratio = max_abs / inflow
        triggered = ratio >= Decimal(str(settings.eod_clearance_threshold))
        score = 50 if triggered else 0
        marker = f"max_eod_net/inflow={ratio:.2%}"
        return RuleResult(rule_name=self.name, score=score, triggered=triggered, marker=marker)


DEFAULT_RULES: list[BaseAMLRule] = [
    VelocityTransitRule(),
    TaxStarvationRule(),
    EODClearanceRule(),
]