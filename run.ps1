# Live Kidz launcher
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
}

Write-Host "Installing dependencies..." -ForegroundColor Cyan
& .\.venv\Scripts\python.exe -m pip install --upgrade pip | Out-Null
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt

if (-not (Test-Path "livekidz.db")) {
    Write-Host "Seeding starter data..." -ForegroundColor Cyan
    & .\.venv\Scripts\python.exe seed.py
}

Write-Host ""
Write-Host "Live Kidz is starting at http://127.0.0.1:5000" -ForegroundColor Green
Write-Host "Starter password: LiveKidz123!" -ForegroundColor Yellow
Write-Host ""
& .\.venv\Scripts\python.exe app.py
