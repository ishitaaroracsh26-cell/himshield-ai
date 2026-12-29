"""HimShield Copilot — Grounded Google Gemini Assistant (Backend Only).

SAFETY & GROUNDING CONTRACT:
- API key (`GEMINI_API_KEY`) is never exposed to clients.
- Retrieves live database context (district weather, warnings, incidents, road
  status, risk assessment, data-source health) before composing an answer.
- Clearly separates OBSERVED/OFFICIAL/DEMO FACTS from MODEL ESTIMATES.
- Never invents road closures, official warnings, or guarantees of safety.
- When GEMINI_API_KEY is unset or upstream fails, returns a transparent
  context-grounded deterministic briefing labelled `is_live_llm=False`.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.core.config import get_settings
from backend.core.database import get_conn
from backend.services.repository import (
    get_district,
    get_road_segment,
    is_demo_mode_enabled,
    list_data_sources,
)
from backend.services.risk_service import assess_district, assess_road_segment

SYSTEM_INSTRUCTION = """You are HimShield Copilot, the decision-support AI assistant for HIMSHIELD AI (Himachal Pradesh landslide and mountain highway hazard awareness platform).

STRICT SAFETY RULES:
1. You are NOT an emergency dispatch system or certified landslide predictor.
2. NEVER claim a road is safe, clear for travel, or free from landslide risk.
3. NEVER invent road closures, official IMD warnings, timestamps, or rainfall figures.
4. Rely ONLY on the JSON context provided below. If something is missing or marked DEMO, explicitly state that it is unavailable or simulated DEMO data.
5. Clearly separate:
   - Facts & official/demo records (with provenance & timestamps)
   - Model estimates (relative uncalibrated hazard index 0-100, NOT probability)
6. Always direct travellers to verify current conditions with HPSDMA (SEOC 1070 / District DEOC 1077), National Emergency (112), IMD Shimla, or HP Police/PWD/BRO.
7. Be concise, clear, structured, and helpful."""


def _build_grounding_context(
    district_id: Optional[str],
    road_segment_id: Optional[str],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[str], list[str], bool]:
    include_demo = is_demo_mode_enabled()
    demo_clause = "" if include_demo else "AND is_demo = 0"
    citations: list[dict[str, Any]] = []
    facts: list[str] = []
    estimates: list[str] = []
    demo_included = False
    ctx: dict[str, Any] = {
        "demo_mode_enabled": include_demo,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    with get_conn() as conn:
        if district_id:
            dist = get_district(district_id)
            if dist:
                ctx["district"] = {
                    "id": dist["id"],
                    "name": dist["name"],
                    "hq_town": dist["hq_town"],
                    "elevation_range_m": f"{dist['elevation_min_m']}–{dist['elevation_max_m']} m",
                    "mean_slope_deg": dist["mean_slope_deg"],
                    "deoc_phone": f"{dist['deoc_phone']} (Toll-free: 1077)",
                    "susceptibility_notes": dist["susceptibility_notes"],
                }
                obs = conn.execute(
                    f"""
                    SELECT * FROM weather_observations WHERE district_id = ? {demo_clause}
                    ORDER BY CASE provenance WHEN 'OFFICIAL' THEN 1 WHEN 'SUPPLEMENTARY' THEN 2 ELSE 3 END, observed_at DESC LIMIT 1
                    """,
                    (district_id,),
                ).fetchone()
                if obs:
                    obs_d = dict(obs)
                    if obs_d["is_demo"]:
                        demo_included = True
                    ctx["latest_weather"] = {
                        "source_id": obs_d["source_id"],
                        "provenance": obs_d["provenance"],
                        "is_demo": bool(obs_d["is_demo"]),
                        "observed_at": obs_d["observed_at"],
                        "temperature_c": obs_d["temperature_c"],
                        "humidity_pct": obs_d["humidity_pct"],
                        "precip_24h_mm": obs_d["precipitation_mm_24h"],
                        "condition": obs_d["weather_condition"],
                    }
                    citations.append({
                        "label": f"{dist['name']} weather observation ({obs_d['source_id']})",
                        "source": obs_d["source_id"],
                        "provenance": obs_d["provenance"],
                        "timestamp": obs_d["observed_at"],
                    })
                    facts.append(
                        f"[{obs_d['provenance']}] Weather ({obs_d['station_name']}): {obs_d['temperature_c']}°C, "
                        f"humidity {obs_d['humidity_pct']}%, 24h rain {obs_d['precipitation_mm_24h']} mm."
                    )

                warns = [dict(r) for r in conn.execute(
                    f"SELECT * FROM official_warnings WHERE district_id = ? AND is_active = 1 {demo_clause} ORDER BY is_demo ASC",
                    (district_id,),
                ).fetchall()]
                ctx["warnings"] = [
                    {
                        "severity_color": w["severity_color"],
                        "headline": w["headline"],
                        "provenance": w["provenance"],
                        "is_demo": bool(w["is_demo"]),
                        "valid_until": w["valid_until"],
                    }
                    for w in warns
                ]
                for w in warns:
                    if w["is_demo"]:
                        demo_included = True
                    citations.append({
                        "label": f"{w['severity_color']} warning — {w['headline']}",
                        "source": w["source_id"],
                        "provenance": w["provenance"],
                        "timestamp": w["issued_at"],
                    })
                    facts.append(f"[{w['provenance']}] {w['severity_color']} advisory: {w['headline']} (valid until {w['valid_until'][:16]} UTC).")
                if not warns:
                    facts.append("No active warning rows loaded for this district (note: IMD API requires credentials & IP whitelisting).")

                incs = [dict(r) for r in conn.execute(
                    f"SELECT * FROM incidents WHERE district_id = ? {demo_clause} ORDER BY observed_at DESC LIMIT 6",
                    (district_id,),
                ).fetchall()]
                ctx["recent_incidents"] = [
                    {
                        "title": i["title"],
                        "category": i["category"],
                        "severity": i["severity"],
                        "verification_status": i["verification_status"],
                        "location_label": i["location_label"],
                        "observed_at": i["observed_at"],
                        "is_demo": bool(i["is_demo"]),
                    }
                    for i in incs
                ]
                for i in incs[:3]:
                    if i["is_demo"]:
                        demo_included = True
                    facts.append(f"[{'DEMO' if i['is_demo'] else 'REPORT'} / {i['verification_status'].upper()}] {i['title']} ({i['category']}).")

                assess = assess_district(district_id, persist=False)
                if assess:
                    if assess["includes_demo_data"]:
                        demo_included = True
                    ctx["risk_assessment"] = assess
                    estimates.append(
                        f"Relative Hazard Index (NOT probability): {assess['risk_score'] if assess['risk_score'] is not None else 'N/A'}/100 "
                        f"({assess['risk_category']}), completeness {assess['data_completeness_pct']}%, uncertainty {assess['uncertainty_level']}."
                    )
                    citations.append({
                        "label": f"HimShield Baseline Risk Assessment ({dist['name']})",
                        "source": assess["model_version"],
                        "provenance": "MODEL_ESTIMATE",
                        "timestamp": assess["assessed_at"],
                    })

        if road_segment_id:
            seg = get_road_segment(road_segment_id)
            if seg:
                rs = conn.execute(
                    f"SELECT * FROM road_status WHERE road_segment_id = ? {demo_clause} ORDER BY updated_at DESC LIMIT 1",
                    (road_segment_id,),
                ).fetchone()
                rs_d = dict(rs) if rs else None
                if rs_d and rs_d["is_demo"]:
                    demo_included = True
                ctx["corridor"] = {
                    "id": seg["id"],
                    "highway_code": seg["highway_code"],
                    "segment_name": seg["segment_name"],
                    "authority": seg["authority"],
                    "terrain_susceptibility": seg["terrain_susceptibility"],
                    "key_passes_tunnels": seg["key_passes_tunnels"],
                    "road_status": rs_d["status"] if rs_d else "UNKNOWN",
                    "status_summary": rs_d["summary"] if rs_d else "No official status record loaded.",
                    "status_provenance": rs_d["provenance"] if rs_d else "UNKNOWN",
                }
                if rs_d:
                    facts.append(f"[{rs_d['provenance']}] Corridor {seg['highway_code']} ({seg['segment_name']}) status: {rs_d['status']} — {rs_d['summary']}")
                    citations.append({
                        "label": f"{seg['highway_code']} road status record",
                        "source": rs_d.get("source_id") or "demo_simulator",
                        "provenance": rs_d["provenance"],
                        "timestamp": rs_d["updated_at"],
                    })
                seg_assess = assess_road_segment(road_segment_id, persist=False)
                if seg_assess:
                    if seg_assess["includes_demo_data"]:
                        demo_included = True
                    ctx["corridor_risk_assessment"] = seg_assess
                    estimates.append(
                        f"Corridor {seg['highway_code']} relative index (NOT probability): "
                        f"{seg_assess['risk_score'] if seg_assess['risk_score'] is not None else 'N/A'}/100 ({seg_assess['risk_category']})."
                    )

        if not district_id and not road_segment_id:
            # Statewide summary
            warns_count = conn.execute(f"SELECT COUNT(*) AS c, MAX(is_demo) AS d FROM official_warnings WHERE is_active = 1 {demo_clause}").fetchone()
            inc_count = conn.execute(f"SELECT COUNT(*) AS c, SUM(CASE WHEN verification_status='verified' THEN 1 ELSE 0 END) AS v FROM incidents WHERE 1=1 {demo_clause}").fetchone()
            ctx["statewide_summary"] = {
                "active_warning_rows": int(warns_count["c"]),
                "total_incident_rows": int(inc_count["c"]),
                "verified_incidents": int(inc_count["v"] or 0),
                "includes_demo": bool(include_demo),
            }
            if include_demo:
                demo_included = True
            facts.append(
                f"Statewide DB holds {warns_count['c']} active advisory record(s) and {inc_count['c']} incident report(s) ({inc_count['v'] or 0} verified)."
            )
            citations.append({
                "label": "HimShield Statewide Registry",
                "source": "himshield_db",
                "provenance": "DEMO" if include_demo else "OBSERVED",
                "timestamp": ctx["generated_at"],
            })

    sources = list_data_sources()
    ctx["data_sources_health"] = [
        {"id": s["id"], "name": s["name"], "health_status": s["health_status"], "official_status": s["official_status"]}
        for s in sources
    ]
    return ctx, citations, facts, estimates, demo_included


def _offline_grounded_reply(
    question: str,
    ctx: dict[str, Any],
    facts: list[str],
    estimates: list[str],
    demo_included: bool,
) -> str:
    """Transparent deterministic response built solely from retrieved context."""
    parts = [
        "**Grounded Briefing** *(synthesized directly from HimShield database records — `GEMINI_API_KEY` not configured, so no external LLM was invoked)*:",
        "",
    ]
    if demo_included:
        parts.append("> **Notice:** This summary includes **SIMULATED DEMO** records that are **not** official government warnings or live road closures.\n")

    q = question.lower()
    if "district" in ctx:
        d = ctx["district"]
        parts.append(f"### {d['name']} District Overview")
        parts.append(f"- **Terrain & Susceptibility Context:** {d['susceptibility_notes']} (Mean slope ~{d['mean_slope_deg']}°, elevation {d['elevation_range_m']}).")
        parts.append(f"- **DEOC Emergency Line:** {d['deoc_phone']}.")

    if "corridor" in ctx:
        c = ctx["corridor"]
        parts.append(f"### {c['highway_code']} — {c['segment_name']}")
        parts.append(f"- **Recorded Status [{c['status_provenance']}]:** **{c['road_status']}** — {c['status_summary']}")
        parts.append(f"- **Key Hazard Zones:** {c['key_passes_tunnels']} (Authority: {c['authority']}).")

    if facts:
        parts.append("\n### Retrieved Facts & Advisories")
        for f in facts[:6]:
            parts.append(f"- {f}")

    if estimates:
        parts.append("\n### Model Estimates (Non-Official, Uncalibrated)")
        for e in estimates:
            parts.append(f"- {e}")
        parts.append("- *Local rainfall I-D threshold calibration is UNAVAILABLE; scores are relative indicators, NOT landslide probabilities.*")

    if any(k in q for k in ("source", "data", "api", "imd")):
        parts.append("\n### Connected Data Sources")
        for s in ctx.get("data_sources_health", [])[:6]:
            parts.append(f"- **{s['name']}**: `{s['health_status']}` ({s['official_status']})")

    parts.append("\n### What to Verify Before Departure")
    parts.append("- Check **IMD Shimla** official district warnings (`mausam.imd.gov.in`) and **HPSDMA SEOC (1070)** / **District DEOC (1077)**.")
    parts.append("- Confirm live road opening/closure status with **HP Police**, **HP PWD**, or **BRO** control rooms. Dial **112** in an emergency.")
    parts.append("- Avoid assuming any corridor is safe based solely on an index score or absence of reports.")
    return "\n".join(parts)


async def generate_copilot_response(
    *,
    message: str,
    district_id: Optional[str] = None,
    road_segment_id: Optional[str] = None,
    history: Optional[list[dict[str, str]]] = None,
) -> dict[str, Any]:
    settings = get_settings()
    ctx, citations, facts, estimates, demo_included = _build_grounding_context(district_id, road_segment_id)
    now_iso = datetime.now(timezone.utc).isoformat()
    safety_note = (
        "Decision-support awareness only — NOT a certified landslide prediction or emergency dispatch service. "
        "Verify road closures and weather alerts with HPSDMA (1070/1077), IMD, HP Police, PWD/BRO, or dial 112."
    )

    if settings.gemini_api_key:
        model = settings.gemini_model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        contents: list[dict[str, Any]] = []
        for h in (history or [])[-6:]:
            contents.append({
                "role": "model" if h.get("role") == "assistant" else "user",
                "parts": [{"text": str(h.get("content", ""))[:2000]}],
            })
        prompt = (
            f"RETRIEVED HIMSHIELD CONTEXT (JSON):\n{ctx}\n\n"
            f"USER QUESTION:\n{message}\n\n"
            "Remember: Cite source provenance and timestamps, separate FACTS from MODEL ESTIMATES, "
            "flag any DEMO data, never claim a road is safe, and never invent warnings or closures."
        )
        contents.append({"role": "user", "parts": [{"text": prompt}]})

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json={
                        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
                        "contents": contents,
                        "generationConfig": {"temperature": 0.25, "maxOutputTokens": 900},
                    },
                )
            if resp.status_code == 200:
                payload = resp.json()
                candidates = payload.get("candidates") or []
                if candidates:
                    text_parts = candidates[0].get("content", {}).get("parts") or []
                    answer = "\n".join(p.get("text", "") for p in text_parts).strip()
                    if answer:
                        return {
                            "answer": answer,
                            "model_used": model,
                            "is_live_llm": True,
                            "citations": citations,
                            "facts_summary": facts,
                            "model_estimates_summary": estimates,
                            "safety_note": safety_note,
                            "demo_data_included": demo_included,
                            "generated_at": now_iso,
                        }
        except Exception:
            # Fall through gracefully to deterministic context-grounded reply
            pass

    return {
        "answer": _offline_grounded_reply(message, ctx, facts, estimates, demo_included),
        "model_used": "himshield-grounded-fallback (no GEMINI_API_KEY configured)",
        "is_live_llm": False,
        "citations": citations,
        "facts_summary": facts,
        "model_estimates_summary": estimates,
        "safety_note": safety_note,
        "demo_data_included": demo_included,
        "generated_at": now_iso,
    }
