# Guard-AML · Автоматический AML-скоринг для compliance

Микросервис, который за доли секунды оценивает риск контрагента по правилам **115-ФЗ**:
выявляет транзитные операции, налоговое «голодание» и обнуление остатков.
Детерминированные финансовые правила + опциональный LLM-аналитик.
Чистая архитектура, готов к внедрению в контур банка/финтеха.

---

## 🎯 Для конечного пользователя (бизнес)

| Что вы получите | Зачем |
|---|---|
| **Скоринг по 1 ИНН/компании за миллисекунды** | Автоматизация первичной AML-проверки |
| **Готовое «объяснение» риска** | Каждое срабатывание = понятный маркер (`out/in=95%`, `tax/turnover=0.0000`) |
| **Уровни риска LOW / MEDIUM / HIGH / CRITICAL** | Быстрое триаж-решение аналитика |
| **Готовый JSON для вашего АБС/CRM** | `POST /api/v1/compliance/verify` |
| **Не падает при сбоях DaData / LLM** | Fail-soft: возвращает математический скоринг даже без внешних API |

### Как пользоваться (UI/интеграция)

1. Передайте `inn` и массив `transactions` (inbound / outbound) в API.
2. Получите `risk_level` + детализацию по правилам + AI-вердикт.
3. Если `risk_level ∈ {HIGH, CRITICAL}` — отправьте отчёт на ручной разбор.

📊 **Презентация для стейкхолдеров:** откройте [`presentation.html`](./presentation.html) в браузере.

---

## 🛠 Для разработчика

### Архитектура (Clean Architecture / DDD)

```
┌────────────────────────┐
│      api/routes.py     │  ← FastAPI transport (Pydantic v2)
└───────────┬────────────┘
            │
┌───────────▼────────────┐
│ application/aml_service│  ← AMLOrchestratorService (use-case)
└─────┬────────────┬─────┘
      │            │
┌─────▼───────┐  ┌─▼──────────────────┐
│ domain/     │  │ infrastructure/   │  ← DaData + LLM gateways
│ rules.py    │  │ dadata · ai_client│
└─────────────┘  └───────────────────┘
```

- **`domain/`** — Pydantic v2 модели + 3 правила (`VelocityTransit`, `TaxStarvation`, `EODClearance`), чистая `Decimal`-математика, ноль внешних зависимостей.
- **`application/`** — оркестратор с DI через конструктор → легко мокать.
- **`infrastructure/`** — `DaDataClient` (КЯР/ЕГРЮЛ, бонус «новая компания»), `AIAnalystClient` (GigaChat / YandexGPT, JSON-mode).
- **`api/`** — единственный бизнес-endpoint + `/health` liveness.

### Запуск

```bash
pip install -r requirements.txt
copy .env.example .env            # опционально: DADATA_TOKEN / GIGACHAT_TOKEN
uvicorn guard_aml.main:app --reload --host 127.0.0.1 --port 8000
```

- Swagger UI:    http://127.0.0.1:8000/docs
- ReDoc:         http://127.0.0.1:8000/redoc
- Health:        `GET  /health`
- Verify:        `POST /api/v1/compliance/verify`

### Пример запроса

```bash
curl -X POST http://127.0.0.1:8000/api/v1/compliance/verify ^
  -H "Content-Type: application/json" ^
  -d "{\"inn\":\"7707083893\",\"transactions\":[{\"txn_id\":\"t1\",\"amount\":\"100000.00\",\"direction\":\"INBOUND\",\"ts\":\"2026-08-07T10:00:00Z\"},{\"txn_id\":\"t2\",\"amount\":\"95000.00\",\"direction\":\"OUTBOUND\",\"ts\":\"2026-08-08T11:00:00Z\"}]}"
```

### Пример ответа

```json
{
  "inn": "7707083893",
  "total_score": 100,
  "risk_level": "CRITICAL",
  "rules": [
    {"rule_name": "VELOCITY_TRANSIT_90_IN_48H", "score": 60, "triggered": true, "marker": "out/in=95.00%"},
    {"rule_name": "TAX_STARVATION_0.9_PCT",     "score": 40, "triggered": true, "marker": "tax/turnover=0.0000"},
    {"rule_name": "EOD_CLEARANCE",                "score": 50, "triggered": true, "marker": "max_eod_net/inflow=100.00%"}
  ],
  "ai_verdict": {"suspicious": true, "confidence": 0.5, "summary": "stub"},
  "company":    {"inn": "7707083893", "status": "ACTIVE"}
}
```

### Правила и пороги (настраиваются в `config.py`)

| Правило | Что детектирует | Порог | Score |
|---|---|---|---|
| `VelocityTransitRule` | Транзит: вывод / приход ≥ X% за 48 ч | **90 %** | **60** |
| `TaxStarvationRule` | Налог / оборот < порога | **0.9 %** | **40** |
| `EODClearanceRule` | Обнуление остатка к концу дня | **5 %** | **50** |
| `NewCompanyBoost` (в `DaDataClient`) | Компания моложе 3 мес. | +25 | 25 |

**Маппинг `risk_level`:**
- `total_score ≥ 70` → `CRITICAL`
- `total_score ≥ 40` → `HIGH` (вызов LLM-аналитика)
- `total_score > 0`  → `MEDIUM`
- иначе             → `LOW`

### Тестирование

```python
from guard_aml.application.aml_service import AMLOrchestratorService
from guard_aml.infrastructure.dadata_client import DaDataClient
from guard_aml.infrastructure.ai_client import AIAnalystClient

svc = AMLOrchestratorService(
    dadata=DaDataClient(token="stub"),
    ai=AIAnalystClient(),
)
result = svc.analyze_company("7707083893", transactions=[])
assert result.risk_level in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
```

### Отказоустойчивость (Fail-Soft)

- **DaData недоступен** → подставляется stub `Company{status=INACTIVE}`, правила продолжают работать.
- **LLM недоступен / timeout** → `ai_verdict.verdict=None`, инцидент логируется, клиент всё равно получает математический скоринг. **Никаких 500.**

### Структура проекта

```
guard-aml/
├── config.py            # пороги 115-ФЗ, токены (env-driven)
├── main.py              # FastAPI entrypoint
├── domain/
│   ├── models.py        # Pydantic v2 entities
│   └── rules.py         # BaseAMLRule + 3 правила
├── application/
│   └── aml_service.py   # AMLOrchestratorService (DI)
├── infrastructure/
│   ├── dadata_client.py
│   └── ai_client.py
└── api/
    └── routes.py        # POST /api/v1/compliance/verify
```

### Деплой

- Любой ASGI-runner: `uvicorn`, `gunicorn -k uvicorn.workers.UvicornWorker`.
- Контейнеризация: `python:3.12-slim`, EXPOSE 8000, CMD как в Quick Start.
- Health-probe для k8s: `GET /health`.

---

📊 **Презентация для конечных пользователей:** [`presentation.html`](./presentation.html)
📜 **Техническое задание:** [`TZ.md`](./TZ.md)