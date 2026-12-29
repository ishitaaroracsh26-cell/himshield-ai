# HIMSHIELD AI — System Architecture

```mermaid
flowchart LR
    subgraph Client["React + TypeScript + Vite Frontend"]
        UI["Command Center / 12 Pages"]
        MAP["MapLibre GL JS (GIS Layers + Clustering)"]
        CHT["Recharts Visualizations"]
        WS_C["WebSocket Realtime Client"]
    end

    subgraph API["Python FastAPI Backend"]
        AUTH["Auth + RBAC + Rate Limiter + Upload Guard"]
        ROUTES["REST API + /ws/live"]
        RISK["Explainable Baseline Risk Engine"]
        COPILOT["HimShield Copilot (Grounded RAG)"]
        SYNC["Sync Orchestrator + TTL Cache"]
    end

    subgraph Data["Persistence"]
        PG["PostgreSQL + PostGIS (Production / Supabase)"]
        SQLITE["Local SQLite Fallback (Zero-Config Demo)"]
    end

    subgraph External["External Providers (Independent Adapters)"]
        IMD["IMD API (Credential + IP Whitelist)"]
        OM["Open-Meteo (Live Public Supplementary)"]
        GSI["GSI Bhusanket / NLSM (Portal Only)"]
        NRSC["ISRO / NRSC Bhuvan (WMS/WFS Selective)"]
        HPSDMA["HPSDMA SEOC (Portal / 1070 / 1077)"]
        OSM["OSM Overpass / Open-Elevation"]
        NASA["NASA Earthdata (Token Gated)"]
        GEMINI["Google Gemini API (Backend Key Only)"]
    end

    UI --> ROUTES
    MAP --> ROUTES
    CHT --> ROUTES
    WS_C <--> ROUTES
    ROUTES --> AUTH
    ROUTES --> RISK
    ROUTES --> COPILOT
    ROUTES --> SYNC
    ROUTES --> PG
    ROUTES --> SQLITE
    SYNC --> IMD
    SYNC --> OM
    SYNC --> GSI
    SYNC --> NRSC
    SYNC --> HPSDMA
    SYNC --> OSM
    SYNC --> NASA
    COPILOT --> GEMINI
```

## Security Boundaries
1. All private API keys (`GEMINI_API_KEY`, `IMD_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `NASA_EARTHDATA_TOKEN`) remain strictly server-side.
2. Public frontend builds read only `VITE_*` non-secret configuration.
3. Uploaded images are verified by **magic bytes** (`JPEG`, `PNG`, `WEBP`), size-capped (`5 MB`), and stored under randomized UUID filenames.
4. Community incident submissions always default to `verification_status = 'pending'`.
5. Model-generated alerts enforce `is_official = False` in backend service logic.
6. Admin/moderator/analyst endpoints enforce JWT + RBAC checks and log mutations to `audit_logs`.
