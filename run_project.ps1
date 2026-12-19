# OpenCrewBot 2.0 - One-Click Startup Script (Module 1 + Module 2)
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$EnvFile = Join-Path $BackendDir ".env"
$RequiredModel = "qwen3:4b"
$ConfiguredProvider = "openai"
$ProviderKeyPresent = $false

if (Test-Path $EnvFile) {
    $EnvLines = Get-Content -LiteralPath $EnvFile
    $ProviderLine = $EnvLines | Where-Object { $_ -match '^\s*LLM_PROVIDER\s*=' } | Select-Object -First 1
    if ($ProviderLine -match '^\s*LLM_PROVIDER\s*=\s*(.+?)\s*$') { $ConfiguredProvider = $Matches[1].Trim().ToLowerInvariant() }
    $ProviderKeyName = switch ($ConfiguredProvider) {
        "openai" { "OPENAI_API_KEY" }
        "gemini" { "GEMINI_API_KEY" }
        "anthropic" { "ANTHROPIC_API_KEY" }
        "groq" { "GROQ_API_KEY" }
        "openrouter" { "OPENROUTER_API_KEY" }
        default { "" }
    }
    if ($ProviderKeyName) {
        $KeyLine = $EnvLines | Where-Object { $_ -match "^\s*$ProviderKeyName\s*=" } | Select-Object -First 1
        if ($KeyLine -match "^\s*$ProviderKeyName\s*=\s*\S+") { $ProviderKeyPresent = $true }
    }
    if ($ConfiguredProvider -eq "openai" -and -not $ProviderKeyPresent) {
        $GenericKey = $EnvLines | Where-Object { $_ -match '^\s*LLM_API_KEY\s*=' } | Select-Object -First 1
        if ($GenericKey -match '^\s*LLM_API_KEY\s*=\s*\S+') { $ProviderKeyPresent = $true }
    }
}

if ($ConfiguredProvider -eq "ollama") {
    try {
        $OllamaTags = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 3
        $InstalledModel = $OllamaTags.models | Where-Object { $_.name -eq $RequiredModel -or $_.name -eq "${RequiredModel}:latest" }
        if (-not $InstalledModel) { Write-Host "Ollama is running, but '$RequiredModel' is not installed. Run: ollama pull $RequiredModel" -ForegroundColor Yellow }
    } catch {
        Write-Host "Ollama is not reachable, but OpenCrewBot will still start. Start Ollama to enable local chat." -ForegroundColor Yellow
    }
}

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating backend virtual environment..." -ForegroundColor Yellow
    Push-Location $BackendDir
    python -m venv .venv
    $VenvCreateExitCode = $LASTEXITCODE
    Pop-Location
    if ($VenvCreateExitCode -ne 0 -or -not (Test-Path $VenvPython)) {
        Write-Error "Could not create the backend virtual environment. Install Python 3.11 and retry."
    }
}

$RequirementsFile = Join-Path $BackendDir "requirements.txt"
$RequirementsStamp = Join-Path $BackendDir ".venv\.requirements.sha256"
$RequirementsHash = (Get-FileHash -LiteralPath $RequirementsFile -Algorithm SHA256).Hash
$InstalledRequirementsHash = if (Test-Path $RequirementsStamp) { (Get-Content -LiteralPath $RequirementsStamp -Raw).Trim() } else { "" }
if ($RequirementsHash -ne $InstalledRequirementsHash) {
    Write-Host "Installing backend dependencies..." -ForegroundColor Yellow
    & $VenvPython -m pip install -r $RequirementsFile
    if ($LASTEXITCODE -ne 0) { Write-Error "Backend dependency installation failed." }
    Set-Content -LiteralPath $RequirementsStamp -Value $RequirementsHash -NoNewline
}

if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
    Write-Host "Installing frontend dependencies..." -ForegroundColor Yellow
    Push-Location $FrontendDir
    npm ci
    Pop-Location
}

function Get-OpenCrewHealth([string]$HealthUrl, [int]$TimeoutSeconds = 3) {
    try {
        $response = Invoke-RestMethod -Uri $HealthUrl -TimeoutSec $TimeoutSeconds
        return ($response.status -eq 'ok' -and $null -ne $response.agent_count)
    } catch {
        return $false
    }
}

if (Get-OpenCrewHealth 'http://127.0.0.1:8000/api/chief-of-staff/health') {
    Write-Host 'OpenCrewBot backend is already running.' -ForegroundColor Green
} else {
    Write-Host 'Starting OpenCrewBot backend...' -ForegroundColor Cyan
    Start-Process powershell -ArgumentList @(
        '-NoExit', '-Command',
        "Set-Location '$BackendDir'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    )
    $BackendReady = $false
    for ($Attempt = 0; $Attempt -lt 20; $Attempt++) {
        Start-Sleep -Seconds 1
        if (Get-OpenCrewHealth 'http://127.0.0.1:8000/api/chief-of-staff/health') { $BackendReady = $true; break }
    }
    if (-not $BackendReady) {
        Write-Error 'Backend did not become ready. Read the backend PowerShell window for the startup error.'
    }
}

if (Get-OpenCrewHealth 'http://localhost:3000/api/chief-of-staff/health' 15) {
    Write-Host 'OpenCrewBot frontend is already connected.' -ForegroundColor Green
} else {
    Write-Host 'Starting OpenCrewBot frontend...' -ForegroundColor Cyan
    Start-Process powershell -ArgumentList @(
        '-NoExit', '-Command',
        "Set-Location '$FrontendDir'; npm run dev -- --port 3000"
    )
}

Write-Host ''
Write-Host 'OpenCrewBot 2.0:' -ForegroundColor White
if ($ConfiguredProvider -in @("openai", "gemini", "anthropic", "groq", "openrouter")) {
    $KeyState = if ($ProviderKeyPresent) { "key found; run live test" } else { "API key missing in backend/.env" }
    Write-Host "  AI Provider:              $ConfiguredProvider ($KeyState)" -ForegroundColor $(if ($ProviderKeyPresent) { "Green" } else { "Yellow" })
} else {
    Write-Host "  AI Provider:              $ConfiguredProvider (check backend/.env and live test)" -ForegroundColor Yellow
}
Write-Host "  Module 1 (Chief of Staff): http://localhost:3000" -ForegroundColor Cyan
Write-Host "  Module 2 (Execution):      http://localhost:3000/execution" -ForegroundColor Cyan
Write-Host "  Backend API Docs:          http://127.0.0.1:8000/docs" -ForegroundColor Cyan
