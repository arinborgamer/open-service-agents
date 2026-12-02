param([string]$Python = '', [switch]$Open)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $repo
if (-not $Python) {
    $Python = if (Test-Path -LiteralPath "$repo\.venv\Scripts\python.exe") { "$repo\.venv\Scripts\python.exe" } else { 'python' }
}
if (-not (Test-Path -LiteralPath "$repo\.local\runtime.env")) {
    & $Python -m open_service_agents init
    if ($LASTEXITCODE -ne 0) { throw 'Runtime initialization failed.' }
}
$shell = (Get-Command pwsh -ErrorAction SilentlyContinue).Source
if (-not $shell) {
    foreach ($candidate in @("$env:ProgramFiles\PowerShell\7\pwsh.exe", "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe")) {
        if (Test-Path -LiteralPath $candidate) { $shell = $candidate; break }
    }
}
if (-not $shell) { throw 'PowerShell 7 (pwsh) is required for the supervisor.' }
$resolvedPython = (Get-Command $Python -ErrorAction Stop).Source
$process = Start-Process -FilePath $shell -ArgumentList @('-NoProfile', '-WindowStyle', 'Hidden', '-File', "`"$PSScriptRoot\supervise.ps1`"", '-Python', "`"$resolvedPython`"") -WorkingDirectory $repo -WindowStyle Hidden -PassThru
$healthy = $false
for ($attempt = 0; $attempt -lt 15; $attempt++) {
    try {
        $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8787/health' -TimeoutSec 2
        $healthy = $health.service -eq 'open-service-agents' -and $health.workspace_mode -eq 'owner'
        foreach ($service in @('serve','worker','mail-worker','reader-worker')) {
            $pidFile = "$repo\.local\$service.pid"
            if (-not (Test-Path -LiteralPath $pidFile)) { $healthy = $false; break }
            $serviceId = [int](Get-Content -LiteralPath $pidFile)
            $serviceProcess = Get-CimInstance Win32_Process -Filter "ProcessId=$serviceId" -ErrorAction SilentlyContinue
            if (-not $serviceProcess -or -not $serviceProcess.CommandLine.Contains("$repo\.local\data") -or $serviceProcess.CommandLine -notmatch "open_service_agents.+\s$service(\s|$)") { $healthy = $false; break }
        }
    } catch { $healthy = $false }
    if ($healthy) { break }
    Start-Sleep -Seconds 1
}
if (-not $healthy) { throw 'Studio services did not become ready. Check .local/*.error.log.' }
Write-Output 'Your Studio: http://127.0.0.1:8787/studio'
Write-Output 'Background work runs while this computer is awake. Connections: More > Connections.'
if ($Open) { Start-Process 'http://127.0.0.1:8787/studio' }
