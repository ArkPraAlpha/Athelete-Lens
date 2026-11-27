"""Structured logging with structlog (and stdlib fallback)."""

from __future__ import annotations

import logging
from typing import Any


def get_logger(name: str = "athletelens") -> Any:
    try:
        import structlog

        structlog.configure(
            processors=[
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.processors.add_log_level,
                structlog.processors.JSONRenderer(),
            ]
        )
        return structlog.get_logger(name)
    except ImportError:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
        return logging.getLogger(name)
