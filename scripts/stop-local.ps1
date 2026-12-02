$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSVersion.Major -lt 7) {
    $studioShell = (Get-Command pwsh -ErrorAction SilentlyContinue).Source
    if (-not $studioShell) {
        foreach ($candidate in @("$env:ProgramFiles\PowerShell\7\pwsh.exe", "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\powershell\pwsh.exe")) {
            if (Test-Path -LiteralPath $candidate) { $studioShell = $candidate; break }
        }
    }
    if (-not $studioShell) { throw 'PowerShell 7 is required to stop service process trees.' }
    & $studioShell -NoProfile -File $PSCommandPath
    exit $LASTEXITCODE
}
$repo = Split-Path -Parent $PSScriptRoot
function Stop-StudioProcessTree([int]$ServiceId) {
    $serviceProcess = Get-Process -Id $ServiceId -ErrorAction SilentlyContinue
    if (-not $serviceProcess) { return }
    try { $serviceProcess.Kill($true); $serviceProcess.WaitForExit(5000) | Out-Null }
    catch { if (-not $serviceProcess.HasExited) { throw "Could not stop Studio process $ServiceId." } }
    if (-not $serviceProcess.HasExited) { throw "Studio process $ServiceId is still running." }
}
$task = Get-ScheduledTask -TaskName 'OpenServiceAgents-Local' -ErrorAction SilentlyContinue
if ($task) { Stop-ScheduledTask -TaskName $task.TaskName }
# Verify command lines and executable names before acting on persisted PIDs.
foreach ($service in @('supervisor', 'serve', 'worker', 'mail-worker', 'reader-worker')) {
    $pidPath = "$repo\.local\$service.pid"
    if (Test-Path -LiteralPath $pidPath) {
        $recordedId = [int](Get-Content -LiteralPath $pidPath)
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$recordedId" -ErrorAction SilentlyContinue
        if ($proc -and (($service -eq 'supervisor' -and $proc.CommandLine.Contains("$PSScriptRoot\supervise.ps1")) -or ($service -ne 'supervisor' -and $proc.CommandLine.Contains("$repo\.local\data") -and $proc.CommandLine -match "open_service_agents.+$service"))) {
            Stop-StudioProcessTree $recordedId
        }
    }
}
# Recover services launched directly from this checkout, including venv launcher children.
$repoNative = $repo.Replace('/', '\')
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
    $command = ($_.CommandLine -as [string]).Replace('/', '\')
    ($command.Contains("$repoNative\.venv\Scripts\python.exe") -or $command.Contains("$repoNative\.local\data")) -and
        $command -match 'open_service_agents\s+(?:.*\s)?(serve|worker|mail-worker|reader-worker)(\s|$)'
} | ForEach-Object {
    Stop-StudioProcessTree $_.ProcessId
}
Write-Output 'Local processes stopped. The scheduled task will still run at the next sign-in.'
