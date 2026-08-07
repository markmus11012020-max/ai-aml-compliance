from __future__ import annotations

import json
import logging
import re
from typing import Iterable, Optional

import httpx
from pydantic import ValidationError

from guard_aml.config import settings
from guard_aml.domain.models import AIVerdict, Company, RuleResult, Transaction

log = logging.getLogger(__name__)


class AIError(Exception):
    pass


_PROMPT_TEMPLATE = (
    "Ты AML-аналитик. ИНН: {inn}. Наименование: {name}.\n"
    "Сработавшие правила: {rules}\n"
    "Краткая история операций (кол-во={n}): first={first}, last={last}.\n"
    "Верни строго JSON: {{\"summary\": str, \"suspicious\": bool, "
    "\"justification\": str, \"confidence\": float 0..1}}"
)


class AIAnalystClient:
    def __init__(self, timeout: float = 20.0) -> None:
        self._timeout = timeout

    def _build_prompt(self, company: Company, rules: Iterable[RuleResult], txns: Iterable[Transaction]) -> str:
        rls = [f"{r.rule_name}({'+' + str(r.score) if r.triggered else '0'}): {r.marker}" for r in rules]
        txs = list(txns)
        first = txs[0].ts.isoformat() if txs else "n/a"
        last = txs[-1].ts.isoformat() if txs else "n/a"
        return _PROMPT_TEMPLATE.format(
            inn=company.inn, name=company.name, rules="; ".join(rls) or "none",
            n=len(txs), first=first, last=last,
        )

    def _call(self, prompt: str) -> str:
        if settings.ai_provider == "gigachat":
            token = settings.gigachat_token
            url = "https://gigachat.devices.api.sk.ru/api/v1/chat/completions"
        else:
            token = settings.yandex_token
            url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
        if token == "REPLACE_ME":
            log.warning("AI token not set; returning stub verdict")
            return json.dumps({"summary": "stub", "suspicious": True, "justification": "no-token", "confidence": 0.5})
        try:
            with httpx.Client(timeout=self._timeout) as c:
                r = c.post(url, headers={"Authorization": f"Bearer {token}"}, json={"prompt": prompt})
                r.raise_for_status()
                return r.text
        except httpx.HTTPError as e:
            log.error("AI call failed: %s", e)
            raise AIError(str(e)) from e

    def _parse(self, raw: str) -> AIVerdict:
        m = re.search(r"\{.*\}", raw, re.S)
        body = m.group(0) if m else raw
        try:
            return AIVerdict.model_validate_json(body)
        except ValidationError as e:
            log.error("AI parse failed: %s; body=%s", e, body[:200])
            return AIVerdict(summary="parse_error", suspicious=False, justification=raw[:200], confidence=0.0)

    def analyze(self, company: Company, rules: list[RuleResult], txns: list[Transaction]) -> Optional[AIVerdict]:
        prompt = self._build_prompt(company, rules, txns)
        try:
            raw = self._call(prompt)
            return self._parse(raw)
        except AIError:
            return None