# TrafficVision AI — Windows Environment Setup Script
$ErrorActionPreference = "Stop"

Write-Host "1. Creating Python virtual environment..." -ForegroundColor Cyan
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

Write-Host "2. Installing backend & AI dependencies..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r backend/requirements.txt

Write-Host "3. Generating .env if missing..." -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    $jwt = & ".\.venv\Scripts\python.exe" -c "import secrets; print(secrets.token_urlsafe(48))"
    $sensor = & ".\.venv\Scripts\python.exe" -c "import secrets; print(secrets.token_urlsafe(32))"
    (Get-Content ".env") `
        -replace "JWT_SECRET=.*", "JWT_SECRET=$jwt" `
        -replace "SENSOR_API_KEY=.*", "SENSOR_API_KEY=$sensor" `
        -replace "ADMIN_PASSWORD=.*", "ADMIN_PASSWORD=Admin@TV2026!" `
        -replace "OPERATOR_PASSWORD=.*", "OPERATOR_PASSWORD=Operator@TV2026!" `
        -replace "ANALYST_PASSWORD=.*", "ANALYST_PASSWORD=Analyst@TV2026!" | Set-Content ".env" -Encoding UTF8
}

Write-Host "4. Downloading & verifying pretrained YOLO11 models..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" scripts/download_models.py

Write-Host "5. Seeding development users & database..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" scripts/seed_users.py

Write-Host "6. Installing frontend dependencies..." -ForegroundColor Cyan
Push-Location frontend
npm.cmd install
Pop-Location

Write-Host "Environment setup complete!" -ForegroundColor Green
