import os
import socket

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator, metrics

APP_VERSION = os.getenv("APP_VERSION", "dev")

# Includes 0.3 s so Prometheus can count requests under the 300 ms SLO exactly.
LATENCY_BUCKETS = (0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.5)

app = FastAPI(title="shop-api")

instrumentator = Instrumentator()
instrumentator.add(metrics.requests())
instrumentator.add(metrics.latency(buckets=LATENCY_BUCKETS))
instrumentator.instrument(app).expose(app)  # serves GET /metrics


@app.get("/")
def root():
    return {
        "message": "shop-api is running",
        "served_by": socket.gethostname(),
        "version": APP_VERSION,
    }


@app.get("/health")
def health():
    return {"status": "ok"}
