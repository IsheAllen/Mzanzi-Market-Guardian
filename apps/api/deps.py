import os
import logging
import structlog

# pick numeric level
MIN_LEVEL = logging.DEBUG if os.getenv("ENV", "dev") == "dev" else logging.INFO

# (optional) also configure stdlib logging so uvicorn/fastapi align
logging.basicConfig(
    level=MIN_LEVEL,
    format="%(message)s",
)

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(MIN_LEVEL),
)

def get_logger():
    return structlog.get_logger()