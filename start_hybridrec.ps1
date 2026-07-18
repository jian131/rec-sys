$ErrorActionPreference = "Stop"

function Wait-Docker {
    param(
        [int] $MaxAttempts = 36,
        [int] $SleepSeconds = 5
    )

    for ($i = 1; $i -le $MaxAttempts; $i++) {
        cmd /c "docker info >nul 2>nul"
        if ($LASTEXITCODE -eq 0) {
            return $true
        }
        Start-Sleep -Seconds $SleepSeconds
    }
    return $false
}

function Request-Text {
    param(
        [string] $Url,
        [int] $TimeoutSeconds = 15
    )

    try {
        return (Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec $TimeoutSeconds).Content
    } catch {
        return "ERROR: $($_.Exception.Message)"
    }
}

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host ""
Write-Host "HybridRec startup" -ForegroundColor Cyan
Write-Host "Project root: $ProjectRoot"
Write-Host ""

cmd /c "docker info >nul 2>nul"
if ($LASTEXITCODE -ne 0) {
    $dockerDesktop = "C:\Program Files\Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dockerDesktop) {
        Write-Host "Starting Docker Desktop..."
        Start-Process -FilePath $dockerDesktop -WindowStyle Hidden
    } else {
        Write-Host "Docker Desktop executable not found: $dockerDesktop" -ForegroundColor Red
        exit 1
    }

    Write-Host "Waiting for Docker engine..."
    if (-not (Wait-Docker)) {
        Write-Host "Docker engine is not ready after waiting." -ForegroundColor Red
        exit 1
    }
}

Write-Host "Docker engine is ready." -ForegroundColor Green
Write-Host "Starting Docker Compose stack..."
docker compose up -d
if ($LASTEXITCODE -ne 0) {
    Write-Host "docker compose up failed." -ForegroundColor Red
    exit $LASTEXITCODE
}

Write-Host ""
Write-Host "Containers:"
docker compose ps

Write-Host ""
Write-Host "Health checks:"
$apiHealth = Request-Text "http://localhost:8000/health" 10
$apiStatus = Request-Text "http://localhost:8000/status" 20
$streamlitHealth = Request-Text "http://localhost:8501/_stcore/health" 10

Write-Host "API /health: $apiHealth"
Write-Host "Streamlit health: $streamlitHealth"
Write-Host "API /status: $apiStatus"

Write-Host ""
Write-Host "Open these URLs:" -ForegroundColor Cyan
Write-Host "Streamlit demo : http://localhost:8501"
Write-Host "FastAPI docs   : http://localhost:8000/docs"
Write-Host "FastAPI status : http://localhost:8000/status"
Write-Host "pgAdmin        : http://localhost:5050"
Write-Host "n8n            : http://localhost:5678"
Write-Host ""
Write-Host "HybridRec is running." -ForegroundColor Green
