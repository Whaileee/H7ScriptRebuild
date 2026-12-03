# H7ScriptRebuild

Tools to recover the scripts of **Might & Magic Heroes VII** (UnrealScript, Unreal Engine 3) and recompile all 14
script packages with the game's official editor. You can then change the game's code (`MMH7Game` and the rest),
build it and run it in the game.

The game has been tested on the rebuilt packages: the menus and maps load, and the game log matches the one from
the shipped packages. The example change in [`examples/rebuilt-menu-tag.ps1`](examples/rebuilt-menu-tag.ps1)
adds `[REBUILT]` to the version number in the main menu.

> This repository contains **no game files and no data taken from them**: no sources, no default values, no
> binaries. Everything the build needs is generated locally from your own copy of Heroes VII, plus five stock macro
> files (`.uci`) copied from your own UDK install.

## Requirements

- Heroes VII **v2.2.1** (Ubisoft Connect build, editor changelist 40632). The editor patcher checks the SHA-256 of
  the `.exe` and refuses any other build.
- Python 3.10+ (`python` on PATH).
- **UDK-2015-02** (the last Unreal Development Kit release, engine version 12791) installed anywhere. Only five of its
  `.uci` macro files are used, checked by SHA-256. Heroes VII uses the same files but does not ship them.
  Epic no longer hosts the installer, `UDKInstall-2015-02.exe`; the Internet Archive has a
  [copy of the original download](http://web.archive.org/web/20160403145412/http://download.udk.com/UDKInstall-2015-02.exe).
- PowerShell 7 (`pwsh`). MinGW-w64 `gcc` is optional and only needed for the stub `Wintab32.dll`.
- Start the game at least once first, so that it creates the user config in `Documents\My Games\Might & Magic Heroes VII`.

## Quick start

All scripts take the game folder from `-GameDir` or from the `H7_GAME_DIR` environment variable, and
`setup_sources.ps1` takes the UDK folder from `-UdkDir` or `UDK_DIR`:

```powershell
$env:H7_GAME_DIR = 'C:\Games\Might and Magic Heroes VII'
$env:UDK_DIR = 'C:\UDK\UDK-2015-02'
```

1. **Sources.** Extracts the original UnrealScript from the game's packages into `Development\Src`, restores the
   `` `include `` lines and macro files, and regenerates all `defaultproperties` from the packages (under a minute):

   ```powershell
   .\scripts\setup_sources.ps1
   ```

2. **Config.** Removes from `MMH7Engine.ini` three `EditPackages` entries for packages the game does not ship
   (`OnlineSubsystemGameCenter`, `SubstanceAir`, `SubstanceAirEd`). A backup is saved as `MMH7Engine.ini.before-h7rebuild`:

   ```powershell
   .\scripts\prepare_config.ps1
   ```

3. **Editor.** Creates a patched copy, `Binaries\Win64\MMH7Editor-make.exe`. The original editor is left untouched:

   ```powershell
   .\scripts\patch_editor.ps1
   ```

   If the editor crashes inside `Wintab32.dll` (a pen-tablet driver), add `-WintabStub`.

4. **Build.** Compiles all 14 packages (`make -full`) into `Development\Build`. Takes a few minutes:

   ```powershell
   .\scripts\build.ps1
   ```

   Expected result: `Success - 0 error(s), 4 warning(s)`. The warnings are two references into `EngineMaterials.upk`,
   which cannot load while the shipped `Engine.u` is hidden during the build (see "Verification").

5. **Install.** Copies the packages into `MMH7Game\CookedPC`. The first run saves a verified copy of the shipped packages in
   `Development\ShippedScripts`:

   ```powershell
   .\scripts\install.ps1 -Cooked
   ```

   With `-Cooked` the packages first get the cooked package flags and LZO compression (see "Cooked form" below).
   Without it, the game loads the plain compiled packages, which also works.

6. Start the game as usual through Ubisoft Connect.

7. **Back to the original:**

   ```powershell
   .\scripts\restore.ps1
   ```

## Making your own changes

Edit files in `Development\Src\<Package>\Classes\*.uc`, then run `build.ps1` and `install.ps1`. To try the main-menu example:

```powershell
.\examples\rebuilt-menu-tag.ps1
```

After building and installing, the main menu shows `[REBUILT]` next to the version number.

## How it works

### "Decompiling": the original sources are inside the packages

A decompiler (e.g. UE Explorer) produces code that does not compile: `@NULL` garbage, lost structs, wrong types.
The cooked Heroes VII packages `CookedPC\*.u`, however, still contain the **original UnrealScript source** of all
3266 classes as `ScriptText` (`TextBuffer`) objects. `tools/extract_src.py` pulls it out without any decompiling.

The extraction is clean: 3266 of 3266 classes, none without source. The text is exactly what the developers wrote,
comments and formatting included. It lacks three things, and in each case the line numbers are kept, so compiler
messages point to the right lines:

- **`defaultproperties` blocks:** regenerated from the packages (see the next section).
- **`` `include`` lines:** replaced by blank lines. They are put back in the same places. The exception is
  `Texture.uc`, whose `PixelFormatEnum.uci` content is already inlined.
- **`cpptext`:** each line is replaced by `// (cpptext)`. It is not needed to compile scripts; the native side lives
  in the game's exe, and the compiler checks that the class layouts match it.

The packages carry no `.uci` macro files. `tools/finish_src.py` restores them:

- `Core`, `Engine`, `GameFramework` and `OnlineSubsystemSteamworks` use stock UDK-2015-02 files, unchanged in
  Heroes VII. They are copied from your UDK install and checked by SHA-256.
- `MMH7Game\Globals.uci` is written from scratch:
  - the H7 log macros (`LOG_AI`, `gamelog`, `log_gui`, ...) expand to nothing, as the shipped bytecode shows;
  - `` `Localize(section,key,package) `` calls `class'H7Loca'.static.LocalizeSave(key, section)`.

No other line of the extracted code is changed.

### `defaultproperties`: regenerated from the default objects

The default values are still in the packages, only not as text. Each class has a default object (`Default__X`) whose
properties are saved as differences from the parent class, and each component or other subobject it defines is saved
as a template (`Default__X.Mesh_0`, ...) with its differences from its archetype. `tools/gen_defaults.py` decodes both
with the property, struct and enum definitions from the packages themselves (`tools/h7types.py`) and writes them back
as a `defaultproperties` block:

- templates become `Begin Object Class=... Name=...` blocks, or `Begin Object Name=...` when they override a template
  inherited from the parent class. Nested templates are written inside their owner's block;
- arrays are written whole, after `.Empty`, because that is how they are saved;
- references to the class's own templates use the bare template name, all others the full path;
- template names are kept exactly, including the `_0` in `Mesh_0`, `ParticleSystem_0`, ...: cooked maps import
  templates by exact name.

The blocks hold exactly what the shipped packages hold, so the compiled default objects match them (see
"Verification"). The comments and formatting of the developers' original `defaultproperties` are not recoverable.

### Editor: `-H7NOEDITOR` and 4 patches

The official `MMH7Editor-Win64-Shipping.exe` runs commandlets (`make`, `cookpackages`, ...) only with the hidden
`-H7NOEDITOR` switch. Even then, `make` refuses to compile because it insists on loading the existing script packages
first. `scripts/patch_editor.py` changes 4 places in a **copy** of the file, `MMH7Editor-make.exe`:

| File offset | Bytes | Effect |
|---|---|---|
| `0x0117ad48` | `74` → `eb` | a missing shipped script package is no longer fatal |
| `0x0117adca` | `75 06` → `66 90` | does not force-load the shipped packages before compiling |
| `0x0117ae44` | `0f 85 3e 12 00 00` → 6-byte NOP | skips "Could not load existing package file" |
| `0x001e8424` | `4c 8b c7 48 8d` → `e9 48 02 00 00` | jumps over the async preload of a package that no longer exists |

The script checks the SHA-256 before and after patching.

### Building: `build.ps1`

`make` has to compile everything from scratch, so `build.ps1` renames `CookedPC\*.u` to `*.hidden_for_make` while it
runs. In INSTALLED mode the editor writes its output to `Documents\...\MMH7Game\CookedPC`, and the game can load
packages from there as well. The script therefore moves the output to `Development\Build`, restores the originals and
checks their hashes. It does this in a `finally` block, so it also happens after an error.

> **Do not pipe `build.ps1` into `Select-Object -First`.** Stopping the pipeline skips the `finally` block and leaves
> the game's packages renamed. If that happens, rename the `*.hidden_for_make` files back by hand and delete the `.u`
> files from `Documents\...\CookedPC`.

### Cooked form: `tools/cook.py`

The official cooker cannot be used:

- `cookpackages` skips script packages;
- the editor looks for packages **only** in `CookedPC` and `Documents\...\CookedPC`, ignoring `ScriptPaths` and `Paths` in the ini;
- `cookpackages -full` starts by **deleting all of `CookedPC`** (13 GB of game content).

**Never run `cookpackages -full` on the game folder.**

`tools/cook.py` (used by `install.ps1 -Cooked`) gives the compiled packages the same form as the shipped ones:

- **package flags and `CookedContentVersion`:** copied from the shipped package of the same name, **except
  `PKG_Cooked`**. With `PKG_Cooked` set, the engine reads `immutablewhencooked` structs (31 types, e.g. `AimComponent`,
  `PolyReference`) as raw binary. `make`, however, writes them as tagged properties, so the game crashes at startup with
  `Bad name index`. Setting the flag would require re-serializing those values, which only a real cooker does.
  `OnlineSubsystemPC` and `OnlineSubsystemSteamworks` stay uncompressed, as shipped;
- **LZO compression:** `tools/lzo.py` is a pure-Python LZO1X compressor with a round-trip self-test (`python -I tools\lzo.py`).
  It produces the shipped layout:
  - the summary stays uncompressed;
  - the body is split at export boundaries into chunks of up to 1 MiB, with the header tables as the first chunk;
  - each chunk has a `7HMM`-tagged header and LZO1X blocks of 128 KiB.

  `MMH7Game.u` shrinks from 22 MB to 6.5 MB (shipped: 6.3 MB).

This is not a full cooker: object data stays byte-for-byte identical, and editor-only data is not stripped. After
writing each package, `cook.py` reads it back and checks that it unpacks to the exact original bytes.

## Verification

`tools/cdofix.py` and `tools/cmp_subobjects.py` compare rebuilt packages with the shipped ones as typed values:

- `cdofix.py` compares class default objects (`Default__X`);
- `cmp_subobjects.py` compares every component template (`Default__X:Mesh_0`, ...).

They decode values using the property, struct and enum definitions from the packages themselves (`tools/h7types.py`).
They skip `config`, `globalconfig` and `deprecated` properties, and `CollisionType` and `BlockRigidBody`, which the engine derives itself.

```powershell
$g = $env:H7_GAME_DIR; $pk = 'AkAudio,Core,Engine,GFxUI,GFxUIEditor,GameFramework,IpDrv,MMH7Engine,MMH7Game,OnlineSubsystemPC,OnlineSubsystemSteamworks,OnlineSubsystemUPlay,UnrealEd,WinDrv'
python -I tools\cdofix.py "$g\Development\ShippedScripts" "$g\Development\Build" "$g\Development\Src" $pk
python -I tools\cmp_subobjects.py "$g\Development\ShippedScripts" "$g\Development\Build" "$g\Development\Src" $pk
```

The first argument is a folder with the shipped packages: `CookedPC` before installing, `ShippedScripts` after. Use
`BuildCooked` instead of `Build` to check the cooked form.

Expected result:

- **component templates:** 0 differences and 0 missing templates;
- **class default objects:** 4 differences, all in `Engine`:
  - `ApexDestructibleAsset.DestructibleParameters` and `CoverLink.Slots`: features H7 does not use;
  - `FogVolumeDensityComponent.DefaultFogVolumeMaterial` and `MaterialExpressionTextureSampleParameterNormal.Texture`:
    references into `EngineMaterials.upk`, which cannot load while `Engine.u` is hidden during `make`.

## Layout

```
scripts/      setup_sources, prepare_config, patch_editor(.py), build, install, restore, h7make (commandlet runner), env
tools/        upk (package reader), extract_src, finish_src, gen_defaults, h7types (typed decoder),
              cdofix and cmp_subobjects (verification), lzo and cook (cooked form)
examples/     rebuilt-menu-tag.ps1: a visible example change
wintab_stub/  stub Wintab32.dll ("no tablet") and build.ps1
```

## Limitations

- Tested in game: main menu, CouncilHub and a skirmish map, with the plain and the cooked form (`install.ps1 -Cooked`).
  The campaign, combat, saving/loading and multiplayer are not tested.
- Multiplayer against someone with the shipped packages may not work: replication data from cooking was not checked.
- The tools support only the v868 / licensee 4 format (Heroes VII 2.2.1).
