# HIMSHIELD AI — Setup & Deployment Guide

## 1. Local Development (Zero Config)
- **Backend:**
  ```bash
  python -m venv backend/.venv
  backend/.venv/Scripts/pip install -r backend/requirements.txt
  backend/.venv/Scripts/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
  ```
- **Frontend:**
  ```bash
  cd frontend
  npm install
  npm run dev
  ```

## 2. Production PostgreSQL + PostGIS (or Supabase)
1. Provision PostgreSQL 15+ with PostGIS 3.3+ (or create a Supabase project and enable the `postgis` extension).
2. Run migrations in order:
   - `database/migrations/001_initial_postgis_schema.sql`
   - `database/migrations/002_rls_and_security.sql`
   - `database/migrations/003_seed_reference_data.sql`
3. Configure `.env` with `DATABASE_URL`, `SECRET_KEY`, `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `GEMINI_API_KEY`, and (once approved with static IP) `IMD_API_KEY` / `IMD_JWT_TOKEN`.

## 3. Cloud Deployment
- **Frontend → Vercel:** Root config provided in `vercel.json`. Set `VITE_API_BASE_URL`, `VITE_WS_BASE_URL`, and optionally `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`, `VITE_MAP_STYLE_URL`.
- **Backend → Render / Railway:** Config provided in `render.yaml` and `backend/Dockerfile`. Supply secret env vars in the platform dashboard only.
- **Docker Compose (Self-hosted PostGIS + FastAPI):**
  ```bash
  docker compose up --build
  ```

## 4. Running Automated Tests
```bash
backend/.venv/Scripts/pytest -v
```
