from fastapi import FastAPI, Request
from apps.api.routes.verify import router as verify_router
from apps.api.deps import get_logger
import time

app = FastAPI(title="Mzansi Market Guardian", version="0.1.0")
log = get_logger()

@app.on_event("startup")
async def on_startup():
    log.info("startup", app=app.title, version=app.version)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration_ms = int((time.time() - start) * 1000)
    log.info(
        "http_request",
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        duration_ms=duration_ms,
    )
    return response

@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(verify_router, prefix="")