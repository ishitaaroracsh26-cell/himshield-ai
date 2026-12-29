"""Base adapter implementing timeouts, bounded retries, TTL caching, and provenance."""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import httpx

logger = logging.getLogger("himshield.adapters")


@dataclass
class AdapterResult:
    source_id: str
    status: str  # SUCCESS | PARTIAL | FAILED | NOT_CONFIGURED | PORTAL_ONLY | SKIPPED
    data: Any = None
    records_count: int = 0
    http_status: Optional[int] = None
    duration_ms: int = 0
    error_message: Optional[str] = None
    cached: bool = False
    fetched_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    provenance: str = "SUPPLEMENTARY"


class BaseDataAdapter:
    source_id: str = "base"
    default_timeout: float = 10.0
    max_retries: int = 2
    cache_ttl_seconds: int = 900  # 15 minutes
    user_agent: str = "HimShield-AI/1.0 (NIT Hamirpur Hackathon Decision-Support Platform)"

    def __init__(self) -> None:
        self._cache: Dict[str, tuple[float, Any]] = {}

    def _get_cached(self, key: str) -> Optional[Any]:
        entry = self._cache.get(key)
        if not entry:
            return None
        expires_at, payload = entry
        if time.monotonic() >= expires_at:
            self._cache.pop(key, None)
            return None
        return payload

    def _set_cached(self, key: str, payload: Any, ttl: Optional[int] = None) -> None:
        self._cache[key] = (time.monotonic() + (ttl or self.cache_ttl_seconds), payload)

    async def request_json(
        self,
        url: str,
        *,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
        method: str = "GET",
        data: Optional[dict[str, Any]] = None,
        timeout: Optional[float] = None,
    ) -> tuple[Optional[Any], Optional[int], Optional[str]]:
        """HTTP helper with timeout, bounded retry on 429/5xx/network errors."""
        req_headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        if headers:
            req_headers.update(headers)

        last_status: Optional[int] = None
        last_error: Optional[str] = None
        eff_timeout = timeout or self.default_timeout

        async with httpx.AsyncClient(timeout=eff_timeout, follow_redirects=True) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    if method.upper() == "POST":
                        resp = await client.post(url, params=params, data=data, headers=req_headers)
                    else:
                        resp = await client.get(url, params=params, headers=req_headers)

                    last_status = resp.status_code
                    if resp.status_code == 200:
                        return resp.json(), 200, None

                    if resp.status_code in (401, 403):
                        return None, resp.status_code, (
                            f"HTTP {resp.status_code}: Authentication/authorization rejected "
                            "(check API key, JWT token, or IP whitelisting)."
                        )

                    if resp.status_code == 429:
                        last_error = "HTTP 429: Rate limit exceeded."
                    elif 500 <= resp.status_code < 600:
                        last_error = f"HTTP {resp.status_code}: Upstream server error."
                    else:
                        return None, resp.status_code, f"HTTP {resp.status_code}: {resp.text[:240]}"
                except httpx.TimeoutException:
                    last_error = f"Request timed out after {eff_timeout:.1f}s."
                except httpx.HTTPError as exc:
                    last_error = f"Network/HTTP error: {exc}"
                except ValueError as exc:
                    return None, last_status, f"Invalid JSON response: {exc}"

                if attempt < self.max_retries:
                    await asyncio.sleep(0.5 * (attempt + 1))

        return None, last_status, last_error or "Unknown upstream error."
