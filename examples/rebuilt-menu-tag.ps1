# Example change: append " [REBUILT]" to the version number in the main menu (MMH7Game\Classes\H7MainMenuCntl.uc).
param([string]$GameDir = $env:H7_GAME_DIR)
. "$PSScriptRoot\..\scripts\env.ps1"; $P = Get-H7Paths $GameDir
$f = "$($P.Src)\MMH7Game\Classes\H7MainMenuCntl.uc"
$old = "GetRevisionStr());"; $new = 'GetRevisionStr() $ " [REBUILT]");'
$t = [IO.File]::ReadAllText($f, [Text.Encoding]::Latin1)
if ($t.Contains($new)) { 'already applied'; return }
if (([regex]::Matches($t, [regex]::Escape($old))).Count -ne 1) { throw "expected exactly one '$old' in $f" }
[IO.File]::WriteAllText($f, $t.Replace($old, $new), [Text.Encoding]::Latin1)
"applied: $f"
