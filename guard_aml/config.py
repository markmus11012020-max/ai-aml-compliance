from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    dadata_token: str = os.getenv("DADATA_TOKEN", "REPLACE_ME")
    dadata_url: str = "https://suggestions.dadata.ru/suggestions/api/4_1/rs/findById/party"
    ai_provider: str = os.getenv("AI_PROVIDER", "gigachat")
    gigachat_token: str = os.getenv("GIGACHAT_TOKEN", "REPLACE_ME")
    yandex_token: str = os.getenv("YANDEX_GPT_TOKEN", "REPLACE_ME")

    velocity_threshold_pct: float = 0.90
    velocity_window_hours: int = 48
    tax_starvation_threshold_pct: float = 0.009
    eod_clearance_threshold: float = 0.05
    new_company_months: int = 3
    risk_score_critical: int = 70
    risk_score_high: int = 40


settings = Settings()