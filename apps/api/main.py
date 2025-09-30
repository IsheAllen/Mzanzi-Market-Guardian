# apps/api/main.py
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import RedirectResponse
from apps.api.routes.verify import router as verify_router

import time
import json
import logging


app = FastAPI(
    title="Mzansi Market Guardian",
    version="0.1.0",
)


# ---------- Middleware ----------

# gzip large responses
app.add_middleware(GZipMiddleware, minimum_size=1024)

# allow browser UI (served at /app) to call /verify on same origin or others
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],          # tighten later if you serve from a known origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# your request logging (kept as-is, just formatted a bit)
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    dur_ms = int((time.time() - start) * 1000)
    logging.info(json.dumps({
        "method": request.method,
        "path": request.url.path,
        "status": response.status_code,
        "duration_ms": dur_ms,
        "event": "http_request",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()),
    }))
    return response


# ---------- API routes ----------

app.include_router(verify_router)


# ---------- Frontend (static) ----------

# Serve the tiny frontend from apps/api/static at /app
# Make sure the folder exists and contains index.html
app.mount("/app", StaticFiles(directory="apps/api/static", html=True), name="app")

# Optional: redirect root to /app for convenience
@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/app")