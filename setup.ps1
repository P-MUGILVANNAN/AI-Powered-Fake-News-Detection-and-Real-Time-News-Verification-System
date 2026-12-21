<#
.SYNOPSIS
    One-time portable setup script for VerifiAI on any Windows laptop.
    Keeps backend and frontend startup separate.
#>
$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=== VerifiAI Portable Setup ===" -ForegroundColor Cyan

# 1. Check prerequisites
foreach ($cmd in @("python", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Required tool '$cmd' was not found in PATH. Please install it first."
    }
}

# 2. Backend virtual environment & dependencies
$BackendDir = Join-Path $RootDir "backend"
$VenvPython = Join-Path $BackendDir "venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[1/6] Creating Python virtual environment..." -ForegroundColor Yellow
    python -m venv (Join-Path $BackendDir "venv")
} else {
    Write-Host "[1/6] Virtual environment already exists." -ForegroundColor Green
}

Write-Host "[2/6] Installing backend requirements..." -ForegroundColor Yellow
& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt")

# 3. Environment files
$BackendEnv = Join-Path $BackendDir ".env"
if (-not (Test-Path $BackendEnv)) {
    Copy-Item (Join-Path $BackendDir ".env.example") $BackendEnv
    Write-Host "[3/6] Created backend\.env from .env.example (update secrets if needed)." -ForegroundColor Yellow
} else {
    Write-Host "[3/6] backend\.env already exists." -ForegroundColor Green
}

$FrontendDir = Join-Path $RootDir "frontend"
$FrontendEnv = Join-Path $FrontendDir ".env"
if (-not (Test-Path $FrontendEnv)) {
    Copy-Item (Join-Path $FrontendDir ".env.example") $FrontendEnv
    Write-Host "      Created frontend\.env from .env.example." -ForegroundColor Yellow
}

# 4. MongoDB check & initialization
Write-Host "[4/6] Initializing MongoDB indexes and seed data..." -ForegroundColor Yellow
Push-Location $BackendDir
try {
    & $VenvPython -m scripts.create_indexes
    & $VenvPython -m scripts.seed_admin
    & $VenvPython -m scripts.seed_sources
} catch {
    Write-Warning "MongoDB initialization failed. Ensure MongoDB is running ('net start MongoDB') and re-run setup."
}

# 5. Dataset & ML model check
$DatasetCsv = Join-Path $BackendDir "datasets\WELFake_Dataset.csv"
$ModelFile = Join-Path $BackendDir "models\v2\logistic_regression.joblib"
if (Test-Path $ModelFile) {
    Write-Host "[5/6] Trained ML models (v2) already present." -ForegroundColor Green
} elseif (Test-Path $DatasetCsv) {
    Write-Host "[5/6] Preparing dataset and training v2 ML models (one-time)..." -ForegroundColor Yellow
    & $VenvPython -m ml.prepare_dataset --dataset welfake
    & $VenvPython -m ml.train_model --dataset welfake --version v2
} else {
    Write-Warning "[5/6] WELFake_Dataset.csv not found in backend\datasets\. Place it there and run:"
    Write-Host "      cd backend; .\venv\Scripts\python.exe -m ml.train_model --dataset welfake --version v2" -ForegroundColor Gray
}
Pop-Location

# 6. Frontend npm install
Write-Host "[6/6] Installing frontend dependencies..." -ForegroundColor Yellow
Push-Location $FrontendDir
npm install
Pop-Location

Write-Host "`n=== Setup Complete ===" -ForegroundColor Green
Write-Host "Run Backend (Terminal 1):  cd backend; .\venv\Scripts\python.exe app.py"
Write-Host "Run Frontend (Terminal 2): cd frontend; npm run dev"
