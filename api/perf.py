import logging
import time

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware

log = logging.getLogger("cognistream.perf")


def install(app: FastAPI) -> None:
    app.add_middleware(GZipMiddleware, minimum_size=500)

    @app.middleware("http")
    async def timing(request: Request, call_next):
        t0 = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - t0) * 1000
        response.headers["X-Process-Time-ms"] = f"{ms:.1f}"
        if ms > 500:
            log.warning("slow request %s %s took %.0f ms", request.method, request.url.path, ms)
        return response
