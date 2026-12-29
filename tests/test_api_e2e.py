"""End-to-end API tests covering auth, RBAC, upload validation, moderation, alerts, copilot & demo toggle."""
from __future__ import annotations

import io
from PIL import Image


def _login(client, email: str, password: str) -> str:
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (8, 8), color=(20, 120, 180))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health_and_dashboard_and_gis_layers(test_client):
    h = test_client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["demo_mode"] is True

    ov = test_client.get("/api/dashboard/overview")
    assert ov.status_code == 200
    data = ov.json()
    assert len(data["district_overview"]) == 12
    assert data["kpis"]["official_warnings_count"] == 0  # IMD not configured!
    assert data["kpis"]["demo_warnings_count"] > 0

    layers = test_client.get("/api/map/layers")
    assert layers.status_code == 200
    gj = layers.json()
    assert len(gj["districts"]["features"]) == 12
    assert len(gj["roads"]["features"]) >= 8
    assert len(gj["terrain_susceptibility"]["features"]) >= 6


def test_districts_corridors_and_compare(test_client):
    d = test_client.get("/api/districts/hamirpur")
    assert d.status_code == 200
    assert d.json()["district"]["deoc_phone"] == "01972-221277"

    c = test_client.get("/api/corridors")
    assert c.status_code == 200
    assert len(c.json()["corridors"]) >= 8

    cmp_res = test_client.get("/api/corridors/compare?ids=nh3-mandi-manali,nh5-shimla-reckongpeo")
    assert cmp_res.status_code == 200
    assert len(cmp_res.json()["compared"]) == 2


def test_rbac_protects_admin_endpoints(test_client):
    # Unauthenticated rejected
    assert test_client.get("/api/admin/users").status_code == 401

    # Citizen rejected
    citizen_tok = _login(test_client, "citizen@himshield.demo", "Citizen@2026")
    assert test_client.get("/api/admin/users", headers={"Authorization": f"Bearer {citizen_tok}"}).status_code == 403
    assert test_client.get("/api/admin/audit-logs", headers={"Authorization": f"Bearer {citizen_tok}"}).status_code == 403

    # Admin permitted
    admin_tok = _login(test_client, "admin@himshield.demo", "HimShield@2026")
    r = test_client.get("/api/admin/users", headers={"Authorization": f"Bearer {admin_tok}"})
    assert r.status_code == 200
    assert len(r.json()["users"]) >= 4


def test_incident_lifecycle_upload_validation_and_moderation(test_client):
    citizen_tok = _login(test_client, "citizen@himshield.demo", "Citizen@2026")
    mod_tok = _login(test_client, "moderator@himshield.demo", "Moderate@2026")

    # Create incident (always starts pending / unverified)
    create_res = test_client.post(
        "/api/incidents",
        headers={"Authorization": f"Bearer {citizen_tok}"},
        json={
            "category": "rockfall",
            "severity": "HIGH",
            "title": "Test rockfall near Aut tunnel",
            "description": "Observed falling gravel across left lane near portal.",
            "district_id": "mandi",
            "road_segment_id": "nh3-mandi-manali",
            "lat": 31.737,
            "lon": 77.211,
            "observed_at": "2026-12-29T10:00:00Z",
            "contact_preference": "none",
        },
    )
    assert create_res.status_code == 201
    inc = create_res.json()["incident"]
    assert inc["verification_status"] == "pending"

    # Reject disguised non-image upload
    bad_upload = test_client.post(
        f"/api/incidents/{inc['id']}/media",
        headers={"Authorization": f"Bearer {citizen_tok}"},
        files={"file": ("evil.png", b"not-a-real-image", "image/png")},
    )
    assert bad_upload.status_code == 400

    # Accept genuine PNG image upload
    good_upload = test_client.post(
        f"/api/incidents/{inc['id']}/media",
        headers={"Authorization": f"Bearer {citizen_tok}"},
        files={"file": ("photo.png", _make_png_bytes(), "image/png")},
    )
    assert good_upload.status_code == 201
    media_url = good_upload.json()["url"]
    assert test_client.get(media_url).status_code == 200

    # Moderator verifies incident -> generates non-official alert
    mod_res = test_client.patch(
        f"/api/incidents/{inc['id']}/moderate",
        headers={"Authorization": f"Bearer {mod_tok}"},
        json={"verification_status": "verified", "moderation_notes": "Confirmed with local observer."},
    )
    assert mod_res.status_code == 200
    assert mod_res.json()["incident"]["verification_status"] == "verified"

    alerts = test_client.get("/api/alerts").json()["alerts"]
    assert any("Test rockfall near Aut tunnel" in a["title"] and a["is_official"] == 0 for a in alerts)


def test_copilot_grounded_response_and_model_alerts_never_official(test_client):
    res = test_client.post(
        "/api/copilot/chat",
        json={"message": "What weather warnings and incidents apply to Mandi?", "district_id": "mandi"},
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["citations"]) > 0
    assert "safety_note" in body
    assert body["demo_data_included"] is True
    assert "1070" in body["answer"] or "1077" in body["answer"]

    alerts = test_client.get("/api/alerts?category=elevated_model_risk").json()["alerts"]
    for a in alerts:
        assert a["is_official"] in (0, False)


def test_demo_mode_toggle_and_audit_log(test_client):
    admin_tok = _login(test_client, "admin@himshield.demo", "HimShield@2026")
    off = test_client.patch(
        "/api/admin/demo-mode",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"enabled": False},
    )
    assert off.status_code == 200
    assert off.json()["demo_mode"] is False

    # In live-only mode, demo warnings must disappear cleanly
    ov_live = test_client.get("/api/dashboard/overview").json()
    assert ov_live["kpis"]["demo_warnings_count"] == 0

    # Restore demo mode
    on = test_client.patch(
        "/api/admin/demo-mode",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"enabled": True},
    )
    assert on.status_code == 200

    audits = test_client.get("/api/admin/audit-logs", headers={"Authorization": f"Bearer {admin_tok}"}).json()["audit_logs"]
    actions = [a["action"] for a in audits]
    assert "admin.demo_mode.toggle" in actions
