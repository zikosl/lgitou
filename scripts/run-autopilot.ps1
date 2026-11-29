# لقيتو · autopilot: يخدم Claude Code وحدو، وكي يوصل الحد يستنى الـ reset + 1 دقيقة ويرجع.
# التشغيل: من الدوسي تاع المشروع:  powershell -ExecutionPolicy Bypass -File scripts\run-autopilot.ps1
param([switch]$OneChapter)
$ErrorActionPreference = "Continue"
$log = "docs\autopilot\log.md"
$prompt = "شغّل الـ skill تاع autopilot: كمّل docs/autopilot/queue.md من وين حبست."
if ($OneChapter) { $prompt += " كي تكمّل أول CHAPTER END مازال ما تكوشاش (المجلس الكامل تاعو)، اكتب CHAPTER DONE في log.md وحبس." }
$first = $true
while ($true) {
    if (Test-Path $log) {
        $tail = Get-Content $log -Tail 5 -ErrorAction SilentlyContinue | Out-String
        if ($tail -match "ALL DONE|BLOCKED|CHAPTER DONE") { Write-Host "خلاص: $tail"; break }
    }
    Write-Host "$(Get-Date -Format 'HH:mm') · نبدا جولة"
    $args = @("-p", $prompt, "--permission-mode", "acceptEdits", "--model", "opusplan")
    if (-not $first) { $args += "--continue" }
    $out = & claude @args 2>&1 | Tee-Object -Variable lines | Out-String
    $first = $false
    # كي الحد: Claude يكتب حاجة كيما "limit reached ∙ resets 9pm" ولا "resets at 21:00"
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
        if (-not $wait) { $wait = (Get-Date).AddMinutes(30) }  # ما فهمناش الساعة: نعاودو نجربو كل 30 دقيقة
        Write-Host "الحد وصل. نرجع نخدم $($wait.ToString('HH:mm'))"
        Start-Sleep -Seconds ([int]($wait - (Get-Date)).TotalSeconds)
        continue
    }
    Start-Sleep -Seconds 20
}
