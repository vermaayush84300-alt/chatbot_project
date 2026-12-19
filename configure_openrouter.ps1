param()

$ErrorActionPreference = 'Stop'
$backendDirectory = Join-Path $PSScriptRoot 'backend'
$environmentPath = Join-Path $backendDirectory '.env'
$examplePath = Join-Path $backendDirectory '.env.example'

$secureKey = Read-Host 'Enter your OpenRouter API key' -AsSecureString
$keyPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureKey)
try {
    $apiKey = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($keyPointer).Trim()
    if ($apiKey -notmatch '^sk-or-[A-Za-z0-9_-]+$') {
        throw 'Enter an OpenRouter key beginning with sk-or-.'
    }
    $sourcePath = if (Test-Path -LiteralPath $environmentPath) { $environmentPath } else { $examplePath }
    $values = [ordered]@{
        LLM_PROVIDER = 'openrouter'
        LLM_MODEL = 'openrouter/free'
        OPENROUTER_API_KEY = $apiKey
    }
    $written = @{}
    $lines = [System.Collections.Generic.List[string]]::new()
    foreach ($line in [System.IO.File]::ReadAllLines($sourcePath)) {
        if ($line -match '^[ \t]*([A-Z_]+)[ \t]*=' -and $values.Contains($Matches[1])) {
            $name = $Matches[1]
            $lines.Add("$name=$($values[$name])")
            $written[$name] = $true
        } else {
            $lines.Add($line)
        }
    }
    foreach ($name in $values.Keys) {
        if (-not $written.ContainsKey($name)) { $lines.Add("$name=$($values[$name])") }
    }
    [System.IO.File]::WriteAllLines($environmentPath, $lines, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host 'OpenRouter is configured. Restart the OpenCrewBot backend to use it.'
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($keyPointer)
    $apiKey = $null
    $secureKey.Dispose()
}
