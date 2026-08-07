from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CompanyStatus(str, Enum):
    ACTIVE = "ACTIVE"
    LIQUIDATING = "LIQUIDATING"
    INACTIVE = "INACTIVE"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Transaction(BaseModel):
    model_config = ConfigDict(frozen=True)

    txn_id: str
    amount: Decimal = Field(gt=Decimal("0"))
    direction: str  # INBOUND / OUTBOUND
    ts: datetime
    counterparty_inn: Optional[str] = None
    purpose: Optional[str] = None

    @field_validator("direction")
    @classmethod
    def _dir(cls, v: str) -> str:
        if v not in {"INBOUND", "OUTBOUND"}:
            raise ValueError("direction must be INBOUND or OUTBOUND")
        return v


class Company(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    inn: str = Field(min_length=10, max_length=12)
    name: str
    status: CompanyStatus
    registered_at: datetime
    okved_codes: List[str] = Field(default_factory=list)
    new_company_boost: float = 0.0  # [0..1]

    @property
    def age_months(self) -> int:
        delta = datetime.utcnow() - self.registered_at
        return int(delta.days // 30)


class RuleResult(BaseModel):
    rule_name: str
    score: int = Field(ge=0, le=100)
    triggered: bool
    marker: str = ""


class AIVerdict(BaseModel):
    summary: str
    suspicious: bool
    justification: str
    confidence: float = Field(ge=0.0, le=1.0)


class EvaluationResult(BaseModel):
    inn: str
    total_score: int
    risk_level: RiskLevel
    rules: List[RuleResult]
    ai_verdict: Optional[AIVerdict] = None
    company: Company