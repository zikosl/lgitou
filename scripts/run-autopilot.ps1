# Lguitou autopilot v3: Sonnet, jawla jdida kol mara, yestenna limite + internet, yhabes ghir 3la BLOCKED/ALL DONE/CHAPTER DONE f ster m3arrekh (YYYY-MM-DD ...).
param([switch]$OneChapter)
$ErrorActionPreference = "Continue"
$log = "docs\autopilot\log.md"
$prompt = "Chghol skill autopilot: kemmel docs/autopilot/queue.md men win 7bast (bda b section 0007). Qra ghir CLAUDE.md, docs/team-roster.md w 20 derniers lignes ta3 log.md. Council kamel ghir f CHAPTER START w CHAPTER END. Ila nafs l'mochkil t3awed mrten: kteb BLOCKED f log.md w 7bes."
if ($OneChapter) { $prompt += " Ki tkemmel awel CHAPTER END, kteb CHAPTER DONE f log.md w 7bes." }
$stopRe = "(?m)^\d{4}-\d{2}-\d{2}.*\b(ALL DONE|BLOCKED|CHAPTER DONE)\b"
function Test-Net {
    try { Invoke-WebRequest -Uri "https://api.anthropic.com" -Method Head -TimeoutSec 8 -UseBasicParsing -ErrorAction Stop | Out-Null; return $true }
    catch { if ($_.Exception.Response) { return $true } else { return $false } }
}
$stall = 0
$lastOut = ""
while ($true) {
    if (Test-Path $log) {
        $tail = Get-Content $log -Tail 5 -ErrorAction SilentlyContinue | Out-String
        if ($tail -match $stopRe) { Write-Host "khlas: $tail"; break }
    }
    while (-not (Test-Net)) { Write-Host "$(Get-Date -Format 'HH:mm') - ma kayench internet, nestenna"; Start-Sleep -Seconds 120 }
    $before = if (Test-Path $log) { (Get-FileHash $log).Hash } else { "" }
    Write-Host "$(Get-Date -Format 'HH:mm') - nebda jawla"
    $cargs = @("-p", $prompt, "--permission-mode", "acceptEdits", "--model", "sonnet")
    $out = & claude @cargs 2>&1 | Out-String
    $after = if (Test-Path $log) { (Get-FileHash $log).Hash } else { "" }
    if ($out -match "(?i)(usage limit|limit reached|rate limit|resets)") {
        $wait = $null
        if ($out -match "(?i)resets(?: at)?\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?") {
            $h = [int]$matches[1]; $m = if ($matches[2]) { [int]$matches[2] } else { 0 }
            if ($matches[3] -eq "pm" -and $h -lt 12) { $h += 12 }
            if ($matches[3] -eq "am" -and $h -eq 12) { $h = 0 }
            $reset = (Get-Date).Date.AddHours($h).AddMinutes($m)
            if ($reset -le (Get-Date)) { $reset = $reset.AddDays(1) }
            $wait = $reset.AddMinutes(1)
        }
        if (-not $wait) { $wait = (Get-Date).AddMinutes(30) }
        Write-Host "limite wselt. nrje3 nkhdem $($wait.ToString('HH:mm'))"
        Start-Sleep -Seconds ([int]($wait - (Get-Date)).TotalSeconds)
        continue
    }
    if (-not (Test-Net)) { continue }
    if ($before -eq $after -or $out.Trim() -eq $lastOut.Trim()) { $stall++ } else { $stall = 0 }
    $lastOut = $out
    if ($stall -ge 2) {
        $out | Set-Content "docs\autopilot\last-output.txt" -Encoding utf8
        Add-Content $log "$(Get-Date -Format 'yyyy-MM-dd HH:mm') - BLOCKED - autopilot: 2 jawlat mat9eddemch - chouf docs\autopilot\last-output.txt" -Encoding utf8
        Write-Host "7bests: 2 jawlat bla progres. chouf docs\autopilot\last-output.txt"
        break
    }
    Start-Sleep -Seconds 20
}
