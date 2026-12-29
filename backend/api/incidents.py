"""Community Incident Reporting & Moderation API with strict image upload validation."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse

from backend.api.deps import get_client_ip, get_optional_user, require_roles, require_user
from backend.core.config import get_settings
from backend.core.database import get_conn
from backend.core.security import validate_and_save_upload
from backend.core.websocket import realtime_manager
from backend.schemas.api_schemas import IncidentCreate, IncidentModerationRequest
from backend.services.alert_service import create_notification
from backend.services.audit_service import write_audit_log
from backend.services.repository import infer_nearest_district, is_demo_mode_enabled

router = APIRouter(prefix="/api/incidents", tags=["Incidents & Moderation"])


def _attach_media(conn, rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    ids = [r["id"] for r in rows]
    ph = ",".join("?" for _ in ids)
    media_rows = conn.execute(
        f"SELECT id, incident_id, file_name, mime_type, size_bytes, created_at FROM incident_media WHERE incident_id IN ({ph})",
        tuple(ids),
    ).fetchall()
    by_inc: dict[str, list[dict]] = {}
    for m in media_rows:
        md = dict(m)
        md["url"] = f"/api/incidents/media/{md['id']}"
        by_inc.setdefault(md["incident_id"], []).append(md)
    for r in rows:
        r["media"] = by_inc.get(r["id"], [])
        r["is_demo"] = bool(r.get("is_demo"))
    return rows


@router.get("")
def list_incidents(
    district_id: Optional[str] = Query(default=None),
    road_segment_id: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    verification_status: Optional[str] = Query(default=None),
    mine_only: bool = Query(default=False),
    user: Optional[dict] = Depends(get_optional_user),
):
    include_demo = is_demo_mode_enabled()
    clauses = ["1=1"]
    params: list = []

    is_mod_or_admin = bool(user and user.get("role") in ("moderator", "admin"))
    if mine_only:
        if not user:
            raise HTTPException(status_code=401, detail="Sign in to view your submitted reports.")
        clauses.append("reporter_id = ?")
        params.append(user["id"])
    elif not is_mod_or_admin:
        # Public sees verified, resolved, demo seed, plus user's own pending submissions
        if user:
            clauses.append("(verification_status IN ('verified', 'resolved') OR is_demo = 1 OR reporter_id = ?)")
            params.append(user["id"])
        else:
            clauses.append("(verification_status IN ('verified', 'resolved') OR (is_demo = 1 AND verification_status != 'rejected'))")

    if not include_demo and not mine_only:
        clauses.append("is_demo = 0")
    if district_id:
        clauses.append("district_id = ?")
        params.append(district_id)
    if road_segment_id:
        clauses.append("road_segment_id = ?")
        params.append(road_segment_id)
    if category:
        clauses.append("category = ?")
        params.append(category)
    if verification_status:
        clauses.append("verification_status = ?")
        params.append(verification_status)

    with get_conn() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM incidents WHERE {' AND '.join(clauses)} ORDER BY observed_at DESC LIMIT 150",
                tuple(params),
            ).fetchall()
        ]
        # Strip reporter_contact from non-privileged responses
        if not is_mod_or_admin:
            for r in rows:
                if not user or r.get("reporter_id") != user["id"]:
                    r["reporter_contact"] = None
        enriched = _attach_media(conn, rows)

    return {"demo_mode": include_demo, "incidents": enriched}


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_incident(
    payload: IncidentCreate,
    request: Request,
    user: dict = Depends(require_user),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    inc_id = f"inc-{uuid.uuid4().hex[:12]}"
    district_id = payload.district_id or infer_nearest_district(payload.lat, payload.lon)

    # Community reports ALWAYS start as pending / unverified until moderator reviews.
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO incidents
                (id, reporter_id, district_id, road_segment_id, category, severity,
                 title, description, location_label, lat, lon, observed_at,
                 contact_preference, reporter_contact, verification_status, source_type,
                 is_demo, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', 'community', 0, ?, ?)
            """,
            (
                inc_id, user["id"], district_id, payload.road_segment_id,
                payload.category, payload.severity, payload.title, payload.description,
                payload.location_label, payload.lat, payload.lon, payload.observed_at,
                payload.contact_preference, payload.reporter_contact if payload.contact_preference != "none" else None,
                now_iso, now_iso,
            ),
        )
        row = dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (inc_id,)).fetchone())
        row["media"] = []

    write_audit_log(
        action="incident.create",
        entity_type="incident",
        entity_id=inc_id,
        actor=user,
        details={"category": payload.category, "district_id": district_id},
        ip_address=get_client_ip(request),
    )

    await create_notification(
        alert_category="new_incident",
        severity="MODERATE" if payload.severity in ("LOW", "MODERATE") else "HIGH",
        title=f"Unverified Report: {payload.title}",
        message=f"New community {payload.category.replace('_', ' ')} report submitted — marked UNVERIFIED pending moderator review.",
        location_label=payload.location_label or district_id,
        district_id=district_id,
        road_segment_id=payload.road_segment_id,
        source_name="Community Submission (Unverified)",
        verification_status="unverified",
        is_official=False,
        is_demo=False,
    )
    await realtime_manager.broadcast("incident_created", row)
    return {"incident": row}


@router.post("/{incident_id}/media", status_code=status.HTTP_201_CREATED)
async def upload_incident_media(
    incident_id: str,
    file: UploadFile = File(...),
    user: dict = Depends(require_user),
):
    with get_conn() as conn:
        inc = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not inc:
            raise HTTPException(status_code=404, detail="Incident report not found.")
        if inc["reporter_id"] != user["id"] and user.get("role") not in ("moderator", "admin"):
            raise HTTPException(status_code=403, detail="Not permitted to attach media to this report.")

    raw = await file.read()
    storage_key, detected_mime, size_bytes = validate_and_save_upload(
        raw, file.filename or "photo.jpg", file.content_type
    )
    media_id = f"med-{uuid.uuid4().hex[:12]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO incident_media (id, incident_id, storage_key, file_name, mime_type, size_bytes, uploaded_by, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (media_id, incident_id, storage_key, Path(file.filename or "upload").name, detected_mime, size_bytes, user["id"], now_iso),
        )
    return {
        "id": media_id,
        "incident_id": incident_id,
        "mime_type": detected_mime,
        "size_bytes": size_bytes,
        "url": f"/api/incidents/media/{media_id}",
    }


@router.get("/media/{media_id}")
def get_incident_media(media_id: str):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM incident_media WHERE id = ?", (media_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Media file not found.")
    settings = get_settings()
    upload_root = Path(settings.upload_dir).resolve()
    target = (upload_root / row["storage_key"]).resolve()
    if upload_root not in target.parents or not target.exists():
        raise HTTPException(status_code=404, detail="Stored file missing.")
    return FileResponse(path=str(target), media_type=row["mime_type"], filename=row["file_name"])


@router.patch("/{incident_id}/moderate")
async def moderate_incident(
    incident_id: str,
    payload: IncidentModerationRequest,
    request: Request,
    moderator: dict = Depends(require_roles("moderator", "admin")),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Incident report not found.")
        new_sev = payload.severity or existing["severity"]
        conn.execute(
            """
            UPDATE incidents
            SET verification_status = ?, severity = ?, moderation_notes = ?,
                moderator_id = ?, moderated_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (payload.verification_status, new_sev, payload.moderation_notes, moderator["id"], now_iso, now_iso, incident_id),
        )
        updated = dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone())

    write_audit_log(
        action=f"incident.moderate.{payload.verification_status}",
        entity_type="incident",
        entity_id=incident_id,
        actor=moderator,
        details={"previous_status": existing["verification_status"], "new_status": payload.verification_status, "notes": payload.moderation_notes},
        ip_address=get_client_ip(request),
    )

    if payload.verification_status == "verified":
        await create_notification(
            alert_category="new_incident",
            severity="HIGH" if new_sev in ("HIGH", "CRITICAL") else "MODERATE",
            title=f"Moderator-Verified Incident: {updated['title']}",
            message=f"Verified by {moderator['full_name']}. Note: verify official road closure status with HPSDMA/DEOC (1077).",
            location_label=updated.get("location_label") or updated.get("district_id"),
            district_id=updated.get("district_id"),
            road_segment_id=updated.get("road_segment_id"),
            source_name="HimShield Moderation Desk",
            verification_status="verified",
            is_official=False,
            is_demo=bool(updated.get("is_demo")),
        )
    await realtime_manager.broadcast("incident_updated", updated)
    return {"incident": updated}
