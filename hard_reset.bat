@echo off
echo Stopping existing processes...
taskkill /F /IM python.exe
taskkill /F /IM uvicorn.exe
taskkill /F /IM node.exe

echo Deleting old database...
if exist backend\database.db del backend\database.db

echo Re-initializing database...
venv\Scripts\python init_db.py

echo Seeding database...
start /B venv\Scripts\python -c "import httpx; import time; time.sleep(5); print(httpx.post('http://localhost:8000/api/seed').json())"

echo Starting App...
start_app.bat
