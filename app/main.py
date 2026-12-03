import asyncio
import os
import random
import socket

from fastapi import Depends, FastAPI, HTTPException
from prometheus_fastapi_instrumentator import Instrumentator, metrics

APP_VERSION = os.getenv("APP_VERSION", "dev")

# Fault injection for release drills. Read once at startup, so changing them
# in the config repo starts new pods, which is what triggers a canary.
FAULT_ERROR_RATE = float(os.getenv("FAULT_ERROR_RATE", "0"))  # 0.0 to 1.0
FAULT_LATENCY_MS = int(os.getenv("FAULT_LATENCY_MS", "0"))

# Includes 0.3 s so Prometheus can count requests under the 300 ms SLO exactly.
LATENCY_BUCKETS = (0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5)

app = FastAPI(
    title="shop-api",
    description="Demo service for release and failure drills",
    version=APP_VERSION,
)

instrumentator = Instrumentator()
instrumentator.add(metrics.requests())
instrumentator.add(metrics.latency(buckets=LATENCY_BUCKETS))
instrumentator.instrument(app).expose(app)  # serves GET /metrics


async def inject_faults() -> None:
    """Simulate a bad release: add delay and/or fail some requests."""
    await asyncio.sleep(FAULT_LATENCY_MS / 1000)
    if random.random() < FAULT_ERROR_RATE:
        raise HTTPException(status_code=500, detail="injected fault")


@app.get("/", dependencies=[Depends(inject_faults)])
def root():
    return {
        "message": "shop-api is running",
        "served_by": socket.gethostname(),
        "version": APP_VERSION,
    }


@app.get("/health")
def health():
    return {"status": "ok"}
