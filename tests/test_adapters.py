"""Adapter tests verifying graceful degradation when APIs lack keys or fail."""
from __future__ import annotations

import pytest

from backend.data_sources.external_adapters import (
    GSIAdapter,
    HPSDMAAdapter,
    NASAEarthdataAdapter,
    NRSCBhuvanAdapter,
)
from backend.data_sources.imd_adapter import IMDAdapter


@pytest.mark.asyncio
async def test_imd_adapter_handles_missing_credentials_without_fabricating():
    adapter = IMDAdapter()
    res = await adapter.fetch_district_warnings()
    assert res.status == "NOT_CONFIGURED"
    assert res.data is None
    assert res.provenance == "OFFICIAL"
    assert "api.imd.gov.in" in (res.error_message or "")


@pytest.mark.asyncio
async def test_portal_only_agencies_honestly_report_status():
    for cls in (GSIAdapter, NRSCBhuvanAdapter, HPSDMAAdapter):
        res = await cls().check_status()
        assert res.status == "PORTAL_ONLY"
        assert res.data is not None


@pytest.mark.asyncio
async def test_nasa_earthdata_requires_token():
    res = await NASAEarthdataAdapter().check_status()
    assert res.status == "NOT_CONFIGURED"


def test_imd_warning_normalizer_maps_hp_districts():
    adapter = IMDAdapter()
    normalized = adapter._normalize_warnings({
        "data": [
            {"District": "Mandi", "Color": "ORANGE", "Warning": "Heavy Rain", "Message": "Watch"},
            {"District": "UnknownDistrictXYZ", "Color": "RED", "Warning": "Ignored"},
        ]
    })
    assert len(normalized) == 1
    assert normalized[0]["district_id"] == "mandi"
    assert normalized[0]["severity_color"] == "ORANGE"
    assert normalized[0]["is_demo"] is False
    assert normalized[0]["provenance"] == "OFFICIAL"
