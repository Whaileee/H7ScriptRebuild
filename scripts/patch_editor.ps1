# Step 3: create Binaries\Win64\MMH7Editor-make.exe (patched copy; the original editor stays untouched).
# -WintabStub: also build and install the stub Wintab32.dll (only if the editor crashes in a tablet driver).
param([string]$GameDir = $env:H7_GAME_DIR, [switch]$WintabStub)
. "$PSScriptRoot\env.ps1"; $P = Get-H7Paths $GameDir
& python -I "$PSScriptRoot\patch_editor.py" $P.Game
if ($LASTEXITCODE) { throw 'patching failed' }
if ($WintabStub) {
    & "$($P.Repo)\wintab_stub\build.ps1"
    Copy-Item "$($P.Repo)\wintab_stub\Wintab32.dll" "$($P.Game)\Binaries\Win64\" -Force; 'Wintab32.dll stub installed'
}
