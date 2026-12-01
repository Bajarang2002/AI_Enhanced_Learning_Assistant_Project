@echo off
echo ========================================================
echo Starting AI Enhanced Learning Assistant - FastAPI Backend
echo Port: 8000 ^| Reload: Enabled ^| Docs: http://localhost:8000/docs
echo ========================================================
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
pause
