@echo off
echo Setting up Backend...
python -m venv venv
call venv\Scripts\activate
pip install -r backend/requirements.txt

echo Setting up Frontend...
cd frontend
npm install
cd ..

echo Setup complete. Run start_app.bat to launch.
