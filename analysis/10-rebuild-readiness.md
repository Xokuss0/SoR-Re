# 10 — Full-rebuild readiness: what is missing and next-step test

This document answers two questions:

1. What still blocks rebuilding the full game from the decompiled code and extracted assets?
2. Does the next practical step work: can the rebuilt assemblies replace the game assemblies in a
   workspace copy and run the game?

Evidence: `reports/rebuilt-code-runtime-test.json`, `logs/rebuilt-code-runtime-test.log`, raw logs
under `runtime/rebuilt-code-test/logs/`, `scripts/test_rebuilt_code.py`, the offline staging
manifest `reports/unity-staging.json`, and the Unity compile artifacts
`scripts/stage_unity_project.py`, `scripts/unity_first_compile.py`,
`reports/unity-first-compile.json`, `logs/unity-last-compile.log`, `logs/unity-fresh-compile.log`,
and `logs/unity-first-compile.log` through `logs/unity-sixth-compile.log` described in
`analysis/11-unity-install-and-first-compile.md` and `analysis/12-unity-offline-staging.md`.
The post-staging repair, validation, build, and launch evidence is in
`reports/unity-repairs.json`, `reports/unity-project-validation.json`,
`reports/unity-linux-build.json`, `reports/unity-linux-launch.json`,
`logs/original-player-vanilla-baseline.log`, `scripts/complete_unity_project.py`,
`scripts/unity_validate_and_build.py`, and `analysis/13-unity-project-repair-and-player.md`.

## 1. Current state

| Area | State | Evidence |
|---|---|---|
| Decompiled code | All 26 game assemblies decompiled (7,805 `.cs` files) | `src/raw/`, `analysis/02-code-index.jsonl` |
| Code build check | 26/26 assemblies compile cleanly with `dotnet build` from a patched copy; 167 deterministic source patches; 26 generated projects | `scripts/build_check.py`, `reports/build-check.json`, `reports/build-check-patches.json` |
| Rebuilt-code runtime test | 26 rebuilt DLLs staged into `runtime/rebuilt-code-test/game`; plain launch reaches a loaded scene; BepInEx observe and save runs exit 0 with 44/44 patches; save load and WorldData round trip succeed | `reports/rebuilt-code-runtime-test.json`, `logs/rebuilt-code-runtime-test.log` |
| Unified offline staging | `scripts/stage_unity_project.py` resets the working copy and stages 24 game source assemblies under `Assets/GameAssemblies/` (`4,774` source files, 24 asmdefs, `4,544` namespace conversions, 3 `csc.rsp`, 1 Rewired compatibility fix; 24 original game DLLs/metas removed, the empty AssetRipper `System.Runtime.CompilerServices.Unsafe.dll` dummy removed, 32 real support DLLs restored from original Managed, 17 MonoScript mappings / 898 rewritten references), `3,018` validated source files with `1,572` preserved script metas and `2,348` C# 9 namespace rewrites, 4 native `.so` plugins (`57,369,192` bytes) with deterministic metas, 2 `CharacterPack.dat` marker copies plus the Editor post-build helper, 358 WAV header repairs, and the cursor meta fix | `reports/unity-staging.json`, `analysis/12-unity-offline-staging.md` |
| Unity Editor install and staged compile | Unity CLI 1.3.0 + Editor 2022.3.60f1 installed with active Unity Personal license; source-only staged `runtime/unity-project/ExportedProject` compiled and imported in batchmode with 0 script errors, 0 import errors, and 12,528 assets; all 27 script assemblies compiled (24 game source + 3 project); post-compile re-measurement matched the staging report; original export untouched | `analysis/11-unity-install-and-first-compile.md`, `analysis/12-unity-offline-staging.md`, `scripts/unity_first_compile.py`, `reports/unity-first-compile.json`, `reports/unity-staging.json`, `logs/unity-last-compile.log` |
| Unity repair, validation, build, launch, cached reopen | Fresh validation loaded 4/4 scenes and 902/902 prefabs with 0 missing scripts, 0 missing references, 0 shader/material errors (39 legacy edit-mode logs explained); Linux player build Succeeded with Mono backend 0 and API compatibility 6; launch reached MainGame boot markers at about 2.75 s with `Loaded Character Pack DLC (Folder)`, 0 exceptions and 0 missing-library fallback lines (Galaxy and LightFX skipped on Linux); two cached `-batchmode -nographics` reopens passed with `Library/` preserved (inode/device and marker unchanged), and cached validation via `--no-fresh` passed 4/4 scenes and 902/902 prefabs | `reports/unity-repairs.json`, `reports/unity-project-validation.json`, `reports/unity-linux-build.json`, `reports/unity-linux-launch.json`, `reports/unity-cached-reopen.json`, `reports/unity-cached-validation.json`, `logs/unity-cached-reopen-root-cause.log`, `analysis/13-unity-project-repair-and-player.md` |
| AssetRipper Unity project | 13,054 files under `reconstructed/assetripper_unityproject` (12,906 files in `ExportedProject`): 4 scenes, 902 prefabs, 1,345 `.asset`, 1,115 PNG, 419 WAV, 14 TTF, 31 TXT, 3,019 `.cs`, 204 DLLs | `reconstructed/assetripper_unityproject/`, `analysis/assetripper-reconciliation.json` |
| Original install/saves | Unchanged: 239 game files, 15 sample files, and 14 live save files match the before-manifests | `analysis/hashes-before-*.sha256`, `reports/rebuilt-code-runtime-test.json` (game, sample, and live manifest checks) |

## 2. What is still missing or incomplete for a full Unity rebuild

| ID | Missing item | Measured state | What is needed |
|---|---|---|---|
| B01 | Unity Editor 2022.3.60f1 install, validation, and Linux player build done | Report: `unity_editor_installed=True` (`~/Unity/Hub/Editor/2022.3.60f1/Editor/Unity`); Unity CLI 1.3.0; Unity Personal active; `LinuxStandaloneSupport` present; original export has no `Library/`; `scripts/unity_first_compile.py` calls staging and compiled/imported with 0 errors (`reports/unity-first-compile.json`, `reports/unity-staging.json`, `logs/unity-last-compile.log`). Fresh validation (`scripts/unity_validate_and_build.py`) loaded 4 scenes and 902 prefabs with 0 script/import errors; `UnityBuildLinux.Build` produced `runtime/unity-project/linux-build/StreetsOfRogueLinux.x86_64` + `StreetsOfRogueLinux_Data` with `Succeeded` (`reports/unity-project-validation.json`, `reports/unity-linux-build.json`) | Done for Linux Mono x86_64; a historical graphical Editor scene open via Unity CLI `-openfile` on an off-screen gamescope XWayland display loaded `Assets/Scenes/StartScreen.unity` before the final source-only reset (`reports/unity-interactive-open.json`, 0 Console errors, clean exit 0); GUI reopen of the final source-only project was not retested; the built player's off-screen main menu renders with OpenGL 4.5 (`reports/unity-linux-main-menu.json`, `logs/unity-linux-main-menu.png`), while gameplay remains untested; Editor validation/build use `-batchmode` without `-nographics` to avoid UUM-142569 |
| B02 | 24 of the 26 game assemblies were originally DLL-only in the Unity project (closed) | All 24 game assemblies are now Unity source assemblies under `Assets/GameAssemblies/` (`4,774` `.cs` files, 24 `.asmdef` projects, `4,544` namespace conversions, 3 `csc.rsp`, 1 Rewired compatibility fix); the 24 original `.dll` and `.dll.meta` files are removed, the empty AssetRipper Unsafe.dll dummy is removed, 32 real support DLLs are restored byte-for-byte from original Managed and their metas are unchanged, and 898 serialized refs from 17 DLL MonoScript mappings now point to source scripts. Unity compiled all 26 source assemblies and the Linux player deployed 26 source-compiled assemblies in `Data/Managed` | Done for the 24 game assemblies (`reports/unity-staging.json`, `analysis/unity-dll-script-refs.json`, `reports/unity-dll-script-map.tsv`, `analysis/12-unity-offline-staging.md`); the 32 real support DLLs remain original package/support assemblies |
| B03 | Exported AssetRipper scripts differed from the validated ILSpy source tree | Exported scripts total 3,019; raw files are 2,937 + 83; `UnitySourceGeneratedAssemblyMonoScriptTypes_v1.cs` is absent from both exported sets; all `3,018` validated source files are now staged in place with `1,572` preserved `.cs.meta` files and `2,348` C# 10 file-scoped namespaces converted to C# 9 block namespaces; old Mirror/API script fixes are superseded | Staged source tracks the patched ILSpy tree (1 generated file per assembly excluded); diff any future source changes against `runtime/build-check-src` |
| B04 | All exported shaders were dummy stubs at staging time (closed) | At staging time, 35 of 35 `.shader` files contained `//DummyShaderTextExporter`; AssetRipper ran with `ShaderExportMode: Dummy`; inventory has 42 Shader objects. `scripts/complete_unity_project.py` replaced all 35 with real shader sources (24 Light2D legacy, 4 tk2d, 6 SFSoftShadows, 1 custom unlit) and added the `LightBase.cginc` `PATH_TRACKING_SAMPLES` guard; validation reports 0 shader errors on 35 shader assets and 0 errors on 38 material assets | Done for the working copy (`reports/unity-repairs.json`); off-screen main-menu rendering is verified (`reports/unity-linux-main-menu.json`), while visual coverage beyond that frame remains untested |
| B05 | Missing script references were present at staging time (closed) | At staging time: 20 `m_Script: {fileID: 0}` references in 7 files (`LevelEditorTileFull.prefab` 8, `MainGame.unity` 7, one each in `LevelEditorTile.prefab`, `LevelEditorTileAgentObject.prefab`, `XboxLiveServices.prefab`, `LevelEditorTileFloorBottom.prefab`, `Resources/Lights.prefab`) plus 1 unresolved `XboxLiveServicesSettings` GUID component; inventory has 21 missing MonoBehaviours. All 21 broken components are removed with per-item reasons (no `Mirror.NetworkRigidbodyUnreliable2D` substitution); validation reports 0 missing scripts and 0 `m_Script: {fileID: 0}` references | Done (`reports/unity-repairs.json`, `analysis/13-unity-project-repair-and-player.md`); removed components have no recoverable class/payload in the 26-assembly index |
| B06 | Prefab/scene anchors are reconstructed, not original path IDs | 902 prefabs and 4 scenes; retry mapping has 12 scene components matched by original path ID, 173 joystick maps matched by name, 180 ObjectSprite component prefab blocks without path IDs, 2 AstarPath class-level records | Validate and repair prefab/scene references in Unity; some components are not linked 1:1 to the original serialized objects |
| B07 | Package and player-build settings validated (closed) | Original export `Packages/manifest.json` has 31 built-in module dependencies and no `packages-lock.json`; the work copy generated `packages-lock.json` (32 packages); 33 other plugin DLLs include TextMeshPro, UI, Purchasing, Services, and Timeline; the original export had 18 ProjectSettings files, and the four defaults absent from it were restored by `scripts/complete_unity_project.py`: `ClusterInputManager.asset`, `MemorySettings.asset`, `PresetManager.asset`, `VersionControlSettings.asset`; each fresh source-only reset working copy has 22 files (19 fresh-2022.3.60f1 defaults + 3 extras); the historical graphical Editor open created `PackageManagerSettings.asset` in its copy (23 files: 19 defaults + 4 extras). `PackageManagerSettings.asset` is not a 2022.3.60f1 default; `scripts/complete_unity_project.py` sets explicit Linux/Standalone overrides in `ProjectSettings.asset`: Mono scripting backend (`scriptingBackend: {Standalone: 0}`) and .NET Standard 2.1 API compatibility (`apiCompatibilityLevelPerPlatform: {Standalone: 6}`); global `apiCompatibilityLevel` stays 3 | Unity opened fresh in batchmode and compiled the repaired source-only working copy with 0 script/import errors, preserved all deterministic plugin/helper metas, passed player settings checks, and built a Mono Linux x86_64 player; see `reports/unity-linux-build.json` and `reports/unity-project-validation.json` |
| B08 | Character Pack marker was outside the Unity export (staged and verified) | Now staged at project root `Character Pack/CharacterPack.dat` and `Assets/StreamingAssets/Character Pack/CharacterPack.dat` (390,260 bytes, SHA-256 `02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec`); `Assets/Editor/CharacterPackPostBuild.cs` copies it to `<player>/Character Pack/CharacterPack.dat` during post-build (it skips only `Failed`/`Cancelled` because `BuildSummary.result` is still `Unknown` inside the callback in batchmode) and compiles into `Assembly-CSharp-Editor.dll`. The build log records `[CharacterPackPostBuild] copied`; `reports/unity-linux-build.json` confirms both root and StreamingAssets copies, and launch logs `Loaded Character Pack DLC (Folder)` | Done; the loader checks file existence and DLC characters are hard-coded; the file itself is not BinaryFormatter-deserializable (G11) |
| B09 | Asset completeness and rendering are unverified | 14 font-texture placeholders are 0×0 unreadable; 0 Mesh objects exist in serialized data; 24,182 MeshFilters and 24,129 MeshRenderers refer to non-serialized/built-in meshes; 1,115 PNG in the Unity export vs 1,118 extracted textures; 891 sprite YAML assets plus Resources PNGs vs 1,082 sprites | Validate built-in/default mesh resolution, sprite import, fonts, materials, and visual output in a Unity build; no mesh geometry was extracted |
| B10 | Native Linux plugins were absent from the Unity export | The 4 original `.so` plugins are now staged: `libEOSSDK-Linux-Shipping.so` (28,493,432 B), `libRakNet.so` (2,648,656 B), `libsteam_api.so` (391,056 B) under `Assets/Plugins/x86_64/`, and `libEOSSDK-LinuxArm64-Shipping.so` (25,836,048 B) under `Assets/Plugins/ARM64/`, total 57,369,192 bytes; deterministic metas enable only `Standalone:Linux64` (`x86_64` or `ARM64`) and leave Editor loading disabled; original export has 0 `.so` files | Run a Linux player build and verify native plugin deployment under the player's `Plugins/x86_64` and `Plugins/ARM64`; `GalaxyCSharpGlue` is absent from the original Linux install too; native binary reverse engineering remains outside scope (G20) |
| B11 | Standalone Unity player build and boot launch done; visual/gameplay tests remain | Fresh validation of every scene/prefab exited 0 with 0 missing scripts, 0 missing references, and 0 shader/material errors (`reports/unity-project-validation.json`, `logs/unity-project-validation.log`); Linux player build succeeded (`reports/unity-linux-build.json`); launch reached MainGame boot markers with `Loaded Character Pack DLC (Folder)`, 0 exceptions and 0 missing-library fallback lines; GameController disables GOG Galaxy on Linux (no `GalaxyCSharpGlue` library exists for Linux) and AlienFX skips Windows-only LightFX, while the original-game baseline `logs/original-player-vanilla-baseline.log` logs the pre-existing Galaxy exception (`reports/unity-linux-launch.json`) | A historical interactive scene open (`Assets/Scenes/StartScreen.unity`) was done in the graphical Editor via Unity CLI `-openfile` before the final source-only reset (`reports/unity-interactive-open.json`); the off-screen rendered main menu is verified (`reports/unity-linux-main-menu.json`, `logs/unity-linux-main-menu.png`), while headless gameplay checks confirmed floor textures, keyboard movement, pause/resume, and active AI; Play mode, audio/UI, full save/LAN tests, other screens, and GUI reopen of the final source-only project remain; the launch proof uses `-batchmode -nographics` with display variables kept for UUM-156559 |

## 3. Next-step test that was run

`python3 scripts/test_rebuilt_code.py` copies `runtime/bepinex-validation/game` (which matches the
original `Managed/` directory) to `runtime/rebuilt-code-test/game`. It never writes to the original
game install or live save directory. It first runs a plain baseline launch with the original
assemblies, then replaces all 26 game assemblies with the DLLs produced from `src/raw` and repeats
the tests.

Test results from `reports/rebuilt-code-runtime-test.json` (status `passed`):

| Test | Result |
|---|---|
| Base workspace copy | Matches the original `Managed/` directory; 26 rebuilt DLLs copied; all 26 test-copy hashes match the built DLLs and differ from the original DLLs; non-rebuilt Managed files unchanged |
| Plain baseline launch | Direct `./StreetsOfRogueLinux.x86_64 -batchmode -nographics` with isolated XDG root; scene loaded, 20 missing-script warnings, only `DllNotFoundException` exception class (missing native `GalaxyCSharpGlue`), no fatal marker, hard timeout after 8 seconds |
| Plain rebuilt launch | Same command on the rebuilt DLLs; scene loaded, the same 20 missing-script warnings, 0 exceptions (baseline's `DllNotFoundException` is gone because GameController disables Galaxy on Linux), no fatal marker, hard timeout after 8 seconds |
| Observe validation (BepInEx) | Exit 0; 44/44 patches applied, 0 failed; 21 events; `menu_ready` and `final_snapshot` in `MainGame` with `gameLogErrors=1`, `gameLogExceptions=0`; no failure events; 0 BepInEx log error lines |
| Save/load validation (BepInEx) | Exit 0; 44/44 patches applied, 0 failed; 42 events; `savegame_load2_returned` has `foundFile=true`, `loadedGame=true`; `level_loaded` has `loadComplete=true`; `worlddata_roundtrip` has `keyRestored=true`; final snapshot has `loadComplete=true`, `gameLogErrors=1`, `gameLogExceptions=0`; no failure events; 0 BepInEx log error lines |
| Original/sample/live manifests after test | Original game 239 files unchanged; 15 sample files unchanged; 14 live save files match sample hashes; no missing or mismatched files |

The plain baseline launch logs the expected `DllNotFoundException` for the missing native
`GalaxyCSharpGlue` library; the rebuilt launch has no exception classes at all because the
GameController Linux guard disables Galaxy. The rebuilt exception class set is a subset of the
baseline set with no new classes. The 20 missing-script warnings are
identical in the baseline and rebuilt runs and come from the original missing-script components
(B05/G01).

## 4. What this proves and what comes next

Proven: the decompiled managed code can be rebuilt into 26 assemblies that load and run in the
original Unity Mono runtime. The rebuilt code reaches the main menu and completes the instrumented
save/load and WorldData round trip with the same 44-patch validation plugin. The offline staging
flow replaces the 24 original game DLLs with 24 game source assemblies (4,774 files, 24 asmdefs,
4,544 namespace conversions, 3 `csc.rsp`, 1 Rewired compatibility fix, 898 MonoScript refs
rewritten from 17 mappings; 32 real support DLLs restored from original Managed after removing the empty AssetRipper Unsafe.dll dummy), stages the two script source sets, the 4
native `.so` plugins, and the Character Pack marker in the working copy, and repairs the 358 WAV
headers, cursor meta, and 2,348 C# 9 namespace incompatibilities. Unity Editor `2022.3.60f1` with
Unity Personal opens the source-only staged project copy in batchmode, compiles all 27 script
assemblies with 0 errors, preserves every staged file and deterministic meta, and imports 12,528
assets with 0 import errors
(`reports/unity-staging.json`, `reports/unity-first-compile.json`,
`analysis/12-unity-offline-staging.md`). After `scripts/complete_unity_project.py` repaired the
working copy, fresh validation (`scripts/unity_validate_and_build.py`) loaded all 4 scenes and
902 prefabs with 0 missing scripts, 0 missing references, and 0 shader/material errors; the Linux
standalone player build succeeded and launched to the MainGame boot markers with the Character
Pack DLC folder loaded. The original game install (239 files), 15 sample files, 14 live save
files, and original export remain unchanged. Evidence: `reports/unity-repairs.json`,
`reports/unity-project-validation.json`, `reports/unity-linux-build.json`,
`reports/unity-linux-launch.json`, `reports/unity-linux-main-menu.json`,
`reports/unity-cached-reopen.json`, `reports/unity-interactive-open.json`, and
`analysis/13-unity-project-repair-and-player.md`.

Verified for rendering: the off-screen 1280x800 gamescope/OpenGL 4.5 main menu
(`reports/unity-linux-main-menu.json`, `logs/unity-linux-main-menu.png`). Not proven: gameplay
input, other rendered screens, audio/UI behavior, and visual output beyond that frame; the 14
font-texture placeholders, 0 serialized Mesh objects, and reconstructed prefab anchors (B06/B09)
also remain. The launch test uses `-batchmode -nographics` with an isolated temporary HOME and
reaches MainGame boot markers; it confirms boot and platform fallback behavior. Editor validation/build use `-batchmode` with
the host display; clearing `defaultCursor` in `ProjectSettings.asset` fixes Unity issue
UUM-142569 so cached `-batchmode -nographics` Editor starts also work (verified by
`scripts/unity_cached_reopen_check.py`, `reports/unity-cached-reopen.json`). The interactive
historical graphical Editor check (before the final source-only reset) also opened the real scene
`Assets/Scenes/StartScreen.unity` in the then-cached project via Unity CLI `-openfile` without a
crash (`reports/unity-interactive-open.json`). Before
`MouseCursorSet.SetupCursors()` runs, the player uses the OS default cursor instead of the
original custom default cursor.

Next steps: run the built player with a real display/GPU to test menu interaction, visuals,
gameplay, audio/UI, save/load, and LAN, and address the remaining font/mesh asset limits.

## 5. Reproduce

```bash
cd ~/SoR-RE
python3 scripts/build_check.py
python3 scripts/test_rebuilt_code.py
python3 scripts/unity_first_compile.py
python3 scripts/complete_unity_project.py
python3 scripts/unity_validate_and_build.py
python3 scripts/verify.py
```

`scripts/unity_first_compile.py` recreates the working copy, stages it offline, and runs the
source-only compile. Run `scripts/complete_unity_project.py` after it before validation/build. Constraints respected: the original Steam install and live saves
were not modified; tests used a workspace game copy, the working copy, and isolated XDG/temp
roots; no commit, push, PR, or merge was made.
