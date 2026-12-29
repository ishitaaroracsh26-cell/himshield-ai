@echo off
title HIMSHIELD AI - Local Command Center
echo Starting HIMSHIELD AI backend (FastAPI) on http://localhost:8000 ...
start "HimShield Backend" cmd /k "cd /d %~dp0 && backend\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload"
echo Starting HIMSHIELD AI frontend (Vite) on http://localhost:5173 ...
start "HimShield Frontend" cmd /k "cd /d %~dp0\frontend && set PATH=%~dp0\.tools\node;%PATH% && npm run dev"
echo Ready! Open http://localhost:5173 in your browser.
