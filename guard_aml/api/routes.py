from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException

from guard_aml.application.aml_service import AMLOrchestratorService
from guard_aml.domain.models import EvaluationResult, Transaction

router = APIRouter(prefix="/api/v1/compliance", tags=["compliance"])


def get_service() -> AMLOrchestratorService:
    return AMLOrchestratorService()


@router.post("/verify", response_model=EvaluationResult)
def verify(
    inn: str,
    transactions: List[Transaction],
    svc: AMLOrchestratorService = Depends(get_service),
) -> EvaluationResult:
    if not inn or len(inn) < 10:
        raise HTTPException(status_code=422, detail="invalid inn")
    return svc.analyze_company(inn, transactions)