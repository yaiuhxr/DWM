# RetailIQ — One-Command Windows Local Runner (SQLite Dev Mode)
# For PostgreSQL production mode, run: docker compose up --build

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=== RetailIQ Local Launcher ===" -ForegroundColor Cyan

if (-not (Test-Path "$Root\.env")) {
    Copy-Item "$Root\.env.example" "$Root\.env"
    Write-Host "Created .env from .env.example (SQLite zero-dependency dev mode)." -ForegroundColor Yellow
}

# Run Alembic DB migrations
Push-Location "$Root\backend"
python -m alembic upgrade head
Pop-Location

# Start Backend API on port 8000
Write-Host "Starting FastAPI backend at http://127.0.0.1:8000 (Docs: /docs)..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath "python" -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory "$Root\backend" -PassThru

# Install frontend deps if missing
if (-not (Test-Path "$Root\frontend\node_modules")) {
    Write-Host "Installing frontend npm packages..." -ForegroundColor Yellow
    Push-Location "$Root\frontend"
    npm install
    Pop-Location
}

Write-Host "Starting React/Vite frontend at http://127.0.0.1:5173..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Gray

try {
    Push-Location "$Root\frontend"
    npm run dev -- --host 127.0.0.1 --port 5173
} finally {
    Pop-Location
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
