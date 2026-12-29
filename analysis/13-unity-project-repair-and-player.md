# 13 — Unity project repair, full validation, and Linux player launch

Date: 2026-12-17. Scope: close the offline-staging gaps in the working copy
(`runtime/unity-project/ExportedProject`), run a fresh Unity `2022.3.60f1` validation over every
scene and prefab, build a Linux standalone player, prove it reaches the first scene/main-menu
boot markers, and verify that all original inputs remain unchanged. No commit, push, PR, or merge
was made.

## 1. Repairs (working copy only)

`scripts/complete_unity_project.py` repairs the staged working copy in place and writes
`reports/unity-repairs.json` (status `passed`). It is idempotent and does not reset staging.
The fresh source-only staging manifest is `reports/unity-staging.json`, which records the
pre-repair staging state; `analysis/12-unity-offline-staging.md` describes staging and repairs.

### 1.1 ProjectSettings

- Unity `2022.3.60f1` fresh-project defaults are 19 files. The four defaults absent from the
  AssetRipper export were restored with fresh-2022.3.60f1 content: `ClusterInputManager.asset`,
  `MemorySettings.asset`, `PresetManager.asset`, and `VersionControlSettings.asset`.
- A fresh reset working copy has 22 `ProjectSettings` files: the 19 defaults plus
  `DelayedCallManager.asset`, `RuntimeInitializeOnLoadManager.asset`, and
  `StreamingManager.asset`.
- `PackageManagerSettings.asset` is not a default file in a fresh `2022.3.60f1` project. The
  historical graphical Editor open created it in that working copy (23 files: 19 defaults + 4
  extras). The final fresh source-only staging reset again has 22 `ProjectSettings` files;
  `complete_unity_project.py` reports 22 files and the fresh validation/build succeeded without
  `PackageManagerSettings.asset`. The earlier staging note that listed it among four absent
  defaults was corrected. `scripts/complete_unity_project.py` sets explicit Linux/Standalone
  overrides in `ProjectSettings.asset`: Mono scripting backend
  (`scriptingBackend: {Standalone: 0}`) and .NET Standard 2.1 API compatibility
  (`apiCompatibilityLevelPerPlatform: {Standalone: 6}`); global `apiCompatibilityLevel` stays 3.
  `.NET Standard 2.1` matches the shipped game assemblies (they reference `netstandard`, not
  `mscorlib`) and Unity's template default value 6; the probe showed Unity serializes the
  Standalone override as a block mapping. Unity validation reads back Standalone backend 0 and
  API compatibility 6. The fresh (147.06 s) and cached (24.61 s) validation runs, fresh build
  (198.4 s, build report records Standalone backend 0 and API compatibility 6), launch, and cached
  reopen check were rerun with this override.

### 1.2 Shaders

All 35 exported `.shader` files were AssetRipper dummy stubs (`//DummyShaderTextExporter`) at
staging time. They are now real shader sources:

- 24 legacy Light2D shaders rebuilt from the MIT-licensed `SSS135/Light2D` source;
- 4 tk2d shaders (`tk2d/BlendVertexColor`, `tk2d/LitBlendVertexColor`, `tk2d/BlendAdditiveVertexColor`,
  `tk2d/Depth Mask`);
- 6 SFSoftShadows functional replacements;
- 1 custom `Light2D/Unilt Transparent Dual Color` shader.

`Assets/Resources/shaders/LightBase.cginc` also received a `PATH_TRACKING_SAMPLES` guard around
`light2_fixed_frag`, fixing the build-time shader error
`Shader error in 'Light2D/Light Auto Points': undeclared identifier 'PATH_TRACKING_SAMPLES'`.
`reports/unity-repairs.json` records the pre-import template mapping, bytes, and SHA-256 of all 35
shader files and the include. On the fresh Unity import, the Editor auto-upgraded 13 legacy shader
files and `LightBase.cginc` (adding `// Upgrade NOTE` headers and replacing obsolete
`UNITY_MATRIX_MVP` / `_Object2World` tokens with `UnityObjectToClipPos` / `unity_ObjectToWorld`);
that is Unity's normal import upgrade, not a repair error. Validation reports 35 shader assets
and 38 material assets with 0 errors; `scripts/verify.py` checks the repair hashes against the
templates and verifies that the live shaders are real, non-dummy shader sources.

### 1.3 Missing scripts

At staging time the working copy had 20 `m_Script: {fileID: 0}` references in 7 prefab/scene
files, plus one component in `XboxLiveServices.prefab` that referenced an unresolved
`XboxLiveServicesSettings` MonoScript GUID (21 broken components in total).

- **21 removed with per-item reasons**: the seven `MainGame.unity` scene components
  (`PlayerMarker`, `PlayerMarker2`, `PlayerMarker3`, `PlayerMarker4`, `PlayerMarker5`,
  `StartingChunk`, `EndingChunk`) had no serialized fields and no matching runtime class exists
  in the 26 assemblies; the original-game baseline logs the same missing-script warnings.
  They are removed instead of being mapped to an unrelated `Mirror.NetworkRigidbodyUnreliable2D`
  component. The other 14 broken components are 13 orphaned `fileID: 0` components across six
  prefabs (`LevelEditorTileFull.prefab` 8: Floor, Floor2, Floor3, Wall, PatrolPoint, Light,
  Object, Agent; `LevelEditorTile.prefab` 1; `LevelEditorTileAgentObject.prefab` 1;
  `LevelEditorTileFloorBottom.prefab` 1; `XboxLiveServices.prefab` 1; `Resources/Lights.prefab` 1)
  plus the unresolved `XboxLiveServicesSettings` component. Every removal reason is recorded in
  `reports/unity-repairs.json`.

After the repair: 0 missing scripts, 0 `m_Script: {fileID: 0}` references, and 0 unresolved GUID
references remain in the working copy.

### Cached reopen fix (UUM-142569)

A second `-batchmode -nographics` Editor start on the cached working copy segfaulted during
Editor startup. A GDB backtrace on the cached `Library/` showed `SIGSEGV` in `XAddExtension`
through `XcursorImageLoadCursor` from `Cursors::GenerateCursor` and
`PlayerSettings::InitDefaultCursors` after `Forcing GfxDevice: Null`. This is Unity issue
UUM-142569. The preserved pre-fix stack is `logs/unity-cached-reopen-root-cause.log`. A fresh
project copy without `Library/` does not resolve the imported
`NormalCursor.png` texture before its first import finishes; once `Library/` exists, the cached
project resolves the custom default cursor and Unity `2022.3.60f1` on Linux calls Xcursor with no
X display under `-nographics`.

`scripts/complete_unity_project.py` now clears the `defaultCursor` line in
`ProjectSettings/ProjectSettings.asset` from `{fileID: 2800000, guid:
40a7816c77e6d6b49b8efd741402184e, type: 3}` to `{fileID: 0}` and records the change under
`default_cursor` in `reports/unity-repairs.json`. The `NormalCursor.png` asset and meta stay in
the project; `GameController` calls `MouseCursorSet.SetupCursors()` to set the game's runtime
cursors from `GameResources.mouseCursors` in the MainGame scene.

`scripts/unity_cached_reopen_check.py` runs two consecutive plain `-batchmode -nographics`
launches on the existing `Library/` without deleting it (re-run against the final source-only
working copy after the fresh build). It uses the shared isolated Editor
launcher (`scripts/unity_editor_launcher.py`) and proves the same Library survived by preserving
its directory inode/device and an in-Library survival marker unchanged through both launches
(the marker is removed after the check). Both launched with `Forcing GfxDevice: Null` and
`NullGfxDevice`, reported `Tundra build success` and `Exiting batchmode successfully now!`, had 0
script/import errors and no crash or `XcursorImageLoadCursor` markers, and left the `Library/`
present. Evidence: `reports/unity-cached-reopen.json`, `logs/unity-cached-reopen-1.log`,
`logs/unity-cached-reopen-2.log`, `logs/unity-cached-reopen-root-cause.log`.

The cached validation workflow was also exercised with the real runner on the repaired source-only
working copy (existing `Library/` after fresh validation):
`python3 scripts/unity_validate_and_build.py --no-fresh --skip-build --skip-launch
--validation-report reports/unity-cached-validation.json --validation-log
logs/unity-cached-validation.log`. It kept the existing `Library/` (`fresh_import=false`,
`library_removed_before_validation=false`), exited 0 in 24.61 s, loaded 4/4 scenes and 902/902
prefabs with 0 missing scripts/references/shader errors and 39 explained logs; evidence is
`reports/unity-cached-validation.json` and `logs/unity-cached-validation.log`. The working copy
can now be reopened with the cached `Library/` in both display batchmode and `-nographics`
batchmode; fresh validation/build stays the default for reproducible full evidence.

### Interactive Editor GUI scene-open check (archived historical evidence)

This check ran before the final source-only reset and was not rerun on the final source-only
project. The graphical Unity Editor was launched through Unity CLI `-openfile` pointing at the real
scene `runtime/unity-project/ExportedProject/Assets/Scenes/StartScreen.unity` (not the default
`Untitled` scene) on an off-screen gamescope XWayland display (`DISPLAY=:1`, `1280 x 800 @
60 Hz`) with a temporary `XDG_CONFIG_HOME` (`/tmp/sor-unity-gui-config`, seeded only with the
Unity license symlink). This keeps the graphical Editor and its window off the physical desktop
while preserving the real Editor UI, OpenGL context, Console, and screenshot. The Editor log
records `Batch mode: NO`, `Desktop is 1280 x 800 @ 60 Hz`, `Creating OpenGL 4.5 graphics device`,
`Opening project via file: .../StartScreen.unity`, `Opening scene 'Assets/Scenes/StartScreen.unity'`,
`Loaded scene 'Assets/Scenes/StartScreen.unity'`, resolved entitlement details, `Loading mode
Default (0)`, project load 8.016 s, and scene opening 3.239 s. The window title was
`Unity - ExportedProject - StartScreen - Windows, Mac, Linux - Unity 2022.3.60f1 <OpenGL 4.5>`.
The log has no `SIGSEGV`, `XAddExtension`, `XcursorImageLoadCursor`, script error, import error,
or shader error. The scene screenshot shows the `StartScreen` hierarchy (EventSystem, Main
Camera, StartScreen, AudioHandler, ChunkLoad, GameResources, Canvas) and the Console with 0
errors and 2 pre-existing deprecation warnings (`OnLevelWasLoaded was found on LeanTween`); a
dedicated Console screenshot records the same counts. The Editor exited cleanly with code 0
through File > Exit. The launch isolated `XDG_CONFIG_HOME` so live `prefs` stayed unchanged at
`ef03a42bf8466b9d4b5a4caa77c11ac2b26ede86fe8b21aa2d98b1740337fddc`. It reused the existing cached
`Library/` and created `ProjectSettings/PackageManagerSettings.asset`. Evidence:
`reports/unity-interactive-open.json`,
`logs/unity-interactive-open.log`, `logs/unity-interactive-open.png`,
`logs/unity-interactive-open-console.png`; the temporary config tree was removed after the check.

## 2. Fresh Unity validation

`scripts/unity_validate_and_build.py` runs `UnityProjectValidation.Run` from
`Assets/Editor/UnityProjectValidation.cs` with a fresh `Library/` (removed first) in Unity Editor
`2022.3.60f1` (`5f63fdee6d95`) batchmode. The Editor run uses `-batchmode` without `-nographics`
with the host display available: Unity issue UUM-142569 makes Linux `2022.3.60f1` crash in
`XcursorImageLoadCursor` during default-cursor initialization when a custom default cursor is
imported under `-nographics`. No Editor window was opened.

Final fresh run: exit `0` in 147.06 s, 0 script errors, 0 import errors, 0 shader errors,
5,652 warnings, Tundra build success, clean batchmode exit. The report records per-scene and
per-prefab entries plus totals:

| Check | Result |
|---|---:|
| Scenes loaded | 4 / 4 (0 failed) |
| Prefabs loaded | 902 / 902 (0 failed) |
| GameObjects in loaded assets | 33,442 |
| Missing scripts (loaded objects) | 0 |
| `m_Script: {fileID: 0}` references | 0 |
| Missing asset GUID references | 0 |
| Missing local fileID references | 0 |
| Missing external YAML references | 0 |
| Shader errors on loaded objects | 0 |
| Material assets with errors | 0 / 38 |
| Shader assets with errors | 0 / 35 |
| Unassigned material slots (`{fileID: 0}` in YAML) | 8,487 (informational) |
| Captured Editor log errors while opening assets | 39 |
| Captured errors explained by legacy edit-mode script side effects | 39 (0 unexplained) |

The 8,487 unassigned material slots are Renderer slots that the original YAML already stored as
`{fileID: 0}`; they are not broken GUID references, and no loaded renderer has a null material
object or a missing/error shader. The 39 captured log entries are the known legacy edit-mode side
effects of the shipped game scripts: 35 `tk2dSprite.OnDestroy` calls to `Destroy` and 4 BWF
manager `OnEnable` calls to `DontDestroyOnLoad` (`Destroy may not be called from edit mode`).
Every scene and prefab entry in the report has zero missing scripts, zero missing references, and
zero shader errors; there are no unexplained non-zero items.

Evidence: `reports/unity-project-validation.json`, `logs/unity-project-validation.log`,
`reports/unity-repairs.json`.

## 3. Linux standalone player build

`LinuxStandaloneSupport` is installed (variations `linux64_player_nondevelopment_mono`,
`linux64_player_development_mono`, `mono`; no module missing). `UnityBuildLinux.Build` builds the
four enabled scenes to `runtime/unity-project/linux-build/StreetsOfRogueLinux.x86_64` in a fresh
Editor run (`Library/` removed first, `-batchmode` without `-nographics`).

- `StreetsOfRogueLinux.x86_64`: 14,720-byte ELF launcher.
- `StreetsOfRogueLinux_Data/` plus the root Character Pack copy: build-time tree 200 files /
  311,340,936 bytes (Unity summary `totalSize` 310,950,676 bytes); Unity names the data
  directory from the executable by replacing `.x86_64` with `_Data`. The player creates an 8-byte
  `unity.lock` in the build directory on launch, so the post-launch tree is 201 files /
  311,340,944 bytes; verification accepts that runtime lock file separately.
- `Data/Managed`: all 145 original DLL names are present; 26 are source-compiled (24 game source
  assemblies staged from `Assets/GameAssemblies/` plus `Assembly-CSharp.dll` and
  `Assembly-CSharp-firstpass.dll`), including `Mirror.dll` (hashes recorded in
  `reports/unity-linux-build.json`), and the other 119 engine/support DLLs are byte-identical to
  the original game's Managed directory; no dummy DLL remains.
- `Data/Plugins`: all 4 deployed native Linux plugins match the staged bytes/SHA-256
  (`libEOSSDK-Linux-Shipping.so`, `libRakNet.so`, `libsteam_api.so`,
  `libEOSSDK-LinuxArm64-Shipping.so`); `Assets/Plugins` had 0 game DLLs and 32 real support
  DLLs when the build started (all byte-identical to original Managed), and the empty AssetRipper
  `System.Runtime.CompilerServices.Unsafe.dll` dummy was removed.
- `Character Pack/CharacterPack.dat`: post-build copy at the player root (`390,260` bytes,
  SHA-256 `02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec`), plus the
  `Data/StreamingAssets/Character Pack/CharacterPack.dat` copy.

`Assets/Editor/CharacterPackPostBuild.cs` (`IPostprocessBuildWithReport`) was updated after
staging: inside the callback Unity 2022.3 batchmode still reports
`report.summary.result == BuildResult.Unknown` (it becomes `Succeeded` only after `BuildPlayer`
returns), so the helper now skips only `Failed`/`Cancelled` and copies the marker to the player
root. The build log records `[CharacterPackPostBuild] copied` and the root copy hash matches the
original 390,260-byte file.

Final fresh build: exit `0` in 198.4 s, result `Succeeded`; build report records Standalone
backend 0 (`Mono2x`) and API compatibility 6 (`.NET Standard 2.1`). Build log has 0 script errors,
0 import errors, and 0 shader errors (2,840 BuildSummary warnings; 39 BuildSummary total errors).
The editor `BuildSummary.totalErrors` count is 39, exactly matching the 35 `Destroy` + 4
`DontDestroyOnLoad` legacy edit-mode side-effect entries in the build log; unexplained build
errors are 0. `reports/unity-linux-build.json` records the classification, output hashes, and
tree statistics. Evidence: `reports/unity-linux-build.json`, `logs/unity-linux-build.log`.

## 4. Linux player launch

`scripts/unity_validate_and_build.py` launches the built player from the build directory with
`-batchmode -nographics -logFile logs/unity-linux-launch.log` and an isolated temporary `HOME`
plus `XDG_{CONFIG,DATA,CACHE,STATE}_HOME` paths (`DISPLAY`/`WAYLAND_DISPLAY` are kept for Unity
backend selection; UUM-156559 can crash the player backend when no display variables exist). The
temporary home is deleted after the run; the live save directory is not touched. Settings files
(`TechSettings.dat`, `prefs`, `CloudData/GameSettings.dat`) were created only inside that
temporary home.

Final launch (`reports/unity-linux-launch.json`): elapsed 6.82 s, markers at 2.5 s,
0 exceptions (including 0 Galaxy `DllNotFoundException` lines), 0 crash markers.

Launch results:

- First scene `Assets/Scenes/MainGame.unity` loaded (`------- LOADED SCENE -------`); boot markers
  appeared at about 2.75 s: `v99i`, `Instantiate GameResources`, `Instantiate ChunkLoadBasic`,
  `Instantiate ChunkLoad`, `Instantiate AudioHandler`, `LOADTECHSETTINGS2`/`LOADSETTINGS2`,
  `Window Gain Focus`. This headless launch records boot markers only; the separate off-screen
  rendered main-menu check is in the subsection below.
- The launched player preloaded all three x86_64 native plugins
  (`libEOSSDK-Linux-Shipping.so`, `libRakNet.so`, `libsteam_api.so`); the deployed ARM64 EOS
  library was correctly not preloaded on x86_64.
- Character Pack DLC loaded from the folder beside the executable:
  `Loaded Character Pack DLC (Folder)`.
- The process stayed alive for the 4 s settle window, then the runner sent `SIGTERM`; exit code 0.
  No crash markers and 0 non-Galaxy exceptions were recorded.
- The shipped Linux build has no `GalaxyCSharpGlue` native library (only the four native `.so`
  plugins) while the `GameController` scene sets `usingGalaxy=1`, so the original code throws
  `DllNotFoundException: GalaxyCSharpGlue` every frame. GOG does not provide its Galaxy SDK for
  Linux, so the rebuilt source disables Galaxy on `RuntimePlatform.LinuxPlayer` in
  `GameController` and skips Dell Windows-only LightFX in `AlienFX`; no dummy native library is
  created. The original-game validation copy launched the same way logs `Using Galaxy`,
  `Loaded Character Pack DLC (Folder)`, the scene-loaded marker, and 3,742 of the same exceptions
  in 6 s (`logs/original-player-vanilla-baseline.log`). The final player log records 0 exceptions,
  0 missing-library fallback lines, and no Galaxy/LightFX attempts; the launch report keeps the
  baseline classification for the original copy and treats any exception in this build as fatal
  for the check.
- With Galaxy disabled, the first-run menu opens earlier; under `-nographics` Unity returns an
  empty `Screen.resolutions` array. `MenuGUI.OpenFirstGraphicsSelect` and
  `OpenSettingsGraphics` now use one fallback entry (current screen dimensions if positive,
  otherwise 1024x768) when `Screen.resolutions` is empty, and `OpenFirstGraphicsSelect` uses
  `resolutions.Length - 1`. This changes nothing on a normal display and removes the
  headless-only `IndexOutOfRangeException`.
- Under `-nographics`, the NullGfxDevice logs `ERROR: Shader ... shader is not supported on this
  GPU` for every shader, including the rebuilt ones. This is expected without a graphics device
  and is not a shader compile error; the Editor validation with the display reports 0 shader
  errors and 0 material errors. These lines are counted as benign in the launch analysis.

The fresh isolated HOME has no `GameUnlocks.dat` yet, so `Unlocks.LoadUnlockData` logs
`Failed to Load GameUnlocks (File Not Found), Trying Backup`, loads the default unlocks, and
creates the file; the launch analyzer classifies that first-run message as benign.

Evidence: `reports/unity-linux-launch.json`, `logs/unity-linux-launch.log`,
`logs/original-player-vanilla-baseline.log`.

### Rendered main-menu probe

`scripts/unity_main_menu_probe.py` launches the built player in `gamescope --backend headless`
at 1280x800 with an isolated temporary HOME seeded from the workspace sample files
`samples/saves/prefs`, `TechSettings.dat`, `CloudData/GameSettings.dat`, and
`CloudData/GameUnlocks.dat` (no `SavedGame.dat` copy and no live save-directory access). A fresh
profile intentionally opens `FirstGraphicsSelect` first, so seeding the existing-profile sample
settings/unlocks makes the player boot directly into the main menu. The probe finds the
`Streets of Rogue` X11 window on gamescope's Xwayland display, captures it with Python-Xlib and
Pillow once two consecutive 0.5 s frames are identical and have at least 800 unique colors, saves
`logs/unity-linux-main-menu.png`, and stops the offscreen process group with `SIGKILL` (SIGTERM
produced a post-shutdown NVIDIA GL teardown SIGSEGV in probe logs).

Final probe (`reports/unity-linux-main-menu.json`): passed in 11.11 s; boot markers at 5.01 s;
`OpenGL 4.5` device; first main-menu frame at 9.86 s; stable 1280x800 screenshot 56,979 bytes,
SHA-256 `edcf4ff27b6c5270aabc7b248276acc74ad2226b457615ce3000cf04527db344`, 1,399 unique colors,
273,062 nonblack pixels. The inspected screenshot shows the Streets of Rogue title/logo, Resume
Save, Start Game, Settings, Credits, Give Feedback and Quit buttons, website/social buttons, and
`v99i`. The same log records `LOADSETTINGS2: True`, `LOADTECHSETTINGS2: True`, preloading
`libEOSSDK-Linux-Shipping.so`, `libRakNet.so`, and `libsteam_api.so`, and
`Loaded Character Pack DLC (Folder)`, with 0 crash markers. The temporary HOME was removed after
the run and workspace sample hashes were unchanged.

Evidence: `reports/unity-linux-main-menu.json`, `logs/unity-linux-main-menu.png`,
`logs/unity-linux-main-menu.log`, `logs/unity-linux-main-menu-gamescope.log`,
`scripts/unity_main_menu_probe.py`.

## 5. Verification and unchanged inputs

`scripts/verify.py` now has 26 checks. The source-only staging/first-compile reports are
audited while live comparison allows the 21 removed missing-script components and the updated
post-build helper; the first compile's
`Library/ScriptAssemblies` files are no longer required to match because fresh
validation/build runs replaced them. Staging and verify check all 24 game source assemblies
(4,774 files, 24 asmdefs, 3 `csc.rsp`, 1 Rewired compatibility fix, 4,544 game-source namespace
conversions plus 2,348 script-source conversions), all 21 broken missing-script components
removed with reasons, 0 game DLLs left in
`Assets/Plugins`, 32 unchanged support DLLs/metas restored from original Managed, all 17 MonoScript mappings/898 rewritten
references, and the built player's 26 source-compiled assemblies plus 4 deployed native
plugins. The Unity checks cover `unity_repairs` (live
ProjectSettings/defaultCursor/shaders/missing-script/Editor-script verification),
`unity_project_validation` (per-scene/prefab counts, logs, totals, original export),
`unity_player_build_launch` (build output hashes, Character Pack copies, launch log/markers,
rendered main-menu report/screenshot/log/seed/isolation, 0-exception launch log vs. baseline log,
isolated-home evidence), and `unity_cached_reopen` (two
cached `-batchmode -nographics` launches on the final source-only working copy, with Library
inode/device and survival-marker preservation, no crash markers, the preserved pre-fix GDB
stack, and cached validation via `--no-fresh`) and `unity_interactive_open` (archived historical
Unity CLI `-openfile` graphical Editor scene open from before the source-only reset: log,
scene/Console screenshots, Console warnings, clean exit, isolated prefs, and
`PackageManagerSettings.asset` creation). `reports_integrity` requires the new reports, and docs
consistency requires this document plus the updated report references.

Final verification: `python3 scripts/verify.py` reports 26/26 checks passed. The original game
install (239 files), 15 sample files, and 14 live save files match their before-manifests; the
original AssetRipper export remains 12,906 files / 13,054 entries with tree digest
`318b6553939e969122151f270c6939b4df30874d89da0ba90f2c62ca53beff2e`. All repairs, validation,
build, and launch work happened in the working copy or temporary directories.

Isolation note: the project's `companyName` and `productName` are both `Streets of Rogue`, so a
Unity Editor run with the real `XDG_CONFIG_HOME` writes Editor prefs into the live game prefs
path. An earlier Editor build added `UnityGraphicsQuality` to live `prefs`; that file was restored
byte-for-byte from the hash-verified sample copy (`ef03a42bf8466b9d4b5a4caa77c11ac2b26ede86fe8b21aa2d98b1740337fddc`).
`scripts/unity_validate_and_build.py`, `scripts/unity_first_compile.py`, and
`scripts/unity_cached_reopen_check.py` share `scripts/unity_editor_launcher.py`, which sets a
temporary `XDG_CONFIG_HOME` for Unity Editor runs (with only `~/.config/unity3d/Unity` symlinked
for licensing) and removes the temporary config tree with settle/recheck retries until no helper
recreation remains; their reports record `xdg_config_isolated` and `xdg_config_cleanup_ok`.
Validation/build use `-batchmode` with the
display; the cached reopen check uses `-batchmode -nographics` and passes because the
defaultCursor fix removes the UUM-142569 crash. The interactive GUI check used the same
temporary `XDG_CONFIG_HOME` pattern manually and removed its config tree after exit. The final
logs were produced with this isolation, no temporary config directories were left, and live
`prefs` stayed unchanged. Earlier compile logs (pre-staging and staged trials) predate this
launcher hardening; the final source-only `logs/unity-last-compile.log` used the shared isolated launcher
(`xdg_config_isolated=true`, `xdg_config_cleanup_ok=true` in `reports/unity-first-compile.json`).

## 6. Remaining limits

- A historical interactive graphical Editor check (run before the final source-only reset) opened
  the real `Assets/Scenes/StartScreen.unity` scene through Unity CLI `-openfile` in an off-screen
gamescope XWayland display; the scene loaded with a screenshot and log, and Play mode was not
tested. The archived evidence remains in `reports/unity-interactive-open.json`; it does not prove
  GUI reopen of the final source-only project. The built player launch reaches the first scene/main-menu
  boot markers under `-batchmode -nographics`, and the separate off-screen gamescope probe verifies
  a rendered OpenGL 4.5 main menu with seeded sample settings/unlocks
  (`logs/unity-linux-main-menu.png`); headless gameplay checks confirmed fixed floor rendering,
  keyboard movement, pause/resume movement, and active AI agents; audio and UI interaction were
  not tested.
- The source-only player build replaces all 24 former game DLLs with 24 source assemblies; the
  32 real support DLLs (package/support assemblies) were restored byte-for-byte from the original
  game's Managed directory and were not converted, and the empty AssetRipper
  `System.Runtime.CompilerServices.Unsafe.dll` dummy was removed.
- Pre-existing asset limits remain: 14 font texture placeholders are 0x0 unreadable, 0 Mesh
  objects exist in serialized data, and prefab/scene anchors are reconstructed rather than
  original path IDs (`analysis/08-coverage-gaps.md`).
- The self-contained launch hides Steam via the isolated temporary home; GameController now
  disables GOG Galaxy on Linux and AlienFX skips LightFX on Linux, so the launch attempts neither
  missing native library. Live Steam/GOG Galaxy/EOS services, lobby matchmaking, and external
  network play remain untested.
- Main-menu pixel output is verified only for the off-screen 1280x800 gamescope/OpenGL 4.5 frame
  (`logs/unity-linux-main-menu.png`); other screens and UI interaction pixel output remain
  untested.
- The custom `defaultCursor` setting was cleared for the UUM-142569 fix. Before `GameController`
  calls `MouseCursorSet.SetupCursors()` in the MainGame scene, the built player uses the OS
  default cursor; `NormalCursor.png` and the other cursor textures remain in the project and are
  set at runtime. Interactive visual cursor behavior was not tested.

## 7. Reproduce

```bash
cd ~/SoR-RE
# Recreate the working copy, refresh compile/staging evidence, then repair and validate:
python3 scripts/unity_first_compile.py
python3 scripts/complete_unity_project.py
python3 scripts/unity_validate_and_build.py
# Rendered main-menu probe (headless gamescope; isolated temp HOME seeded from samples/saves):
python3 scripts/unity_main_menu_probe.py
python3 scripts/unity_cached_reopen_check.py
# Cached-only validation without replacing the fresh evidence reports:
python3 scripts/unity_validate_and_build.py --no-fresh --skip-build --skip-launch \
  --validation-report reports/unity-cached-validation.json \
  --validation-log logs/unity-cached-validation.log
# Interactive GUI scene open (off-screen gamescope XWayland; temporary XDG_CONFIG_HOME):
mkdir -p /tmp/sor-unity-gui-config/unity3d
ln -sfn "$HOME/.config/unity3d/Unity" /tmp/sor-unity-gui-config/unity3d/Unity
XDG_CONFIG_HOME=/tmp/sor-unity-gui-config gamescope --backend headless -W 1280 -H 800 -w 1280 -h 800 -- \
  ~/Unity/Hub/Editor/2022.3.60f1/Editor/Unity \
  -openfile "$PWD/runtime/unity-project/ExportedProject/Assets/Scenes/StartScreen.unity" \
  -logFile "$PWD/logs/unity-interactive-open.log"
# Capture the window on DISPLAY=:1, close through File > Exit, remove the temporary config, then record:
python3 scripts/record_unity_interactive_open.py \
  --window-title "Unity - ExportedProject - StartScreen - Windows, Mac, Linux - Unity 2022.3.60f1 <OpenGL 4.5>" \
  --console-errors 0 --console-warnings 2 --exit-code 0 --exit-method "File > Exit menu"
python3 scripts/verify.py
```

`scripts/complete_unity_project.py` must run after any fresh staging reset and before validation.
Unity Editor validation/build use `-batchmode` with the display (without `-nographics`); the
defaultCursor repair makes cached `-batchmode -nographics` reopen safe, verified by
`scripts/unity_cached_reopen_check.py`. The built player launch uses `-batchmode -nographics` with
`DISPLAY`/`WAYLAND_DISPLAY` kept to avoid UUM-156559. The rendered main-menu probe uses
`gamescope --backend headless` with an isolated temporary HOME seeded from `samples/saves` and
writes `reports/unity-linux-main-menu.json` and `logs/unity-linux-main-menu.png`; it never reads
the live save directory. The vanilla original-copy baseline log is retained at
`logs/original-player-vanilla-baseline.log`.
