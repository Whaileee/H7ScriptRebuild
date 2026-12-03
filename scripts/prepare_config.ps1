# Step 2: drop EditPackages entries for packages Heroes VII does not ship (make stops on them).
# Edits Documents\My Games\Might & Magic Heroes VII\MMH7Game\Config\MMH7Engine.ini (encoding kept); a backup is kept next to it.
param([string]$GameDir = $env:H7_GAME_DIR)
. "$PSScriptRoot\env.ps1"; $P = Get-H7Paths $GameDir
if (-not (Test-Path $P.Ini)) { throw "$($P.Ini) not found - start the game once so it creates its user config." }
$bak = "$($P.Ini).before-h7rebuild"; if (-not (Test-Path $bak)) { Copy-Item $P.Ini $bak; "backup: $bak" }
$b = [IO.File]::ReadAllBytes($P.Ini)
$enc = if ($b.Length -ge 2 -and $b[0] -eq 0xFF -and $b[1] -eq 0xFE) { [Text.Encoding]::Unicode } else { [Text.Encoding]::GetEncoding(1252) }
$t = [IO.File]::ReadAllText($P.Ini, $enc)
$re = '(?m)^[ \t]*EditPackages[ \t]*=[ \t]*(OnlineSubsystemGameCenter|SubstanceAir|SubstanceAirEd)[ \t]*\r?\n'
$n = ([regex]::Matches($t, $re)).Count
if ($n) { [IO.File]::WriteAllText($P.Ini, [regex]::Replace($t, $re, ''), $enc); "removed $n line(s)" } else { 'nothing to change' }
