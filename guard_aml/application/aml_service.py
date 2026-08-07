from __future__ import annotations

import logging
from typing import List, Optional

from guard_aml.config import settings
from guard_aml.domain.models import (
    Company,
    EvaluationResult,
    RiskLevel,
    RuleResult,
    Transaction,
)
from guard_aml.domain.rules import BaseAMLRule, DEFAULT_RULES
from guard_aml.infrastructure.ai_client import AIAnalystClient
from guard_aml.infrastructure.dadata_client import DaDataClient, DaDataError

log = logging.getLogger(__name__)


def _level(score: int) -> RiskLevel:
    if score >= settings.risk_score_critical:
        return RiskLevel.CRITICAL
    if score >= settings.risk_score_high:
        return RiskLevel.HIGH
    if score > 0:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


class AMLOrchestratorService:
    def __init__(
        self,
        dadata: Optional[DaDataClient] = None,
        ai: Optional[AIAnalystClient] = None,
        rules: Optional[List[BaseAMLRule]] = None,
    ) -> None:
        self._dadata = dadata or DaDataClient()
        self._ai = ai or AIAnalystClient()
        self._rules = rules or DEFAULT_RULES

    def analyze_company(self, inn: str, txns: List[Transaction]) -> EvaluationResult:
        try:
            company = self._dadata.lookup(inn)
        except DaDataError as e:
            log.error("DaData lookup failed for %s: %s", inn, e)
            company = Company(
                inn=inn, name="UNKNOWN",
                status=__import__("guard_aml.domain.models", fromlist=["CompanyStatus"]).CompanyStatus.INACTIVE,
                registered_at=__import__("datetime").datetime.utcnow(),
                okved_codes=[], new_company_boost=0.0,
            )

        rule_results: List[RuleResult] = [r.execute(company, txns) for r in self._rules]
        base = sum((r.score for r in rule_results), 0)
        boost = int(company.new_company_boost * 100)
        total = min(100, base + boost)
        level = _level(total)

        verdict = None
        if total >= settings.risk_score_high:
            verdict = self._ai.analyze(company, rule_results, txns)

        return EvaluationResult(
            inn=inn, total_score=total, risk_level=level,
            rules=rule_results, ai_verdict=verdict, company=company,
        )