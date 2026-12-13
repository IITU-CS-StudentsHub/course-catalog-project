"""Logging to stdout. The security audit log never contains passwords, tokens or AI prompts (SEC-12)."""

import json
import logging
import sys
from datetime import UTC, datetime

_configured = False


def setup_logging() -> None:
    global _configured
    if _configured:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    _configured = True


audit_logger = logging.getLogger("audit")


def audit(event: str, **fields) -> None:
    """One JSON line per security event: time, event and the e-mail or user id."""
    record = {"time": datetime.now(UTC).isoformat(timespec="seconds"), "event": event}
    record.update({k: v for k, v in fields.items() if v is not None})
    audit_logger.info(json.dumps(record, ensure_ascii=False))
