from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from guard_aml.application.aml_service import AMLOrchestratorService
from guard_aml.domain.models import EvaluationResult, Transaction

router = APIRouter(prefix="/api/v1/compliance", tags=["compliance"])


class VerifyRequest(BaseModel):
    inn: str = Field(min_length=10, max_length=12)
    transactions: List[Transaction] = Field(default_factory=list)


def get_service() -> AMLOrchestratorService:
    return AMLOrchestratorService()


@router.post("/verify", response_model=EvaluationResult)
def verify(
    payload: VerifyRequest,
    svc: AMLOrchestratorService = Depends(get_service),
) -> EvaluationResult:
    if not payload.inn or len(payload.inn) < 10:
        raise HTTPException(status_code=422, detail="invalid inn")
    return svc.analyze_company(payload.inn, payload.transactions)
