# Streets of Rogue — Reverse-Engineering Workspace

Personal-use reverse engineering of the installed Steam Linux build of **Streets of Rogue**
(app `512900`, buildid `19266903`, Unity `2022.3.60f1` Mono), with static analysis plus isolated
BepInEx runtime validation. The original game installation and live saves were not modified;
runtime runs used workspace copies and isolated save directories. Steam/Galaxy/EOS native paths
were blocked; the report's network scope is derived from the captured `ss` evidence in
`runtime/bepinex-validation/logs/lan-ss.txt` (filtered socket snapshots, not a packet capture).

Start with `analysis/00-target.md` and the deliverable docs in `analysis/`.

## Repository contents (GitHub)

The private GitHub repository `Xokuss0/SoR-Re` tracks the work made in this workspace: scripts,
patches, templates, documentation, reports and proof screenshots. Heavy generated or third-party
data stay local and are rebuilt from the installed game with the scripts below: `venv/`,
`src/raw/` (decompiled game code), `reconstructed/`, `assets/`, `data/`, `samples/`, `runtime/`
(Unity working copy and builds), `logs/`, `analysis/il-verify/` and the Workshop payload under
`scripts/integrated_workshop_content/payload/`. See `.gitignore`.

## Layout

```
~/SoR-RE/
├── README.md
├── analysis/                 reports, manifests, docs, CSV/JSONL deliverables
│   ├── 00-target.md           target, tools, scope, hashes
│   ├── 01-architecture.md     game architecture and anchors
│   ├── subsystems/            5 subsystem documents
│   ├── 02-code-index.jsonl    full type/field/method index (11,422 types)
│   ├── 03-assets-inventory.csv every serialized Unity object (181,372 rows)
│   ├── 04-formats-save-settings.md
│   ├── 05-characterpack-custom-content.md
│   ├── 06-network-platform.md
│   ├── 07-evidence-ledger.md
│   ├── 08-coverage-gaps.md
│   ├── 09-runtime-validation.md  BepInEx runtime validation (boot, save/load, LAN host/client)
│   ├── 10-rebuild-readiness.md   full-rebuild gaps and rebuilt-code runtime test
│   ├── 11-unity-install-and-first-compile.md  Unity CLI/Editor install and compile history
│   ├── 12-unity-offline-staging.md  offline staging, source conversion, C# 9 repair, and compile
│   ├── 13-unity-project-repair-and-player.md  repairs, full validation, Linux build and launch
│   ├── save-schema.json       save/custom-content class schema (37 classes)
│   ├── network-catalog.json   RPC/SyncVar/NetworkBehaviour/message catalogue
│   ├── network-urls.json      176 URLs extracted from DLLs and source
│   ├── il-verify-summary.json IL verification (13/13)
│   ├── monoscripts-mapped.jsonl
│   └── hashes-before-*.sha256 / hashes-after-*.sha256
├── src/raw/<assembly>/         decompiled C# for all 26 game assemblies (7,805 files)
├── assets/                     textures (1,118), sprites (1,082), audio (419 WAV), text (31), fonts (14)
├── reconstructed/              AssetRipper 2.0.0 Unity project export (13,054 files under assetripper_unityproject; 12,906 in ExportedProject)
├── data/
│   ├── monobehaviours.jsonl.gz decoded MonoBehaviour data (48,365)
│   ├── monobehaviours_retry.jsonl.gz  AssetRipper retry records (367)
│   ├── scriptableobjects.jsonl.gz     recovered ScriptableObject instances (245)
│   ├── tables/                 per-class/table JSON (Google2u localization, Rewired, etc.)
│   ├── saves/                  SaveDump JSON/text outputs, prefs parse, save-summary.json
│   ├── characterpack/          CharacterPack.dat analysis and working-copy transforms
│   ├── runtime/                SaveDump outputs for runtime-written save/LAN files
│   ├── textassets-index.json   parsed 31 TextAssets
│   └── data-tables-summary.json
├── samples/                    workspace copies of saves and CharacterPack.dat (originals untouched)
├── scripts/                    all scripts + CodeIndex and SaveDump projects
├── logs/                       per-step logs + runtime-validation.log
├── reports/                    machine-readable summaries + verification.json + runtime-validation.json + rebuilt-code-runtime-test.json + unity-staging.json + unity-first-compile.json + unity-repairs.json + unity-project-validation.json + unity-linux-build.json + unity-linux-launch.json + unity-linux-main-menu.json + unity-windows/macos/android/ios-{build,verification}.json + unity-multiplatform-builds.json + multiplatform/ + unity-cached-reopen.json + unity-cached-validation.json + unity-interactive-open.json
├── runtime/                    SaveDump DLL deps, patched build-check copy (`build-check-src`), BepInEx validation (`bepinex-validation/`), isolated rebuilt-DLL test copy (`rebuilt-code-test/`), Unity project working copy (`unity-project/`)
└── venv/                       Python venv (UnityPy 1.25.3, TypeTreeGeneratorAPI 0.0.10, pillow 12.3.0)
```

## Verification

```bash
cd ~/SoR-RE
python3 scripts/verify.py
cat reports/verification.json
```

`scripts/verify.py` checks deliverable files, inventory row count (181,372), code index
(11,422 types; 11,191 resolve to source files, 231 are compiler-generated/embedded attributes
with no standalone `.cs` file; 7,805 decompiled `.cs` files in `src/raw`), MonoScript mapping
(2,247 mapped + 750 unresolved = 742 framework/package + 8 dangling), MonoBehaviour coverage
(48,365 decoded + 386 failures = 48,751; 365 retried, 21 missing scripts), extracted asset
counts, AssetRipper reconciliation, 12/12 save dumps (re-run by the verifier), CharacterPack
analysis, data tables, network catalogue, 13/13 IL checks, build-check record (26/26 assemblies
compile from the patched copy; `analysis/src-raw-ilspy.sha256` verifies 7,832 pristine `src/raw`
files), doc-consistency and tool-provenance checks, and unchanged SHA-256 manifests for the game install (239 files)
and sample copies (15 files: 14 save-side files + CharacterPack.dat). It compares the 14 live
save-data files to the sample hashes and records the 8 non-save live files (Player logs, Unity
Analytics) in `reports/live-save-snapshot.json`. It also checks the runtime-validation report
against a fresh derivation from raw logs, dumps and isolated XDG roots, plugin/BepInEx hashes,
SaveDump values, derived network-scope/socket evidence, and report/doc/log agreement
(`reports/runtime-validation.json`, `analysis/09-runtime-validation.md`). It also checks the
rebuilt-code runtime test report against raw test logs, rebuilt DLL hashes, workspace-copy
hashes, the original game manifest, and measured AssetRipper project gaps
(`reports/rebuilt-code-runtime-test.json`, `analysis/10-rebuild-readiness.md`). It also checks
the Unity staging manifest, live staged working-copy hashes/counts, 24 game source assemblies
(4,774 files, 24 asmdefs, 3 `csc.rsp`, 1 Rewired compatibility fix, 4,544 namespace
conversions), 0 game DLLs left in `Assets/Plugins`, 32 unchanged support DLLs/metas restored from original Managed, all 17
MonoScript mappings with 898 rewritten references (0 old game DLL refs), deterministic native
and Editor-helper metas with parsed platform data, validated source and C# 9 namespace
conversions, preserved script metas, aggregate source/meta tree digests, WAV/cursor repairs, the
content-hash baseline `analysis/original-export.sha256` for the untouched export, and remaining
offline gaps (`reports/unity-staging.json`, `scripts/stage_unity_project.py`,
`analysis/12-unity-offline-staging.md`). It also checks the
staged Unity compile report, log hash/counts, compiled assembly records (all 27: 24 game source
assemblies plus the 3 project assemblies, including the `CharacterPackPostBuild` Editor helper
type), preserved earlier compile logs, and untouched original export (`reports/unity-first-compile.json`,
`scripts/unity_first_compile.py`, `analysis/11-unity-install-and-first-compile.md`). It also
verifies the repaired working copy
(live ProjectSettings/defaultCursor/shaders/missing-script scans and `reports/unity-repairs.json`),
fresh validation over every scene/prefab (`reports/unity-project-validation.json`), the Linux
player build with 26 source-compiled assemblies and 2 deployed native plugins (EOS SDK archived outside
`Assets/` in `UnusedPlugins/EOS` for the offline build), and Character Pack
copies (`reports/unity-linux-build.json`), launch boot markers,
isolated-home evidence, Galaxy exception classification, and baseline log
(`reports/unity-linux-launch.json`, `logs/original-player-vanilla-baseline.log`), rendered
main-menu probe and screenshot (`reports/unity-linux-main-menu.json`,
`logs/unity-linux-main-menu.png`, `scripts/unity_main_menu_probe.py`), cached
project reopen evidence (`reports/unity-cached-reopen.json`, `reports/unity-cached-validation.json`,
`logs/unity-cached-reopen-root-cause.log`), and interactive GUI scene-open evidence
(`reports/unity-interactive-open.json`, `logs/unity-interactive-open.log`,
`logs/unity-interactive-open.png`, `logs/unity-interactive-open-console.png`). It runs 26 checks and writes
`reports/verification.json`, `reports/tool-provenance.json`, and
`analysis/hashes-after-{game,saves}.sha256`.

## Key results (see docs for details)

- Complete decompiled source of all 26 game assemblies and a metadata code index.
- Exact 181,372-object Unity inventory; 48,365 MonoBehaviours decoded with generated typetrees;
  365 failed components recovered from AssetRipper YAML; 21 have missing scripts.
- Extracted assets/text/data tables, including 8 Google2u localization tables (5,228 rows) and
  Rewired joystick maps; AssetRipper Unity project export (13,054 files under
  `assetripper_unityproject`, 12,906 in `ExportedProject`: 4 scenes, 902 prefabs,
  1,115 PNG, 3,019 `.cs` = 2,936 Assembly-CSharp + 82 firstpass + 1 AssetRipper patch, 204 DLLs).
- Saves are Mono `BinaryFormatter` NRBF (`SaveGameData` 151 fields, `UnlockSaveData` 20,
  `SettingsSaveData` 67, `TechSettingsSaveData` 15, `SaveTileData` 8); 12/12 samples dumped with
  exit 0; prefs XML decoded (29 prefs).
- `Character Pack/CharacterPack.dat` is a DLC marker checked only with `File.Exists`; DLC
  characters are hard-coded; the file's 0x00→0x20 transform is lossy and the root type
  `CharacterPackData` is absent from all game assemblies.
- Mirror networking catalogue: 659 attributed RPC/callback methods, 176 SyncVars, 82
  NetworkBehaviours, 28 message types; 176 URLs and platform flows mapped (Steam, GOG Galaxy,
  EOS, UWP/GDK, Twitch, feedback/newsletter/update endpoints).
- 13/13 critical types IL-verified with `ilspycmd -il`; build check compiles 26/26 assemblies
  cleanly from a fresh copy with 167 deterministic source patches plus 26 generated project files
  while `src/raw` stays byte-identical to ILSpy output.
- Rebuilt assemblies run in the original Unity Mono runtime: 26/26 rebuilt DLLs staged in a
  workspace copy reach a loaded scene, pass observe/save validation (44/44 patches, save load and
  WorldData round trip), and leave the original 239-file install manifest unchanged. Unity CLI
  1.3.0 and Unity Editor 2022.3.60f1 are installed with an active Unity Personal license. An
  offline staging script recreates the working copy, replaces all 24 game DLLs with 24 game source
  assemblies under `Assets/GameAssemblies/` (4,774 source files, 24 asmdefs, 4,544 namespace
  conversions, 3 `csc.rsp`, 1 Rewired
  compatibility fix; 898 MonoScript references rewritten from 17 old DLL mappings in 653 files,
  removing the empty AssetRipper `System.Runtime.CompilerServices.Unsafe.dll` dummy, restoring
  all 32 support DLLs byte-for-byte from the original game's Managed directory (all real
  copies) and keeping their 32 export metas unchanged), stages 3,018 validated script source files (1,572
  preserved script metas; 2,348 C# 10 file-scoped namespaces converted to C# 9), and adds 4
  native Linux `.so` plugins (57,369,192 bytes) with deterministic `Standalone:Linux64` metas, 2
  `CharacterPack.dat` marker copies plus the Editor post-build helper, 358 WAV header repairs, and
  the cursor meta fix (`reports/unity-staging.json`, `scripts/stage_unity_project.py`,
  `analysis/12-unity-offline-staging.md`). The source-only
  staged copy compiles and imports in batchmode with 0 script/import errors and 12,528 imports
  and preserves every staged file and meta (`reports/unity-first-compile.json`,
  `logs/unity-last-compile.log`, `scripts/unity_first_compile.py`). The repair pass then restored `ClusterInputManager.asset`,
  `MemorySettings.asset`, `PresetManager.asset`, and `VersionControlSettings.asset` (19 defaults /
  22 ProjectSettings files), replaced all 35 dummy shaders with real shaders, and resolved the
  missing-script references (20 `m_Script: {fileID: 0}` plus 1 unresolved GUID component: all 21
  removed with reasons, with no `Mirror.NetworkRigidbodyUnreliable2D` substitution;
  `reports/unity-repairs.json`). The repair pass also sets explicit Linux/Standalone Mono backend
  (`scriptingBackend: {Standalone: 0}`) and .NET Standard 2.1 API compatibility
  (`apiCompatibilityLevelPerPlatform: {Standalone: 6}`; `.NET Standard 2.1` matches the shipped
  `netstandard` assembly references). Fresh Unity validation loaded 4/4 scenes and 902/902 prefabs with
  0 script errors, 0 import errors, 0 missing scripts, 0 missing references, and 0
  shader/material errors; the Linux player build `StreetsOfRogueLinux.x86_64` +
  `StreetsOfRogueLinux_Data` (Mono backend 0, API compatibility 6, 26 source-compiled assemblies,
  4 deployed native plugins) succeeded, preloaded the three x86_64 plugins, and copied
  `CharacterPack.dat` to the player root. Its launch reached MainGame main-menu boot markers at
  about 2.5 s with `Loaded Character Pack DLC (Folder)`, 0 exceptions and 0 missing-library
  fallback lines; GameController disables GOG Galaxy on Linux (no `GalaxyCSharpGlue` native library
  is shipped and GOG does not provide its SDK for Linux) and AlienFX skips Windows-only LightFX,
  while the original-game copy baseline still has the pre-existing `DllNotFoundException` noise
  (`logs/original-player-vanilla-baseline.log`;
  `reports/unity-project-validation.json`, `reports/unity-linux-build.json`,
  `reports/unity-linux-launch.json`, `analysis/13-unity-project-repair-and-player.md`). A separate
  off-screen gamescope probe (`scripts/unity_main_menu_probe.py`) seeded with the workspace sample
  settings/unlocks rendered the real 1280x800 main menu with `OpenGL 4.5` at 11.11 s (1,399 colors,
  273,062 nonblack pixels; screenshot `logs/unity-linux-main-menu.png`, report
  `reports/unity-linux-main-menu.json`), while preloading the three x86_64 plugins and logging
  `Loaded Character Pack DLC (Folder)`. The historical graphical Editor check (before the final
  source-only reset) opened the real `StartScreen.unity` scene via Unity CLI `-openfile` in an
  off-screen gamescope display with 0 Console errors; the archived evidence is
  `reports/unity-interactive-open.json`, but GUI reopen of the final source-only project was not
  retested. Gameplay input, gameplay/audio/UI behavior, and Play mode remain untested; prefab
  anchors, mesh/font limits, and remaining gaps are in `analysis/10-rebuild-readiness.md` and
  `analysis/08-coverage-gaps.md`.
- Multi-platform builds (Windows, macOS, Linux, Android, iOS): after installing the Unity 2022.3.60f1 target modules via the Unity CLI (`WindowsStandaloneSupport`, `MacStandaloneSupport`, `AndroidPlayer`, `iOSSupport`), `scripts/unity_build_platforms.py` builds and verifies Windows, macOS, Android and iOS, while Linux keeps `scripts/unity_validate_and_build.py`. Outputs (rebuilt 29 Dec 2026 with 144 offline patches): `runtime/unity-project/windows-build/StreetsOfRogue.exe` (PE x86_64, 219 files / 175,836,896 B, exe 666,624 B), `macos-build/StreetsOfRogue.app` (Mach-O universal x86_64+arm64, 223 files / 198,789,469 B, bundle id `com.streetsofrogue.offline`), `android-build/StreetsOfRogue.apk` (IL2CPP arm64-v8a, 177,367,329 B, package `com.streetsofrogue.offline`, versionCode 1, minSdk 22 / targetSdk 35, debug signature verified with `apksigner` v1/v2/v3), `ios-build/` (IL2CPP Xcode project, 3,263 files / 1,546,511,264 B, bundle id `com.streetsofrogue.offline` in `project.pbxproj`) and `linux-build/` (221 files / 176,461,992 B tree). Static verification passes 15/15 (Windows), 17/17 (macOS), 20/20 (Android), 17/17 (iOS): binary headers, 37/37 bundled IntegratedWorkshopContent entries checked against manifest after decompression (read raw `.dat` on Android because Unity's APK packager expands `.gz` StreamingAssets), Character Pack hash, no EOS plugin, IL2CPP metadata containing the Android AssetManager installer, stream close, DLC AssetManager lookup and offline save root, and clean Editor logs. Linux final fresh rebuild passes validation (4/4 scenes, 902/902 prefabs), build (200.31 s, 221 files / 176,461,992 B tree, fresh Library) and launch (MainGame markers at 2.75 s, 37/37 Workshop files installed, 0 exception). Runtime checks done here: Linux headless launch; Windows boot under Wine 11.23 + gamescope headless (menu, 37 IWC files present, Galaxy disabled, 0 exception); Android on HONOR NLA-LX1 (Android 15, arm64-v8a) after `adb install -r -t` + `pm clear`: cold start to rendered landscape 1600x720 main menu, touch Options > Graphics shows 1600x720 and Done returns to menu without garbled prompt, Quick-Start 1 Player reaches character select with 32 icons (26 base + 6 Character Pack DLC), 37 `.dat` installed, saves written (evidence `reports/multiplatform/android-*.png` + `android-device-smoke.json`). macOS and iOS were not run (no macOS/Xcode); the IPA is not built/signed. Rewired has no platform DLLs for these targets (Unity input fallback) and there are no dedicated touch gameplay controls. Details in `reports/unity-multiplatform-builds.json`, `reports/unity-{windows,macos,android,ios}-{build,verification}.json`, `reports/multiplatform/` and `OPTIM_LOG.md` ÉTAPE 19.
- Isolated BepInEx 5.4.23.6 runtime validation (44 Harmony patches, 0 failures): boot reaches the
  main menu with sample settings/unlocks; save/load round-trips `SavedGame.dat`, settings,
  unlocks, tech settings, and `WorldData.dat`; loopback LAN host/client connect over
  `kcp2k.KcpTransport` on UDP 7777 between host and client on `127.0.0.1`, load a level, and write `SavedGameHost.dat`/
  `SavedGameClient.dat`. Details in `analysis/09-runtime-validation.md` and
  `reports/runtime-validation.json`.

## Reproducing key steps

Requires the game at the default Steam path, `ilspycmd` 9.1, .NET 9, `mcs`/Mono 6.12, system
`python3` with PyYAML, and the workspace venv.

```bash
cd ~/SoR-RE
# Phase 1: code
bash scripts/decompile_code.sh
dotnet scripts/CodeIndex/bin/Release/net9.0/CodeIndex.dll \
  "$HOME/.local/share/Steam/steamapps/common/Streets of Rogue/StreetsOfRogueLinux_Data/Managed"
python3 scripts/build_check.py
python3 scripts/test_rebuilt_code.py
# Phase 2: inventory/assets/data
venv/bin/python scripts/asset_inventory.py
venv/bin/python scripts/dump_monobehaviours.py
venv/bin/python scripts/extract_assets.py
venv/bin/python scripts/extract_audio.py
python3 scripts/map_monoscripts.py
python3 scripts/retry_monobehaviours.py
python3 scripts/extract_tables.py
python3 scripts/parse_textassets.py
# Phase 3: saves, CharacterPack, network, IL
python3 scripts/run_savedumps.py
python3 scripts/parse_prefs.py
python3 scripts/decode_characterpack.py
python3 scripts/network_scan.py
python3 scripts/il_verify.py
# Phase 4: isolated runtime validation (BepInEx; see analysis/09-runtime-validation.md)
bash runtime/bepinex-validation/build-plugin.sh
bash runtime/bepinex-validation/run-observe-save.sh
bash runtime/bepinex-validation/run-lan.sh
python3 scripts/record_runtime_validation.py
# Offline staging + Unity batchmode Editor compile (fresh source-only stage; first run can take minutes)
python3 scripts/unity_first_compile.py
# Repair + full fresh validation/build/launch of the working copy (run after any reset)
python3 scripts/complete_unity_project.py
python3 scripts/unity_validate_and_build.py
# Multi-platform builds (Windows, macOS, Android, iOS) + static verification (fresh Library per target):
python3 scripts/unity_build_platforms.py
# Re-verify existing multi-platform artifacts without rebuilding:
python3 scripts/unity_build_platforms.py --verify-only
# Rendered main-menu probe (headless gamescope; isolated temp HOME seeded from samples/saves):
python3 scripts/unity_main_menu_probe.py
python3 scripts/unity_cached_reopen_check.py
# Cached-only validation with --no-fresh (keeps the fresh reports intact):
python3 scripts/unity_validate_and_build.py --no-fresh --skip-build --skip-launch \
  --validation-report reports/unity-cached-validation.json \
  --validation-log logs/unity-cached-validation.log
# Optional interactive GUI scene-open evidence in an off-screen gamescope XWayland display:
rm -rf /tmp/sor-unity-gui-config
mkdir -p /tmp/sor-unity-gui-config/unity3d
ln -s "$HOME/.config/unity3d/Unity" /tmp/sor-unity-gui-config/unity3d/Unity
XDG_CONFIG_HOME=/tmp/sor-unity-gui-config gamescope --backend headless -W 1280 -H 800 -w 1280 -h 800 -- \
  ~/Unity/Hub/Editor/2022.3.60f1/Editor/Unity \
  -openfile "$PWD/runtime/unity-project/ExportedProject/Assets/Scenes/StartScreen.unity" \
  -logFile "$PWD/logs/unity-interactive-open.log"
# Capture the window on DISPLAY=:1, close through File > Exit, remove /tmp/sor-unity-gui-config, then record:
python3 scripts/record_unity_interactive_open.py \
  --window-title "Unity - ExportedProject - StartScreen - Windows, Mac, Linux - Unity 2022.3.60f1 <OpenGL 4.5>" \
  --console-errors 0 --console-warnings 2 --exit-code 0 --exit-method "File > Exit menu"
# Phase 5: verification
python3 scripts/verify.py
```

Environment overrides used by scripts: `SOR_ROOT` (default `~/SoR-RE`), `SOR_GAME` (default
Steam install path; used by all scripts, including the build check, to select `Managed/*.dll`).
Observe and save runtime runs use `game-observe`/`game-save` with `-batchmode -nographics` and
the `SOR_VALIDATION_*` environment variables; `run-observe-save.sh` resets the isolated XDG
roots, runs both modes, dumps the saved files, and writes logs to `runtime/bepinex-validation/logs/`.
`run-lan.sh` resets the host/client XDG roots before its windowed host/client run on `127.0.0.1:7777`; the plugin accepts the default initial character in-process so no desktop input is needed.
Scripts and logs are kept for audit; no commits, pushes, PRs, or merges were made.

## Notes and limitations

- AssetRipper 2.0.0 was run headless on `127.0.0.1:51290`; its output is under
  `reconstructed/assetripper_unityproject/`. Installed binary SHA-256 values and Python package
  pins are in `reports/tool-provenance.json` (the release archive was not kept).
- The rebuilt Linux player boots to the rendered main menu under off-screen gamescope/OpenGL 4.5
  (`logs/unity-linux-main-menu.png`, `reports/unity-linux-main-menu.json`); gameplay input,
  gameplay/audio/UI behavior, and Play mode in the rebuilt player are not tested. Unity CLI 1.3.0 and Unity Editor 2022.3.60f1 are
  installed with a Unity Personal license. `scripts/stage_unity_project.py` resets the workspace
  project copy from the untouched export, replaces the 24 game DLLs with 24 game source
  assemblies (4,774 files, 24 asmdefs, 4,544 namespace conversions, 3 `csc.rsp`, 1 Rewired
  compatibility patch, 898 MonoScript refs rewritten from 17 mappings; 32 real support DLLs
  restored from original Managed after removing the empty AssetRipper `Unsafe.dll` dummy),
  stages 3,018 validated source files (with 2,348 namespace rewrites and 1,572 preserved script
  metas), 4 native `.so` plugins (57,369,192 bytes) with deterministic Linux-only metas, and 2
  `CharacterPack.dat` marker copies plus `CharacterPackPostBuild.cs`; it also repairs 358 WAV
  headers and the cursor meta (`reports/unity-staging.json`, `analysis/12-unity-offline-staging.md`).
  The source-only staged copy compiles and imports in batchmode with 0 script/import errors and
  12,528 imports
  (`scripts/unity_first_compile.py`, `reports/unity-first-compile.json`,
  `logs/unity-last-compile.log`). After `scripts/complete_unity_project.py` repairs the working
  copy (19 default ProjectSettings files including restored `ClusterInputManager.asset`,
  `MemorySettings.asset`, `PresetManager.asset`, and `VersionControlSettings.asset`; 35 real
  shaders; missing scripts mapped or removed with reasons; explicit Mono backend
  `scriptingBackend: {Standalone: 0}` and .NET Standard 2.1 API compatibility
  `apiCompatibilityLevelPerPlatform: {Standalone: 6}`; custom `defaultCursor` cleared to
  `{fileID: 0}` so cached `-batchmode -nographics` starts do not crash in
  `XcursorImageLoadCursor` (UUM-142569); `reports/unity-repairs.json`), fresh
  validation reports 4/4 scenes and 902/902 prefabs with 0 script errors, 0 import errors, 0
  missing scripts, 0 missing references, and 0 shader/material errors. The Linux player
  `StreetsOfRogueLinux.x86_64` + `StreetsOfRogueLinux_Data` builds with `Succeeded` and launches to
  the MainGame boot markers with `Loaded Character Pack DLC (Folder)`, 0 exceptions and 0
  missing-library fallback lines; GameController disables GOG Galaxy on Linux (no
  `GalaxyCSharpGlue` library exists for Linux) and AlienFX skips Windows-only LightFX; the
  original-game copy baseline still logs the pre-existing exception. Unity
  Editor validation/build use display batchmode; the defaultCursor repair makes cached
  `-batchmode -nographics` reopen safe, proven by two consecutive cached launches without
  deleting `Library/` (`scripts/unity_cached_reopen_check.py`, `reports/unity-cached-reopen.json`,
  `logs/unity-cached-reopen-root-cause.log`). Cached validation via `--no-fresh` also passed with
  `Library/` kept (`reports/unity-cached-validation.json`, `logs/unity-cached-validation.log`;
  4/4 scenes, 902/902 prefabs, 0 errors). A historical interactive graphical Editor check (run
  before the final source-only reset) was launched through Unity CLI `-openfile` in an off-screen
gamescope XWayland display (`1280 x 800`) and loaded
  `Assets/Scenes/StartScreen.unity` (project load 8.02 s, scene opening 3.24 s) with no crash,
  0 Console errors, 2 LeanTween deprecation warnings, and clean exit code 0
  (`reports/unity-interactive-open.json`, `logs/unity-interactive-open.log`,
  `logs/unity-interactive-open.png`, `logs/unity-interactive-open-console.png`).
  The player launch keeps display variables for UUM-156559 (`reports/unity-project-validation.json`,
  `reports/unity-linux-build.json`, `reports/unity-linux-launch.json`,
  `reports/unity-linux-main-menu.json`, `analysis/13-unity-project-repair-and-player.md`). The
  off-screen GPU main menu of the built player is captured in `logs/unity-linux-main-menu.png`;
  other screens, Play mode, gameplay input, and audio/UI interaction were not tested; prefab
  anchors differ from original path IDs, 14 font
  textures are placeholders, and 0 Mesh objects exist in serialized data. AssetRipper's hybrid
  script export contains 2,936 Assembly-CSharp `.cs` + 82 Assembly-CSharp-firstpass `.cs` + 1
  patch (3,019 total). The rebuilt managed assemblies were also run in an isolated workspace copy;
  see `analysis/10-rebuild-readiness.md`, `analysis/08-coverage-gaps.md`, and
  `reports/rebuilt-code-runtime-test.json`.
- `src/raw` holds 7,805 decompiled `.cs` files plus 26 `.csproj` files and 1 XML doc file (7,832
  files total), byte-identical to fresh `ilspycmd -p` output; `analysis/src-raw-ilspy.sha256`
  records the hashes. `scripts/build_check.py` copies `src/raw` to `runtime/build-check-src/`,
  applies the 167 deterministic source patches in `reports/build-check-patches.json`, generates
  the 26 project files from `analysis/build-check-projects.json` with the `SOR_GAME` Managed path,
  and builds all 26 projects without modifying `src/raw`. Build `obj/` and `bin/` directories live
  under `runtime/build-check-src`. `scripts/build_check_patches.py` regenerates the patch
  manifest and project configuration from the two trees; `scripts/build_check.py` writes
  `logs/build_check.log` and `logs/build_<assembly>.log`, and `scripts/verify.py` writes
  `logs/verify.log`. The old `runtime/build-check-artifacts/` tree was removed; it is not used by
  the current flow.
- Runtime validation's network evidence is limited to the filtered `ss` socket snapshots
  recorded in `runtime/bepinex-validation/logs/lan-ss.txt`; it does not exercise Steam/Galaxy/EOS
  services, lobby matchmaking, external network play, or a full gameplay session. LAN runs use a
  windowed process because Mirror treats a null graphics device as headless and auto-starts a
  server. Derived scope and findings are in `analysis/09-runtime-validation.md` and
  `analysis/08-coverage-gaps.md`.
- Multi-platform limits (ÉTAPE 19): Linux keeps its runtime-validated pipeline. Windows was smoke-tested only under Wine 11.23 (no native Windows host; LightFX.dll fallback lines are logged by AlienFX). macOS was not launched and its `.app` is not signed/notarized. Android was tested on an unlocked HONOR NLA-LX1 (Android 15, arm64-v8a): cold start, landscape 1600x720 menu, Options > Graphics 1600x720 and Done without broken prompt, 37 `.dat` installed, 32 characters (26 base + 6 Character Pack DLC) in character select, saves written; gameplay, touch controls and FPS were not verified (no Unity logcat lines in the release build, evidence is screenshots + files), and touch gameplay controls are absent (only Rewired UI touch support exists). iOS output is an unsigned Xcode project: compiling the IPA, signing and running require macOS + Xcode (build/sign steps in `OPTIM_LOG.md` ÉTAPE 19). Rewired platform libraries exist only for Linux; other targets fall back to Unity input with limited controller support. No real mobile 60 FPS measurement was made. The historical `scripts/verify.py` suite still reports 6 failures out of 26 (BepInEx runtime/rebuilt-code hashes against the drifted live game/save files, historical staging/compile reports predating the offline/multi-platform edits, and interactive GUI prefs evidence); the checks for repairs, Unity project validation, Linux player build/launch and reports integrity pass.
- Remaining gaps, including absent sample custom-content files and platform-service coverage,
  are listed in `analysis/08-coverage-gaps.md`.
