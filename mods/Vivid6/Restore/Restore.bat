@echo off
rem Vivid Visuals - restore. Puts back the settings.ini copy that Install.bat kept before it changed anything.
rem It touches no other file (no saves, no game files).
setlocal
set "VV_SELF=%~f0"
rem Windows PowerShell with its own modules, also when started from PowerShell 7.
set "PSModulePath="
set "VV_ARG=%~1"
powershell -NoProfile -Command "$s=[IO.File]::ReadAllText($env:VV_SELF,[Text.Encoding]::UTF8); $i=$s.IndexOf([char]10+'#'+'#PS#'+'#'); if($i -lt 0){exit 9}; iex $s.Substring($i)"
set "VV_CODE=%ERRORLEVEL%"
echo.
pause
exit /b %VV_CODE%
##PS##
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$BackupName = 'vivid-visuals-backup'

function Get-Sha([string]$p) { $f = [IO.File]::OpenRead($p); try { -join ([Security.Cryptography.SHA256]::Create().ComputeHash($f) | ForEach-Object { $_.ToString('X2') }) } finally { $f.Dispose() } }
function Say([string]$ar, [string]$en, [string]$color = 'Gray') { Write-Host $ar -ForegroundColor $color; Write-Host $en -ForegroundColor DarkGray }
function Stop-With([string]$ar, [string]$en, [int]$code) { Write-Host ''; Say $ar $en 'Red'; exit $code }

# Each backup Install.bat made: <folder>\data\<title id>\vivid-visuals-backup\settings.ini
function Find-Backups([string]$root) {
    $found = New-Object System.Collections.Generic.List[string]
    $add = { param($dir) $p = Join-Path $dir "$BackupName\settings.ini"; if (Test-Path -LiteralPath $p -PathType Leaf) { $full = (Resolve-Path -LiteralPath $p).Path; if (-not $found.Contains($full)) { $found.Add($full) } } }
    if (Test-Path -LiteralPath $root -PathType Leaf) { $root = Split-Path -Parent $root }
    if ((Split-Path -Leaf $root) -ieq $BackupName) { $root = Split-Path -Parent $root }
    & $add $root
    foreach ($d in @(Get-ChildItem -LiteralPath $root -Directory -ErrorAction SilentlyContinue)) { & $add $d.FullName }
    $dataDirs = @()
    if ((Split-Path -Leaf $root) -ieq 'data') { $dataDirs += Get-Item -LiteralPath $root }
    $dataDirs += @(Get-ChildItem -LiteralPath $root -Directory -Recurse -Depth 3 -Filter 'data' -ErrorAction SilentlyContinue)
    foreach ($data in $dataDirs) { foreach ($t in @(Get-ChildItem -LiteralPath $data.FullName -Directory -ErrorAction SilentlyContinue)) { & $add $t.FullName } }
    return $found
}

Write-Host ''
Write-Host '  Vivid Visuals - إرجاع الإعدادات / Restore' -ForegroundColor Cyan
Write-Host '  ------------------------------------------' -ForegroundColor DarkCyan
Write-Host ''

$root = $env:VV_ARG
if (-not $root) {
    Say 'الصق مسار مجلد اللعبة (نفس المسار الذي استعملته في التثبيت)، ثم اضغط Enter:' 'Paste the path of the game folder (the same one you used to install), then press Enter:' 'Yellow'
    $root = Read-Host '>'
}
$root = [string](@($root | Where-Object { "$_".Trim() }) + '')[0]
$root = ($root -replace '^\s*"|"\s*$', '').Trim().TrimEnd('\')
if (-not $root -or -not (Test-Path -LiteralPath $root)) { Stop-With 'المسار غير موجود. لم يتغير شيء.' 'That path does not exist. Nothing was changed.' 3 }

$found = @(Find-Backups $root)
if ($found.Count -eq 0) {
    $local = Join-Path $env:LOCALAPPDATA 'larp\data'
    if (Test-Path -LiteralPath $local) { $found = @(Find-Backups $local) }
}
if ($found.Count -eq 0) { Stop-With 'لا توجد نسخة محفوظة من التثبيت في هذا المسار، فلا يوجد ما يُرجع. لم يتغير شيء.' 'No copy kept by the installer was found here, so there is nothing to put back. Nothing was changed.' 4 }
$backup = $found[0]
if ($found.Count -gt 1) {
    Say 'وجدت أكثر من نسخة، اختر رقمها:' 'More than one copy was found; type its number:' 'Yellow'
    for ($i = 0; $i -lt $found.Count; $i++) { Write-Host ("  {0}) {1}" -f ($i + 1), $found[$i]) }
    $n = 0
    if (-not [int]::TryParse([string](@(Read-Host '>') + '')[0], [ref]$n) -or $n -lt 1 -or $n -gt $found.Count) { Stop-With 'رقم غير صحيح. لم يتغير شيء.' 'Not a valid number. Nothing was changed.' 5 }
    $backup = $found[$n - 1]
}
$backupDir = Split-Path -Parent $backup
$titleDir = Split-Path -Parent $backupDir
$target = Join-Path $titleDir 'settings.ini'
$runnerDir = Split-Path -Parent (Split-Path -Parent $titleDir)
Say "ملف الإعدادات: $target" "Settings file: $target"

$running = @(Get-Process -ErrorAction SilentlyContinue | Where-Object { try { $_.Path -and $_.Path.StartsWith($runnerDir + '\', [StringComparison]::OrdinalIgnoreCase) } catch { $false } })
if ($running.Count -gt 0) { Stop-With 'اللعبة تعمل الآن. أغلقها ثم أعد المحاولة. لم يتغير شيء.' 'The game is running. Close it and try again. Nothing was changed.' 6 }

# The copy must be the one the installer kept, unchanged.
$hashFile = Join-Path $backupDir 'backup.sha256'
$hash = (Get-Sha $backup)
if ((Test-Path -LiteralPath $hashFile) -and ((Get-Content -LiteralPath $hashFile -Raw).Trim() -ne $hash)) { Stop-With 'النسخة المحفوظة تغيرت بعد التثبيت، فلم أستعملها. لم يتغير شيء.' 'The kept copy changed after the install, so it was not used. Nothing was changed.' 7 }

# The settings as they are now stay beside it, in case they are wanted again.
if (Test-Path -LiteralPath $target) { Copy-Item -LiteralPath $target -Destination (Join-Path $backupDir ('settings-before-restore-' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss') + '.ini')) }
Copy-Item -LiteralPath $backup -Destination $target -Force
if ((Get-Sha $target) -ne $hash) { Stop-With ('فشل الإرجاع. نسختك ما زالت محفوظة في: ' + $backupDir) ('The restore failed. Your copy is still kept in: ' + $backupDir) 8 }

# Done: the kept copy is retired, so a later install keeps the settings of that time.
$done = Join-Path $titleDir ('vivid-visuals-restored-' + (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'))
Move-Item -LiteralPath $backupDir -Destination $done
Write-Host ''
Say 'تم. رجعت إعداداتك كما كانت قبل التثبيت تمامًا.' 'Done: your settings are exactly as they were before the install.' 'Green'
Say 'لم يُلمس أي ملف آخر: الحفظ والتقدم والمودات كما هي.' 'No other file was touched: saves, progress and mods are as they were.' 'Green'
Say "نسخة من الإعدادات قبل الإرجاع محفوظة في: $done" "A copy of the settings from before the restore is in: $done"
exit 0
