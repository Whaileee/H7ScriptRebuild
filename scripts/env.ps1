# Shared paths and checks, dot-sourced by the other scripts.
$ErrorActionPreference = 'Stop'

# SHA-256 of the 14 script packages shipped with Heroes VII v2.2.1 (MMH7Game\CookedPC).
$ShippedSha256 = @{
    'AkAudio.u' = '0c84f00545dea30364d88f9a81f360770d7f906203383d767a3425a7a24e6e3d'
    'Core.u' = '8639e94a11e5294f78fe7cbf19a2c4b1c00f78a5bcaea6c674494c1680f5e1c2'
    'Engine.u' = 'a1b723848a5b6f349d6fc433e452ccffb8f7abe45835b36b2b0bd511782770ed'
    'GFxUI.u' = '38a203b296dcd1a7ce47420c44b8416fb7ac4828b3cb9416c93b98f2e9757042'
    'GFxUIEditor.u' = 'e52a6d8faa1ba9afb4b49a2f68dafac21b0de431a147d16813826a74b5af1b42'
    'GameFramework.u' = 'cd8b28c39bf537a9b1eadd3e13f718a2ddce88fe7480e4c48442c5b22147433a'
    'IpDrv.u' = '99f3f3c3674d83eaee12db22171e7706f001260fa5e2c44f762ef3142a4dc0e3'
    'MMH7Engine.u' = '5ca14432356514ba4d8fbb9663905ee3c01409dca3b6f4a6d12af8bbb8d0abd9'
    'MMH7Game.u' = '5c7075e40659271324ec890aabf50e88d7788c27199ff912ebe4d0502833093f'
    'OnlineSubsystemPC.u' = '655f6e29c5467c91eac4f3741767dd7440672549fbb6d370a382f0328b3fd7b2'
    'OnlineSubsystemSteamworks.u' = '628e53aa24f06f780a0d3e3cb947397e791298e1a571feee1b1a2b1c705791a2'
    'OnlineSubsystemUPlay.u' = '3e8c406c70b811b0d657573b286b3203f28b395c0a08e2d2dc5bd430734bfc24'
    'UnrealEd.u' = '34016a69745d09268b194f6c043f5d1a035525c827e31618dd1177b1ecc99230'
    'WinDrv.u' = '5c9fdeefcc3acf9fa5a22991f85a24d9bcf7430540a0850958c6d0b07f590df2'
}

function Get-H7Paths([string]$GameDir) {
    if (-not $GameDir) { throw 'Pass -GameDir or set $env:H7_GAME_DIR to the Heroes VII install folder.' }
    $GameDir = $GameDir.TrimEnd('\')
    if (-not (Test-Path "$GameDir\Binaries\Win64\MMH7Editor-Win64-Shipping.exe")) { throw "Not a Heroes VII folder (no Binaries\Win64\MMH7Editor-Win64-Shipping.exe): $GameDir" }
    $docs = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'My Games\Might & Magic Heroes VII\MMH7Game'
    [pscustomobject]@{
        Game      = $GameDir
        Cooked    = "$GameDir\MMH7Game\CookedPC"
        Src       = "$GameDir\Development\Src"
        Build     = "$GameDir\Development\Build"
        Backup    = "$GameDir\Development\ShippedScripts"   # verified copy of the shipped .u, made by install.ps1
        DocCooked = "$docs\CookedPC"                         # the editor writes `make` output here (INSTALLED mode)
        Ini       = "$docs\Config\MMH7Engine.ini"
        Logs      = "$docs\Logs"
        Editor    = "$GameDir\Binaries\Win64\MMH7Editor-make.exe"
        Repo      = Split-Path $PSScriptRoot
    }
}

function Test-Shipped([string]$Dir) {
    # $true when $Dir holds exactly the 14 shipped script packages
    foreach ($n in $ShippedSha256.Keys) {
        $f = Join-Path $Dir $n
        if (-not (Test-Path $f) -or (Get-FileHash $f -Algorithm SHA256).Hash -ne $ShippedSha256[$n]) { return $false }
    }
    $true
}

function Assert-GameClosed {
    if (Get-Process | Where-Object { $_.Name -match '^MMH7(Game|Editor)' }) { throw 'Close the game and the editor first.' }
}
