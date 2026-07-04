import time
import uuid
from collections import deque
from typing import Any, Deque, Dict

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse
from starlette.middleware.base import BaseHTTPMiddleware
from prometheus_client import Counter, CONTENT_TYPE_LATEST, generate_latest

app = FastAPI()

EMAIL = "26ds1000040@ds.study.iitm.ac.in"
START_TIME = time.time()

REQUEST_COUNTER = Counter("http_requests_total", "Total HTTP requests received")

LOG_BUFFER: Deque[Dict[str, Any]] = deque(maxlen=2000)


class InstrumentationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        try:
            response = await call_next(request)
        except Exception:
            REQUEST_COUNTER.inc()
            LOG_BUFFER.append(
                {
                    "level": "error",
                    "ts": time.time(),
                    "path": request.url.path,
                    "request_id": request_id,
                    "method": request.method,
                }
            )
            raise

        REQUEST_COUNTER.inc()
        LOG_BUFFER.append(
            {
                "level": "info",
                "ts": time.time(),
                "path": request.url.path,
                "request_id": request_id,
                "method": request.method,
                "status_code": response.status_code,
            }
        )
        response.headers["X-Request-ID"] = request_id
        return response


app.add_middleware(InstrumentationMiddleware)


@app.get("/work")
async def work(n: int = 1):
    n = max(n, 0)
    total = 0
    for i in range(n):
        total += i * i
    return {"email": EMAIL, "done": n}


@app.get("/metrics")
async def metrics():
    data = generate_latest()
    return PlainTextResponse(content=data, media_type=CONTENT_TYPE_LATEST)


@app.get("/healthz")
async def healthz():
    uptime = time.time() - START_TIME
    return {"status": "ok", "uptime_s": uptime}


@app.get("/logs/tail")
async def logs_tail(limit: int = 10):
    limit = max(0, limit)
    entries = list(LOG_BUFFER)[-limit:] if limit > 0 else []
    return entries


@app.get("/")
async def root():
    return {"status": "ok", "service": "observability-demo"}
