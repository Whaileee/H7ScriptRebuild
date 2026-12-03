# Step 1: rebuild the compilable source tree Development\Src from your own game install.
#  - extracts the original UnrealScript that the shipped .u packages still carry (ScriptText, 3266 classes)
#  - restores the `include lines and the macro files (5 stock files from a UDK-2015-02 install, MMH7Game\Globals.uci)
#  - regenerates every defaultproperties block from the default objects in the shipped packages
param([string]$GameDir = $env:H7_GAME_DIR, [string]$UdkDir = $env:UDK_DIR)
. "$PSScriptRoot\env.ps1"; $P = Get-H7Paths $GameDir
if (-not $UdkDir) { throw 'Pass -UdkDir or set $env:UDK_DIR to a UDK-2015-02 install folder (needed for 5 stock .uci macro files).' }
if (Test-Path $P.Src) { throw "$($P.Src) already exists - move it away first." }
$from = if (Test-Shipped $P.Cooked) { $P.Cooked } elseif ((Test-Path $P.Backup) -and (Test-Shipped $P.Backup)) { $P.Backup } else { throw 'Shipped script packages not found (CookedPC holds other .u files and there is no verified backup).' }
$tools = "$($P.Repo)\tools"
"extracting ScriptText from $from"
& python -I "$tools\extract_src.py" $from $P.Src
if ($LASTEXITCODE) { throw 'extraction failed' }
& python -I "$tools\finish_src.py" $P.Src "$UdkDir\Development\Src"
if ($LASTEXITCODE) { throw 'finish_src.py failed' }
"generating defaultproperties"
& python -I "$tools\gen_defaults.py" $from $P.Src
if ($LASTEXITCODE) { throw 'gen_defaults.py failed' }
"done: $($P.Src)"
