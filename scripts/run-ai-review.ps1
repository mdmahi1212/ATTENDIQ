<#
.SYNOPSIS
  Starts the AI attendance review worker in its own window (reused if it already runs).
  It keeps reviewing after the class/demo process has exited. Model choice: Admin -> Settings -> AI attendance review.
  powershell -ExecutionPolicy Bypass -File scripts\run-ai-review.ps1 [-Here]   (-Here = run in this window)
#>
param([switch]$Here)
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
$edge = Join-Path $repo "apps\edge"
$py = Join-Path $edge ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "apps\edge\.venv is missing (see apps\edge\README.md)" }
if (-not (Test-Path (Join-Path $edge ".env"))) { throw "apps\edge\.env is missing (device key + API address)" }

$running = [bool](Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -match "-m edge\.ai_review" })
if ($running) { Write-Host "AI review worker already running (reused)"; return }

if ($Here) {
  Push-Location $edge
  try { & $py -m edge.ai_review } finally { Pop-Location }
  return
}
$logs = Join-Path $repo "logs"
New-Item -ItemType Directory -Force $logs | Out-Null
$log = Join-Path $logs "ai-review.log"
$inner = "`$host.UI.RawUI.WindowTitle = 'ai-review'; Set-Location '$edge'; while (`$true) { & '$py' -m edge.ai_review 2>&1 | Tee-Object -FilePath '$log' -Append; Write-Host 'stopped - restarting in 5 s (close this window to stop)' -ForegroundColor Yellow; Start-Sleep 5 }"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $inner | Out-Null
Write-Host "started ai-review  (log: logs\ai-review.log)"
