# 00 — Target, scope, and method

## Target

| Item | Value |
|---|---|
| Game | Streets of Rogue (Steam app `512900`, DLC Character Pack app `1285810`) |
| Steam buildid | `19266903` |
| Platform | Native Linux x86_64, Mono backend |
| Unity version | `2022.3.60f1` (revision `5f63fdee6d95`) |
| Game install | `~/.local/share/Steam/steamapps/common/Streets of Rogue` |
| Unity data directory | `StreetsOfRogueLinux_Data/` |
| Live Linux save directory | `~/.config/unity3d/Streets of Rogue/Streets of Rogue` |
| Personal workspace | `~/SoR-RE` (all outputs; nothing written to the game or live saves) |

Scope: reverse-engineer the shipped game files on this machine for personal use. The work is
primarily static, plus an isolated BepInEx 5.4.23.6 runtime validation pass (boot/menu, save/load,
WorldData, and LAN host/client on `127.0.0.1:7777`). Steam/Galaxy/EOS native paths were blocked;
captured socket evidence and derived scope are in `reports/runtime-validation.json` (filtered `ss`
snapshots, not a packet capture), and the original game install and live saves were not modified.

### Key input hashes (observed)

| File | SHA-256 |
|---|---|
| `StreetsOfRogueLinux_Data/Managed/Assembly-CSharp.dll` | `c6192078ee1a2fdecb8f4e3c9b7258e23f666588880348dcd8a05c0b2fca77b1` |
| `StreetsOfRogueLinux_Data/Managed/Assembly-CSharp-firstpass.dll` | `b4a9b5a85fd34f102bb0d294a3fb307b40addfddd2a8a42b0c0e55bc8cb59ca8` |
| `Character Pack/CharacterPack.dat` | `02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec` |
| Sample `CloudData/SavedGame.dat` | `6865f2a150463fcfb3b8d68607f38c305acf07449f6def1ceee9ac3c6b415e15` |
| Sample `CloudData/GameUnlocks.dat` | `196fb91b2b5c1760fc0208c29c94edcb446c0dd321b554b4a93be941f3f2bcf4` |
| Sample `CloudData/GameSettings.dat` | `1082fe59d1ee5ed889e52215831cc1ea8aaab52d353a1d2737d189a0b7a45a2d` |
| Sample `TechSettings.dat` | `4defa127ada5384ab53a23d0984688df164014611c2ffeff01d60aecaadd855b` |

The complete before-manifests are `analysis/hashes-before-game.sha256` (239 files) and
`analysis/hashes-before-saves.sha256` (15 sample files: 14 save-side files plus
`CharacterPack.dat`). After-manifests and the compare result are in
`analysis/hashes-after-{game,saves}.sha256` and `reports/verification.json`. The 14 live
save-data files match the sample hashes. The live save folder also holds 8 non-save files
(`Player.log`, `Player-prev.log`, and 6 Unity Analytics files) that were not in the pre-session
manifest; their hashes and mtimes (all predating session start) are recorded in
`reports/live-save-snapshot.json`.

## What was built

| Area | Result | Location |
|---|---|---|
| Decompiled C# | All 26 game assemblies, 7,805 `.cs` files (67 MB) | `src/raw/<assembly>/` |
| Code index | 11,422 types, 67,308 fields, 95,512 methods across 26 assemblies | `analysis/02-code-index.jsonl` (copy of `analysis/code-index.jsonl`) |
| Asset inventory | 181,372 serialized objects in 11 Unity data files, exact count match | `analysis/03-assets-inventory.csv` (copy of `analysis/assets-inventory.csv`) |
| Typed MonoBehaviour data | 48,365 decoded by UnityPy/TypeTreeGenerator + 367 retry records from AssetRipper YAML; 386 original failures accounted for (365 retried + 21 missing scripts) | `data/monobehaviours.jsonl.gz`, `data/monobehaviours_retry.jsonl.gz` |
| Extracted game assets | 1,118 PNG textures, 1,082 PNG sprites, 419 WAV audio (795 MB), 31 text files, 14 TTF fonts; 0 errors | `assets/` |
| AssetRipper reconstruction | 13,054 files under `reconstructed/assetripper_unityproject/` (12,906 files in `ExportedProject`): Unity project export + 204 DLLs, 4 scenes, 902 prefabs, 1,345 `.asset`, 1,115 PNG, 419 WAV, 14 TTF, 31 TXT, 3,019 `.cs` (2,936 Assembly-CSharp + 82 firstpass + 1 patch) | `reconstructed/assetripper_unityproject/` |
| ScriptableObjects and tables | 32 SO classes (13 with instances), 245 recovered SO instances, 25 JSON table files, 8 Google2u localization tables with 5,228 rows | `data/scriptableobjects.jsonl.gz`, `data/tables/`, `data/data-tables-summary.json` |
| Save/custom-content dumps | 12/12 sample files deserialized with Mono BinaryFormatter (exit 0); 37-class schema | `data/saves/`, `analysis/save-schema.json` |
| CharacterPack.dat | Header/payload analysis, DLC loader proof, working-copy transforms | `data/characterpack/`, `analysis/05-characterpack-custom-content.md` |
| Network/platform catalog | 659 attributed RPC/callback methods, 176 SyncVars, 82 NetworkBehaviours, 28 message types, 176 URLs | `analysis/network-catalog.json`, `analysis/network-urls.json` |
| IL verification | 13/13 critical types verified with pattern checks | `analysis/il-verify-summary.json`, `analysis/il-verify/` |
| Build check | 26/26 assemblies build cleanly with `dotnet build` from a fresh patched copy (167 deterministic source patches plus 26 generated project files); `src/raw` byte-identical to fresh ILSpy output | `reports/build-check.json`, `reports/build-check-patches.json`, `analysis/build-check-projects.json`, `analysis/src-raw-ilspy.sha256`, `logs/build_<asm>.log` |
| Runtime validation | BepInEx 5.4.23.6 + 44-patch validation plugin; boot/menu, save/load + WorldData round-trip, LAN host/client on `127.0.0.1:7777` | `runtime/bepinex-validation/`, `reports/runtime-validation.json`, `analysis/09-runtime-validation.md` |
| Rebuilt-code runtime test | 26 rebuilt assemblies staged in a workspace copy; baseline/rebuilt plain launches load a scene; observe/save runs exit 0 with 44/44 patches, save load and WorldData round-trip; original install unchanged | `scripts/test_rebuilt_code.py`, `reports/rebuilt-code-runtime-test.json`, `logs/rebuilt-code-runtime-test.log`, `analysis/10-rebuild-readiness.md` |
| Unity Editor install and staged compile | Unity CLI 1.3.0, Unity Editor 2022.3.60f1, and Unity Personal license installed; source-only staged workspace copy contains 24 game source assemblies under `Assets/GameAssemblies/` (4,774 source files, 24 asmdefs, 4,544 namespace conversions, 3 `csc.rsp`, 1 Rewired compatibility fix; 24 original game DLLs/metas removed, the empty AssetRipper `System.Runtime.CompilerServices.Unsafe.dll` dummy removed, 32 real support DLLs restored from original Managed, 17 MonoScript mappings / 898 rewritten references), 3,018 validated script source files with 2,348 C# 9 namespace rewrites, 4 native `.so` plugins (57,369,192 bytes) with deterministic metas, two `CharacterPack.dat` copies plus the Editor post-build helper, and 358 WAV/cursor repairs; batchmode compiled all 27 script assemblies and imported 12,528 assets with 0 script/import errors | `analysis/11-unity-install-and-first-compile.md`, `analysis/12-unity-offline-staging.md`, `scripts/stage_unity_project.py`, `scripts/unity_first_compile.py`, `reports/unity-staging.json`, `reports/unity-first-compile.json`, `logs/unity-last-compile.log`, `logs/unity-fresh-compile.log`, `runtime/unity-project/ExportedProject/` |
| Unity repair, validation, build, and player launch | Working copy repaired (4 default ProjectSettings restored, 35 real shaders, 20 missing-script references plus 1 unresolved GUID component removed with reasons (no `Mirror.NetworkRigidbodyUnreliable2D` substitution)); fresh Editor validation loaded 4/4 scenes and 902/902 prefabs with 0 missing scripts, 0 missing references, 0 shader/material errors; source-only Linux player build Succeeded with 26 source-compiled assemblies and 4 deployed native plugins, launch reached MainGame boot markers with Character Pack DLC loaded, and a seeded off-screen gamescope probe rendered the real main menu with OpenGL 4.5 | `reports/unity-repairs.json`, `reports/unity-project-validation.json`, `reports/unity-linux-build.json`, `reports/unity-linux-launch.json`, `reports/unity-linux-main-menu.json`, `logs/unity-linux-main-menu.png`, `analysis/13-unity-project-repair-and-player.md` |
| Verification | Automated assertions and hash comparison | `scripts/verify.py`, `reports/verification.json` |

A full Unity player rebuild is validated from the repaired working copy; the off-screen main
menu renders under gamescope/OpenGL 4.5, while gameplay input and other rendered screens are not tested. Unity CLI `1.3.0` and Unity Editor `2022.3.60f1` are installed
with an active Unity Personal license. The working copy at
`runtime/unity-project/ExportedProject` is recreated from the untouched original export by
`scripts/stage_unity_project.py`: it replaces the 24 original game DLLs with 24 game source
assemblies under `Assets/GameAssemblies/` (4,774 source files, 24 asmdefs, 4,544 namespace
conversions, 3 `csc.rsp`, 1 Rewired compatibility fix, 17 MonoScript mappings / 898 rewritten
references; 32 real support DLLs restored from original Managed after removing the empty AssetRipper Unsafe.dll dummy), stages 3,018 validated script source files with 1,572
preserved script metas and 2,348 C# 9 namespace rewrites, 4 native Linux `.so` plugins
(57,369,192 bytes) with deterministic Linux-only metas, and the CharacterPack.dat marker
(390,260 bytes) at the project root and in StreamingAssets with the `CharacterPackPostBuild`
Editor helper. It also repairs 358 WAV headers and the default cursor meta. The source-only
staged copy compiles all 27 script assemblies and imports cleanly in batchmode with 0
script/import errors and 12,528 imports (`reports/unity-staging.json`,
`reports/unity-first-compile.json`, `analysis/12-unity-offline-staging.md`). `scripts/complete_unity_project.py` then repaired the
remaining gaps: restored `ClusterInputManager.asset`, `MemorySettings.asset`,
`PresetManager.asset`, and `VersionControlSettings.asset` (19 defaults / 22 ProjectSettings
files after every fresh staging reset; the historical interactive GUI open created
`PackageManagerSettings.asset`, giving 23 files in that working copy), replaced all 35 dummy
shaders with real shaders, and mapped/removed the missing-script
components (`reports/unity-repairs.json`). Fresh validation of every scene/prefab (0 script
errors, 0 import errors, 0 missing scripts/references, 0 shader/material errors), the Linux
standalone build (Succeeded), launch to the MainGame boot markers with `Loaded Character Pack
DLC (Folder)`, and the seeded off-screen main-menu render (`logs/unity-linux-main-menu.png`) are
recorded in `reports/unity-project-validation.json`, `reports/unity-linux-build.json`,
`reports/unity-linux-launch.json`, `reports/unity-linux-main-menu.json`, and
`analysis/13-unity-project-repair-and-player.md`. A historical interactive graphical Editor
check (run before the final source-only reset) opened the real scene
`Assets/Scenes/StartScreen.unity` in the then-cached project without a crash via Unity CLI
`-openfile` (`reports/unity-interactive-open.json`); GUI reopen of the final source-only project
was not retested, and Play mode, gameplay input/rendering, and audio/UI remain untested; prefab anchors are reconstructed, 14 font textures are
placeholders, and 0 Mesh objects exist in serialized data. The rebuilt-code runtime test shows
that the 26 rebuilt managed assemblies load and run in the original Unity Mono runtime. Details
and next steps are in `analysis/10-rebuild-readiness.md`.

## Tools and versions used

| Tool | Version / install | Purpose |
|---|---|---|
| ilspycmd | `9.1.0.7988` (`~/.local/bin/ilspycmd`) | Decompile all 26 assemblies; IL disassembly for verification |
| CodeIndex | .NET 9 console app in `scripts/CodeIndex` | Metadata index from `System.Reflection.Metadata` |
| AssetRipper | `2.0.0` free headless (`~/.local/share/re-tools/assetripper/2.0.0/`; binary SHA-256 and version receipt in `reports/tool-provenance.json`) | Unity project/YAML reconstruction and MonoBehaviours retry |
| UnityPy | `1.25.3` in `~/SoR-RE/venv` | Unity object inventory, asset extraction, MonoBehaviour dump |
| TypeTreeGeneratorAPI | `0.0.10` in `~/SoR-RE/venv` | Generated typetrees from `Managed/` DLLs for MonoBehaviour decoding |
| Pillow | `12.3.0` in `~/SoR-RE/venv` | Image export |
| Mono / mcs | Mono 6.12 | `SaveDump.exe` helper with BinaryFormatter and runtime reflection; compile the BepInEx validation plugin |
| BepInEx | `5.4.23.6` Linux x64 (`runtime/bepinex-validation/download/BepInEx_linux_x64_5.4.23.6.zip`) | Isolated runtime validation plugin host |
| PyYAML | `6.0.4` (system `python3`) | Parse AssetRipper YAML in `scripts/retry_monobehaviours.py` |

## Deliverable map

- `README.md` — workspace guide and reproduction commands.
- `analysis/00-target.md` — this file.
- `analysis/01-architecture.md` — high-level game architecture and anchors.
- `analysis/subsystems/*.md` — five subsystem notes.
- `analysis/02-code-index.jsonl` — full type/field/method/attribute index.
- `analysis/03-assets-inventory.csv` — every serialized Unity object.
- `analysis/04-formats-save-settings.md` — save, settings, prefs and backup formats.
- `analysis/05-characterpack-custom-content.md` — CharacterPack.dat and custom content formats.
- `analysis/06-network-platform.md` — Mirror catalogue, URLs, Steam/Galaxy/EOS/Twitch/community flows.
- `analysis/07-evidence-ledger.md` — evidence per finding and confidence.
- `analysis/08-coverage-gaps.md` — known gaps and unresolved items.
- `analysis/09-runtime-validation.md` — isolated BepInEx runtime validation (boot, save/load, LAN host/client; generated from the report).
- `analysis/10-rebuild-readiness.md` — full-rebuild gaps and rebuilt-code runtime test.
- `analysis/11-unity-install-and-first-compile.md` — Unity install, license, and compile history.
- `analysis/12-unity-offline-staging.md` — offline staging of the 24 game source assemblies, validated script source, native plugins, and Character Pack, with C# 9 repair and source-only staged compile evidence.
- `reports/unity-staging.json` — staged working-copy manifest with hashes, aggregate source/meta digests, and counts.
- `analysis/original-export.sha256` — content-hash baseline manifest of the 12,906 original export files.
- `analysis/src-raw-ilspy.sha256` — SHA-256 manifest of the 7,832 pristine ILSpy files in `src/raw`.
- `reports/build-check-patches.json` — deterministic source patches applied to the build-check copy.
- `analysis/build-check-projects.json` — per-project target-framework and reference changes used to generate the build-check `.csproj` files.
- `scripts/build_check_patches.py` — regenerates the patch manifest and project configuration from `src/raw` and the patched copy.
- `reports/rebuilt-code-runtime-test.json` — rebuilt-code runtime test, project gap metrics, and hash checks.
- `scripts/test_rebuilt_code.py` — stages rebuilt DLLs in a workspace copy and runs the baseline, rebuilt, observe, and save tests.

## Rules respected

- Original game install and live save files were not modified; runtime runs used workspace game copies and isolated XDG save roots.
- Only workspace copies (`samples/`) were deserialized or transformed.
- Analysis scripts made no requests to game/community/Steam endpoints; runtime LAN used `127.0.0.1:7777`, captured socket evidence is recorded as filtered `ss` snapshots in `reports/runtime-validation.json` (not a packet capture), and Steam/Galaxy/EOS native paths were blocked.
- Nothing was committed, pushed, or merged.
