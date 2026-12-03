# Step 4: compile all 14 script packages from Development\Src with the patched editor (make -full).
# The shipped CookedPC\*.u are renamed to *.hidden_for_make during the run so everything compiles fresh; the outputs
# (written by the editor to Documents\...\CookedPC) are moved to Development\Build; the shipped files are restored and
# hash-checked in every case.
# NEVER pipe this script into Select-Object -First: stopping the pipeline skips the finally block.
param([string]$GameDir = $env:H7_GAME_DIR, [int]$StallSeconds = 300)
. "$PSScriptRoot\env.ps1"; $P = Get-H7Paths $GameDir; Assert-GameClosed
if (-not (Test-Path $P.Editor)) { throw 'MMH7Editor-make.exe missing - run patch_editor.ps1' }
if (-not (Test-Path $P.Src)) { throw 'Development\Src missing - run setup_sources.ps1' }
if ((Get-ChildItem $P.Cooked -Filter *.hidden_for_make) -or (Get-ChildItem $P.DocCooked -Filter *.u -EA SilentlyContinue)) { throw 'Leftovers from an interrupted run (*.hidden_for_make in CookedPC or .u in Documents CookedPC): restore them first.' }
$files = Get-ChildItem $P.Cooked -Filter *.u; if ($files.Count -ne 14) { throw "expected 14 .u in CookedPC, found $($files.Count)" }
$hash = @{}; $files | ForEach-Object { $hash[$_.Name] = (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
New-Item -ItemType Directory -Force $P.Build | Out-Null
try {
    $files | ForEach-Object { Rename-Item $_.FullName ($_.Name + '.hidden_for_make') }
    & "$PSScriptRoot\h7make.ps1" -Exe $P.Editor -LogDir $P.Logs -Extra '-full' -Stall $StallSeconds
} finally {
    Get-Process MMH7Editor-make -EA SilentlyContinue | Stop-Process -Force; Start-Sleep 1
    Get-ChildItem $P.DocCooked -Filter *.u -EA SilentlyContinue | ForEach-Object { Move-Item $_.FullName (Join-Path $P.Build $_.Name) -Force; "built: $($_.Name) $($_.Length)" }
    Get-ChildItem $P.Cooked -Filter *.hidden_for_make | ForEach-Object { Rename-Item $_.FullName ($_.Name -replace '\.hidden_for_make$', '') }
}
"CookedPC restored unchanged: " + (@($files | Where-Object { (Get-FileHash $_.FullName -Algorithm SHA256).Hash -ne $hash[$_.Name] }).Count -eq 0)
