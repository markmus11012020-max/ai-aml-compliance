# Guard-AML: Enterprise-Grade Automated AML Scoring Engine

Guard-AML is a production-ready, highly resilient automated anti-money laundering (AML) transaction monitoring and risk evaluation microservice. Built using **Clean Architecture** and **Domain-Driven Design (DDD)** principles, the engine automatically detects suspicious transactional behavior (such as transit schemes and tax starvation) in accordance with regulatory compliance standards (e.g., Russian Federal Law No. 115-FZ) by combining deterministic financial heuristics with Generative AI (LLM) risk synthesis.

---

## 🏛️ Architectural Overview

The project strictly isolates business logic from external frameworks, infrastructure clients, and transport layers, allowing 100% testability with decoupled mocks.

```
┌────────────────────────┐
│      api/routes.py     │  (FastAPI Transport)
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ application/service.py │  (Use Case Orchestrator)
└─────┬────────────┬─────┘
      │            │
┌────────────────▼┐  ┌▼─────────────────┐
│  domain/rules.py│  │  infrastructure/ │  (DaData & LLM Gateways)
└────────────────┘  └──────────────────┘
```

### Layer Breakdown

* **`domain/` (The Core)**: Pure, zero-dependency financial models and entities. Features dynamic `Decimal`-based accurate math rules (`VelocityTransitRule`, `TaxStarvationRule`, `EODClearanceRule`) that ingest configuration thresholds.
* **`application/` (The Brain)**: Orchestrates the use case (`AMLOrchestratorService`). It relies completely on **Dependency Injection (DI)** through the constructor, making it seamlessly compatible with `pytest` mocks.
* **`infrastructure/` (The Bridges)**: External HTTP communication layer.
    * `DaDataClient`: Enhances risk vectors using legal registers (with built-in risk multipliers for new companies $<3$ months old).
    * `AIAnalystClient`: Router for LLMs (GigaChat/YandexGPT toggle) that performs rigid Prompt Engineering to yield validated JSON-structured risk reports.
* **`api/` & `main.py` (The Shell)**: Lightweight FastAPI transport router validating inputs with Pydantic v2 and exposing a critical `/health` check.

---

## 🛡️ Production-Grade Resiliency (Fail-Soft Design)

The system is built to handle network failures gracefully, ensuring non-blocking execution flows:

* **DaData Outage**: If the KYC register is unavailable, the engine falls back to an `INACTIVE` stub-Company object and continues processing transactional rules rather than throwing 500 errors.
* **LLM Outage**: If the AI provider timeouts or fails, the core system falls back to `verdict=None`, returns the raw mathematical AML score, logs the incident, and prevents API pipeline crashes.

---

## ⚡ Financial Logic & Thresholds (Config Driven)

All legal rules are highly tunable via `config.py` using system environment variables:

* **Velocity Transit**: Flags entities funneling $>90\%$ of incoming cash out within a $48$-hour threshold.
* **Tax Starvation**: Detects companies whose tax-to-debit ratio falls below $0.9\%$.
* **EOD Clearance**: Triggers if the End-of-Day balance regularly drops below $5\%$ of daily turnover.

Risk level mapping:
* `total_score >= 70` → `CRITICAL`
* `total_score >= 40` → `HIGH` (triggers AI analyst call)
* `total_score > 0`  → `MEDIUM`
* otherwise          → `LOW`

New-company boost: `+25` if `age_months < 3`.

---

## 🚀 Quick Start

### Installation

1. Clone the repository and install requirements:

```bash
pip install -r requirements.txt
```

2. Configure environment variables (optional; stubs are returned if unset):

```bash
set DADATA_TOKEN=your_token
set GIGACHAT_TOKEN=your_token
set AI_PROVIDER=gigachat   # or "yandex"
```

3. Run the application locally via Uvicorn:

```bash
uvicorn guard_aml.main:app --reload --host 0.0.0.0 --port 8000
```

### Endpoints

* `GET  /health` — liveness probe.
* `POST /api/v1/compliance/verify` — risk evaluation.

Request body:

```json
{
  "inn": "7707083893",
  "transactions": [
    {"txn_id": "t1", "amount": "100000.00", "direction": "INBOUND",  "ts": "2026-08-07T10:00:00Z"},
    {"txn_id": "t2", "amount": "95000.00",  "direction": "OUTBOUND", "ts": "2026-08-08T11:00:00Z"}
  ]
}
```

---

## 🧪 Testing

The service is designed for unit-testing via `pytest` thanks to constructor-level DI:

```python
from guard_aml.application.aml_service import AMLOrchestratorService
from guard_aml.infrastructure.dadata_client import DaDataClient
from guard_aml.infrastructure.ai_client import AIAnalystClient

svc = AMLOrchestratorService(
    dadata=DaDataClient(token="stub"),
    ai=AIAnalystClient(),
)
result = svc.analyze_company("7707083893", transactions=[])
```

---

## 📁 Project Layout

```
guard_aml/
├── config.py          # 115-ФЗ limits, tokens, env-driven settings
├── main.py            # FastAPI entrypoint
├── domain/
│   ├── models.py      # Pydantic v2 entities
│   └── rules.py       # BaseAMLRule + 3 concrete rules
├── application/
│   └── aml_service.py # AMLOrchestratorService (DI orchestrator)
├── infrastructure/
│   ├── dadata_client.py
│   └── ai_client.py
└── api/
    └── routes.py      # POST /api/v1/compliance/verify