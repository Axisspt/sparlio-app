"""Scrub secrets from log records — never raises."""
from __future__ import annotations

import logging
import re

_PATTERNS = [
    (re.compile(r"(?i)(sk_live_|sk_test_|rk_live_|rk_test_)[A-Za-z0-9]+"), r"\1[redacted]"),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[redacted]"),
    (re.compile(r"(?i)(AIza)[0-9A-Za-z\-_]{20,}"), r"\1[redacted]"),
    (re.compile(r"(?i)(api[_-]?key[\"'=\s:]+)[^\s\"']+"), r"\1[redacted]"),
    (re.compile(r"(?i)(SESSION_SECRET|ADMIN_TOKEN|STRIPE_WEBHOOK_SECRET)[=:\s]+\S+"), r"\1=[redacted]"),
    (re.compile(r"\b\d{6}\b"), "[otp]"),
]


class SecretScrubFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            scrubbed = msg
            for rx, repl in _PATTERNS:
                scrubbed = rx.sub(repl, scrubbed)
            if scrubbed != msg:
                record.msg = scrubbed
                record.args = ()
        except Exception:
            pass
        return True


def install_scrub_filter() -> None:
    flt = SecretScrubFilter()
    root = logging.getLogger()
    root.addFilter(flt)
    for h in root.handlers:
        h.addFilter(flt)
    logging.getLogger("sparlio").addFilter(flt)
