# 12 — Offline Unity staging, source conversion, and C# 9 repair

Date: 2026-12-17. Scope: stage all 26 game assemblies as Unity source (the 24 former DLL-only
assemblies plus the two script assemblies), native Linux `.so` plugins, Character Pack marker,
and supporting source into the AssetRipper Unity project working copy offline, repair what can be
repaired without Unity, and verify a fresh Editor batchmode import and source-only Linux player
build. The original Steam install, live save directory, and original AssetRipper export were not
modified.

## 1. Deliverables and ownership

- `scripts/stage_unity_project.py` recreates `runtime/unity-project/ExportedProject` from the
  untouched original export by default and applies all staging and offline repairs. It writes
  `reports/unity-staging.json` with game-source counts, asmdef/csc.rsp/compatibility-fix
  records, MonoScript reference mappings, native-plugin hashes, per-assembly aggregate
  source/meta tree digests, the original-export tree digest, and errors.
- `analysis/original-export.sha256` is the content-hash baseline for the original export:
  12,906 file lines (`sha256  path`), tree digest
  `318b6553939e969122151f270c6939b4df30874d89da0ba90f2c62ca53beff2e`. Staging computes the
  tree digest (`tree_sha256`) before and after itself and fails if either differs from this
  baseline; `scripts/verify.py` repeats the check.
- `scripts/unity_first_compile.py` calls `stage_unity_project.stage_offline`, compiles the staged
  copy in Unity Editor `2022.3.60f1` batchmode, re-measures the working copy after the compile,
  and writes `logs/unity-last-compile.log` and `reports/unity-first-compile.json`.
- The untouched original export remains
  `reconstructed/assetripper_unityproject/ExportedProject` with `12,906 files` and
  `13,054 entries` (directories included) and no `Library/`.

## 2. Game assemblies as source (24 source assemblies, 4,774 files)

All 24 former DLL-only game assemblies are converted to Unity source projects under
`Assets/GameAssemblies/<assembly>/`. The 24 original `Assets/Plugins/<assembly>.dll` and
`.dll.meta` files are removed from the working copy, leaving 32 real support DLLs restored
byte-for-byte from the original game's Managed directory and their unchanged metas
(`Assets/Plugins` has 32 plugin DLLs total; the empty AssetRipper
`System.Runtime.CompilerServices.Unsafe.dll` dummy is removed). The 24 source assemblies keep
their original assembly names and the existing internal dependency graph: each has one
`<assembly>.asmdef` (with `autoReferenced` enabled so `Assembly-CSharp` can reference the source
assemblies, and internal `.asmdef` references where the old `.csproj` referenced another game
assembly; `unsafe` is enabled only for `GalaxyCSharp`, `Mirror`, and `Rewired_Linux`). Every staged file and folder has a deterministic `.meta`; GUIDs
use the seed `SoR-RE unity game source:<project-relative path>`.

The 24 source assemblies are: `AlienFXManagedWrapper3.5`, `AstarPathfindingProject`,
`GalaxyCSharp`, `Mirror`, `Mirror.Authenticators`, `Mirror.BouncyCastle.Cryptography`,
`Mirror.Components`, `Mirror.Examples`, `Mirror.Transports`, `Newtonsoft.Json`,
`Pathfinding.ClipperLib`, `Pathfinding.Ionic.Zip.Reduced`, `Pathfinding.Poly2Tri`,
`Purchasing.Common`, `Rewired_Core`, `Rewired_Linux`, `SimpleWebTransport`, `SonyPS4SavedGames`,
`Telepathy`, `TwitchChatter`, `XInputDotNetPure`, `cInput`,
`com.rlabrecque.steamworks.net`, and `kcp2k`. They total 4,774 `.cs` files from
`runtime/build-check-src/<assembly>` (each tree's generated MonoScript registry file is excluded).

Source-only conversion changes applied by `scripts/stage_unity_project.py`:

- **File-scoped namespaces**: 4,544 game-source files use C# 10 file-scoped namespaces; they are
  deterministically rewritten to C# 9 block namespaces, matching the validated script source
  (2,348 files).
- **C# 11 unsigned right shift**: `Pathfinding.ClipperLib` (`Int128.cs` uses `>>>=`),
  `Pathfinding.Ionic.Zip.Reduced`, and `Mirror.BouncyCastle.Cryptography` use `>>>`; each gets a
  `csc.rsp` with `-langversion:preview` plus a deterministic `DefaultImporter` `.meta`.
- **Rewired pointer compatibility**: the unused `Rewired_Linux/PGWhFwizDwKKzPkovWcsQcfVDcMB.cs`
  generic pointer getter/setter is patched to use `Marshal.PtrToStructure<_0001>` and
  `Marshal.StructureToPtr`.
- **Serialized MonoScript references**: 17 distinct DLL MonoScript mappings (from a Unity Editor
  mapping pass over 444 MonoScript rows, stored in `reports/unity-dll-script-map.tsv` and
  `analysis/unity-dll-script-refs.json`) are rewritten from old DLL GUID/fileID references to the
  source `.cs` GUID with `fileID: 11500000`. Staging rewrites 898 original references in 653
  serialized files; `scripts/complete_unity_project.py` later removes all 21 broken missing-script
  components with reasons and does not map them to `Mirror.NetworkRigidbodyUnreliable2D`; the
  898 rewritten references remain unchanged. Zero old game DLL MonoScript GUID references remain.

`reports/unity-staging.json` records per-assembly source/meta tree digests and aggregate
digests; `scripts/verify.py` recomputes them from the live working copy and from the source tree.

## 3. Validated script source (3,018 files)

The validated source comes from `runtime/build-check-src/{Assembly-CSharp,Assembly-CSharp-firstpass}`,
the patched ILSpy tree that passed the 26/26 `dotnet build` check. Its normalized paths (namespace
dots in directory names converted to path separators) match the export script paths exactly. All
`3,018` `.cs` files (`2,936` Assembly-CSharp + `82` Assembly-CSharp-firstpass) are written over the
export scripts in place:

- `1,572` existing `.cs.meta` files (`1,515` + `57`) are preserved byte-for-byte, keeping the 386
  resolved serialized script GUID references valid.
- Each source tree's one generated file, `UnitySourceGeneratedAssemblyMonoScriptTypes_v1.cs`, is
  excluded from staging (as it was absent from the AssetRipper export), so there are no extra or
  missing script paths.
- The staged source contains 0 old explicit property-accessor calls, 0
  `CollisionDetectionMode2D.None` uses, and 0 public Mirror override methods; those earlier
  AssetRipper-script fixes are no longer needed.

### C# 9 compatibility repair (2,348 files)

The first staged Unity compile failed with 192 `CS8773` errors in 64 `Assembly-CSharp-firstpass`
files: ILSpy 9 emits C# 10 file-scoped namespaces (`namespace X;`), but Unity 2022.3 uses C# 9.
The staging script deterministically rewrites file-scoped declarations to block-scoped namespaces
(`namespace X` followed by `{` and a closing `}` at end of file). This affected `2,348` files:
`2,284` in `Assembly-CSharp` and `64` in `Assembly-CSharp-firstpass`; 670 global-namespace files
were unchanged. The `runtime/build-check-src` tree stays untouched; the transformation is applied
only to the staged working-copy source and is re-checked byte-for-byte on every validation.
`reports/unity-staging.json` records aggregate digests per assembly
(`staged_tree_sha256`, `preserved_meta_tree_sha256`) so the staged source and preserved script
meta snapshots can be attested from the manifest alone. The failed and corrected trial logs are
kept as `logs/unity-staged-compile-test.log` and `logs/unity-staged-compile-test2.log`.

## 4. Native Linux plugins (4 files, 57,369,192 bytes)

The four original native plugins are copied from the game's `StreetsOfRogueLinux_Data/Plugins`
directory into the working copy with deterministic Linux-only `.meta` files (GUIDs derived from
SHA-256 of the target path). `Assets/Plugins/x86_64/` holds the three x86_64 libraries and
`Assets/Plugins/ARM64/` holds the aarch64 library, matching Unity's desktop plugin layout.

| File | Arch | Bytes | SHA-256 | Deterministic GUID |
|---|---|---:|---|---|
| `Assets/Plugins/x86_64/libEOSSDK-Linux-Shipping.so` | `x86_64` | 28,493,432 | `5d06b940d1d67736db2df3ce81520424b55b1fc0924bfc2f88ef7c06dc3c8a5c` | `c1c51f805ad5a4a583354a51102fdb8e` |
| `Assets/Plugins/x86_64/libRakNet.so` | `x86_64` | 2,648,656 | `c087e1faaa38b97cc16ad13c84a360fe121e1d4d9f5fc11ed8e833a5beeb2e0b` | `2eda6b488ab561cc82193a1e34ca9cc2` |
| `Assets/Plugins/x86_64/libsteam_api.so` | `x86_64` | 391,056 | `f2bdc356e6fdef0cf1bb51e0a71152f26446b7bcb8e2182fcd8c070aa50c3c7a` | `f4102d968bde495a304b594304c8cce6` |
| `Assets/Plugins/ARM64/libEOSSDK-LinuxArm64-Shipping.so` | `ARM64` | 25,836,048 | `cc51a1d97be28927ffe8327e18f73605e62903d6d05ece14a24d57736554a7de` | `7ae27f21944ae8952133d8b97d9b8026` |

Every meta uses `PluginImporter` with `Any` disabled, `Editor` disabled, and
`Standalone: Linux64` enabled with CPU `x86_64` or `ARM64` respectively (recorded in the
staging report as `Standalone:Linux64:x86_64` or `Standalone:Linux64:ARM64`). Editor loading stays
disabled so batchmode Editor startup does not load Steam/EOS/RakNet native code; Unity's desktop
plugin importer supports both x86_64 and ARM64 for Linux64 and places the selected plugin under
`Plugins/x86_64` or `Plugins/ARM64` in a Linux player build. Validation parses the actual
`.meta` text (`platformData` entries) and checks that `Any` is disabled, `Editor` is disabled,
and `Standalone: Linux64` is enabled with the expected CPU; the report records those parsed
fields instead of trusting the generator. The final fresh compile confirmed that Unity accepted
and preserved all four deterministic metas byte-for-byte.

## 5. Character Pack marker and post-build helper

`Character Pack/CharacterPack.dat` (`390,260` bytes, SHA-256
`02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec`) is staged at two working-copy
paths:

- `Character Pack/CharacterPack.dat` (project root, next to the exported project for Editor use).
- `Assets/StreamingAssets/Character Pack/CharacterPack.dat` (copied into the player's
  `StreamingAssets` by Unity).

`Assets/Editor/CharacterPackPostBuild.cs` adds an `IPostprocessBuildWithReport` callback that
copies the marker from the project root (or StreamingAssets fallback) to
`<player directory>/Character Pack/CharacterPack.dat`, matching the runtime check in
`SteamGog.DlcInstalled` (`Path.GetFullPath(".") + "/Character Pack/CharacterPack.dat"`). Its
deterministic `.cs.meta` GUID is `97ec76c7cf3a36cbb03ea89f70aeb353` and is unchanged. The helper
compiles into `Assembly-CSharp-Editor.dll`. In the later build pass the callback ran; Unity
2022.3 batchmode still reports `report.summary.result == BuildResult.Unknown` inside the callback
(it becomes `Succeeded` only after `BuildPlayer` returns), so the helper was updated to skip only
`Failed`/`Cancelled`. The build log records `[CharacterPackPostBuild] copied` and
`reports/unity-linux-build.json` verifies the root copy (390,260 bytes, SHA-256
`02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec`) plus the StreamingAssets
copy (`analysis/13-unity-project-repair-and-player.md`).

## 6. Offline repairs and deterministic staging

Applied by `scripts/stage_unity_project.py` on every fresh copy:

1. Removed the 24 game DLLs and their metas, and staged 24 source assemblies (4,774 files, 24
   asmdefs, 4,774 source metas, 3 `csc.rsp` files with metas, 1 Rewired compatibility patch). The
   empty AssetRipper `System.Runtime.CompilerServices.Unsafe.dll` dummy and its meta are removed;
   all 32 support DLLs are restored byte-for-byte from the original game's `Managed`
   directory, with their 32 export metas unchanged.
2. Rewrote 898 MonoScript references from 17 old game DLL mappings to source script GUIDs.
3. Staged 3,018 validated script source files, preserved 1,572 script `.cs.meta` files, and
   converted 2,348 file-scoped namespaces to C# 9 block namespaces.
4. Staged 4 native `.so` plugins and wrote 4 deterministic Linux-only `.so.meta` files.
5. Staged 2 CharacterPack marker copies plus `CharacterPackPostBuild.cs` and its deterministic
   `.cs.meta`.
6. Repaired 358 zero-sized WAV RIFF/data headers in `Assets/AudioClip` (419 WAV files total;
   0 zero headers remain; valid files untouched).
7. Changed `textureCompression` from 2 to 0 in `Assets/Texture2D/NormalCursor.png.meta` so the
   default cursor imports uncompressed. Later fresh Editor validation/build runs use `-batchmode`
   without `-nographics` (display available) to keep the established flow; the cached `Library/`
   still crashed under `-nographics` because Unity `2022.3.60f1` on Linux calls
   `XcursorImageLoadCursor` for a custom default cursor (UUM-142569).
   `scripts/complete_unity_project.py` now clears `defaultCursor` in `ProjectSettings.asset` to
   `{fileID: 0}`, and
   `scripts/unity_cached_reopen_check.py` proves two cached `-batchmode -nographics` launches pass
   without removing or recreating `Library/` (inode/device and survival marker preserved;
   `reports/unity-cached-reopen.json`, `logs/unity-cached-reopen-root-cause.log`). Cached
   validation via `scripts/unity_validate_and_build.py --no-fresh` also passed with `Library/`
   kept (`reports/unity-cached-validation.json`). All Editor scripts share
   `scripts/unity_editor_launcher.py`. The built player uses `-batchmode -nographics` with
   `DISPLAY`/`WAYLAND_DISPLAY` kept to avoid UUM-156559.

## 7. Batchmode verification of the staged project

`python3 scripts/unity_first_compile.py` recreated the working copy, staged offline, removed
the 24 game DLLs, staged 24 game source assemblies, and became the final verified source-only
compile (run from a clean reset):

- Unity Editor `2022.3.60f1` batchmode (shared isolated launcher, without `-nographics`) exited
  `0` after 119.4 s.
- `12,528` imports started; `0 script errors`; 0 import errors; `5,715` compiler warnings
  (`CS8632` 2,544, `CS0649` 1,292, `CS0436` 740, `CS0618` 651, `CS0169` 202, and smaller
  counts); Tundra build success; clean batchmode exit; Unity Personal entitlement resolved.
- All 27 script assemblies compiled and were recorded: 24 game source assemblies plus `Assembly-CSharp.dll`
  (8,537,600 bytes,
  `a87f38f7a0eecec975e89048696a75ab66c3e0a69a7b1685bf061e22520fe925`),
  `Assembly-CSharp-firstpass.dll` (269,824 bytes,
  `7d528042f0ba038341d16bea73d15a93b30415b0b1dff82d47405b88bb84aee5`), and
  `Assembly-CSharp-Editor.dll` (9,216 bytes,
  `2d6927c713e52b563c27f5f8c0b06d652e095571514abeeb2b941bec0c9358c1`, containing the
  `CharacterPackPostBuild` type and `OnPostprocessBuild` callback). Per-assembly hashes are in
  `reports/unity-first-compile.json`.
- Staging attestations matched: original-export baseline tree digest
  `318b6553939e969122151f270c6939b4df30874d89da0ba90f2c62ca53beff2e`; game source aggregate
  `488312c826526401a8cfdf6a8be9d1e35169044de2e7f64c2a74de91e1f5b499`; game meta aggregate
  `f2bb1c524a42f17f891c21e55dcb64d07820b4ed9b27ea093f893cb8291fe579`; validated script source
  `staged_tree_sha256`
  `27e7b0f5b39e8ddc3577b13e1103edba070009323d15f73bcd586aaebc37a87e`; preserved script meta
  aggregate `preserved_meta_tree_sha256`
  `cf91a3cc4c721cb9c4caa576381103899cc6924a13256c7c30b12a902fa65f7c`.
- `Packages/packages-lock.json` has 32 dependencies; re-measuring the working copy after the
  compile returned zero errors, and every staged source file, asmdef, csc.rsp, meta, native
  plugin, marker, WAV repair, and cursor setting still matched `reports/unity-staging.json`.
  Zero game DLLs remain in `Assets/Plugins` (32 unchanged support DLLs restored from original Managed).

Evidence: `reports/unity-staging.json`, `reports/unity-first-compile.json`,
`logs/unity-last-compile.log` (plus the preserved earlier compile logs and the two staged trial
logs).

## 8. Offline gaps at staging time (closed by the repair pass)

These were measured in the staged working copy before the repair pass.
`scripts/complete_unity_project.py` closed the recoverable items;
`analysis/13-unity-project-repair-and-player.md` has the results. The source-only conversion
closed the former 24-DLL gap: all 24 game assemblies are now Unity source assemblies, and the
Linux player build has 26 source-compiled assemblies plus 4 deployed native plugins.

- At staging time, 35 of 35 exported `.shader` files were AssetRipper dummy stubs
  (`//DummyShaderTextExporter`). All 35 were replaced with real shader sources (24 legacy Light2D,
  4 tk2d, 6 SFSoftShadows, 1 custom unlit) and `LightBase.cginc` received a
  `PATH_TRACKING_SAMPLES` guard; validation reports 35 shader assets with 0 errors.
- At staging time, `20 missing-script` `m_Script: {fileID: 0}` references remained in 7
  prefab/scene files (`LevelEditorTileFull.prefab` 8, `MainGame.unity` 7, one each in
  `LevelEditorTile.prefab`, `LevelEditorTileAgentObject.prefab`, `XboxLiveServices.prefab`,
  `LevelEditorTileFloorBottom.prefab`, and `Resources/Lights.prefab`), plus one unresolved
  `XboxLiveServicesSettings` MonoScript GUID component. Result: all 21 removed with reasons (no
  `Mirror.NetworkRigidbodyUnreliable2D` mapping), 0 missing scripts and 0 `m_Script: {fileID: 0}`
  references left.
- Four default `ProjectSettings` files were absent from the original export:
  `ClusterInputManager.asset`, `MemorySettings.asset`, `PresetManager.asset`, and
  `VersionControlSettings.asset`. They are now restored with fresh-2022.3.60f1 content; a fresh
  reset working copy has 22 files (19 defaults + 3 extras).
  `PackageManagerSettings.asset` is not a `2022.3.60f1` default; the historical interactive GUI
  open created it in its working copy (23 files: 19 defaults + 4 extras), and the final fresh
  source-only staging reset again has 22 files. Validation/build succeeded without it.
  `ProjectSettings.asset` now has explicit Linux/Standalone overrides: Mono scripting backend
  (`scriptingBackend: {Standalone: 0}`) and .NET Standard 2.1 API compatibility
  (`apiCompatibilityLevelPerPlatform: {Standalone: 6}`); the Mono Linux player was rebuilt with
  that override and `Succeeded`.
- Remaining limits: prefab/scene anchors are reconstructed rather than original path IDs; 14 font
  textures are unreadable placeholders; 0 Mesh objects exist in serialized data; the Linux player
  build succeeded, reached MainGame boot markers, and rendered the off-screen OpenGL 4.5 main
  menu with seeded sample settings/unlocks (`reports/unity-linux-main-menu.json`,
  `logs/unity-linux-main-menu.png`); a historical interactive graphical Editor check (before the
  final source-only reset) opened `Assets/Scenes/StartScreen.unity` via Unity CLI `-openfile`
  with 0 Console errors (`reports/unity-interactive-open.json`), but GUI reopen of the final
  source-only project, Play mode, gameplay input, other rendered screens, and audio/UI tests
  have not been run.

Evidence for the closed gaps and player build/launch: `reports/unity-repairs.json`,
`reports/unity-project-validation.json`, `reports/unity-linux-build.json`,
`reports/unity-linux-launch.json`, `reports/unity-linux-main-menu.json`,
`reports/unity-cached-reopen.json`,
`reports/unity-cached-validation.json`, `reports/unity-interactive-open.json`,
`logs/unity-cached-reopen-root-cause.log` (plus `logs/original-player-vanilla-baseline.log`).
Next steps are tracked in `analysis/10-rebuild-readiness.md` and `analysis/08-coverage-gaps.md`;
`scripts/verify.py` now has 26 checks, including live repair verification, full validation counts,
source-only build/launch evidence (24 game source assemblies, 26 source-compiled assemblies,
4 deployed native plugins), cached reopen evidence, interactive GUI scene-open evidence, and the
source-only staging/compile reports.

## 9. Reproduce

```bash
cd ~/SoR-RE
python3 scripts/unity_first_compile.py         # fresh source-only staging + batchmode compile
python3 scripts/complete_unity_project.py      # required after the reset
python3 scripts/unity_validate_and_build.py    # fresh validation + Linux build + launch
python3 scripts/unity_cached_reopen_check.py        # two cached -nographics reopens
python3 scripts/unity_validate_and_build.py --no-fresh --skip-build --skip-launch \
  --validation-report reports/unity-cached-validation.json \
  --validation-log logs/unity-cached-validation.log   # cached validation, fresh reports intact
# After a graphical Editor scene-open check (Unity CLI -openfile on an off-screen gamescope display):
python3 scripts/record_unity_interactive_open.py \
  --window-title "Unity - ExportedProject - StartScreen - Windows, Mac, Linux - Unity 2022.3.60f1 <OpenGL 4.5>" \
  --console-errors 0 --console-warnings 2 --exit-code 0 --exit-method "File > Exit menu"
python3 scripts/verify.py
```

Constraints respected: the original Steam install, live save directory, original AssetRipper
export, and sample copies were not modified; no commits, pushes, PRs, or merges were made.
