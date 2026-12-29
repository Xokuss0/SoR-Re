# 11 — Unity CLI install, license, and first compile

Date: 2026-12-16. Host: CachyOS Linux x86_64, kernel `7.3.8-1-cachyos`, glibc 2.44,
32 GB RAM, display `:0` with Wayland.

## 1. Installed tools and license

- Unity CLI **1.3.0** is installed at `~/.local/bin/unity` with the official installer:
  `curl -fsSL https://unity.com/install.sh | bash`.
- The Unity account was signed in with `unity auth login` (browser flow).
- The free **Unity Personal** license is active with
  `unity license activate --personal --accept-eula`; `unity license status` shows
  `Unity Personal Assigned` and `Asset Store Assigned`.
- Unity Editor **2022.3.60f1** (changeset **5f63fdee6d95**) is installed at
  `~/Unity/Hub/Editor/2022.3.60f1/Editor/Unity` with:
  `unity install 2022.3.60f1 -c 5f63fdee6d95 --accept-eula --yes --set-default`.
  The Editor archive is 4,114,643,992 bytes; the installed tree is 7.1 GB.
- `Editor/Data/PlaybackEngines/LinuxStandaloneSupport` is present. The Linux Editor
  includes Mono Linux build support by default; no extra module is needed for Mono.
- `libxml2-legacy` 2.13.9-2.1 was installed from the CachyOS extra repository with
  `pacman`, because Unity needs `libxml2.so.2` while the system provides `libxml2.so.16`.
- The Unity Hub desktop application is not needed for this workflow.

## 2. Working copy and files

- The original export stays untouched at
  `reconstructed/assetripper_unityproject/ExportedProject` (`12,906 files`; `13,054 entries`
  including directories, no `Library/`). The parent
  `reconstructed/assetripper_unityproject/` has 13,054 files total, including
  `AuxiliaryFiles/`.
- A working copy is at `runtime/unity-project/ExportedProject` (2.2 GB with generated
  files). Unity generated `Library/`, `Temp/`, `.meta` files, and
  `Packages/packages-lock.json` (32 packages) only in this copy.
- The pre-staging compile logs are kept in `logs/unity-first-compile.log` through
  `logs/unity-sixth-compile.log`, and the pre-staging fresh run is
  `logs/unity-fresh-compile.log` (7,435 imports). The final fresh source-only compile is
  `logs/unity-last-compile.log` with report `reports/unity-first-compile.json` and staging
  manifest `reports/unity-staging.json`; trial logs from the staged compile are
  `logs/unity-staged-compile-test.log` and `logs/unity-staged-compile-test2.log`. The later
  repaired-project validation and build/logs are `logs/unity-project-validation.log`,
  `logs/unity-linux-build.log`, and `logs/unity-linux-launch.log` with reports
  `reports/unity-project-validation.json`, `reports/unity-linux-build.json`, and
  `reports/unity-linux-launch.json` (`analysis/13-unity-project-repair-and-player.md`).
- The original game install, the 15 sample files, and the 14 live save files remain
  unchanged (also checked by `scripts/verify.py`).

## 3. Compile attempts

| Run | Exit | Result |
|---|---|---|
| `logs/unity-first-compile.log` | 1 | 102 compiler error lines = 34 distinct errors in 13 files: 24 `CS0507` Mirror override visibility errors in 12 scripts and 10 `CS0534` Rewired demo errors in 1 script. The exported plugin DLLs differ from the original `Managed` DLLs. |
| `logs/unity-second-compile.log` | 1 | 40 distinct file/line/column error locations in 12 files: 31 `CS0571` explicit property-accessor calls (two calls share one line in `PlayerMouseSpriteExample.cs`) and 9 `CS0619` obsolete `CollisionDetectionMode2D.None` uses. |
| `logs/unity-third-compile.log` | 0 | `Tundra build success`; `Library/ScriptAssemblies/Assembly-CSharp.dll` built (8.2 MB). 7,430 asset imports started; 358 WAV files failed to import. |
| `logs/unity-fourth-compile.log` | 139 | Crash at Editor startup in `libXcursor` because the imported default cursor texture was invalid under `-nographics`. |
| `logs/unity-fifth-compile.log` | 139 | Same cursor crash with display variables removed. |
| `logs/unity-sixth-compile.log` | 0 | Clean cache after the cursor fix. 7,435 imports started, 0 import errors, 0 audio errors, 0 `error CS` lines, `Tundra build success` (8.40 s), script compilation 14.11 s, `Exiting batchmode successfully now!`. |

The pre-staging final log also contained 1,536 compiler warnings: 640 `CS0436` duplicate
`GeneratedNetworkCode` warnings, 450 `CS0649`, 146 `CS0618` obsolete-API warnings,
140 `CS0169`, 50 `CS0414`, and smaller counts of other warnings.

The Editor log reports a transient licensing client message
`Code 500 ... No ULF license found,Token not found in cache`, then
`Successfully resolved entitlement details`, a serial assignment with a `UnityPers`
prefix, and `Pro License: NO`. The compile and import complete normally with the
Unity Personal entitlement. The serial value is not copied into this document.

The first staged compile (`logs/unity-staged-compile-test.log`) then failed with 192 `CS8773`
errors in 64 `Assembly-CSharp-firstpass` files because ILSpy source used C# 10 file-scoped
namespaces in Unity's C# 9 compiler. After the deterministic namespace conversion
(`2,348` files; see `analysis/12-unity-offline-staging.md`), the next trial
(`logs/unity-staged-compile-test2.log`) and, after the source-only conversion of the 24 game
assemblies, the final fresh run (`logs/unity-last-compile.log`) exited 0 with 0 script/import
errors, `12,528` imports, and all 27 script assemblies compiled (24 game source assemblies plus
the 3 project assemblies).

## 4. Pre-staging working-copy fixes (historical)

These fixes applied to the earlier AssetRipper-script working copy; the original export was
unchanged. They are superseded by the offline staging flow in
`scripts/stage_unity_project.py` and `analysis/12-unity-offline-staging.md` (the staged
validated source already contains the Mirror/API fixes; native plugins and Character Pack are
now staged).

1. **Mirror override visibility**: 12 `Assets/Scripts/Assembly-CSharp/*.cs` files had
   `public override` on `SerializeSyncVars`/`DeserializeSyncVars`; changed 24 methods to
   `protected override` to match `Mirror.NetworkBehaviour`.
2. **Plugin DLLs**: restored 56 of 57 `Assets/Plugins/*.dll` files from the original
   game's `Managed` directory; the one export-only empty DLL
   (`System.Runtime.CompilerServices.Unsafe.dll`) was left in place in that historical copy.
   Offline staging now removes that AssetRipper dummy DLL and restores the 32 real support
   DLLs byte-for-byte from the original game's `Managed` directory.
3. **Rewired and obsolete API**: 12 scripts fixed: 31 explicit accessor calls in
   6 Rewired scripts (`.get_x()`, `.set_x(v)`, `.add_X(h)`, `.remove_X(h)`) changed to
   property/event syntax, and 9 `CollisionDetectionMode2D.None` values in 6 scripts
   changed to `CollisionDetectionMode2D.Discrete`.
4. **WAV headers**: 358 16-bit PCM WAV files had zero RIFF and data sizes; set the
   RIFF size to file size minus 8 and the data size to file size minus 44. The 61 valid
   IEEE-float WAV files were unchanged.
5. **Default cursor import**: changed `textureCompression` from 2 to 0 in
   `Assets/Texture2D/NormalCursor.png.meta` so Unity imports the default cursor as
   uncompressed RGBA32 and does not crash in `-nographics` startup.

The staged flow keeps repairs 4 and 5, adds the C# 9 namespace conversion and deterministic
native-plugin/helper metas, and replaces the old fix list with: 24 game source assemblies
(4,774 source files, 24 asmdefs, 4,544 namespace conversions, 3 `csc.rsp`, 1 Rewired
compatibility fix, 24 original game DLLs/metas removed, the empty AssetRipper Unsafe.dll dummy
removed, 32 real support DLLs restored from original Managed, 17
MonoScript mappings / 898 rewritten references), 3,018 validated script source files (2,348
namespace conversions), 4 native `.so` plugins with 4 metas, 2 Character Pack marker copies
plus the Editor helper, 358 WAV headers, and the cursor meta.

## 5. What is proven and what is still missing

Proven: the source-only staged AssetRipper Unity project working copy opens in Unity Editor
2022.3.60f1 in batchmode with an active Unity Personal license, compiles all 27 script
assemblies with 0 errors, and imports `12,528` assets with 0 import errors (the earlier staged
trial compiles predate the shared launcher; the final source-only compile and post-staging
repair/validation/build runs use `-batchmode` with the display to avoid UUM-142569 Xcursor
crashes). Zero game DLLs remain in
`Assets/Plugins` (32 real support DLLs restored byte-for-byte from original Managed). The post-compile working-copy re-measurement
matched `reports/unity-staging.json` for all staged inputs.
`Library/ScriptAssemblies/Assembly-CSharp.dll`, `Assembly-CSharp-firstpass.dll`, and
`Assembly-CSharp-Editor.dll` plus all 24 game assembly outputs were produced; the Editor
assembly contains `CharacterPackPostBuild`, and the Linux player deployed 26 source-compiled
assemblies in `Data/Managed`. A historical graphical Editor check (before the final source-only
reset) later opened the then-cached project and real scene `Assets/Scenes/StartScreen.unity` via
Unity CLI `-openfile` without a crash (8.02 s project load, 3.24 s scene open; 0 Console errors and 2 LeanTween warnings; clean
exit 0; `reports/unity-interactive-open.json`).

The gaps listed at the end of the staging pass were closed by
`scripts/complete_unity_project.py` and verified by `scripts/unity_validate_and_build.py`
(`reports/unity-repairs.json`, `reports/unity-project-validation.json`,
`reports/unity-linux-build.json`, `reports/unity-linux-launch.json`,
`analysis/13-unity-project-repair-and-player.md`):

- The 35 dummy shaders were replaced with real shaders; validation reports 35 shader assets
  with 0 errors and 38 material assets with 0 errors.
- The 20 `m_Script: {fileID: 0}` references plus 1 unresolved `XboxLiveServicesSettings`
  component were resolved (all 21 removed with reasons; no `Mirror.NetworkRigidbodyUnreliable2D`
  substitution); validation reports 0 missing scripts and 0 missing references over 4/4 scenes and
  902/902 prefabs.
- The four missing defaults `ClusterInputManager.asset`, `MemorySettings.asset`,
  `PresetManager.asset`, and `VersionControlSettings.asset` were restored (19 defaults / 22
  ProjectSettings files in each fresh reset working copy; the historical graphical Editor open
  created `PackageManagerSettings.asset` in that copy, bringing it to 23 files; it is not a
  2022.3.60f1 default and is absent after the final fresh reset). Existing
  `ProjectSettings.asset` now has explicit Linux/Standalone overrides: Mono scripting backend
  (`scriptingBackend: {Standalone: 0}`) and .NET Standard 2.1 API compatibility
  (`apiCompatibilityLevelPerPlatform: {Standalone: 6}`); the Mono Linux x86_64 player was
  rebuilt with that override and `Succeeded`; the build report records Standalone backend 0 and
  API compatibility 6.
- The Linux player `StreetsOfRogueLinux.x86_64` + `StreetsOfRogueLinux_Data` built with
  `Succeeded`; `CharacterPackPostBuild` ran and copied `CharacterPack.dat` to the player root
  (verified with the StreamingAssets copy). Launch reached MainGame boot markers with
  `Loaded Character Pack DLC (Folder)`, 0 exceptions and 0 missing-library fallback lines;
  GameController disables GOG Galaxy on Linux because no `GalaxyCSharpGlue` native library exists
  there, and AlienFX skips Dell Windows-only LightFX (the original-game copy baseline still logs
  the pre-existing `DllNotFoundException`).
- Remaining limits: prefab/scene anchors are reconstructed; 14 font textures are unreadable and
  0 mesh objects exist in serialized data; interactive scene open is recorded in
  `reports/unity-interactive-open.json`; the built player's off-screen main menu renders with
  OpenGL 4.5 (`reports/unity-linux-main-menu.json`, `logs/unity-linux-main-menu.png`), but Play
  mode, gameplay input, other rendered screens, and audio/UI tests were not run. The built player launch uses `-batchmode -nographics` with
  `DISPLAY`/`WAYLAND_DISPLAY` kept to avoid UUM-156559. The 32 real support DLLs remain original
  package/support assemblies restored byte-for-byte from Managed; only the 24 former game DLLs
  were converted to source, and the empty AssetRipper Unsafe.dll dummy is gone.

The 24 game source assemblies (`Assets/GameAssemblies/`), validated source, native `.so` plugins
(`57,369,192` bytes), Character Pack marker (`390,260` bytes), and offline repairs are staged and
verified; see
`analysis/12-unity-offline-staging.md`, `analysis/13-unity-project-repair-and-player.md`, and
`reports/unity-staging.json`.

## 6. Reproduce the Editor compile

`scripts/unity_first_compile.py` owns the full flow: it recreates the working copy from the
untouched export through `scripts/stage_unity_project.py`'s offline staging, runs Unity Editor
2022.3.60f1 in batchmode, re-measures the staged working copy, and writes
`logs/unity-last-compile.log`, `reports/unity-staging.json`, and
`reports/unity-first-compile.json`. A full fresh source-only compile took 119.4 seconds here;
the script waits up to 600 seconds for the Editor. The earlier second-launch crash on a cached
`Library/` was Unity issue UUM-142569: once `Library/` resolved the imported custom
`NormalCursor.png` default cursor (`defaultCursor` in `ProjectSettings.asset`), Unity
`2022.3.60f1` on Linux segfaulted in `XcursorImageLoadCursor`/`XAddExtension` under
`-batchmode -nographics`. `scripts/complete_unity_project.py` now clears `defaultCursor` to
`{fileID: 0}`, and `scripts/unity_cached_reopen_check.py` proves two consecutive cached
`-batchmode -nographics` launches pass without deleting or recreating `Library/` (inode/device
and survival marker preserved; `reports/unity-cached-reopen.json`,
`logs/unity-cached-reopen-1.log`, `logs/unity-cached-reopen-2.log`,
`logs/unity-cached-reopen-root-cause.log`). Cached validation via
`scripts/unity_validate_and_build.py --no-fresh` also passed with `Library/` kept
(`reports/unity-cached-validation.json`, `logs/unity-cached-validation.log`). The documented
flow still resets for reproducible staging evidence; cached reopening no longer needs a fresh
`Library/`.

```bash
cd ~/SoR-RE
export PATH="$HOME/.local/bin:$PATH"
unity license status
python3 scripts/unity_first_compile.py         # fresh source-only staging + batchmode compile
python3 scripts/complete_unity_project.py      # required after the reset
python3 scripts/unity_validate_and_build.py    # fresh validation + Linux build + launch
python3 scripts/verify.py
```

The historical logs `logs/unity-first-compile.log` through
`logs/unity-sixth-compile.log`, the preserved earlier fresh-run log
`logs/unity-fresh-compile.log`, and the two staged trial logs are kept for audit.
`scripts/verify.py` validates `reports/unity-staging.json`, `reports/unity-first-compile.json`
and its log hash, the compiled assemblies, the staged working copy, the fresh-run logs, and the
untouched original export. `scripts/unity_first_compile.py` has since been aligned with the
shared `scripts/unity_editor_launcher.py` (display batchmode without `-nographics`, temporary
`XDG_CONFIG_HOME` to protect live game prefs, and retried temp-config cleanup); the preserved
earlier compile logs (pre-staging and staged trials) predate that hardening. The final
source-only `logs/unity-last-compile.log` used it. Run `scripts/complete_unity_project.py` after
`scripts/unity_first_compile.py` or any other working-copy reset before validation/build. Cached
`-batchmode -nographics` reopening is verified by
`scripts/unity_cached_reopen_check.py` (`reports/unity-cached-reopen.json`,
`logs/unity-cached-reopen-root-cause.log`); cached validation with `--no-fresh` is recorded in
`reports/unity-cached-validation.json`, and the graphical Editor scene open is recorded in
`reports/unity-interactive-open.json`.
