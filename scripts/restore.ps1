# Put the shipped script packages back from Development\ShippedScripts and verify them.
param([string]$GameDir = $env:H7_GAME_DIR)
. "$PSScriptRoot\env.ps1"; $P = Get-H7Paths $GameDir; Assert-GameClosed
if (-not (Test-Shipped $P.Backup)) { throw "no verified backup in $($P.Backup)" }
Copy-Item "$($P.Backup)\*.u" $P.Cooked -Force
if (Test-Shipped $P.Cooked) { 'shipped packages restored and verified' } else { throw 'verification failed after restore' }
