@echo off
rem Vivid Visuals - installer. Writes the picture settings of vivid-visuals.ini into the game's settings.ini.
rem It keeps a copy of settings.ini first and touches no other file (no saves, no game files).
rem The PowerShell part at the end of this file (after the marker line) does the work; this window only starts it.
setlocal
set "VV_SELF=%~f0"
rem Windows PowerShell with its own modules, also when started from PowerShell 7.
set "PSModulePath="
set "VV_DIR=%~dp0"
set "VV_ARG=%~1"
powershell -NoProfile -Command "$s=[IO.File]::ReadAllText($env:VV_SELF,[Text.Encoding]::UTF8); $i=$s.IndexOf([char]10+'#'+'#PS#'+'#'); if($i -lt 0){exit 9}; iex $s.Substring($i)"
set "VV_CODE=%ERRORLEVEL%"
echo.
pause
exit /b %VV_CODE%
##PS##
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$Mod = 'Vivid Visuals'
$BackupName = 'vivid-visuals-backup'

function Get-Sha([string]$p) { $f = [IO.File]::OpenRead($p); try { -join ([Security.Cryptography.SHA256]::Create().ComputeHash($f) | ForEach-Object { $_.ToString('X2') }) } finally { $f.Dispose() } }
function Say([string]$ar, [string]$en, [string]$color = 'Gray') { Write-Host $ar -ForegroundColor $color; Write-Host $en -ForegroundColor DarkGray }
function Stop-With([string]$ar, [string]$en, [int]$code) { Write-Host ''; Say $ar $en 'Red'; exit $code }

# Each settings.ini of the runner: <folder>\data\<title id>\settings.ini with a [picture] section.
function Find-Settings([string]$root) {
    $found = New-Object System.Collections.Generic.List[string]
    $add = { param($p) if ((Test-Path -LiteralPath $p -PathType Leaf) -and (Select-String -LiteralPath $p -Pattern '^\s*\[picture\]' -Quiet)) { $full = (Resolve-Path -LiteralPath $p).Path; if (-not $found.Contains($full)) { $found.Add($full) } } }
    if (Test-Path -LiteralPath $root -PathType Leaf) { & $add $root; return $found }
    & $add (Join-Path $root 'settings.ini')
    foreach ($d in @(Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue)) { & $add (Join-Path $d.FullName 'settings.ini') }
    $dataDirs = @()
    if ((Split-Path -Leaf $root) -ieq 'data') { $dataDirs += Get-Item -LiteralPath $root }
    $dataDirs += @(Get-ChildItem -LiteralPath $root -Directory -Recurse -Depth 3 -Filter 'data' -ErrorAction SilentlyContinue)
    foreach ($data in $dataDirs) {
        foreach ($t in @(Get-ChildItem -LiteralPath $data.FullName -Directory -ErrorAction SilentlyContinue)) { & $add (Join-Path $t.FullName 'settings.ini') }
    }
    return $found
}

# The mod's lines: section -> ordered key/value list.
function Read-Mod([string]$path) {
    $mod = [ordered]@{}; $sec = $null
    foreach ($l in [IO.File]::ReadAllLines($path, [Text.Encoding]::UTF8)) {
        if ($l -match '^\s*\[(\w+)\]\s*$') { $sec = $Matches[1]; if (-not $mod.Contains($sec)) { $mod[$sec] = [ordered]@{} }; continue }
        if ($sec -and $l -match '^\s*([a-z0-9_]+)\s*=\s*(.*?)\s*$') { $mod[$sec][$Matches[1]] = $Matches[2] }
    }
    return $mod
}

Write-Host ''
Write-Host "  $Mod - تثبيت / Install" -ForegroundColor Cyan
Write-Host '  ------------------------------------------' -ForegroundColor DarkCyan
Write-Host ''

$modFile = Join-Path $env:VV_DIR 'vivid-visuals.ini'
if (-not (Test-Path -LiteralPath $modFile)) { Stop-With 'ملف vivid-visuals.ini غير موجود بجانب Install.bat. فك ضغط المجلد كاملا ثم أعد المحاولة.' 'vivid-visuals.ini is missing next to Install.bat. Extract the whole folder and try again.' 2 }
$mod = Read-Mod $modFile
$count = ($mod.Values | ForEach-Object { $_.Count } | Measure-Object -Sum).Sum
if ($count -lt 10) { Stop-With 'ملف vivid-visuals.ini تالف.' 'vivid-visuals.ini looks damaged.' 2 }

# The folder: dragged onto the .bat, or pasted.
$root = $env:VV_ARG
if (-not $root) {
    Say 'الصق مسار مجلد اللعبة (المجلد الذي فيه ملف تشغيل اللعبة)، ثم اضغط Enter:' 'Paste the path of the game folder (the folder with the game''s start program), then press Enter:' 'Yellow'
    $root = Read-Host '>'
}
$root = [string](@($root | Where-Object { "$_".Trim() }) + '')[0]
$root = ($root -replace '^\s*"|"\s*$', '').Trim().TrimEnd('\')
if (-not $root -or -not (Test-Path -LiteralPath $root)) { Stop-With 'المسار غير موجود. انسخه من شريط العنوان في مستكشف الملفات وأعد المحاولة.' 'That path does not exist. Copy it from the address bar of File Explorer and try again.' 3 }

$found = @(Find-Settings $root)
if ($found.Count -eq 0) {
    $local = Join-Path $env:LOCALAPPDATA 'larp\data'
    if (Test-Path -LiteralPath $local) { $found = @(Find-Settings $local) }
}
if ($found.Count -eq 0) { Stop-With 'لم أجد ملف إعدادات اللعبة (settings.ini). شغّل اللعبة مرة واحدة حتى تصل للعالم ثم أغلقها، وأعد التثبيت.' 'The game''s settings file (settings.ini) was not found. Start the game once until you are in the world, close it, then run Install.bat again.' 4 }
$target = $found[0]
if ($found.Count -gt 1) {
    Say 'وجدت أكثر من ملف إعدادات، اختر رقمه:' 'More than one settings file was found; type its number:' 'Yellow'
    for ($i = 0; $i -lt $found.Count; $i++) { Write-Host ("  {0}) {1}" -f ($i + 1), $found[$i]) }
    $n = 0
    if (-not [int]::TryParse([string](@(Read-Host '>') + '')[0], [ref]$n) -or $n -lt 1 -or $n -gt $found.Count) { Stop-With 'رقم غير صحيح. لم يتغير شيء.' 'Not a valid number. Nothing was changed.' 5 }
    $target = $found[$n - 1]
}
$titleDir = Split-Path -Parent $target
$runnerDir = Split-Path -Parent (Split-Path -Parent $titleDir)
Write-Host ''
Say "ملف الإعدادات: $target" "Settings file: $target"

# The game must be closed: it writes this file itself.
$running = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { try { $_.Path -and $_.Path.StartsWith($runnerDir + '\', [StringComparison]::OrdinalIgnoreCase) } catch { $false } })
if ($running.Count -gt 0) { Stop-With 'اللعبة تعمل الآن. أغلقها ثم أعد التثبيت. لم يتغير شيء.' 'The game is running. Close it and run Install.bat again. Nothing was changed.' 6 }

# A copy of the player's own settings, once: installing again never replaces it.
$backupDir = Join-Path $titleDir $BackupName
$backup = Join-Path $backupDir 'settings.ini'
if (-not (Test-Path -LiteralPath $backup)) {
    New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
    Copy-Item -LiteralPath $target -Destination $backup
    $h1 = (Get-Sha $target); $h2 = (Get-Sha $backup)
    if ($h1 -ne $h2) { Remove-Item -LiteralPath $backup -Force; Stop-With 'تعذر حفظ نسخة احتياطية. لم يتغير شيء.' 'The backup copy could not be made. Nothing was changed.' 7 }
    Set-Content -LiteralPath (Join-Path $backupDir 'backup.sha256') -Value $h1 -Encoding ASCII
    Say 'حُفظت نسخة من إعداداتك الأصلية.' 'A copy of your own settings was kept.' 'Green'
} else {
    Say 'نسختك الأصلية محفوظة من تثبيت سابق، ولن تُستبدل.' 'Your original settings were kept by an earlier install and stay as they are.' 'Green'
}

# Text, BOM and line ends as they are; only the values of the mod's keys change.
$bytes = [IO.File]::ReadAllBytes($target)
$bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
$text = (New-Object Text.UTF8Encoding($false)).GetString($bytes, $(if ($bom) { 3 } else { 0 }), $bytes.Length - $(if ($bom) { 3 } else { 0 }))
$nl = if ($text.Contains("`r`n")) { "`r`n" } else { "`n" }
$endsWithNl = $text.EndsWith("`n")
$lines = New-Object System.Collections.Generic.List[string]
$lines.AddRange([string[]]($text -split "`r?`n"))
if ($endsWithNl) { $lines.RemoveAt($lines.Count - 1) }

$changed = 0; $added = 0
foreach ($sec in $mod.Keys) {
    foreach ($key in $mod[$sec].Keys) {
        $value = $mod[$sec][$key]
        $pattern = '^(\s*' + [regex]::Escape($key) + '\s*=\s*)(.*?)(\s*)$'
        $hit = $false
        for ($i = 0; $i -lt $lines.Count; $i++) {
            $m = [regex]::Match($lines[$i], $pattern)
            if ($m.Success) {
                $hit = $true
                if ($m.Groups[2].Value -ne $value) { $lines[$i] = $m.Groups[1].Value + $value + $m.Groups[3].Value; $changed++ }
            }
        }
        if (-not $hit) {
            # Not in this file: under its section, which is made at the end if it is missing.
            $h = -1
            for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match ('^\s*\[' + $sec + '\]\s*$')) { $h = $i; break } }
            if ($h -lt 0) { $lines.Add(''); $lines.Add("[$sec]"); $lines.Add("$key = $value") }
            else {
                $end = $lines.Count
                for ($i = $h + 1; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^\s*\[') { $end = $i; break } }
                while ($end -gt $h + 1 -and $lines[$end - 1].Trim() -eq '') { $end-- }
                $lines.Insert($end, "$key = $value")
            }
            $added++
        }
    }
}

$out = [string]::Join($nl, $lines.ToArray()) + $(if ($endsWithNl) { $nl } else { '' })
$outBytes = (New-Object Text.UTF8Encoding($bom)).GetPreamble() + (New-Object Text.UTF8Encoding($false)).GetBytes($out)
$tmp = "$target.vivid-visuals.tmp"
[IO.File]::WriteAllBytes($tmp, $outBytes)
Move-Item -LiteralPath $tmp -Destination $target -Force

# Check: every key of the mod now reads as the mod has it.
$check = [IO.File]::ReadAllText($target, [Text.Encoding]::UTF8)
$bad = @()
foreach ($sec in $mod.Keys) { foreach ($key in $mod[$sec].Keys) {
    if (-not [regex]::IsMatch($check, '(?m)^\s*' + [regex]::Escape($key) + '\s*=\s*' + [regex]::Escape($mod[$sec][$key]) + '\s*$')) { $bad += $key }
} }
if ($bad.Count -gt 0) {
    Copy-Item -LiteralPath $backup -Destination $target -Force
    Stop-With ('فشل التحقق، فأُرجعت إعداداتك كما كانت: ' + ($bad -join ', ')) ('The check failed, so your settings were put back as they were: ' + ($bad -join ', ')) 8
}
Add-Content -LiteralPath (Join-Path $backupDir 'install.log') -Value ("{0}  installed: {1} values changed, {2} added, {3} keys checked" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $changed, $added, $count)

# Frame generation (60 shown from 30 real) needs NVIDIA's frame generation files beside the game's runner.
$sl = @(Get-ChildItem -LiteralPath $runnerDir -Recurse -Depth 3 -Filter 'sl.interposer.dll' -ErrorAction SilentlyContinue)
if ($sl.Count -eq 0) {
    Write-Host ''
    Say 'تنبيه: لم أجد ملفات توليد الإطارات (sl.interposer.dll) بجانب اللعبة. بدونها ستعمل اللعبة على 30 فريم فقط؛ يمكنك رفع Frame-rate cap إلى 40 أو 60 من قائمة F10.' 'Note: the frame generation files (sl.interposer.dll) were not found next to the game. Without them the game runs at 30 frames only; you can raise the Frame-rate cap to 40 or 60 in the F10 menu.' 'Yellow'
}
Write-Host ''
Say "تم التثبيت. تغيّرت $changed قيمة وأضيفت $added، وتم التحقق من $count إعدادًا." "Installed: $changed values changed, $added added, all $count checked." 'Green'
Say 'لم يُلمس أي ملف آخر: الحفظ والتقدم والمودات كما هي.' 'No other file was touched: saves, progress and mods are as they were.' 'Green'
Say 'لإرجاع إعداداتك: شغّل Restore.bat من مجلد Restore.' 'To get your own settings back: run Restore.bat in the Restore folder.'
exit 0
