# Build the stub Wintab32.dll with MinGW-w64 gcc (x86_64). Only needed if the editor crashes inside the system
# Wintab32.dll (a broken pen-tablet driver); copy the result next to MMH7Editor-make.exe.
$ErrorActionPreference = 'Stop'
& gcc -shared -O2 -s -o "$PSScriptRoot\Wintab32.dll" "$PSScriptRoot\wintab32_stub.c"
if ($LASTEXITCODE) { throw 'gcc failed' }
"built $PSScriptRoot\Wintab32.dll"
