"""Authentication, RBAC, and rate-limiting FastAPI dependencies."""
from __future__ import annotations

from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.core.database import get_conn
from backend.core.security import SlidingWindowRateLimiter, decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)
api_rate_limiter = SlidingWindowRateLimiter(max_requests=180, window_seconds=60)
copilot_rate_limiter = SlidingWindowRateLimiter(max_requests=25, window_seconds=60)
auth_rate_limiter = SlidingWindowRateLimiter(max_requests=30, window_seconds=60)


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[dict]:
    if not credentials or not credentials.credentials:
        return None
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        return None
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, email, full_name, role, organization, is_active, is_demo, last_login_at, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if row:
        u = dict(row)
        u["is_active"] = bool(u["is_active"])
        u["is_demo"] = bool(u["is_demo"])
        if not u["is_active"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled.")
        return u
    # If authenticated via Supabase JWT before user sync, default least-privilege role='citizen'
    if payload.get("_provider") == "supabase":
        return {
            "id": str(user_id),
            "email": str(payload.get("email") or ""),
            "full_name": str((payload.get("user_metadata") or {}).get("full_name") or "Supabase User"),
            "role": "citizen",
            "organization": None,
            "is_active": True,
            "is_demo": False,
        }
    return None


def require_user(user: Optional[dict] = Depends(get_optional_user)) -> dict:
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(*allowed_roles: str):
    def _checker(user: dict = Depends(require_user)) -> dict:
        if user.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {', '.join(allowed_roles)}.",
            )
        return user
    return _checker
