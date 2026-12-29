# HIMSHIELD AI — Himachal Pradesh Landslide & Mountain Highway Risk Intelligence

> **Navigate the Mountains. Understand the Risks.**  
> Built for the **NIT Hamirpur Hackathon**.

> **Important Safety Notice:** HIMSHIELD AI is a **decision-support and hazard awareness platform**, NOT a certified landslide prediction or emergency dispatch system. Never assume a road is safe based solely on an AI or index score. Always verify road closures and warnings directly with official authorities:
> - **National Emergency:** `112`
> - **HPSDMA State Emergency Operation Centre (SEOC):** `1070`
> - **District Emergency Operation Centre (DEOC):** `1077`
> - **IMD Weather Warnings:** https://mausam.imd.gov.in/

---

## Key Capabilities

- **Command Center Dashboard** — Active advisories, verified vs unverified incidents, affected NH corridors, 30-day rainfall trends, district hazard matrix, data-source health, assessment coverage, last successful sync, and global filters (district, route, time period, hazard category).
- **Interactive GIS Hazard Map (MapLibre GL JS)** — 12 district boundaries, 10 major NH corridors (NH-3, NH-5, NH-154, NH-154A, NH-305, NH-505, NH-707), clustered incident markers, historical landslide inventory, illustrative terrain susceptibility polygons, rainfall circle overlay, weather warning markers, layer toggles with source attribution, search, legend, inspector drawer, and permission-based geolocation.
- **Mountain Highway Risk Navigator** — Segment-level closure status, verified incidents, historical landslides, nearby warnings, factor contribution charts, uncertainty indicators, and side-by-side comparison (never auto-claims a route is safe).
- **Weather Intelligence** — Strictly separates official **IMD** (`api.imd.gov.in`), supplementary **Open-Meteo** forecasts, and clearly-labelled **DEMO** records. Gracefully handles missing API keys, HTTP 401/403 IP whitelisting, rate limits, and outages.
- **Explainable Risk Assessment Engine** — Transparent weighted relative hazard index (`0–100`, categories `LOW`, `MODERATE`, `HIGH`, `VERY HIGH`, `UNKNOWN`). Explicitly marks `is_probability = False` and `threshold_calibrated = False`. Returns `UNKNOWN` when input completeness is below 40%.
- **HimShield Copilot (Google Gemini API)** — Strictly backend-proxied conversational assistant grounded in live database records with provenance citations, facts vs model estimates separation, and deterministic grounded fallback when `GEMINI_API_KEY` is unset.
- **Community Incident Reporting & Moderation** — Map coordinate picker, Zod + Pydantic validation, magic-byte-verified image uploads (JPEG/PNG/WEBP ≤ 5 MB), mandatory `UNVERIFIED / PENDING` default, and moderator review lifecycle (`pending → verified / rejected / resolved`).
- **Real-time Alert & Notification Center** — Live WebSocket stream (`/ws/live`) separating official warnings, road closures, community submissions, non-official model alerts, and data availability changes. Model alerts can NEVER impersonate official government warnings.
- **District Intelligence (All 12 Districts)** — Dedicated pages for Shimla, Kullu, Mandi, Kangra, Chamba, Kinnaur, Lahaul-Spiti, Hamirpur, Bilaspur, Solan, Sirmaur, and Una with verified DEOC contact numbers.
- **RBAC Admin Console** — User/role management, moderation queue, provider toggles, sync monitor, ML readiness review, alert rules, demo mode switch, and immutable audit logs.

---

## Project Structure

```
himshield-ai/
├── backend/
│   ├── api/                # FastAPI routers (auth, dashboard/map, weather/districts/corridors/alerts/copilot, incidents, admin)
│   ├── core/               # Config, JWT/bcrypt/RBAC/upload security, DB engine, WebSocket manager
│   ├── data_sources/       # Independent adapters (IMD, Open-Meteo, GSI, NRSC, HPSDMA, Overpass, Open-Elevation, NASA) + DEMO seed
│   ├── ml/                 # Explainable baseline index engine + honest Scikit-learn ML readiness pipeline
│   ├── models/             # Table registry matching PostgreSQL/PostGIS schema
│   ├── schemas/            # Strict Pydantic v2 schemas
│   ├── services/           # Repository, risk, alert, sync, copilot, and audit services
│   ├── Dockerfile
│   ├── main.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/     # AppShell, SafetyBanner, ProvenanceBadge, HimachalMap, LocationPickerMap, Recharts, UI primitives
│   │   ├── context/        # AuthContext, RealtimeContext, FilterContext
│   │   ├── lib/            # API client, Zod schemas, constants, formatters
│   │   └── pages/          # 12 full pages (Command Center, GIS Map, Corridors, Weather, Districts, Incidents, Alerts, Copilot, Sources, Admin, Auth)
├── database/migrations/    # Complete 18-table PostgreSQL + PostGIS DDL, RLS policies & seed data
├── tests/                  # Pytest unit, adapter & end-to-end API tests
└── docs/                   # Architecture, API integration matrix, risk methodology, deployment guide
```

---

## Quick Start (Zero-Config Local Run)

1. **Backend (FastAPI — runs out-of-the-box with local SQLite fallback mirroring all tables):**
   ```powershell
   backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Frontend (React + Vite):**
   ```powershell
   cd frontend
   npm run dev
   ```
   Open **http://localhost:5173** (or double-click `start.bat` on Windows).

3. **Demo Evaluation Accounts (clearly labelled DEMO only):**
   | Role | Email | Password |
   |---|---|---|
   | Citizen / Reporter | `citizen@himshield.demo` | `Citizen@2026` |
   | Moderator | `moderator@himshield.demo` | `Moderate@2026` |
   | Analyst | `analyst@himshield.demo` | `Analyst@2026` |
   | Admin | `admin@himshield.demo` | `HimShield@2026` |

> Disable `DEMO_MODE` and rotate credentials/secrets before any production deployment.

---

## Documentation

- [System Architecture & ER Diagram](docs/ARCHITECTURE.md)
- [API Integrations Honesty Matrix](docs/API_INTEGRATIONS.md)
- [Explainable Risk Methodology](docs/RISK_METHODOLOGY.md)
- [Setup & Production Deployment (PostGIS, Supabase, Vercel, Render)](docs/SETUP_AND_DEPLOYMENT.md)
