"""Authentication API: register, login, profile, demo account metadata."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status

from backend.api.deps import auth_rate_limiter, get_client_ip, require_user
from backend.core.database import get_conn
from backend.core.security import create_access_token, hash_password, verify_password
from backend.schemas.api_schemas import AuthResponse, LoginRequest, RegisterRequest, UserPublic
from backend.services.audit_service import write_audit_log
from backend.services.repository import is_demo_mode_enabled

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request):
    ip = get_client_ip(request)
    allowed, retry = auth_rate_limiter.check(f"reg:{ip}")
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many attempts. Retry in {retry}s.")

    email = payload.email.strip().lower()
    now_iso = datetime.now(timezone.utc).isoformat()
    uid = f"user-{uuid.uuid4().hex[:12]}"

    with get_conn() as conn:
        exists = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="An account with this email already exists.")
        conn.execute(
            """
            INSERT INTO users
                (id, email, full_name, password_hash, role, organization, phone, is_active, is_demo, last_login_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'citizen', ?, ?, 1, 0, ?, ?, ?)
            """,
            (uid, email, payload.full_name.strip(), hash_password(payload.password), payload.organization, payload.phone, now_iso, now_iso, now_iso),
        )

    user_dict = {
        "id": uid,
        "email": email,
        "full_name": payload.full_name.strip(),
        "role": "citizen",
        "organization": payload.organization,
        "is_active": True,
        "is_demo": False,
        "last_login_at": now_iso,
        "created_at": now_iso,
    }
    write_audit_log(action="auth.register", entity_type="user", entity_id=uid, actor=user_dict, ip_address=ip)
    token = create_access_token(uid, email, "citizen", user_dict["full_name"])
    return AuthResponse(access_token=token, user=UserPublic(**user_dict))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request):
    ip = get_client_ip(request)
    allowed, retry = auth_rate_limiter.check(f"login:{ip}")
    if not allowed:
        raise HTTPException(status_code=429, detail=f"Too many login attempts. Retry in {retry}s.")

    email = payload.email.strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not row or not verify_password(payload.password, row["password_hash"] or ""):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        if not row["is_active"]:
            raise HTTPException(status_code=403, detail="Account is deactivated. Contact an administrator.")
        now_iso = datetime.now(timezone.utc).isoformat()
        conn.execute("UPDATE users SET last_login_at = ?, updated_at = ? WHERE id = ?", (now_iso, now_iso, row["id"]))

    user_dict = {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "role": row["role"],
        "organization": row["organization"],
        "is_active": bool(row["is_active"]),
        "is_demo": bool(row["is_demo"]),
        "last_login_at": now_iso,
        "created_at": row["created_at"],
    }
    write_audit_log(action="auth.login", entity_type="user", entity_id=row["id"], actor=user_dict, ip_address=ip)
    token = create_access_token(row["id"], row["email"], row["role"], row["full_name"])
    return AuthResponse(access_token=token, user=UserPublic(**user_dict))


@router.get("/me", response_model=UserPublic)
def get_me(user: dict = Depends(require_user)):
    return UserPublic(**user)


@router.get("/demo-accounts")
def demo_accounts_info():
    """Return non-secret demo account descriptions when demo mode is active."""
    if not is_demo_mode_enabled():
        return {"demo_mode": False, "accounts": []}
    return {
        "demo_mode": True,
        "notice": "These seeded DEMO accounts are for local hackathon evaluation only. Disable demo mode and rotate accounts before production deployment.",
        "accounts": [
            {"role": "citizen", "email": "citizen@himshield.demo", "password_hint": "Citizen@2026", "label": "Traveller / Reporter"},
            {"role": "moderator", "email": "moderator@himshield.demo", "password_hint": "Moderate@2026", "label": "Incident Moderator"},
            {"role": "analyst", "email": "analyst@himshield.demo", "password_hint": "Analyst@2026", "label": "GIS / Risk Analyst"},
            {"role": "admin", "email": "admin@himshield.demo", "password_hint": "HimShield@2026", "label": "System Admin"},
        ],
    }
