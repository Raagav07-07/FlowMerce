from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_event(
    *,
    event_type: str,
    user_id: int,
    payload: dict[str, Any],
    trace_id: str | None = None,
    schema_version: int = 1,
) -> dict[str, Any]:
    event_id = str(uuid.uuid4())
    return {
        "event_id": event_id,
        "idempotency_key": event_id,
        "event_type": event_type,
        "user_id": user_id,
        "occurred_at": utc_now_iso(),
        "schema_version": schema_version,
        "trace_id": trace_id or event_id,
        "payload": payload,
    }
