"""Immutable audit log writer for authentication, moderation, and admin operations."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.database import get_conn


def write_audit_log(
    *,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    actor: Optional[dict[str, Any]] = None,
    details: Optional[dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO audit_logs
                (id, actor_id, actor_email, actor_role, action, entity_type, entity_id, details_json, ip_address, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid.uuid4()),
                actor.get("id") if actor else None,
                actor.get("email") if actor else "system",
                actor.get("role") if actor else "system",
                action,
                entity_type,
                entity_id,
                json.dumps(details or {}, default=str),
                ip_address,
                now_iso,
            ),
        )
