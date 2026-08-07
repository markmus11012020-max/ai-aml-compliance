from __future__ import annotations

import logging

from fastapi import FastAPI

from guard_aml.api.routes import router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Guard-AML", version="1.0.0")
app.include_router(router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}