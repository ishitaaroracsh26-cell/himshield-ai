"""Alert and notification generator.

SAFETY INVARIANT:
Model-generated alerts (`elevated_model_risk`) MUST ALWAYS have `is_official=False`
and `verification_status='model_estimate'`. Only verified official government feeds
may set `is_official=True`.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.core.database import get_conn
from backend.core.websocket import realtime_manager


async def create_notification(
    *,
    alert_category: str,
    severity: str,
    title: str,
    message: str,
    source_name: str,
    verification_status: str,
    location_label: Optional[str] = None,
    district_id: Optional[str] = None,
    road_segment_id: Optional[str] = None,
    valid_until: Optional[str] = None,
    is_official: bool = False,
    is_demo: bool = False,
    metadata: Optional[dict[str, Any]] = None,
    broadcast: bool = True,
) -> dict[str, Any]:
    # Hard safety guardrail: never allow model alerts or demo records to impersonate official warnings.
    if alert_category in ("elevated_model_risk", "new_incident", "data_availability_change") or is_demo:
        is_official = False
    if alert_category == "elevated_model_risk":
        verification_status = "model_estimate"
    if is_demo and verification_status == "official":
        verification_status = "demo"

    now_iso = datetime.now(timezone.utc).isoformat()
    nid = f"notif-{uuid.uuid4().hex[:12]}"
    record = {
        "id": nid,
        "alert_category": alert_category,
        "severity": severity,
        "title": title,
        "message": message,
        "location_label": location_label,
        "district_id": district_id,
        "road_segment_id": road_segment_id,
        "source_name": source_name,
        "verification_status": verification_status,
        "valid_from": now_iso,
        "valid_until": valid_until,
        "is_official": bool(is_official),
        "is_demo": bool(is_demo),
        "metadata": metadata or {},
        "created_at": now_iso,
    }
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO notifications
                (id, alert_category, severity, title, message, location_label,
                 district_id, road_segment_id, source_name, verification_status,
                 valid_from, valid_until, is_official, is_demo, metadata_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                nid, alert_category, severity, title, message, location_label,
                district_id, road_segment_id, source_name, verification_status,
                now_iso, valid_until, 1 if is_official else 0, 1 if is_demo else 0,
                json.dumps(metadata or {}), now_iso,
            ),
        )
    if broadcast:
        await realtime_manager.broadcast("alert_created", record)
    return record
