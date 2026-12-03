# Step 5: put the compiled packages (Development\Build\*.u) into the game. The game loads them uncooked.
# -Cooked: first convert them with tools\cook.py into Development\BuildCooked (shipped package flags +
#          LZO chunk compression, same layout as the shipped files) and install those instead.
# The first run keeps a verified copy of the shipped packages in Development\ShippedScripts (used by restore.ps1).
param([string]$GameDir = $env:H7_GAME_DIR, [switch]$Cooked)
. "$PSScriptRoot\env.ps1"; $P = Get-H7Paths $GameDir; Assert-GameClosed
$built = Get-ChildItem $P.Build -Filter *.u -EA SilentlyContinue; if ($built.Count -ne 14) { throw "expected 14 .u in $($P.Build), found $($built.Count) - run build.ps1" }
if (-not (Test-Path $P.Backup)) {
    if (-not (Test-Shipped $P.Cooked)) { throw 'CookedPC does not hold the shipped packages and there is no backup: verify/repair the game files first.' }
    New-Item -ItemType Directory $P.Backup | Out-Null; Copy-Item "$($P.Cooked)\*.u" $P.Backup
}
if (-not (Test-Shipped $P.Backup)) { throw "backup in $($P.Backup) is not the shipped set" }
$from = $P.Build
if ($Cooked) {
    $from = "$($P.Game)\Development\BuildCooked"
    & python -I "$($P.Repo)\tools\cook.py" $P.Build $P.Backup $from
    if ($LASTEXITCODE) { throw 'cook.py failed' }
}
$pkgs = Get-ChildItem $from -Filter *.u
Copy-Item "$from\*.u" $P.Cooked -Force
$bad = @($pkgs | Where-Object { (Get-FileHash $_.FullName).Hash -ne (Get-FileHash (Join-Path $P.Cooked $_.Name)).Hash })
if ($bad) { throw "copy mismatch: $($bad.Name -join ', ')" }
"installed $($pkgs.Count) rebuilt packages ($(if ($Cooked) { 'cooked form' } else { 'uncooked' })); restore.ps1 puts the shipped ones back"
