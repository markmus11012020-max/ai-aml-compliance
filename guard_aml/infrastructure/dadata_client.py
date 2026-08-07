from __future__ import annotations

import logging
from datetime import datetime
from typing import List, Optional

import httpx

from guard_aml.config import settings
from guard_aml.domain.models import Company, CompanyStatus

log = logging.getLogger(__name__)


class DaDataError(Exception):
    pass


class DaDataClient:
    def __init__(self, token: Optional[str] = None, timeout: float = 10.0) -> None:
        self._token = token or settings.dadata_token
        self._timeout = timeout
        self._url = settings.dadata_url

    def _status(self, raw: Optional[str]) -> CompanyStatus:
        if not raw:
            return CompanyStatus.INACTIVE
        u = raw.upper()
        if "ЛИКВИД" in u or "BANKRUPT" in u:
            return CompanyStatus.LIQUIDATING
        if "ДЕЙСТВ" in u or "ACTIVE" in u:
            return CompanyStatus.ACTIVE
        return CompanyStatus.INACTIVE

    def lookup(self, inn: str) -> Company:
        if self._token == "REPLACE_ME":
            log.warning("DADATA_TOKEN not set; returning stub company for %s", inn)
            return Company(
                inn=inn,
                name="UNKNOWN",
                status=CompanyStatus.ACTIVE,
                registered_at=datetime.utcnow(),
                okved_codes=[],
                new_company_boost=0.0,
            )
        payload = {"query": inn}
        headers = {"Authorization": f"Token {self._token}", "Content-Type": "application/json"}
        try:
            with httpx.Client(timeout=self._timeout) as c:
                r = c.post(self._url, json=payload, headers=headers)
                r.raise_for_status()
                data = r.json()
        except (httpx.HTTPError, ValueError) as e:
            log.error("DaData lookup failed: %s", e)
            raise DaDataError(str(e)) from e

        sugg = (data.get("suggestions") or [])
        if not sugg:
            raise DaDataError(f"no suggestions for inn={inn}")
        item = sugg[0]
        opf = (item.get("data") or {}).get("opf") or {}
        raw_status = (item.get("data") or {}).get("state", {}).get("status")
        try:
            reg = datetime.fromisoformat(
                (item.get("data") or {}).get("state", {}).get("registration_date") or datetime.utcnow().isoformat()
            )
        except ValueError:
            reg = datetime.utcnow()
        okveds: List[str] = [
            str(o.get("code"))
            for o in ((item.get("data") or {}).get("okveds") or [])
            if o.get("main") or o.get("type") == 2014
        ]
        name = (opf.get("full") or item.get("value") or "UNKNOWN").strip()
        company = Company(
            inn=inn,
            name=name,
            status=self._status(raw_status),
            registered_at=reg,
            okved_codes=okveds,
        )
        company = company.model_copy(update={"new_company_boost": company.new_company_boost})
        if company.age_months < settings.new_company_months:
            company = company.model_copy(update={"new_company_boost": 0.25})
        return company