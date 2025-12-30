@echo off
start cmd /k "cd backend && ..\venv\Scripts\activate && uvicorn app.main:app --reload --port 8001"
start cmd /k "cd frontend && npm run dev"
echo App started. Backend at http://localhost:8001, Frontend at http://localhost:5173
