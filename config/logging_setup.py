"""
Optional structured logging for Render / local. Additive — never raises.
"""
from __future__ import annotations

import logging
import os
import sys


def configure_logging() -> None:
    level_name = (os.getenv("SPARLIO_LOG_LEVEL") or "INFO").strip().upper()
    level = getattr(logging, level_name, logging.INFO)
    use_json = (os.getenv("SPARLIO_LOG_JSON") or "").strip().lower() in ("1", "true", "yes", "on")

    root = logging.getLogger()
    if getattr(root, "_sparlio_configured", False):
        root.setLevel(level)
        return

    handler = logging.StreamHandler(sys.stdout)
    if use_json:
        handler.setFormatter(
            logging.Formatter(
                '{"level":"%(levelname)s","logger":"%(name)s","msg":%(message)r}'
            )
        )
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        )

    # Don't wipe existing handlers if uvicorn already attached some
    if not root.handlers:
        root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger("sparlio").setLevel(level)
    try:
        from services.log_scrub import install_scrub_filter

        install_scrub_filter()
    except Exception:
        pass
    root._sparlio_configured = True  # type: ignore[attr-defined]
