"""RBAC-protected Admin Panel API: users, roles, sources, sync logs, alert rules, demo mode, audit logs."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.api.deps import get_client_ip, require_roles
from backend.core.database import get_conn, json_loads_safe
from backend.core.websocket import realtime_manager
from backend.ml.ml_baseline import evaluate_ml_readiness
from backend.schemas.api_schemas import (
    AlertRuleUpdateRequest,
    DataSourceToggleRequest,
    DemoModeUpdateRequest,
    RoleUpdateRequest,
    SyncRequest,
)
from backend.services.audit_service import write_audit_log
from backend.services.repository import get_demo_banner, is_demo_mode_enabled, list_data_sources, set_demo_mode
from backend.services.risk_service import compute_all_assessments
from backend.services.sync_service import run_sync

router = APIRouter(prefix="/api/admin", tags=["Admin Panel"])


@router.get("/overview")
def admin_overview(admin: dict = Depends(require_roles("admin", "moderator", "analyst"))):
    with get_conn() as conn:
        user_count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        pending_count = conn.execute("SELECT COUNT(*) AS c FROM incidents WHERE verification_status = 'pending'").fetchone()["c"]
        verified_count = conn.execute("SELECT COUNT(*) AS c FROM incidents WHERE verification_status = 'verified'").fetchone()["c"]
        sync_fail_count = conn.execute("SELECT COUNT(*) AS c FROM api_sync_logs WHERE status IN ('FAILED', 'NOT_CONFIGURED')").fetchone()["c"]
        audit_count = conn.execute("SELECT COUNT(*) AS c FROM audit_logs").fetchone()["c"]
        rules = [dict(r) for r in conn.execute("SELECT * FROM alert_rules ORDER BY name ASC").fetchall()]
        for r in rules:
            r["condition_json"] = json_loads_safe(r["condition_json"], {})
            r["is_enabled"] = bool(r["is_enabled"])
            r["email_notify"] = bool(r["email_notify"])
    return {
        "demo_mode": is_demo_mode_enabled(),
        "demo_banner": get_demo_banner(),
        "counts": {
            "users": int(user_count),
            "pending_reports": int(pending_count),
            "verified_reports": int(verified_count),
            "sync_warnings": int(sync_fail_count),
            "audit_events": int(audit_count),
        },
        "alert_rules": rules,
        "ml_model_status": evaluate_ml_readiness([]),
    }


@router.get("/users")
def list_users(admin: dict = Depends(require_roles("admin"))):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, email, full_name, role, organization, is_active, is_demo, last_login_at, created_at FROM users ORDER BY created_at DESC"
        ).fetchall()
    return {"users": [{**dict(r), "is_active": bool(r["is_active"]), "is_demo": bool(r["is_demo"])} for r in rows]}


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: str,
    payload: RoleUpdateRequest,
    request: Request,
    admin: dict = Depends(require_roles("admin")),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        target = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not target:
            raise HTTPException(status_code=404, detail="User not found.")
        if target["id"] == admin["id"] and payload.role != "admin":
            raise HTTPException(status_code=400, detail="Admins cannot demote themselves.")
        new_active = int(payload.is_active) if payload.is_active is not None else target["is_active"]
        conn.execute(
            "UPDATE users SET role = ?, is_active = ?, updated_at = ? WHERE id = ?",
            (payload.role, new_active, now_iso, user_id),
        )
        updated = dict(conn.execute(
            "SELECT id, email, full_name, role, organization, is_active, is_demo, last_login_at, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone())

    write_audit_log(
        action="admin.user.role_update",
        entity_type="user",
        entity_id=user_id,
        actor=admin,
        details={"old_role": target["role"], "new_role": payload.role, "is_active": bool(new_active)},
        ip_address=get_client_ip(request),
    )
    return {"user": {**updated, "is_active": bool(updated["is_active"]), "is_demo": bool(updated["is_demo"])}}


@router.patch("/data-sources/{source_id}")
def toggle_data_source(
    source_id: str,
    payload: DataSourceToggleRequest,
    request: Request,
    admin: dict = Depends(require_roles("admin")),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM data_sources WHERE id = ?", (source_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Data source not found.")
        notes = payload.notes if payload.notes is not None else existing["notes"]
        conn.execute(
            "UPDATE data_sources SET is_enabled = ?, notes = ?, updated_at = ? WHERE id = ?",
            (1 if payload.is_enabled else 0, notes, now_iso, source_id),
        )
        updated = dict(conn.execute("SELECT * FROM data_sources WHERE id = ?", (source_id,)).fetchone())
    write_audit_log(
        action="admin.data_source.update",
        entity_type="data_source",
        entity_id=source_id,
        actor=admin,
        details={"is_enabled": payload.is_enabled},
        ip_address=get_client_ip(request),
    )
    return {"data_source": updated}


@router.post("/sync")
async def admin_sync(
    payload: SyncRequest,
    request: Request,
    admin: dict = Depends(require_roles("admin", "analyst")),
):
    results = await run_sync(
        payload.source_ids,
        triggered_by=admin["email"],
        include_live_open_meteo=payload.include_live_open_meteo,
    )
    write_audit_log(
        action="admin.sync.trigger",
        entity_type="data_source",
        entity_id=",".join(payload.source_ids or ["all"]),
        actor=admin,
        details={"results_count": len(results)},
        ip_address=get_client_ip(request),
    )
    return {"results": results}


@router.get("/sync-logs")
def admin_sync_logs(admin: dict = Depends(require_roles("admin", "analyst"))):
    with get_conn() as conn:
        logs = [dict(r) for r in conn.execute("SELECT * FROM api_sync_logs ORDER BY started_at DESC LIMIT 100").fetchall()]
    return {"logs": logs, "sources": list_data_sources()}


@router.post("/risk/recompute")
def admin_recompute_risk(request: Request, admin: dict = Depends(require_roles("admin", "analyst"))):
    result = compute_all_assessments(persist=True)
    write_audit_log(
        action="admin.risk.recompute",
        entity_type="risk_assessment",
        entity_id="all",
        actor=admin,
        details={"districts": len(result["districts"]), "corridors": len(result["road_segments"])},
        ip_address=get_client_ip(request),
    )
    return {"status": "recomputed", "counts": {"districts": len(result["districts"]), "corridors": len(result["road_segments"])}}


@router.patch("/alert-rules/{rule_id}")
def update_alert_rule(
    rule_id: str,
    payload: AlertRuleUpdateRequest,
    request: Request,
    admin: dict = Depends(require_roles("admin")),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM alert_rules WHERE id = ?", (rule_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Alert rule not found.")
        enabled = int(payload.is_enabled) if payload.is_enabled is not None else row["is_enabled"]
        email_n = int(payload.email_notify) if payload.email_notify is not None else row["email_notify"]
        sev = payload.severity_output or row["severity_output"]
        cond = json.dumps(payload.condition_json) if payload.condition_json is not None else row["condition_json"]
        conn.execute(
            "UPDATE alert_rules SET is_enabled = ?, email_notify = ?, severity_output = ?, condition_json = ?, updated_by = ?, updated_at = ? WHERE id = ?",
            (enabled, email_n, sev, cond, admin["id"], now_iso, rule_id),
        )
        updated = dict(conn.execute("SELECT * FROM alert_rules WHERE id = ?", (rule_id,)).fetchone())
        updated["condition_json"] = json_loads_safe(updated["condition_json"], {})
        updated["is_enabled"] = bool(updated["is_enabled"])
        updated["email_notify"] = bool(updated["email_notify"])
    write_audit_log(
        action="admin.alert_rule.update",
        entity_type="alert_rule",
        entity_id=rule_id,
        actor=admin,
        details={"is_enabled": updated["is_enabled"], "severity_output": sev},
        ip_address=get_client_ip(request),
    )
    return {"alert_rule": updated}


@router.patch("/demo-mode")
async def update_demo_mode(
    payload: DemoModeUpdateRequest,
    request: Request,
    admin: dict = Depends(require_roles("admin")),
):
    new_state = set_demo_mode(payload.enabled, payload.banner, actor_id=admin["id"])
    write_audit_log(
        action="admin.demo_mode.toggle",
        entity_type="app_settings",
        entity_id="demo_mode",
        actor=admin,
        details=new_state,
        ip_address=get_client_ip(request),
    )
    await realtime_manager.broadcast("demo_mode_changed", new_state)
    return {"demo_mode": new_state["enabled"], "banner": new_state["banner"]}


@router.get("/audit-logs")
def get_audit_logs(admin: dict = Depends(require_roles("admin"))):
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM audit_logs ORDER BY created_at DESC LIMIT 200").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["details"] = json_loads_safe(d.pop("details_json", "{}"), {})
        out.append(d)
    return {"audit_logs": out}
