# Setup script for local development (Windows PowerShell)

Write-Host "=== Land Records Management System — Dev Setup ===" -ForegroundColor Cyan

# Backend
Write-Host "`n[1/4] Creating Python virtual environment..." -ForegroundColor Yellow
Set-Location "$PSScriptRoot\..\backend"
python -m venv venv
.\venv\Scripts\Activate.ps1

Write-Host "[2/4] Installing Python dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

Write-Host "[3/4] Initialising MongoDB (indexes + validators)..." -ForegroundColor Yellow
python manage.py init_mongodb

Write-Host "[4/4] Done. Run the backend with:" -ForegroundColor Green
Write-Host "  cd backend && python manage.py runserver" -ForegroundColor White

# Frontend
Write-Host "`n[Frontend] Installing npm packages..." -ForegroundColor Yellow
Set-Location "$PSScriptRoot\..\frontend"
npm install

Write-Host "`n=== Setup complete ===" -ForegroundColor Green
Write-Host "Start backend:  cd backend && python manage.py runserver" -ForegroundColor Cyan
Write-Host "Start frontend: cd frontend && npm run dev" -ForegroundColor Cyan
