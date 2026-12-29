"""Geological Survey of India (GSI), ISRO/NRSC Bhuvan, HPSDMA, Overpass,
Open-Elevation, and NASA Earthdata adapters.

Each adapter strictly documents real-world access constraints (no fabricated APIs).
"""
from __future__ import annotations

import time
from typing import Any

from backend.core.config import get_settings
from backend.data_sources.base import AdapterResult, BaseDataAdapter


class GSIAdapter(BaseDataAdapter):
    """Geological Survey of India (Bhusanket / Bhukosh / NLSM).

    No unrestricted public REST JSON API is documented for automated ingestion.
    This adapter exposes official metadata and NLSM ingestion guidance cleanly.
    """

    source_id = "gsi"

    async def check_status(self) -> AdapterResult:
        return AdapterResult(
            source_id=self.source_id,
            status="PORTAL_ONLY",
            data={
                "portal_url": "https://bhusanket.gsi.gov.in/",
                "hazard_info_url": "https://gsi.gov.in/landslide-hazard/",
                "datasets": [
                    "National Landslide Susceptibility Mapping (NLSM)",
                    "Post-Disaster Landslide Studies (PDLS)",
                    "Bhusanket / NLFC Regional Landslide Bulletins",
                ],
                "integration_note": (
                    "GSI does not provide an unrestricted public JSON REST API. Official "
                    "shapefiles/GeoJSON from Bhukosh or formal institutional feeds should "
                    "be imported into landslide_inventory and terrain_layers."
                ),
            },
            provenance="OFFICIAL",
        )


class NRSCBhuvanAdapter(BaseDataAdapter):
    """ISRO / NRSC Bhuvan Landslide Atlas & Disaster Services.

    Select OGC WMS/WFS layers exist via Bhuvan Geoportal; availability depends
    on layer licensing and server reachability.
    """

    source_id = "nrsc_bhuvan"

    async def check_status(self) -> AdapterResult:
        return AdapterResult(
            source_id=self.source_id,
            status="PORTAL_ONLY",
            data={
                "portal_url": "https://bhuvan.nrsc.gov.in/",
                "dms_url": "https://www.nrsc.gov.in/nrscnew/Apps_DMS.php",
                "protocols": ["OGC WMS", "OGC WFS (select public layers)"],
                "integration_note": (
                    "Connect institutional/approved Bhuvan WMS URLs inside terrain_layers. "
                    "Current local map renders clearly-labelled illustrative DEMO polygons."
                ),
            },
            provenance="OFFICIAL",
        )


class HPSDMAAdapter(BaseDataAdapter):
    """Himachal Pradesh State Disaster Management Authority (SEOC / DEOC).

    Official portal: https://sdma.hp.gov.in/
    No public documented REST API is provided for live road closures.
    """

    source_id = "hpsdma"

    async def check_status(self) -> AdapterResult:
        return AdapterResult(
            source_id=self.source_id,
            status="PORTAL_ONLY",
            data={
                "portal_url": "https://sdma.hp.gov.in/",
                "seoc_helpline": "1070",
                "deoc_helpline": "1077",
                "national_emergency": "112",
                "landlines": ["0177-2929688", "0177-2629439", "0177-2629939"],
                "integration_note": (
                    "HPSDMA disseminates operational advisories via web bulletins, district "
                    "DEOC control rooms, and the Aapda Rakshak ecosystem — no public open "
                    "REST API exists for automated road closure feeds."
                ),
            },
            provenance="OFFICIAL",
        )


class OverpassAdapter(BaseDataAdapter):
    """OpenStreetMap Overpass API adapter with caching and polite fair-use limits."""

    source_id = "osm_overpass"
    default_timeout = 12.0
    cache_ttl_seconds = 86400  # 24h cache to respect fair use

    async def fetch_highway_geometry(self, highway_ref: str = "NH3") -> AdapterResult:
        started = time.perf_counter()
        cache_key = f"overpass_{highway_ref}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return AdapterResult(
                source_id=self.source_id,
                status="SUCCESS",
                data=cached,
                records_count=len(cached),
                http_status=200,
                cached=True,
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="SUPPLEMENTARY",
            )

        settings = get_settings()
        query = (
            f'[out:json][timeout:10];'
            f'way["highway"]["ref"="{highway_ref}"](30.3,75.5,33.3,79.1);'
            f'out geom 20;'
        )
        payload, status_code, err = await self.request_json(
            settings.overpass_api_url,
            method="POST",
            data={"data": query},
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        if err or payload is None:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message=err,
                duration_ms=duration_ms,
                provenance="SUPPLEMENTARY",
            )
        elements = payload.get("elements", []) if isinstance(payload, dict) else []
        self._set_cached(cache_key, elements)
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data=elements,
            records_count=len(elements),
            http_status=200,
            duration_ms=duration_ms,
            provenance="SUPPLEMENTARY",
        )


class OpenElevationAdapter(BaseDataAdapter):
    """Open-Elevation API (coarse SRTM-derived terrain context ONLY)."""

    source_id = "open_elevation"
    default_timeout = 8.0
    cache_ttl_seconds = 86400

    async def lookup_point(self, lat: float, lon: float) -> AdapterResult:
        started = time.perf_counter()
        cache_key = f"elev_{lat:.3f}_{lon:.3f}"
        cached = self._get_cached(cache_key)
        if cached is not None:
            return AdapterResult(
                source_id=self.source_id,
                status="SUCCESS",
                data=cached,
                records_count=1,
                cached=True,
                http_status=200,
                duration_ms=int((time.perf_counter() - started) * 1000),
                provenance="SUPPLEMENTARY",
            )

        settings = get_settings()
        payload, status_code, err = await self.request_json(
            settings.open_elevation_url,
            params={"locations": f"{lat:.4f},{lon:.4f}"},
        )
        duration_ms = int((time.perf_counter() - started) * 1000)
        if err or payload is None:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message=err,
                duration_ms=duration_ms,
                provenance="SUPPLEMENTARY",
            )
        results = payload.get("results", []) if isinstance(payload, dict) else []
        if not results:
            return AdapterResult(
                source_id=self.source_id,
                status="FAILED",
                http_status=status_code,
                error_message="No elevation value returned.",
                duration_ms=duration_ms,
                provenance="SUPPLEMENTARY",
            )
        data = {
            "elevation_m": results[0].get("elevation"),
            "caveat": "Coarse SRTM-derived context only; not suitable for slope stability engineering.",
        }
        self._set_cached(cache_key, data)
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data=data,
            records_count=1,
            http_status=200,
            duration_ms=duration_ms,
            provenance="SUPPLEMENTARY",
        )


class NASAEarthdataAdapter(BaseDataAdapter):
    """NASA Earthdata optional research satellite/IMERG adapter."""

    source_id = "nasa_earthdata"

    async def check_status(self) -> AdapterResult:
        settings = get_settings()
        if not settings.nasa_earthdata_token:
            return AdapterResult(
                source_id=self.source_id,
                status="NOT_CONFIGURED",
                error_message=(
                    "NASA_EARTHDATA_TOKEN not configured. Required for authenticated "
                    "GES DISC / GPM IMERG satellite precipitation queries."
                ),
                provenance="SUPPLEMENTARY",
            )
        return AdapterResult(
            source_id=self.source_id,
            status="SUCCESS",
            data={
                "token_configured": True,
                "portal_url": "https://www.earthdata.nasa.gov/",
                "note": "Token present; enable scheduled IMERG batch ingestion in production worker.",
            },
            provenance="SUPPLEMENTARY",
        )
