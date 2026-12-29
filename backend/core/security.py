"""Authentication, RBAC, rate limiting, and upload validation helpers."""
from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Deque, Dict, Optional, Tuple

import bcrypt
import jwt
from fastapi import HTTPException, status

from backend.core.config import get_settings


VALID_ROLES = ("citizen", "moderator", "analyst", "admin")

ALLOWED_IMAGE_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

MAGIC_SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
}


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: str, email: str, role: str, full_name: str) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": role,
        "full_name": full_name,
        "iss": "himshield-ai",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """Decode local HimShield JWT or Supabase Auth HS256 JWT when configured."""
    settings = get_settings()
    errors = []
    # 1. Try local backend JWT
    try:
        return jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            options={"verify_aud": False},
        )
    except jwt.PyJWTError as exc:
        errors.append(str(exc))

    # 2. Try Supabase JWT secret if configured
    if settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                options={"verify_aud": False},
            )
            payload["_provider"] = "supabase"
            return payload
        except jwt.PyJWTError as exc:
            errors.append(str(exc))

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def sniff_image_mime(data: bytes) -> Optional[str]:
    """Validate image magic bytes instead of trusting user-supplied Content-Type."""
    for sig, mime in MAGIC_SIGNATURES.items():
        if data.startswith(sig):
            return mime
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def validate_and_save_upload(
    file_bytes: bytes,
    original_filename: str,
    declared_mime: Optional[str],
) -> Tuple[str, str, int]:
    """Validate size, magic bytes, extension, and store under a random UUID key."""
    settings = get_settings()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(file_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds maximum allowed size of {settings.max_upload_mb} MB.",
        )

    detected_mime = sniff_image_mime(file_bytes)
    if detected_mime not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Only valid JPEG, PNG, and WEBP images are accepted.",
        )

    if declared_mime and declared_mime not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=400,
            detail="Declared content type is not allowed. Accepted: image/jpeg, image/png, image/webp.",
        )

    ext = ALLOWED_IMAGE_MIMES[detected_mime]
    safe_stem = Path(original_filename or "upload").name
    digest = hashlib.sha256(file_bytes).hexdigest()[:12]
    storage_key = f"{secrets.token_hex(12)}_{digest}{ext}"
    upload_root = Path(settings.upload_dir).resolve()
    upload_root.mkdir(parents=True, exist_ok=True)
    target = (upload_root / storage_key).resolve()

    if upload_root not in target.parents:
        raise HTTPException(status_code=400, detail="Invalid upload path.")

    target.write_bytes(file_bytes)
    return storage_key, detected_mime, len(file_bytes)


class SlidingWindowRateLimiter:
    """In-memory per-IP/key sliding-window rate limiter suitable for single-node FastAPI."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def check(self, key: str) -> Tuple[bool, int]:
        now = time.monotonic()
        bucket = self._hits[key]
        cutoff = now - self.window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            retry_after = max(1, int(self.window_seconds - (now - bucket[0])))
            return False, retry_after
        bucket.append(now)
        return True, 0
