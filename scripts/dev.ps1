# One-command local start without Docker, for Windows PowerShell.
#   powershell -ExecutionPolicy Bypass -File scripts\dev.ps1
$ErrorActionPreference = "Stop"

Set-Location (Join-Path $PSScriptRoot "..")

$env:DATABASE_URL = if ($env:DATABASE_URL) { $env:DATABASE_URL } else { "sqlite:///./codestrix.db" }
$env:LOG_PRETTY = "1"

Set-Location backend

if (-not (Test-Path ".venv")) {
    Write-Host "Creating a virtual environment..."
    python -m venv .venv
}
& .\.venv\Scripts\Activate.ps1

pip install --quiet -r requirements.txt

alembic upgrade head
python -m seeds.run_seed

Write-Host ""
Write-Host "API      http://localhost:8000"
Write-Host "Docs     http://localhost:8000/docs"
Write-Host "Frontend run 'npm run dev' in .\frontend in another terminal"
Write-Host ""
uvicorn app.main:app --reload --port 8000
