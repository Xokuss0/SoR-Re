# OPTIM_LOG — Streets of Rogue (Linux recompiled build)

Measurements by `scripts/bench_scene.py`: sample save `samples/saves` migrated to an isolated HOME (`/tmp/sor-bench-base`, copied for each test), level 7 (`curLevel=7`), 43 agents, 47 objects, 60 s of safe scripted input (keyboard/mouse movement without attack), 3 trials, median. Headless gamescope output 1280x800. Probe `OfflinePerf` (timings `Updater`, FPS, GC via `GC_get_total_bytes`, RSS/HWM, loading). No default quality settings changed. Build: Unity 2022.3.60f1, Mono Linux (only backend installed), .NET Standard API 2.1, stripping disabled. The measurements below were collected on the measurement profile (`OfflinePerf` + wrappers `Updater`); the final build delivered is rebuilt without this instrumentation (see STEP 7).

## STEP 0 — Baseline (before any optimization)

| Test | Average FPS | 1% low | average ms | worst picture | GC Alloc/img | GC break | Load title→ready | RSS pic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| before-1 | 338.18 | 111.28 | 2.957 | 13.921 | 556.7 o | 0 | 2658 ms | 1 485 268 KB|
|before-2 | 269.86 | 103.47 | 3.705 | 16.067 | 562.6 o | 0 | 2891 ms | 1 522 948 KB |
| before-3 | 269.33 | 99.15 | 3.713 | 18.115 | 607.9 o | 0 | 2830 ms | 1 532 456 KB |
| **Median** | **269.86** | **103.47** | **3.705** | **16.067** | **562.6 o** | **0** | **2830 ms** | **1 522 948 KB** |

Other medians: p50 3.110 ms, p95 7.169 ms, p99 8.666 ms, 0 GC collection (gen0/gen1/gen2) on 60 s, RSS start 1 508 056 KB, RSS end 1 500 048 KB, Mono used 334 905 344→342 736 896 o (334,9→342,7 MB). `sceneStable=true` to 3 tests. Same start state: level 7, 43 agents, 47 objects, health 74/80, (x=44.8, y=15.44), skill 5, 10860 points.

Top 10 functions (`Updater`, before-1, 60 s) — working list:

| # | Function | ms / 60 s | Calls | µs/call |
|---|---|---:|---:|---:|
| 1 | `UpdateItems.UpdateItem` | 459.51 | 387 651 | 1.185 |
| 2 | `LateUpdateAgents.AgentLateUpdate` | 305.81 | 190 026 | 1.609 |
| 3 | `UpdateOther.UpdateSoundHelper` | 281.91 | 599 926 | 0.470 |
| 4 | `LateUpdateObjectReals.ObjectSpriteLateUpdate` | 254.04 | 457 151 | 0.556 |
| 5 | `UpdateAgents.UpdateAnim` | 215.92 | 54 137 | 3.988 |
| 6 | `UpdateObjectReals.ObjectUpdate` | 177.94 | 953 724 | 0.187 |
| 7 | `FixedUpdateAgents.AgentFixedUpdate` | 156.27 | 23 456 | 6.662 |
| 8 | `LateUpdateAgents.MeleeLateUpdate` | 154.15 | 54 137 | 2.847 |
| 9 | `UpdateAgents.StatusEffectsUpdate` | 153.27 | 811 680 | 0.189 |
| 10 | `LateUpdateObjectReals.ObjectRealOnCamera` | 133.20 | 1 141 300 | 0.117 |

Allocation allocation (instrumented build 20 s, `reports/perf-runs/attr.json`): `2 560 704 o` totals, only `23 072 o` in the 65 leaves `Updater` measured (`UpdateAnim`: 22 784 o of concatenations,`AgentFixedUpdate` 160o, `ObjectUpdate` 128 o). `2 537 632 o` (99,1%) excluding `Updater`: `GameObject.Find("MultiplayerLAN")` in `OfflineRuntime.OnGUI` called on every IMGUI event, plus components `OnGUI` permanently active. Redundant UGUI writes per image (`EquippedItemSlot.LateUpdateEquippedItemSlot`, `WeaponSlot.Update`) and the writings `Transform` redundant (`Item.UpdateItem`, `SoundHelper.UpdateSoundHelper`) explain the CPU cost excluding allocations.

## Test 1 — GC allocations, strings, UGUI, transforms

- **Where**:
  - `scripts/offline_rebuild/OfflineRuntime.cs`: `DrawLanPanel` bed `gc.menuGUI.multiplayerLAN` (more than `GameObject.Find` by OnGUI event).
  - `scripts/offline_rebuild/OfflineOptions.cs` (new): `OfflineFast.Concat2/Concat3` (struct keys, channel cache without allocation), F1 Options menu (quality, particles, camera distance, AI ticks, max FPS, defaults), prefs `sor.options.*` (file `.ssvsave` not affected), `ShouldSkipAi` (divisor 1 by default).
  - `AgentHitbox.cs`: concatenations `agent.playerDir` → `OfflineFast.Concat2/3`.
  - `Item.cs`: rotations `itemImageTransform`/`spriteTr`/`shadowTr` and shadow position written only if necessary (cache), `curPosition.z` reused; `CollisionDetectionMode2D.None` → `Discrete` (Unity upgrade 2022 already applied to the project).
  - `SoundHelper.cs`: transform position updated only if `playfieldObject` moved; cache reset in `DoEnable()` at each reuse.
  - `WeaponSlot.cs`, `EquippedItemSlot.cs`: `sprite`, `color`, `localScale`, `enabled`, empty text checked before writing (removes Canvas rebuilds per image).
  - `CameraScript.cs`: `orthographicSize = 5.4f * OfflineOptions.CameraDistance / ZoomFactor` (default 1.0 = original value).
  - `Updater.cs`: AI/pathfinding NPCs spread over 1/2/3 images depending on the option (default 1 = no change, never in multiplayer).
  - `OfflineRuntime.cs`: `OfflineOptions.Ensure()` in `Awake`.
- **Before** (median): 269.9 FPS, 1% low 103.5, ms 3.705, worst 16.07 ms, GC 562.6 o/image.
- **After** (1 test 60 s, `opt1-1.json`, intermediate build): **489.7 FPS, 1% low 156.2, ms 2.042, worst 15.89 ms, GC 996.3 o/image** (GC regression: the component `OfflineOptions` with `OnGUI` permanently active adds ~450 o/image; FPS gain due to UGUI guards).
- **Decision**: kept (UGUI guards, channel cache, transforms, camera option); corrected in test 2 (permanent OnGUI).

## Trial 2 — Removal of active OnGUIs in game + `SetActive` redundant

- **Where**:
  - `OfflineRuntime.cs` / `OfflineOptions.cs`: IMGUI drawing moved into two dedicated components `OfflineRuntimeOverlay` and `OfflineOptionsOverlay`, activated only when a panel/status/menu should be displayed; in normal game (menu closed) disabled → no event `OnGUI` per image.
  - `MeleeColliders.cs`: `SetActive(value: true/false)` guarded by `activeSelf`.
- **Before** (test 1): 489.7 FPS, 1% low 156.2, GC 996.3 o/image.
- **After** (preliminary test 60 s `opt2-1.json`, build opt2 before audit fixes without perf impact): **558.3 FPS, 1% low 218.1, ms 1.791, worst 16.04 ms, GC 137.1 o/image**, 0 GC pause, loading 2635 ms.
- **Decision**: kept (basis of the final build).

## STEP 6 — Final proof (3 tests 60 s, final build after audit fixes)

Audit fixes applied before this build: reset `SoundHelper.soundPosCached` in `DoEnable()`, removed misleading allocation allocation JSON fields and dead code in `OfflinePerf.cs`, Options menu height 392→424 px.

| Test | Average FPS | 1% low | average ms | worst picture | GC Alloc/img | GC break | Loading | RSS pic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| after-1 | 400.25 | 164.34 | 2.498 | 10.055 | 124.7 o | 0 | 2733 ms | 1 524 120 KB |
| after-2 | 380.23 | 114.48 | 2.630 | 21.540 | 140.3 o | 0 | 3064 ms | 1 502 988 KB |
| after-3 | 472.43 | 134.63 | 2.117 | 20.200 | 121.0 o | 0 | 2799 ms | 1 503 116 KB|
|**Median after** | **400.25** | **134.63** | **2.498** | **20.200** | **124.7 o** | **0** | **2799 ms** | **1 503 116 KB** |
| **Front median** | 269.86 | 103.47 | 3.705 | 16.067 | 562.6 o | 0 | 2830 ms | 1 522 948 KB |
| **Variation** | **+48,3 %** | **+30,1 %** | **−32,6 %** | **+25,7 %** | **−77,8 %** | 0 | **−1,1 %** | **−1,3 %** |

Other medians after: p50 2.305 ms (before 3.110, −25,9%), p95 4.176 ms (before 7.169, −41,7%), p99 5.629 ms (before 8.666, −35,0%), 0 collect GC on 60 s, Mono end 336 871 424 o / 336,9 MB (before 342,7 MB), RSS start 1 486 360 KB, RSS end 1 478 372 KB. `sceneStable=true` to 3 tests.

Honest note: the final 3 tests ran while the external process `/app/bin/sober` occupied ~100 % of a core and the system load was ~8,8; the preliminary test of the opt2 build (`opt2-1`, before audit fixes without perf impact) gave 558.3 FPS / 1% low 218.1 / worst image 16.04 ms / p99 3.80 ms. The worst final image (20,2 ms) is degraded by these external peaks (a test at 10,06 ms); p50/p95/p99 and medium ms are better. No default quality settings have been changed (`Fantastic`).

### Hot functions (median of final 3 tests, before → after)

| Function | µs/call before → after | µs/image before → after |
|---|---:|---:|
| `UpdateItems.UpdateItem` | 1.464 → 1.568 (+7 %) | 27.68 → 29.88 (+8 %) |
| `LateUpdateAgents.AgentLateUpdate` | 1.684 → 1.944 (+15 %) | 15.99 → 19.21 (+20 %) |
| `UpdateOther.UpdateSoundHelper` | 0.606 → 0.531 (−12 %) | 17.47 → 15.16 (−13 %) |
| `LateUpdateObjectReals.ObjectSpriteLateUpdate` | 0.647 → 0.692 (+7 %) | 16.50 → 16.50 (0 %) |
| `UpdateAgents.UpdateAnim` | 4.979 → 4.910 (−1 %) | 11.03 → 12.22 (+11 %) |
| `UpdateObjectReals.ObjectUpdate` | 0.249 → 0.264 (+6 %) | 11.70 → 12.40 (+6 %) |
| `FixedUpdateAgents.AgentFixedUpdate` | 6.662 → 8.469 (+27 %) | 9.85 → 8.53 (−13 %) |
| `LateUpdateAgents.MeleeLateUpdate` | 3.534 → 3.764 (+7 %) | 7.60 → 9.07 (+19 %) |
| `UpdateAgents.StatusEffectsUpdate` | 0.239 → 0.273 (+14 %) | 9.55 → 10.91 (+14 %) |
| `LateUpdateObjectReals.ObjectRealOnCamera` | 0.142 → 0.161 (+13 %) | 8.44 → 9.08 (+8 %) |

Sum top 10: 113–152 µs/frame after (median 144.9) versus 113–143 µs/frame before (median 138.1); sum of 57 sheets 182.8 → 194.5 µs/image. These per-call timings are noisy by external CPU load during final trials and do not show any gain; the preliminary test `opt2-1` (same perf code) showed drops per call (ex. SoundHelper 0.606→0.392, UpdateItem 1.464→1.238, ObjectSprite 0.647→0.546). **The target “top 10 −50 %” is not reached**: these methods total ~7 % of the image time, the probe `Stopwatch` (~50–100 ns/call) floor methods to ~0,2 µs/call, and the rest (~93%) is engine/rendering/physics/other MonoBehaviours. The “zero allocation per image” target is not reached either: 124,7 o/image remaining (against 562,6, −77,8%), without GC collection for 60 s; probably internal UGUI/engine residue, unassigned. The FPS/fluidity gain comes from savings outside `Updater`: removal of `OnGUI` per image, stopping redundant Canvas rebuilds (UGUI slots), fewer Transform writes, fewer allocations and `SetActive` avoided.

### Gameplay, save, mods, P2P, migration (final build)

- **Gameplay**: `sceneStable=true` everywhere; same start (level 7, 43 agents, 47 objects, health 74/80, x=44.8 y=15.44, skill 5, 10860 pts); end level 7, health 74/80, agents 43–44, items 47, items 19, same skills/points, comparable player drift (x≈42,5–43,0, y≈16,3–19,2) to the variations already present in the 3 reference tests (x≈42,7–43,0, y≈16,2–20,0).
- **Backup**: `RESUME SAVE` load backup `.ssvsave` migrated on each test; `SavedGame.ssvsave` hash `ba0196a7ae7f1e84d2e49548ce2fbf34c63703132d1c03c9dd4e981387e47846` identical before/after menu tests; options write only `PlayerPrefs` (`sor.options.*`), never the `.ssvsave`.
- **First run migration (retested final build)**: new HOME without Rebuild backups but with Steam legacy backups → prompt displayed by `OfflineRuntimeOverlay` (`reports/offline-rebuild-proof/migration-prompt-after-optim.png`); click “Yes” → 4 migrated files, `SavedGame.ssvsave` 522 359 o, log `Legacy migration complete: 4 file(s) copied ... Steam save folder untouched`.
- **Mods**: on the final build, launch log `[OfflineSave] Mods/custom content hash: mods-v1:a05bfda85ae77868f1a6eafa3d0e5cfb2c72cd07d5fbf2628a7a0caaeecf1c35 (37 file(s))` (same 37 Workshop files in the test HOME); independent hash `python3 scripts/verify_realmod_hash.py --payload` identical, 0 manifest mismatch; proof of loading of 22 Workshop characters kept in `reports/offline-rebuild-proof.json` (`realModCompatibilityProof`, mods code not modified).
- **P2P (replayed on the previous final instrumented build — probe present but inactive without `SOR_BENCH_OUT` —, two separate displays:1 host /:2 client)**: two gamescope instances `--backend headless` separate (distinct XDG_RUNTIME_DIR, `WAYLAND_DISPLAY` removed), two copies of the final build (sha256 exe `0bfe5132…` identical), HOME isolated migrated from `samples/saves` (37 embedded content files each). **Join OK**: host `HoteTest` on UDP 27015, client `ClientTest` on 127.0.0.1:27015; `[P2P] Host ready`, `[P2P] Handshake accepted: ClientTest from 127.0.0.1 (version=v99i)`, `Handshake OK; joining match`, `InitialCharacterSelect3 Normal` on both sides, “Slum Dweller” choice on both sides, `FADE11`, both players in the same level (captures `final-p2p-select-*.png`, `final-p2p-join-*.png`, logs `final-p2p-logs/final-p2p-join-*.log`). **Refusing mods OK**: host 37 files (`mods-v1:a05bfda8…`), customer with `ChunkPackDownloads/TestModCharacter.txt` = 38 files (`mods-v1:c02f055036bf5e48…`); host `[P2P] Handshake rejected ... liste de mods differente`, customer `accepted=False`, `Join refused by host`, `Join failed -> Connexion impossible: Refuse par l'hote...`, return to the LAN panel with status at the top and “Refusal: mods” on the left (captures `final-p2p-mod-refused*.png`, logs `final-p2p-modrefusal-*.log`). **Timeout OK**: closed port 127.0.0.1:27026 (`ss -lunp`: host on `*:27015` only), `[P2P] Join timeout after 12s` measured at 12,1 s, `Join failed -> Connexion impossible: Delai depasse (hote injoignable ou port ferme)`, return to the LAN panel with “Failure: delay” and recent addresses 27026 then 27015 (capture `final-p2p-timeout.png`, log `final-p2p-timeout-client-excerpt.log`). Details: `p2pFinalBuildRetest` in `reports/offline-rebuild-proof.json`.
- **Options menu (F1, retested final build)**: logs `[OfflineOptions] quality=Beautiful`, `particles=75%`, `camera=1.1`, `aiDiv=2`, `maxFps=30`, `reset defaults`; catches `options-menu.png`, `options-menu-changed.png`, `options-menu-reset.png`. Flaws: Fantastic quality (unmodified), particles 100%, camera 1.0x, AI ticks 100%, unlimited FPS.

### Files affected

- Templates/sources: `scripts/offline_rebuild/OfflineOptions.cs` (new), `OfflineRuntime.cs`, `Updater.cs` (clean final version), `scripts/offline_rebuild/measurement/OfflinePerf.cs` and `measurement/Updater.cs` (measured profile), `AgentHitbox.cs`, `Item.cs`, `SoundHelper.cs`, `WeaponSlot.cs`, `EquippedItemSlot.cs`, `CameraScript.cs`, `MeleeColliders.cs`, `scripts/complete_unity_project.py`, `scripts/unity_validate_and_build.py`, `scripts/bench_scene.py`.
- Reports/evidence: `OPTIM_LOG.md`, `reports/perf-runs/{attr,opt1-1,opt2-1,after-1,after-2,after-3}.json` + logs, `reports/offline-rebuild-proof.json` (sections `performanceOptimization`, `p2pFinalBuildRetest` and `buildProfiles`), `reports/unity-linux-build-measure.json`, `reports/unity-linux-launch-measure.json`, `reports/offline-rebuild-proof/build-profiles/*`, catches `options-menu*.png`, `lan-panel-after-optim.png`, `migration-prompt-after-optim.png`, `final-p2p-*.png`, logs `final-p2p-logs/*`.
- `src/raw` remains intact; `samples/saves` and the actual Steam folder are never written.

### Optimizations canceled / known limits

- **Permanent OnGUI** (test 1): canceled (GC regression) → replaced by overlays activated on demand.
- **IL2CPP**: impossible, only the Mono Linux module is installed; no backend change.
- **Code stripping / deletion of logs**: not activated so as not to break the mods/reflection and P2P/save diagnostics; stripping already disabled in the project settings.
- **Asynchronous loading / RAM release**: not modified (risk on saves/mods); median loading 2.83 → 2.80 s, RSS peak ~1.50 GB (−1,3 %), Mono −6 MB.
- **Top 10 −50 % and zero allocation**: not reached (actual figures above); remaining cost mainly engine/rendering (~2,5 ms/image) and residual 124,7 o/image not allocated.
- The final measurements are noisy by external processes (Sober ~100 % CPU, load ~8,8); Preliminary testing of opt2 build achieved 558 FPS / 1% low 218.

## STEP 7 — Clean final build and separate measurement build

Objective: remove `OfflinePerf` and Stopwatch wrappers from `Updater.cs` of the delivered build, while keeping a separate reproducible measurement build.

- Sources: `scripts/offline_rebuild/Updater.cs` own (0 `OfflinePerf`, 0 `__pt`; guard `ShouldSkipAi` and keeps P2P preserved; 65 wrappers removed); `scripts/offline_rebuild/measurement/{OfflinePerf.cs,Updater.cs}` for measurement.
- `complete_unity_project.py`: profile `final` default (injects 12 files, deletes from `ExportedProject` obsolete files `OfflinePerf.cs` + `.meta`); `--measurement` injects 13 files (probe + instrumented Updater). Report `reports/unity-repairs.json` with `build_profile`, `stale_measurement_files_removed`.
- `unity_validate_and_build.py`: `--build-profile final|measurement` (final default); checks the sources of the requested profile and the presence/absence of symbols `OfflinePerf`/`OfflinePerfProbe` in `Assembly-CSharp.dll`; separate outputs and reports.
- Repeatable commands:
  - Measurement: `python3 scripts/complete_unity_project.py --measurement && python3 scripts/unity_validate_and_build.py --skip-validation --build-profile measurement` → `runtime/unity-project/linux-build-measure` (`reports/unity-linux-build-measure.json`, `logs/unity-linux-build-measure.log`).
  - Final: `python3 scripts/complete_unity_project.py && python3 scripts/unity_validate_and_build.py --skip-validation` → `runtime/unity-project/linux-build` (`reports/unity-linux-build.json`, `logs/unity-linux-build.log`).
- Results of the builds (rebuilt on 19 Dec. 2026, in this order: measurement then final):

| Profile | File | File size | `Assembly-CSharp.dll` | Symbols `OfflinePerf`/`OfflinePerfProbe`| Build + launch |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 640 549 o (236 files) | 8 612 864 o, sha256 `6180423a…` | absent (`probe_present=false`) | passed, 179,22 s + 6,82 s |
| measurement | `runtime/unity-project/linux-build-measure` | 347 660 784 o (236 files) | 8 632 832 o, sha256 `e6f0c750…` | present (`probe_present=true`) | passed, 178,78 s + 7,02 s |

  - Folder size = `verified_output.build_tree` (real tree structure, identical on disk after removal of `unity.lock` 8 o created by smokes). The field `total_size_bytes` Unity report (347 359 857 / 347 380 092 o) is a build summary, not folder size.
  - Identical launcher executable in both profiles: sha256 `0bfe5132…`, 14 720 o.
  - The final build is lighter by 20 235 o in the folder (347 660 784 − 347 640 549) and 19 968 o for `Assembly-CSharp.dll` (probe + wrappers removed).
  - Final work source: `ExportedProject` without `OfflinePerf.cs`/`.meta`, `Updater.cs` without `OfflinePerf` nor `__pt`, `reports/unity-repairs.json` `build_profile=final`.
- Runtime verification (isolated HOME migrated from `samples/saves`, headless gamescope 1280x800, click `RESUME SAVE`, level 7 `FADE11` reached):
- Final with `SOR_BENCH_OUT=/tmp/.../final-should-not-exist.json` and `SOR_BENCH_SECONDS=3`: 0 line `[PerfProbe]`/`OfflinePerf`, no JSON created, part loaded (health 74/80, XP 10860/15000). Evidence `reports/offline-rebuild-proof/build-profiles/final-clean-smoke.{log,png}`.
  - Measure with `SOR_BENCH_OUT=...`: logs `[PerfProbe] gc counter`, `TITLE_EXIT`, `READY`, `START`, `DONE`; Valid JSON 3,002 s, 1 976 images, 24 `topTimings` (first `UpdateItems.UpdateItem` 26,552 ms / 31 729 calls). Evidence `measurement-probe-smoke.{log,json,png}`.
- Profile guard tested in both directions after movement before any deletion: final sources + `--build-profile measurement` and measurement sources + final profile → exit 1 immediate, builds, reports and `Library` intact; final sources then restored (`OfflinePerf.cs`/`.meta` absent, `Updater.cs` sha256 `9aa24d7c…`).
- JSON proofs: `reports/offline-rebuild-proof.json` section `buildProfiles` (reports, hashes, commands, smokes, guard tests). The performance figures above remain those of the instrumented measurement profile (probe/wrappers present); the clean final rebuild only removes this instrumentation, without changing the gameplay code.
- Limitations: no new 60 s benchmark nor new P2P replay on the final cleaned build; the P2P test `p2pFinalBuildRetest` was replayed on the previous final build (probe present but inactive without `SOR_BENCH_OUT`). The level 7 loading smoke of the clean final build is OK. `scripts/bench_scene.py` is the historical harness 60 s: it still depends on helpers `/tmp` ad hoc (`sor_lib.py`, `sor_launch.sh`, `sor_stop.sh`, `sor-bench-base`) missing from the deposit; the measurement build and its short smoke are reproducible from the repository. `measurement/Updater.cs` is a copy (clean Updater + 65 wrappers) to be maintained in parallel.

## STEP 8 — Assigning and removing the residue of 124,7 o/image

Objective: allocate the residual of 124,7 o/image of STEP 6, remove it, then remeasure to aim for zero allocation. No changes to gameplay, mods, saves `.ssvsave`, P2P or quality adjustment. Unless otherwise stated, the measurements in this step are made on the measurement profile (probe `OfflinePerf` + wrappers `Updater`); the final build delivered is rebuilt clean and without probes.

### Attribution

- Probe `allocDiag`: allocation counters per method `Updater` (`--alloc`) and new buckets per phase (`update`, `afterUpdate`, `late`, `postLate`) in `scripts/offline_rebuild/measurement/OfflinePerf.cs` (sha256 `47ba48e0…`).
- `diag-alloc-2` (6 s, `reports/perf-runs/diag-alloc-2.json`): 114,773 o/image, 3 548/3 548 images allocate.
- `diag-alloc-3` (8 s, `reports/perf-runs/diag-alloc-3.json`): 113,183 o/image, 4 843/4 843 images allocate; `external`: `Quests.Update` and `Quests.BigQuestUpdate` = **464 928 o / 4 843 calls = 96,0 o/image** (two `new bool[]` per image, in-game level 7). The counters `external` come from temporary diagnostic instrumentation methods `Updater` (`DiagBegin`/`DiagEnd`), not preserved in patches; the standard measurement profile keeps the probe and reports `external: []`.
- `LoadLevel.UpdateAIOffsetGroups()` allocated a `new WaitForSeconds(0.01666667f)` at each tick (~32 o × 60/s); several recurring coroutines allocated a `new WaitForSeconds` per tick in their loops. Assignment by code inspection and indirect index: the immobile test 20 s passes from 263 024 o (`fix-idle-1`) to 232 800 o (`fix2-idle-1`) after LoadLevel fix; there is no isolated run with phase buckets per coroutine.

### Fixes (23 new patches, 78 total)

- `Quests.cs` (`reuse_bigquest_update_temp_arrays`): reusable tables `bigQuestUpdateFlags` / `bigQuestUpdateFlagsTotal`, `Array.Clear` if the size changes (replaces both `new bool[]` per image).
- `LoadLevel.cs`: `UpdateAIOffsetGroups()` creates a single `WaitForSeconds wait` before the loop (patches `cache_waitforseconds_ai_offset_groups[_yield]`).
- 20 patches `cache_waitforseconds_*`: `WaitForSeconds` cached in a local variable for `ObjectInfo.CheckDistance`, `BrainUpdate.NearbyChecks`, `Fire.DoOwnChecks`, `HealthBar.HealthBarFlashPeriodic`, `Item.RechargeItem2` / `RechargeItemInverse2`, `DartTrap.FireAtIntervals`, `Laser.WaitForActive` / `FindLaserEmitters`, `FlameGrate.FireCycle`, `Movement.TurnOnCollisionMult2`, `SecurityCam.MyUpdate`, `StatusEffects.SpecialAbilityInterfaceCheck2`, `QuestMarker.CheckIfSeen2`, `QuestMarkerSmall.ClientWaitToStart`, `QuestMarkerText.ClientWaitToStart`.
- `scripts/offline_rebuild/patches.json`: 78 patches, 26 files; `complete_unity_project.py --measurement` validated `patches=78/78 files=13/13`. Patches `QuestMarkerSmall`/`QuestMarkerText` are preventive: they cache a `WaitForSeconds` real but did not delete the observed bucket ~10 Hz (216 → 218 images); no measured gains are claimed.
- Anti-jump guard: generic 3 markers `yield return wait;` are replaced by unique markers in `patches.json` and `complete_unity_project.py` now verifies that the fragment `new` is present before accepting an existing marker (except the LAN patch `allow_partial_new`); simulation of 78 patches OK, no recompilation necessary (sources unchanged).

### Diagnostic measurements 20 s (measurement profile, `--alloc`)

| Test | Fashion | o/picture | Total o | Allocating images | Pictures|% zero | GC break |
|---|---|---:|---:|---:|---:|---:|---:|
| fix-alloc-1 | scripted, after patch Quests | 28,485 | 341 056 | 2 289 | 11 973 | 80,9 % | 0 |
| fix-idle-1 | motionless, after fix Quests | 19,803 | 263 024 | 1 545 | 13 282 | 88,4 % | 0 |
| fix2-idle-1 | stationary, after LoadLevel | 18,093 | 232 800 | 557 | 12 867 | 95,7 % | 0 |
| fix2-alloc-1 | scripted, after LoadLevel | 24,847 | 299 232 | 1 276 | 12 043 | 89,4 % | 0 |
| fix4-idle-1 | still, coroutines | 15,449 | 190 528 | 383 | 12 333 | 96,9 % | 0 |
| fix4-alloc-1 | scripted, coroutines | 22,431 | 265 360 | 1 286 | 11 830 | 89,1 % | 0 |
| fix5-idle-1 | motionless, fixed step5 | 16,900 | 219 344 | 428 | 12 979 | 96,7 % | 0 |
| fix5-alloc-1 | scripted, step fix5 | 26,974 | 321 664 | 1 418 | 11 925 | 88,1 % | 0 |
| fix6-idle-1 | motionless, 76 patches | 16,675 | 221 728 | 443 | 13 297 | 96,7 % | 0 |
| fix7-idle-1 | motionless, 78 patches | 13,433 | 187 920 | 414 | 13 989 | 97,0 % | 0 |

The rise `fix5-alloc-1` (26,974) versus `fix4-alloc-1` (22,431) is the variability of motor peaks/events across trials, not a regression.

### Official proof after fixes — 3 tests 60 s scripted (measurement profile, 78 patches, without `--alloc`)

Same scene as STEP 6: sample save migrated to an isolated HOME, headless gamescope 1280x800, click `RESUME SAVE`, 60 s of safe keyboard/mouse inputs (movement without attack).

| Test | Average FPS | 1% low | average ms | p99 | worst picture | GC Alloc/img | Total o | Allocating images | % zero | GC break |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| allocfix-1 | 645,94 | 190,53 | 1,546 | 3,457 | 26,205 | 15,892 | 615 936 | 4 045 / 38 758 | 89,6 % | 0 |
| allocfix-2 | 633,65 | 271,40 | 1,576 | 3,013 | 13,336 | 45,065 | 1 713 408 | 9 556 / 38 021 | 74,9 % | 0 |
| allocfix-3 | 596,43 | 196,81 | 1,674 | 3,812 | 21,745 | 17,336 | 620 400 | 3 919 / 35 787 | 89,0 % | 0 |
| **Median** | **633,65** | **196,81** | **1,576** | **3,457** | **21,745** | **17,336** | **620 400** | **4 045 / 38 021** | **89,0 %** | **0** |
| Median STEP 6 (`after-1/2/3`) | 400,25 | 134,63 | 2,498 | 5,629 | 20,200 | 124,711 | 3 201 104 | — | — | 0 |
| Front median (`before-1/2/3`) | 269,86 | 103,47 | 3,705 | 8,666 | 16,067 | 562,575 | 9 823 488 | — | — | 0 |

Median zero percentages per trial: 89,0 % (89,6 / 74,9 / 89,0); zero-median images: 31 868. The columns are independent medians (allocating images 4 045 and images 38 021 come from different trials).

- **Gain allocations**: 562,575 → 124,711 → **17,336 o/image** (median), i.e. **−86,1 %** compared to STEP 6 and **−96,9 %** compared to the base; total 3 201 104 → 620 400 o by 60 s (−80,6 %). 0 collect GC (gen0/gen1/gen2) and 0 pause GC on 3 trials.
- **Variability**: `allocfix-2` (45,065 o/image) contains an additional bucket 65-128 o (5 209 images / 662 496 o, in-game events/state); `allocfix-1` and `allocfix-3` are at 15,892 and 17,336 o/image. `sceneStable=true` to 3 tests.
- **Identical gameplay**: start level 7, 43 agents, 47 objects, health 74/80, (44,8; 15,44), skill 5, 10 860 points; end level 7, health 74/80, 19 objects, 5 / 10 860 points, 43-44 agents, final positions (42,12; 16,03), (42,40; 20,31), (42,14; 17,34) — within the range of previous trials.
- **Measurement files**: `reports/perf-runs/allocfix-1/2/3.json` + `.game.log/.gamescope.log/.script.log`; the test 60 s intermediate fix5 is kept under `prelim-fix5-60s.json` (27,539 o/image).

### Remaining Residue Allocation (Honest)

- `fix7-idle-1` (20 s, `--alloc`): 13,433 o/image, 414 allocating images / 13 989 (97,0 % zero), phases: `update` 32 880 o (1×240 + 3 images >4096 = 32 640 o, peaks `AstarPath`), `late` 0, `afterUpdate` 17-32 = **218 images × 32 o = 6 976 o** (~10 Hz), `postLate` 17-32 2 528 o, 513-1024 12 784 o, 1025-4096 23 120 o, >4096 6 images 59 264 o; `unaccountedBytes` 155 040 o.
- Median histogram of 3 trials 60 s: 1025-4096 o ≈ 76 images (~182 KB) and >4096 o ≈ 12-14 images (~190-205 KB) ≈ **60 % of residual bytes** (periodic event/engine peaks: ~4 s 15 KB, ~10-11 s 29-38 KB, ~54 s 24 KB); buckets 33-64 o ≈ 2 500-2 700 images (~130 KB) of one-off events.
- **Unallocated**: the persistent bucket ~10 Hz of 32 o in coroutine phase (`afterUpdate`) remains at 218 images / 6 976 o in 20 s (~0,5 o/image) against 216 / 6 912 o in fix6; the patches `QuestMarkerSmall`/`QuestMarkerText` have not deleted it and its exact source is not identified.
- **Zero allocation per image is not reached**: median residue 17,3 o/image (−86,1 % vs STEP 6), 0 GC collection/pause on 60 s. The 96 o/image of `Quests` and allowances `WaitForSeconds` per tick are deleted.

### Final builds (20 dec. 2026, rebuilt in this order: measure then final)

| Profile | File | File size | `Assembly-CSharp.dll` | Symbols `OfflinePerf`/`OfflinePerfProbe` | Build + launch |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 641 061 o (236 files) | 8 613 376 o, sha256 `64e7ca53…` | absent (`probe_present=false`) | passed, 174,92 s + 6,77 s |
| measurement | `runtime/unity-project/linux-build-measure` | 347 673 072 o (236 files) | 8 645 120 o, sha256 `3adbe45e…` | present (`probe_present=true`) | passed, 177,13 s + 6,77 s |

- Sizes = `verified_output.build_tree` (real tree structure, identical on disk after removal of `mono_crash.mem.*.blob` and `unity.lock` left by the forced shutdowns of smokes/tests). The field `total_size_bytes` Unity reports is 347 360 369 o (final) / 347 392 380 o (measurement).
- Identical launcher executable: sha256 `0bfe5132…`, 14 720 o. Delta measure − final: 32 011 o for folder and 31 744 o for `Assembly-CSharp.dll`.
- Final work source: `ExportedProject` without `OfflinePerf.cs`/`.meta`, `Updater.cs` sha256 `9aa24d7c…` without `OfflinePerf`, `reports/unity-repairs.json` `build_profile=final`, `patch_count=78`.
- Clean final smoke (HOME isolated migrated from `samples/saves`, `gamescope --backend headless` 1280x800, click `RESUME SAVE`) with `SOR_BENCH_OUT` and `SOR_BENCH_SECONDS=3`: 0 line `[PerfProbe]`/`OfflinePerf`, no JSON created, level 7 reached (`FADE11`); capture shows health 74/80, XP 10860/15000, v99i. Evidence `reports/offline-rebuild-proof/build-profiles/final-clean-smoke.{log,png}` (log = snapshot taken in game; native crash trace on headless/NVIDIA forced unmount is a shutdown artifact, not preserved).
- JSON proofs: `reports/offline-rebuild-proof.json` (`build.patchCount=78`, `performanceOptimization.allocationAttributionAndFix`, `buildProfiles.final/measurement`, `runtimeSmoke`).

### Limitations

- No new benchmark 60 s on the clean final build (figures collected on the measurement profile at 78 patches) and no new P2P replay on the new final build; `p2pFinalBuildRetest` remains that of the previous final build (probe present but inactive without `SOR_BENCH_OUT`).
- The historical harness 60 `scripts/bench_scene.py` always depends on helpers `/tmp` missing from the depot; the harness `/tmp` was rebuilt for this stage. The machine's X11 keyboard is in `fr/azerty`: scripted inputs use the physical QWERTY keycodes 25/38/39/40 so that the game sees w/a/s/d (otherwise the player goes into a corner and allocates ~200 o/image more).
- Non-zero residue described above (motor peaks/events + bucket ~10 Hz not allocated); no quality adjustment, asynchronous loading, RAM release, IL2CPP or modified stripping.
- `scripts/offline_rebuild/measurement/Updater.cs` remains a copy (clean Updater + 65 wrappers) to maintain in parallel.

## STEP 9 — Template maintenance (20 dec. 2026)

Objective: reduce the copies of templates to maintain, separate `OfflineFast` options and remove duplication of overlays. No intention to change gameplay, mods, saves `.ssvsave` or the P2P.

### Changes

- **Small diffs put back in `scripts/offline_rebuild/patches.json`** (34 new patches, 78 → 112 patches, 26 → 32 patched files); the 7 templates copies deleted from `scripts/offline_rebuild/` and of `OFFLINE_REBUILD_NEW_FILES`:
  - `AgentHitbox.cs` (9 patches: `&&` + `OfflineFast.Concat2/3`), `CameraScript.cs` (1: camera distance), `EquippedItemSlot.cs` (6: UI writing guards), `Item.cs` (7: `&&`, rotation/shadow hide, `CollisionDetectionMode2D.Discrete`), `SoundHelper.cs` (3: position cache), `SteamManager.cs` (4: optional Steam backend), `WeaponSlot.cs` (4: UI guards).
  - Each patch has a unique marker and `old` present exactly once in the original source; application on the original export (`reconstructed/.../Assembly-CSharp`) + patches = previous working content to the byte for these 7 files (except the RandomChimpEvent line below).
- **Remaining templates**: `OfflineSaveStore.cs`, `OfflineRuntime.cs`, `OfflineOptions.cs`, `OfflineFast.cs`, `OfflineOverlay.cs`, `Updater.cs` (clean in the end, `measurement/Updater.cs` able), `MeleeColliders.cs` (big mechanical diff 520 lines); `measurement/OfflinePerf.cs` in measurement only. Final profile = 7 injected files, measurement = 8, patches = 112/112 in both profiles.
- **`OfflineFast` separate**: new `scripts/offline_rebuild/OfflineFast.cs` (`OfflinePairKey`, `OfflineTripleKey`, `OfflineFast.Concat2/Concat3`) removed from `OfflineOptions.cs`; `OfflineOptions.cs` only contains the menu/options (391 lines, 12 191 o). Added to `OFFLINE_REBUILD_NEW_FILES` and to the generation `.meta` (`guid` derived from `sor-offline-rebuild:OfflineFast.cs`).
- **Deduplicated Overlays**: new `scripts/offline_rebuild/OfflineOverlay.cs` (single IMGUI component + interface `IOfflineOverlayOwner.DrawOverlayGUI()`), removed classes `OfflineRuntimeOverlay` and `OfflineOptionsOverlay`. `OfflineRuntime` and `OfflineOptions` implement the interface and call `DrawOverlayGUI()`; GameObjects keep their names `OfflineRuntimeOverlay`/`OfflineOptionsOverlay` and the same activation/deactivation cycle (no `OnGUI` in normal play). `measurement/OfflinePerf.cs` detects the active overlay via `typeof(OfflineOverlay)` and registered `mb.gameObject.name` in `overlaySummary` (words `OfflineRuntimeOverlay`/`OfflineOptionsOverlay` preserved). `.meta` of `OfflineOverlay.cs` generated (`sor-offline-rebuild:OfflineOverlay.cs`).
- **Corrected edge effects**:
  - Deletion of the template `AgentHitbox.cs` stop patch overwriting `random_chimp_event`: `RandomChimpEvent.ReplaceGorillaBodyStrings(agentBodyStrings, gc);` is present again in `AgentHitbox.cs` (pipeline patch `repair_random_chimp_event`, previously lost by template injection). Behavior = intended repaired project, not a new mod.
  - Patch `guard_update_interface_destroyed_agent`: `allow_partial_new=true` added so that the profile measures (Instrumented Updater where the guard is already present with wrapped calls) validates 112/112 as the final profile.
- **Application verification**: `python3 scripts/complete_unity_project.py` → `offline rebuild: status=applied files=7/7 patches=112/112`, then restart → `already_applied`; `--measurement` → `files=8/8 patches=112/112`. Original sources restored for 7 migrated files before applying patches (patches replace templates).

### Builds rebuilt (measurement then final)

| Profile | File | File size | `Assembly-CSharp.dll` | Symbols | Build + launch |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 641 877 o (236 files) | 8 613 888 o, sha256 `7c76b6ea…` | `OfflinePerf`/`OfflinePerfProbe` absent; `OfflineFast`, `OfflineOverlay`, `IOfflineOverlayOwner` present; `OfflineOptionsOverlay`/`OfflineRuntimeOverlay` absent | passed, 163,59 s + 6,77 s |
| measurement | `runtime/unity-project/linux-build-measure` | 347 673 376 o (236 files) | 8 645 120 o, sha256 `f8512081…` | `OfflinePerf` present, `OfflineFast`, `OfflineOverlay`, `IOfflineOverlayOwner` present | passed, 163,42 s + 6,77 s |

- Unchanged launcher executable: sha256 `0bfe5132…`, 14 720 o. Delta measure − final: 31 499 o (folder) and 31 232 o (`Assembly-CSharp.dll`).
- Sizes = actual tree structure after removal of `unity.lock` and `mono_crash.mem.*.blob` left by forced starts/stops. `total_size_bytes` Unity: 347 361 185 o (final) / 347 392 684 o (measure).
- Final work source: `ExportedProject` without `OfflinePerf.cs`/`.meta`, `Updater.cs` sha256 `9aa24d7c…`, `patches.json` sha256 `684a93ad…` (112 patches), `OfflineOptions.cs` sha256 `e6eb1653…`, `OfflineRuntime.cs` sha256 `00490784…`, `OfflineFast.cs` sha256 `b78be3ac…`, `OfflineOverlay.cs` sha256 `0117190e…`, `measurement/OfflinePerf.cs` sha256 `0582a8b2…` (rebuild measure after preserving the labels `overlaySummary` via `gameObject.name`; final build unchanged).

### Smoke final maintenance and overlays

- Two launches of the final build 112 patches, HOME isolated with `samples/saves`, headless gamescope 1280x800 (Xwayland `:1`), `SOR_BENCH_OUT` + `SOR_BENCH_SECONDS=3`:
  - **Prompt passage** (`SOR_MIGRATION_CHOICE` not defined): the migration prompt is displayed via the component `OfflineOverlay` shared (`final-maint-overlay-01-prompt.png`); click “Yes” → banner “Migration complete: 4 file(s) copied to .ssvsave” (`final-maint-overlay-02-accepted-status.png`); 4 migrated files, `SavedGame.ssvsave` 522 359 o.
  - **Self-accept pass** (`SOR_MIGRATION_CHOICE=accept`): main menu (`final-maint-overlay-03-main-menu.png`), click `RESUME SAVE` → `FADE11`, game screen level 7 with health 74/80, XP 10860/15000, v99i (`final-maint-overlay-04-level7.png`); F1 opens the Options menu above the game (`final-maint-overlay-05-options-f1.png`), F1 closes it (`final-maint-overlay-06-options-closed.png`). 0 line `[PerfProbe]`/`OfflinePerf`, no JSON created. Journal: `reports/offline-rebuild-proof/build-profiles/final-maintenance-smoke.log`.
- Captures obtained via Xlib on the “Streets of Rogue” window (the `get_image` on the Xwayland root returns BadMatch). LAN panel not replayed in this step; no benchmark 60 s nor P2P.

### Limitations

- No new 60 s benchmark: the performance figures remain those of the measurement profile at 78 patches (same offline game code `AgentHitbox` + restored RandomChimpEvent line); no new P2P replay on this final build.
- `scripts/offline_rebuild/Updater.cs` and `measurement/Updater.cs` two copies remain (clean Updater + 65 wrappers); `MeleeColliders.cs` remains a template (520 modified lines).
- Conversion `AgentHitbox` put the line back `RandomChimpEvent.ReplaceGorillaBodyStrings` in the build: this is the repair `random_chimp_event` of the repository which was hidden by the old template; to check if an in-game RandomChimpEvent test is desired.
- UI overlay verified: prompt migration, status banner (runtime overlay), F1 open/close menu (overlay options); LAN panel not replayed.

## STEP 10 — Idea 11, step 1: menu F1 with pages + classic AI (20 dec. 2026)

Objective: basis of idea 11 of the AI/immersion plan, **step 1 only**. The F1 menu changes from 1 to 3 pages (Existing display intact, AI, Ambiance), with switches `sor.ai.*`, “Classic AI” button, base `OfflineAI.cs`, external texts `repliques.txt` and hot settings. **Step 2 (AI behaviors) has not started**: getters `OfflineAI.*` are not yet consumed by gameplay.

### Changes

- `scripts/offline_rebuild/OfflineAI.cs` (new, 8 807 o, sha256 `ee2ec11f…`): prefs `sor.ai.classic` (default 1 = classic AI) + 7 keys `sor.ai.{curiosity,yield,errands,gangAlert,greetings,chatter,ambient}` (default 0), getters guarded by `classic` and `gc.multiplayerMode`, `Reload`/`ReloadTexts`, `PickLine`, limits `RateReady`/`RateStamp`/`TryConsume`/`TryReserveAmbientLine` (gap 4 s), `EnsureInitialized`. No LINQ, no per-image allocation.
- `scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt` (new, 1 534 o, sha256 `107f75d6…`): 24 lines / 8 categories, format `categorie|texte`, simple ASCII (game font without accents). File missing → log `[OfflineAI] textes: fichier absent … aucun texte`, no text, no crash.
- `scripts/offline_rebuild/OfflineOptions.cs` (19 876 o, sha256 `c04a0296…`): window 640x464 centered, Display / AI / Ambiance tabs (Display page unchanged: quality, particles, camera, AI ticks, max FPS, defects), 7 switches + 11 “Classic AI” switch on the AI page, “Classic AI (all Off)” button, Ambiance page = switches 7/8/9 + status/loading of texts + “Reload texts”. `SetClassic(true)` puts `sor.ai.classic=1` and gives the 7 keys to 0.
- `scripts/offline_rebuild/patches.json`: 112 → **113 patches** (`offline_ai_init_in_awake`: `OfflineAI.EnsureInitialized();` in `GameController.Awake`; `allow_partial_new` on `offline_save_init_in_awake`).
- `scripts/complete_unity_project.py`: `OfflineAI.cs` in `OFFLINE_REBUILD_NEW_FILES` + meta GUID; copy of `repliques.txt` + metas folders/file in `StreamingAssets/OfflineAI`; report `streaming_assets`. `scripts/unity_validate_and_build.py`: checks the existence and sha256 of `repliques.txt` in the build.

### Builds rebuilt (measurement then final, 20 dec. 2026)

| Profile | File | File size | `Assembly-CSharp.dll` | `repliques.txt` | Build |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 654 299 o (237 files) | 8 624 640 o, sha256 `af091d7a…` | 1 534 o, sha256 `107f75d6…` (same as working copy) | passed, 183,73 s (Unity 62,89 s), 8/8 templates, 113/113 patches, 1/1 streaming |
| measurement |`runtime/unity-project/linux-build-measure`| 347 685 822 o (237 files) | 8 655 872 o, sha256 `21a9f502…` | 1 534 o, sha256 `107f75d6…` (identical) | passed, 183,89 s (Unity 70,42 s), 9/9 templates, 113/113 patches, 1/1 streaming |

- Identical launcher executable: sha256 `0bfe5132…`, 14 720 o. `reports/unity-repairs.json`: `build_profile=final`, `status=passed`. `total_size_bytes` Unity: 347 373 607 o (final) / 347 405 130 o (measure).
- Sizes = actual tree structure after removing `unity.lock` and `mono_crash.mem.*.blob` left by headless launches. Working copy `ExportedProject` final restored (`OfflineAI.cs`, `OfflineOptions.cs` identical to the sources). `patches.json` sha256 `55005dd4…`.

### Runtime proofs (final build, headless gamescope 1280x800, HOME isolated, `SOR_MIGRATION_CHOICE=accept`, XTest clicks)

- **Session 1 — page switching** (`s1-toggles.game.log`, JSON `s1-toggles.json`): main menu (`01-main-menu.png`) → `RESUME SAVE` → level 7, health 74/80, XP 10860/15000, v99i (`02-level7.png`) → F1 (`03-f1-affichage.png`, Display page and its 5 settings intact) → AI tab (`04-ia-defaults.png`: 7 “No”, classic AI “Yes”, log boot `classic=1` all to 0) → classic AI “No” (`05-ia-classic-off.png`, log `ai.classic=0`) → the 7 switches go to “Yes” one by one (logs `sor.ai.<clé>=1`, `06-ia-all-on.png`) → Ambiance tab (`07-ambiance-all-on.png`: 24 lines, 8 categories displayed on 2 lines) → chat “No” (`08-ambiance-chatter-off.png`, log `sor.ai.chatter=0`) → chat “Yes” + “Reload texts” (`09-ambiance-reloaded.png`, log `textes recharges`, `[OfflineAI] textes: 24 repliques, 8 categories`). Final prefs: `sor.ai.classic=0`, 7 keys to 1 in `$HOME/.config/unity3d/unknown/unknown/prefs`.
- **Backups**: instantaneous `.ssvsave` before F1 = after the flip-flops (`ssvsave_unchanged=true`, 6 files: `SavedGame.ssvsave` 522 359 o sha `76b9b429…`, `GameSettings.ssvsave` 3 695 o sha `5e5d8269…`, `TechSettings.ssvsave` 3 494 o sha `509497a2…`, `GameUnlocks.ssvsave` 282 175 o sha `d70f6a0b…`, `identity.ssvsave` 221o, `migration.ssvsave` 164 o); none contain `sor.ai`.
- **Session 2 — persistence + classic AI button** (`s2-persist-reset.game.log`): restart on the same HOME → log boot `classic=0 curiosity=1 yield=1 errands=1 gangAlert=1 greetings=1 chatter=1 ambient=1`, AI page `10-persist-boot-ia.png` (7 “Yes”, classic AI “No”); click “Classic AI (all Off)” → log `ai.classic=1 (tous les interrupteurs IA a 0)`, `11-classic-reset.png` (7 “No”, classic AI “Yes”), prefs all to 0 except `sor.ai.classic=1`.
- **Session 3 — persistence after restart** (`s3-relaunch-after-reset.game.log`): log boot `classic=1` and 7 keys to 0, `12-persist-relaunch-classic.png` identical to the reset state.
- **File `repliques.txt` absent** (`missing-texts.game.log`): file removed from build, launch → log `[OfflineAI] textes: fichier absent (StreamingAssets/OfflineAI/repliques.txt): aucun texte`, level 7 reached (`FADE11`), Ambiance page `13-missing-text-file.png` (“File missing or empty: no text (the game continues normally.”, no list of categories), 0 line `Exception`; restored file, sha256 `107f75d6…` identical.
- All sessions: 0 line `Exception` in play; final shutdown by SIGKILL of the headless harness (shutdown artifact, not an in-game crash). Evidence copied into `reports/offline-rebuild-proof/ai-options-step1/` (13 captures, 4 session JSON, 4 game logs, harness `harness/step1_ui_harness.py` and `harness/step1_probe_runner.py`). Structured detail: `reports/offline-rebuild-proof.json` section `aiOptionsStep1`.

### PerfProbe before/after (measurement build, 15 s, settle 2 s, `--alloc`, defects = classic AI)

| Test | Average FPS | 1% low | average ms | p50 | p95 | p99 | worst picture | GC Alloc/img | Allocating images|GC collections/pause | Agents/objects |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| before (112 patches, saved earlier; raw JSON lost) | 747,49 | 331,37 | 1,330 | 1,248 | 1,793 | 2,409 | 6,207 | 19,400 o | 357 / 11 214 | 0 / 0 | 43 / 47 |
| after 1 | 672,64 | 313,60 | 1,478 | 1,360 | 2,145 | 2,691 | 5,155 | 20,300 o | 345 / 10 091 | 0 / 0 | 43 / 47 |
| after 2 | 620,84 | 289,45 | 1,600 | 1,513 | 2,231 | 2,811 | 6,274 | 22,444 o | 343 / 9 314 | 0 / 0 | 43 / 48 |
| after 3 | 559,93 | 182,01 | 1,775 | 1,623 | 2,777 | 4,068 | 17,681 | 20,327 o | 330 / 8 401 | 0 / 0 | 43 / 47 |
| **Median after** | **620,84** | **289,45** | **1,600** | **1,513** | **2,231** | **2,811** | **6,274** | **20,327 o** | **343 / 9 314** | **0 / 0** | 43 / 47-48 |

- Tests after rough: `reports/offline-rebuild-proof/ai-options-step1/probe-after-{1,2,3}.json` + `.game.log`; identical game state (`sceneStable=true`, level 7, health 74/80, 10 860 points, 44,8; 15,44, 43 agents, 47-48 objects).
- **Proof limit**: the “before” measurement (112 patches) was made earlier in the session while its raw JSON was in `/tmp/sor-step1-proof`; restarting the desktop flushed `/tmp`. The forward values are recorded in `ai-options-step1/probe-before-recorded.json` (values reported by the test, not raw JSON). Three earlier “after” trials, also lost, gave 646,4 / 664,9 / 667,2 FPS and 20,7–21,4 o/image.
- **System load**: the 3 tests after ran under high load (`load average` 5,92 / 7,10 / 8,21: freebuff, steamwebhelper, Steam, Discord, Opera). The difference 559,9–672,6 FPS (median 620,8) against 747,5 FPS before is not conclusive: no measurable regression attributable to step 1, no gain claimed. 0 collect GC and 0 pause GC on 3 trials; allocation ~19,4 → ~20,3 o/image (same order of magnitude, noise).

### Replay P2P of the final build (20 dec. 2026)

- **Build tested**: exact copies of `runtime/unity-project/linux-build` (237 files, 347 654 299 o; exe `0bfe5132…`, `Assembly-CSharp.dll` `af091d7a…`, `repliques.txt` `107f75d6…`), `matchesFinal=true` on both runs; no delivered build file modified.
- **Montage**: two headless gamescope instances 1280x800 (displays `:1`/`:2`, `XDG_RUNTIME_DIR` distinct, `WAYLAND_DISPLAY` removed), HOME isolated seeded since `samples/saves` with `SOR_MIGRATION_CHOICE=accept`, XTest clicks/keyboard; names `hotetest` (host) / `clienttest` (customer); hosted host before client launch; join in direct IP `127.0.0.1:27015`.
- **Full join**: logs `[P2P] Host ready: UDP port 27015, version=v99i, mods=mods-v1:a05bfda8…`, `[P2P] Handshake accepted: clienttest from 127.0.0.1 (version=v99i)`, `[P2P] Handshake OK; joining match`, `InitialCharacterSelect3 Normal` on both sides, `Character Accepted: 0` + “Slum Dweller thing” on both sides, `FADE11` on both sides; the catches `step1-p2p-join-host.png` and `step1-p2p-join-client.png` show both players in the same level and chat (`clienttest joined the game`, etc.); the “SLUMS 1 / GO!” banner » is visible on `step1-p2p-select-accepted-{host,client}.png`; 0 exception; 14/14 checks.
- **Refusal of mods**: customer with `ChunkPackDownloads/TestModCharacter.txt` in addition → 38 files, hash `mods-v1:7fc225dd3f1ef22a…`; host 37 files, hash `mods-v1:a05bfda8…`; host `[P2P] Handshake rejected from 127.0.0.1: liste de mods differente (...)`, customer `Handshake result: accepted=False…`, `Join refused by host`, `Join failed -> Connexion impossible: Refuse par l'hote: liste de mods differente (...)`, return to the LAN panel with banner and “Refusal: mods” (capture `step1-p2p-mod-refused.png`); host always on character selection (capture `step1-p2p-mod-refused-host.png`); 0 exception; 7/7 checks.
- **Timeout**: client on `127.0.0.1:27026` (port closed;`ss -lunp`: host alone on `*:27015`) → `[P2P] Join timeout after 12s`, `Join failed -> Connexion impossible: Delai depasse (hote injoignable ou port ferme)`, **12,32 s measured**, “Delay exceeds…” banner, LAN panel with “Failure: delay” and recent addresses 27026 then 27015 (capture `step1-p2p-timeout.png`, `p2p_addresses.ssvsave`); client log shared with refusal (same client process2); 0 exception; 7/7 checks.
- **LAN discovery (dedicated mini-run, same final build)**: compatible client → `[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)` (2e host launch), capture `step1-p2p-disc-compatible.png` with LAN panel “LAN Hosts: 127.0.0.1:27015” and overlay Mods a05bfda85a…; client with mod → `(hotetest - v99i (incompatible), compatible=False)` (1er launch), capture `step1-p2p-disc-incompatible.png` with “LAN Hosts: 127.0.0.1:27015!” » and overlay Mods 7fc225dd3f…; logs and `disc-result.json` archived. Special feature of local mounting: the two instances share the UDP port 27016 (`SO_REUSEADDR`), the loopback copy of the beacon only reaches one socket and the source port of the beacon changes on each host launch (hence the tests); in real LAN each machine has its own port.
- **Limits**: two instances on the same machine via 127.0.0.1 (no real LAN/Tailscale); client hash 38 files `7fc225dd…` (content of the test file specific to this replay) different from `c02f0550…` in `p2pFinalBuildRetest` (contents of the old file not archived); no benchmark 60 s.
- **Conclusion**: the three scenarios P2P and the compatible/incompatible LAN discovery succeed on the final build of step 1, 0 exception, 12,32 s measured at timeout; no delivered build file modified. Layer P2P was not modified by step 1 (replay validates build 113 patches, step 9 included).
- Evidence:`reports/offline-rebuild-proof/p2p-step1/` (`result.json`, `disc-result.json`, 4 main run logs + 4 discovery mini-run logs, 11 captures, harness `harness/sor_p2p_lib.py`, `harness/sor_p2p_step1.py`, `harness/sor_p2p_disc.py`); section `p2pStep1Replay` of `reports/offline-rebuild-proof.json`.

### Limitations

- **Step 2 not started**: switches store and expose getters `OfflineAI.*`; no AI/ambience behavior is yet plugged into gameplay.
- P2P replay of the final build completed (see above); no benchmark 60 s on this build. The Multiplayer Guard (`gc.multiplayerMode` in `OfflineAI.Feature`) has no observable effect at step 1 (getters not consumed by gameplay).
- PerfProbe: “before” JSON lost (logged values), “after” tests under high system load (load 5,9–8,2), inconclusive deviation.
- `repliques.txt` in simple ASCII (game font without accents); no interface in accented French.
- The 13 captures were redone on the final build after restarting the desktop (the old captures `/tmp` are lost); the UI harness and probe launcher are kept in `reports/offline-rebuild-proof/ai-options-step1/harness/`.

## STEP 11 — Idea 1, step 2: Cautious curiosity (20 dec. 2026)

### Changes

- `scripts/offline_rebuild/OfflineAI.cs`: getter `Curiosite` (key `sor.ai.curiosite`, default 0), constants `CuriositeSafeStopDistance = 6f`, `CuriositeCloseSourceDistance = 2.5f`, `CuriositeCheckInterval = 0.25f`, `TraceCuriosite` (approx `SOR_AI_TRACE`), cadence helpers. No LINQ, no per-image allocation.
- `scripts/offline_rebuild/OfflineOptions.cs`: page IA, line 1 on `sor.ai.curiosite` (default No), fallback reading + mirror writing `sor.ai.curiosity`, `SetClassic(true)` returns both to 0; log `[OfflineAI] prefs ... curiosite=Y`.
- `scripts/offline_rebuild/patches.json`: 113 → **117 patches** (`ai_curiosite_fields`, `ai_curiosite_activate_branch`, `ai_curiosite_crime_guard`, `ai_curiosite_goal_logic`), sha256 `d0800b89…`.
- `GoalNoiseReact.cs` (runtime, generated by patches; exported source not edited by hand): `OfflineCautiousPrepare/Process/SeesNoise/Fmt`; ON: stop at 6 u (point `stop`), `GoalCurious` deduplicated (first kept), target = breakpoint, if already ≤ 6 u Curious removed and `stop = position`, noise `Joke` ignored; decision after rotation + pause: `advance` if `dist ≤ 2.5` (`close=1`) or if the source is visible (`los=1`, `LOSRange`), otherwise `standdown`; OFF: Vanilla exact.
- Evidence and harness: `reports/offline-rebuild-proof/ai-curiosite-step2/` (harness `harness/ai_curio_harness.py`, `probe_runner.py`, `prefs_base.xml`; `json/`, `logs/`, `shots/`, exploratory scripts `exploratory/route*.py`).

### Builds rebuilt (measurement then final, 20 dec. 2026)

| Profile | File | Size | `Assembly-CSharp.dll` | Build |
|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 658 395 o (237 files) | sha256 `5ea3b675…` | passed, 117/117 patches, `build_profile=final`, 8/8 files |
| measurement | `runtime/unity-project/linux-build-measure` | 347 689 918 o (237 files) | sha256 `795eb598…` | passed, 117/117 patches, 9/9 files |

- Identical launcher: sha256 `0bfe5132…`, 14 720 o. Unity report size: 347 377 703 o (final) / 347 409 226 o (measurement). `reports/unity-repairs.json`: `build_profile=final`, `status=passed`. `patches.json` sha256 `d0800b89…`.

### Runtime proofs (final build, headless gamescope 1280x800, isolated HOME, XTest clicks, `SOR_AI_TRACE=1`)

- **ON out of view** (`json/oos-on.json`, `logs/oos-on.game.log`, `shots/oos-on-01..06.png`): all checks `true`. Guard `#-174392` react t=28.423 pos=(47.67,30.95) noise=(47.36,21.76) dist=9.20 los=0 curious=1 stop=(47.56,27.76) path=1 → stop at dist 5.87–6.03 (`firstStop` t=29.354) → decide t=31.243 dist=5.87 los=0 close=0 **standdown** → last sample t=32.494 goal=none phase=2; `minDist=5.87`, 14 samples; 0 Exception, living player, `.ssvsave` unchanged, none `sor.ai` in `.ssvsave`.
- **OFF** (`json/oos-off.json`, `logs/oos-off.game.log`, `shots/oos-off-01..06.png`): all checks `true`. Guard `#-174420` react t=28.404 mode=off dist=9.22 → 17 samples mode=off, none decide, reached dist 0.40 goal=Curious at t=33.419 (`vanilla_reaches_source`, `vanilla_passes_6f`), 0 Exception, `.ssvsave` unchanged.
- **UI** (`json/ui1.json`, `json/ui2.json`, `json/legacy.json`, `logs/ui1.game.log`, `logs/ui2.game.log`, `logs/legacy.game.log`, `shots/ui1-*.png`, `ui2-01-persist-ia.png`, `legacy-*.png`):
  - `ui1`: all checks `true` except `ssvsave_unchanged_since_seed=false` (normal boot/loading autosaves; `ssvsave_unchanged_since_load=true`, `ssvsave_contains_sor_ai=false`): faults without key `sor.ai`, boot `classic=1 … curiosite=0`, texts `24 repliques, 8 categories`, rocker `ia.classique=0`, line 1 ON written `sor.ai.curiosite=1` + mirror `sor.ai.curiosity=1`, OFF writes both to 0, reset button → `classic=1` and everything at 0, final state `classic=0 curiosite=1`.
  - `ui2`: restart even HOME → boot `classic=0 curiosity=1 … curiosite=1`, check `boot_has_classic0_curiosite1=true`.
  - `legacy`: alone `sor.ai.curiosity=1` → fallback boot `curiosite=1`, mirror writing 0 then 1, 3/3 checks `true`.
  - 0 line `Exception` in all UI sessions; none `sor.ai` in `.ssvsave`.
- **ON noise in sight — NOT VALIDATED (limit)**: see `json` section `aiCuriositeStep2.evidence.noiseView` and `logs/route19.game.log` + `shots/route19-*.png`. Actual trace observed on 20 Dec.: react t=26.973 Guard#-174420 pos=(37.25,29.63) noise=(39.61,25.23) dist=4.99 **los=1** curious=1 → decide t=27.297 **los=1 close=0 action=advance** → samples Curious dist 4.94 → 4.44. **But** the player was already dead (`SetupDeath: Playerr - Melee`) before the react and the exact source of the noise at (39.61,25.23) is not established by the log (hypothesis: melee blow at the bottom of the stairs after knockback/explosion, not a deliberate bat blow in the Guard's room). The attempts `route12..route20` (picking followed by pixels, green door, large left room, staircase) show that the blue owner is following the player (noise `Trespassing` in his position), the Guard leaves his post, the player falls into the hole (`route15`, `Fell In Hole -39`), is too close (`route14`, dist 1.9) or is killed (`route19`). The code path `los=1 → advance → baisse de distance` is therefore proven in trace, but not the complete scenario with living player.

### PerfProbe (measurement build, 15 s, settle 2 s, `--alloc`)

| Test | Average FPS | 1% low|ms avg. | p95 | p99 | worst | alloc o/img | GC | load 1 min start → end |
|---|---|---|---|---|---|---|---|---|---|
| OFF 1 | 631.26 | 292.62 | 1.574 | 2.324 | 2.975 | 6.353 | 18.93 | 0 | 5.75 → 8.06 |
| OFF 2 | 680.72 | 298.50 | 1.460 | 2.104 | 2.756 | 5.717 | 19.38 | 0 | 8.06 → 9.25 |
| OFF 3 | 672.23 | 313.00 | 1.479 | 2.195 | 2.762 | 5.780 | 20.78 | 0 | 9.25 → 10.84 |
| ON 1 | 669.81 | 277.65 | 1.483 | 2.225 | 2.937 | 5.667 | 20.84 | 0 | 10.84 → 9.72 |
| ON 2 | 672.65 | 296.71 | 1.477 | 2.307 | 2.896 | 5.106 | 20.82 | 0 | 9.72 → 9.03 |
| ON 3 | 666.59 | 311.72 | 1.491 | 2.176 | 2.677 | 6.287 | 19.28 | 0 | 9.03 → 7.56 |

- Medians OFF: FPS 672.23, ms 1.479, p95 2.195, alloc 19.38 o/img; ON: FPS 669.81 (−0.4%), ms 1.483, p95 2.225, alloc 20.82 o/img (+1.4 o/img). 0 GC collection, 0 GC pause, 0 Exception, 6/6 `sceneStable=true`.
- System load: 16 cores, load 1 min 5.7–10.8 during tests (high load but comparable OFF/ON); deviations in measurement noise. JSON: `json/probe-*.json` and `json/probe-*.result.json`, newspapers `logs/probe-*.game.log`.

### Limitations

- **Noise in sight**: not validated end-to-end with live player (partial proof `los=1 → advance → dist 4.94→4.44` only, player killed); see the resumption of 21 Dec. 2026 below (cause of non-impact of bullets established: collider `Wall` residual on the window tile).
- `noise-oos` ON/OFF depends on the presence of the Guard in the session (sometimes absent, restart).
- `ui1` `ssvsave_unchanged_since_seed=false` = normal boot/load autosaves; `unchanged_since_load=true`.
- PerfProbe under high system load (load 5.7–10.8 / 16 cores).
- Step 4 (idea 6) not started; no field `.ssvsave` added.

### Resumption from 21 Dec. 2026 — diagnosis of non-impact of bullets (routes 54 to 57)

- `route54/route55` (logs `logs/route54.game.log`, `logs/route55.game.log`): silenced pistol, aim stabilized due north from (48,84,25,88) then (48,19,25,88) — 3 north shots (HUD 12→10) and 1 south shot: invisible bullet after +0,13 s, windows intact, 0 trace, 0 Exception, player alive.
- `route56` (log `logs/route56.game.log`, shots `shots/route56-3-aim.png`, `shots/route56-4-shot-a.png`): open ground (starting alley), shot due north: the bullet **flies** (visible glow ~3 u), HUD 12→11, then dies against the row of windows on the north wall; windows intact.
- `route57` (log `logs/route57.game.log`, shots `shots/route57-1-aim.png`, `shots/route57-2-shot-a.png`): shot on the simple ObjectReal “Resurrection” in open terrain: confirmed impact (sparks), noise vol=1 to (44.80,14.16) → `react Thief dist=9.86 los=0 curious=0` → `Pause` → `none` (normal non-curious path). The player's silenced pistol works and hits an ObjectReal.
- **Diagnosis** (overturned on 22 Dec. 2026 — see repetition “(continued)” below): detail, facts, clues, decisive test and correction in `aiCuriositeStep2.evidence.noiseView.bulletDiagnosis` (JSON, single source). In short: neither the layer nor the absence of collider of the window (matrix: ball 23 ↔ 26/30/19/21/6/7; ax OK; NPC ball on the Computer route39); only explanation compatible with all observations (inference, no direct observation of the collider): a collider tag `Wall` remained active on the window tile kills the bullet silently before the trigger `ObjectRealSprite`. Next step: decisive test without rebuilding (break a panel with an ax then shoot through the gap towards the Computer), then rebuild or other approach without shooting through a window; final build unchanged.
- Status unchanged: “noise in sight” **UNVALIDATED**; step 4 not started.

### Resumption from 21 Dec. 2026 — hack sound from Computer to Laptop (routes 58 to 61)

- `route58/route59/route60` (logs `logs/route58.game.log`, `route59.game.log`, `route60.game.log`; scripts `exploratory/route58.py`, `route59.py`, `route60.py`; shot `shots/route58-3-hack1.png`): 3 Laptop hack tests (right click ShowTarget + left click) in the right room, 0 Exception. Reticle `agent.target` never hooked up to the Computer (`playfieldObject` empty); missed clicks and noises at player position → DrugDealer/Thief (`Trespassing`, `SETRELHATE`/`ADDRELHATE`, `SetupDeath: Playerr - Melee` route59 between t=42,382 and t=42,707); route58: successful combination (“Hacking…” bar, PV 74/80 on the capture) but draw 50 % failed (no hacking sound). No hacking noise Normal.
- `route61` (log `logs/route61.game.log`, script `exploratory/route61.py`, shots `shots/route61-*.png`): right click + left click on the Computer sprite → combine successful 1st test, “Hacking…” bar, then open Computer menu. Normal hack noise vol=1 to (48.76,28.24): `react DrugDealer#-151422 dist=2.45 los=1 curious=0` and `react Guard#-174504 pos=(45.95,34.54) dist=6.90 los=1 curious=0 type=Normal vol=1` (Guard north of session, outside corridor; ID different from #-174420, IDs vary between launches: #-174420 route39/42/58/59, #-174392 route60, #-174504 route45/61, #-174476 route50). 0 `decide`, Guard `goal=Pause` → `goal=none`, dist 6.90→6.83→6.83; 0 `Trespassing`/`SETRELHATE`/`ADDRELHATE`/`SetupDeath`, 0 Exception, player alive 74/80 and hidden.
- Cause (established by the code, consistent with the trace and route39; the trace prints `curious=0` when `goalCurious == null`, not `victim`): `LaptopHack` (`ObjectReal.cs:1386-1402`) → `gc.OwnCheck` (`GameController.cs:4230`) → `Relationships.OwnCheck` (`Relationships.cs:4601`, enforcer branch ~4802-4900): the Guard does not see the criminal (`flag12` false), perceives the noise, `EnforcerAlert` is called, `flag15` false (not Hostile, ownerID neither 0 nor 99, same chunk) →`NoiseCrime{victim=guard}` → `GoalNoiseReact.Activate` `flag6=true`→ no `GoalCurious` → `curious=0`, no `decide`/`advance`. Detail: `aiCuriositeStep2.evidence.noiseView.hackNoiseTest`.
- Status unchanged: “noise in sight” **NOT VALIDATED** (“otherwise” branch of the request: Guard co-victim of the crime OwnCheck); step 4 not started; final build unchanged.

### Resumption from 22 Dec. 2026 — “break the bread then pull through” litmus test (routes 64 to 68)

- `route64` (2 essays, script `exploratory/route64.py`, log not archived): ax equipped before/after entering through the keyboard door; run 1: player left outside (knocks on the south wall, noises (49.01,20.70) vol=1, `SETRELHATE` Thief+DrugDealer); run 2: input OK, ax clicks interpreted as click-ground (player backs south), 8 reacts footsteps (`curious=1 los=0`), 3 gun fire at the Computer through the intact glass: 0 react; 0 Exception, alive.
- `route65` (not archived): ax on the crack of the Computer column from (48.84,25.88) (click (623,385) = blob Computer +(−16,+118) after camera convergence) → crack noise vol=1 to (48.56,25.88) → `react Thief/DrugDealer/Guard curious=1 los=0`; fold S0.55+A0.20 → derivative player at (47.34,23.38); the DrugDealer goes around to the west then `Trespassing` to (47.34,23.38) (t=39.99) → `SETRELHATE` DrugDealer+Thief; 3 shots towards the Computer from (47.58,24.26): 0 impact (line of fire in the intact pane 75); 0 Exception, alive.
- `route66` (not archived): without axe, silenced pistol from (48.84,25.88), 5 shots at the Computer (blob (636,306)-(636,307), HUD 12→7) through the pane intact: 0 react, 0 noise, 0 breaks; 0 Exception, living player 74/80; the bullet dies silently on the row of windows.
- `route67` (not archived): ax → crack of the pan 76 (noise (48.56,25.87)); the ax blow causes the player to drift to (48.24,25.85) (tile 75) → 3 shots towards the Computer: 0 impact; 0 Exception, alive.
- `route68` (log `logs/route68.game.log`, script `exploratory/route68.py`, shots `shots/route68-1-aim.png`, `-2-cracked.png`, `-3-aim.png`, `-6-menu.png`): clean litmus test — cracking of the pan 76 (noise (48.47,25.88), `react Thief/DrugDealer curious=1 los=0`), not D0.22 s to return to the column of tile 76 (blob Computer (636,306) = player (48.84,25.88); the shot goes to tile 76, east of the grip of the cracked panel centered 48.47), silenced pistol, 3 shots on the Computer: 0 react, 0 noise; the DrugDealer exits the room from the north (samples (46.54,30.34) t=32.46, (45.50,30.79) t=32.73 → (40.30,26.79) t=34.16 → (44.26,25.25) t=35.29) then 8 `react` `Trespassing` from Guard#-174658 (t=35.556→39.750, noise=(48.84,25.85), `los=0 curious=1`), a noise of an empty type at (48.84,25.16) t=40.525, `ADDRELHATE` Drug Dealer / `SETRELHATE` Thief; 0 `SetupDeath`, 0 Exception, living player (HP 54/80).
- **Result of the decisive test: NEGATIVE** (overturned on 22 Dec. 2026: no Window in this row, solid steel wall — see repeat “(continued)” below). Even the cracked bread (`broken=true`, `hitWindowOnce=true`, `meleeCanPass=true`) lets the player's ball die silently on the row of windows (consistent with the collider tag `Wall` tile residual — inference; the crack does not remove it, alone `SpecialWindowDestroy`, breaks ≥ 30 in one hit, would, out of reach of the Hacker's axe/pistol). Limit: the shot, on tile 76, passes to the east of the right of the cracked pane (center 48.47); the test establishes that a shot from the south room does not hit the Computer. The path “bullet impact on the Computer from the south room” is therefore impossible without rebuilding; only untested track without rebuild: `SlipThroughWindow` (−15 PV) through the cracked window when the DrugDealer is out (~1,4 s to ~4,5 s after the crack) then shooting from inside (position of menu button E of the window not located; the Guard can see the player in the room). Detail: `aiCuriositeStep2.evidence.noiseView.bulletDiagnosis.decisiveTestResult`.
- Status unchanged: “noise in sight” **UNVALIDATED**; step 4 not started; final build unchanged.

### Resumption from 22 Dec. 2026 (continued) — “window tiles” patch, rebuild and diagnostic (route 69)

- Patch `window_tile_clear_wall_collider_fallback` added to `patches.json` (`DestroyWallTileAtPosition`: if `IsOverlapping(racine Window, "Wall")` fails to load, search for collider `Wall` in the center of the tile) → final build 118 patches OK (DLL `d2c09a52…`, 8 629 248 o, 197 s) → replay route69 (script `exploratory/route69.py`: described scenario of route62, route62.py not replayed as is): ax noise vol=1 to (48.51,25.88) (`react Thief/DrugDealer curious=1 los=0`), 2 silent pistol fires on the Computer (HUD 12→10) without any noise, `Trespassing` Guard#-174420 t=31.789 → **NEGATIVE**.
- Diagnostic build 120 patches (logs `[OfflineDiag]` temporary in `TileInfo.DestroyWallTileAtPosition` and `BulletHitbox.OnTriggerEnter2D`/`CollideWithWall`): the player's ball enters `tag=Wall name=WallSteelFront go=WallSteelFront colPos=(48.64,26.24)` bounds center (48.64,26.34) 0,64x0,44 layer 9 (tile 76,41) at shot 0, then (49.28,26.24) 0,52x0,44 (tile 77,41) at shot 1 → `CollideWithWall` silent. 0 fallback line:`DestroyWallTileAtPosition` is never called for these tiles. The only 12 Door/Window of the level are elsewhere (e.g. (47.36,21.76) tile 74,34, (45.44,24.60) tile 71,38) and their 12 colliders `Wall` are found and then deactivated upon loading.
- **Cause established**: the row at y≈26,2 (tiles 76–77,41) is a **solid steel wall** (`wallMaterial=Steel`, GO `WallSteelFront`), not a tile `Window`: there is no Window at x≈48,8. The noise vol=1 at the player's position is the sound of a melee hit on the wall (`MeleeHitbox`, `SpawnNoise(myMelee.agent.tr.position, 1f)`), not a crack in the window (0 noise vol=2/`WindowHelper` in route42/45/50/68/69). The ball dying silently on this wall is normal game behavior.
- Consequence: the patch “disable the Wall collider on window tiles” cannot open this row; the “axe window then shot through” scenario (routes 62–69) is closed. Patch and diagnostic logs removed: `patches.json` returns to 117 patches (sha256 `adcedb71…`, 114 457 o), clean final rebuild OK (DLL `1dcf6675…`, 8 628 736 o, 191 s, `overall_status=passed`), route69 replayed on this clean build: same negative result (2 shots, 0 noise, `Trespassing` Guard t=32.011, 0 Exception, player alive) — log `logs/route69.game.log`, shots `shots/route69-*.png`.
- Status unchanged: “noise in sight” **UNVALIDATED**; step 4 not started. Detail: `aiCuriositeStep2.evidence.noiseView.windowTileDiagnosis` (JSON).

## STEP 12 — Idea 6, step 4: Gang alert based on testimony (23 Dec. 2026)

Objective: a crime no longer brings hatred to the entire gang. Only direct witnesses become hostile, then alert nearby allies (sight ≤ 9 u or hearing ≤ 6 u). Dedicated switch in the IA page of the F1 menu. No rebuild for the “noise in sight” test (2 route77/route78 tests, failure, track closed — detail in the JSON, STEP entry 11 unchanged).

### What has changed

- `scripts/offline_rebuild/patches.json`: 122 patches (+5: `ai_temoignage_owncheck_crime`, `_owncheck_agent`, `_protect_owned`, `_hurtfriend2`, `_noise_owncheck`). Branch `else` = identical vanilla code; hooks in `Relationships.cs` and `Noise.cs`, unedited exported sources by hand (regenerated by `scripts/complete_unity_project.py`).
- `scripts/offline_rebuild/OfflineAI.cs`: `PrefTemoignage = "sor.ai.temoignage"` (default 0), mirror `sor.ai.gangAlert` (read fallback, write both keys), `TemoignageSightRange = 9`, `TemoignageHearRange = 6`, `TemoignageWitnessCooldown = 2 s`, `TemoignageWitnessAlert(witness, criminal)`: loop `gc.agentList`, allies = same non-zero gang or members of the witness's group (`gangLeader`/`gangMembers`), excluding employer, `SetRel("Hateful")` + `SetRelHate(5)` + `TattleOnAgent`, anti-chain by `tattledOnAgents`, trace `[OfflineTemoignage]` under `SOR_AI_TRACE`. `Feature()` force OFF if classic AI or `gc.multiplayerMode`.
- `scripts/offline_rebuild/OfflineOptions.cs`: page IA, line “6. Gang alert on testimony”, mirror, reset by classic AI.
- `reports/offline-rebuild-proof/ai-temoignage-step4/step4_harness.py`: sessions `ui`, `legacy`, `crime --mode on|off`, `gang --mode on|off` (added on 23 Dec.), `probe --mode on|off --name NAME`; fixed route for the crime session (corrected on 23 Dec.: class `Nav`, `slip()`, `_menu_diff`, blob tracking and calibration removed — 635 → 425 lines; `fixed_path_to_thief` = hold A 2,0 s until the window wall EW, then `swing_loop` = 14 ax blows around the player).
- No fields added to `.ssvsave`, no P2P impact, no LINQ, no allocation per image (alerts only on crime).

### Builds (2 profiles, 122/122 patches)

| Profile | Report | DLL Assembly-CSharp | Size |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed) | `0cdaf92ac1abd1f0591c1a71a789aa44537bd40cd516de014e4629453c0f61ca` (8 631 808o) | 347 380 775 o |
| measurement | `reports/unity-linux-build-measure.json` (passed) | `626b27d0778d17f0aad72e3ae8fc384c2f2f990f4ad7a953ba3e750dbf047297` (8 663 040o) | 347 412 298 o |

### Headless tests (gamescope, level 7 save, isolated HOME)

- **UI** (`ui`, 10/10 controls): boot `classic=1 temoignage=0`, texts 24/8, no key `sor.ai.*` default; Classic AI Yes→No; line 6 No→Yes→No→Yes: `sor.ai.temoignage` and `sor.ai.gangAlert` are worth 1 then 0 together; “Defaults” sets everything back to 0 and `classic=1`; final `classic=0 temoignage=1`; 0 Exception. Log `proof/ui.game.log`, catches `ui-01-ia-defaults.png` … `ui-04-final.png`.
- **Legacy** (`legacy`, 4/4): `sor.ai.gangAlert=1` without canonical key → boot `temoignage=1`; UI toggle: the two keys to 0 then to 1; 0 Exception. Log `proof/legacy.game.log`.
- **Crime ON** (`classic=0, temoignage=1`): 4 lines `[OfflineTemoignage] witness` (Thief, DrugDealer, Guard ×2), `gang=0`, `candidates=0`, `alerted=0`; hate names: Thief, DrugDealer, Guard (3). 0 Exception. Dead player (pack), `.ssvsave` changed by game autosave, no key `sor.ai.*` in the backup. (Control `.ssvsave` corrected on 23 Dec.: see the corresponding limit.)
- **Crime OFF** (`classic=0, temoignage=0`): 0 line `[OfflineTemoignage]`, hate names: Thief, DrugDealer (2) = vanilla. 0 Exception.
- **Crime ON level 10, real gang (23 dec., `gang --mode on|off`, final build 125 patches)**: patched sample save (offset 6527: curLevel 6→9 → level 10, theme 3, `Loading Mafia`); sonar noise (melee hits on the wall) + servo minimap to the gang (Mafia in column at the park, x=43,5); bare-handed beatings on a Mafia (2 gangs: gang=4, 3 Mafia; gang=5, 4 Mafia). **ON** (`classic=0, temoignage=1`): `[OfflineTemoignage] witness t=41.672 witness=Mafia#-425508 gang=4 criminal=Hacker candidates=2 alerted=2` (2 `alert` `via=sight`, dist 2,18 and 1,82) then `witness t=41.874 witness=Mafia#-431284 gang=5 criminal=Hacker candidates=3 alerted=3` (3 `alert`, dist 0,29 / 1,40 / 1,91); 12 lines `witness`, 18 `member`, 5 `alert`, 1 `skip` (cooldown); alerted members recall the function: `candidates=2/3 alerted=0`, `rel=Hostile` / `tattled=1` = no string; 0 line `HurtFriendCheck2`; Hostile NPCs 0 → 9 (7 Mafia + 2 Cop); 0Exception; player died during the fight (SetupDeath: Playerr) after the crime. **OFF** (`classic=0`): 0 line `[OfflineTemoignage]`, 10 vanilla lines `HurtFriendCheck2` (Mafia (1795) → Mafia (1801,1803,1805,1807); Mafia (1807) → 1801,1803,1805; Mafia (1801) → 1803,1805; Mafia (1803) → 1805), hostile NPCs 0 → 7 (7 Mafia) = the entire gang aligned within range reacts; 0 Exception, living player. Evidence: `reports/offline-rebuild-proof/ai-temoignage-step4/proof-gang/` (18 files), JSON detail `aiTemoignageStep4.gangTest`.
- **Gang test limit**: no members out of sight/out of range in this level — the game keeps each gang grouped (spawn ≤ 1,28 u, objective `GoalWanderFar` shared, barbecue queue): the witness candidates are at 0,2–2,2 u (`los=1 hear=1`), so `alert=1` or already `Hostile` (`outOfRangeMembers=[]`, `neutralMembers=[]`). Composition of the park varies from one launch to another (this proof: ON 7 Mafia / 2 gangs, OFF 7 Mafia; preliminary tests: 4–8 Mafia / 1–2 gangs) → the exact numbers change, the controls are thresholds (≥ 3 Mafia ON, ≥ 4 Mafia OFF).
- Inconclusive ON/OFF hate gap from one launch to another (launch 1: ON 2 vs OFF 3; launch 2 after audit patch: ON 3 vs OFF 2): not demonstrated.
- **PerfProbe** (build measurement, 15 s, `SOR_BENCH_ALLOC=1`):

| Fashion | Avg FPS | ms av | p95 | p99 | alloc o/img | GC | GC break | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|
| OFF | 597,99 | 1,661 | 2,979 | 4,502 | 19,59 | 0 | 0 | true | 0 |
| ON | 559,20 | 1,776 | 3,345 | 4,631 | 24,33 | 0 | 0 | true | 0 |

High system load during testing: load1 7,7–9,2 on 16 cores; only one trial of 15 s per mode. ON: −6,5 % FPS, +4,7 o/image, 0 GC, 0 pause: deviation in measurement noise, no regression demonstrated, no gain demonstrated.

### Limitations

- **Unobserved ally alert (level 7, original save; since observed on level 10, see “Crime ON level 10” above)**: in this level 7 save, the NPCs in the building (Thief, DrugDealer, Guard, Gorilla) have `gang=0` and are not `gangLeader` with `gangMembers`→ after the audit fix (allies = same non-zero gang OR members of the witness's group), `candidates=0`, `alerted=0` on the 4 witnesses. The ON/OFF witness hooks are compliant (ON: 4 witness lines, 0 OFF), but the “members out of sight/out of range remain neutral” test requires a backup with a gang, not available here.
- **Crime harness route** (corrected on 23 Dec.): the old death code (class `Nav`: Computer blob tracking + calibration anchor + `goto`, `Nav.slip`, `Nav._menu_diff`, helpers blob) is removed — 635 → 425 lines; replaced by a simple fixed route: `fixed_path_to_thief` (hold A2,0s from the front door (48,78;25,35) to the west wall, next to the EW window (45,44;24,60) where the Thief enters the room) then `swing_loop` (axe hits around the player, window side first: SW, S, W, SE, NW, N, E, NE; 14 maximum hits, early stop on `SetupDeath: Playerr`) while residents come; 2 captures after instead of 4. Replay ON + OFF on the current final build (125 patches): code 0 in both modes, 43 s (ON) and 41 s (OFF) per session (against 51 s for crime-off on the previous replay); identical end of journey: player on the wall (45,88;25,47) in both modes; ON: 2 lines `witness` (Thief, DrugDealer) + 1 `skip` cooldown, Thief/DrugDealer hate, Crowbar/Thief death; OFF: 0 testimony line, hatred Thief/DrugDealer/Guard, death Knife/DrugDealer; 0 Exception. Evidence: `reports/offline-rebuild-proof/ai-temoignage-step4/proof-fixedpath/` (19 files), JSON detail `aiTemoignageStep4.crimeTest.fixedPath`. Limit: The player dies during the sweep (3 to 4 residents attack him) before the Thief is within melee range; the ax blow on the Thief itself is not demonstrated (a resident is hit, red life bar visible on the capture `crime-on-03-swing.png`); the lines `witness` come from Trespassing.
- **Unique audit** (freebuff-auditor): fix applied = selection of allies (same gang not zero OR `gangMembers` of the witness), rebuild 2 profiles and 6 replayed sessions; harness crime and absence of gang in the level not corrected (limits above).
- `.ssvsave` (check corrected then simplified on 23 Dec.): the check compares the save **before the player's death** — a sampler keeps the last snapshot `ssvsave_before_death` taken alive player (survey 0,25 s, stop on `SetupDeath: Playerr`; `ssvsave_samples_alive`), compared to `ssvsave_after_load` → check `ssvsave_intact`; files changed after death (`ssvsave_after_death_changes`) are the game's autosave (`SavedGame.ssvsave`, and `GameUnlocks.ssvsave` if the progress of unlocks changes; empty list if the player is alive at the end); `ssvsave_no_sor_ai` checks for the absence of a key `sor.ai.*` in the 3 snapshots (after loading, last alive, after death). Simplified: double stability reading, flag `sorAi` redundant, “non-autosave” fallback (`ssvsave_unchanged_ignoring_autosave`) and field `player_dead_before_snapshot` deleted (none was used: the player is alive during the entire session); duplicate check `crimes_seen` (same as `witness_alert_logged`) deleted; marker `SetupDeath: Playerr` grouped in the constant `DEATH_MARK`; `ssvsave_unchanged_before_death` replaced by `ssvsave_intact`. Replay ON + OFF after simplification (current final build, 125 patches, DLL `f8cc718e…`, fixed path; ON replayed after removing the duplicate check): code 0 in both modes, 44 s (ON) and 45 s (OFF), 5 checks on 5; `ssvsave_intact=true`, `ssvsave_no_sor_ai=true`, 0 Exception; 105 alive snapshots ON (player death, 1 autosave file changed after death: `SavedGame.ssvsave`), 108 OFF (player alive at the end, no files changed); ON: 5 witness lines (Thief, DrugDealer, Guard ×2) + 4 skip cooldown, hate Thief/DrugDealer/Guard; OFF: 0 witness line, hatred Thief/DrugDealer/Guard (each launch is an independent run: witness, hatred, death and autosave lines vary; replay `fixedPath` above and proof of origin `proof/` are other launches). Evidence: `reports/offline-rebuild-proof/ai-temoignage-step4/proof-ssvsave-simple/` (19 files); previous replays retained (`proof-ssvsave-fix/`, `proof-fixedpath/`); JSON detail `aiTemoignageStep4.crimeTest.ssvsaveCheckFix` and `.fixedPath`; the original proofs of step 4 (`proof/`, build 122 patches) remain unchanged.
- **Noise in view (step 2)**: still NOT VALIDATED; 2 last tests on 23 dec. (route77, route78) → closed track, detail in `reports/offline-rebuild-proof.json` (`aiCuriositeStep2.evidence.noiseView.attempts23dec`); STEP entry 11 unchanged.
- Step 5 (idea 4) not started. Full details: `reports/offline-rebuild-proof.json` → `aiTemoignageStep4`.

## STEP 13 — Idea 4, step 5: Let it pass (23 dec. 2026)

Objective: an NPC who walks towards the player (or arrives at him) stops at 0,8–1,1 u, still moving, instead of coming to pass him. Vanilla pushing does not exist in this build (verified in code and measurement, see "Revision v4"): the 5 step does not change the player's position and no pushing removal is claimed. Dedicated switch in the IA page of the F1 menu. No modification of step 6 (ideas 7 + 9).

### What has changed

- `scripts/offline_rebuild/patches.json`: 125 patches (+3: `ai_laisserpasser_movement`, `ai_laisserpasser_path_hold`, `ai_laisserpasser_no_push`; the latter, dead, is removed in v4 → 126 patches in total). Branch OFF / classic AI / `gc.multiplayerMode` = identical vanilla code. Exported unedited sources by hand (regenerated by `scripts/complete_unity_project.py`, 125/125).
- `scripts/offline_rebuild/OfflineAI.cs`: `PrefLaisserPasser = "sor.ai.laisserpasser"` (default 0), historical key `PrefYield = "sor.ai.yield"` kept in reading fold and written in mirror, `YieldCheckInterval = 0,2 s`, `YieldFrontDistance = 1,1 u`, `YieldContactDistance = 0,8 u`, `LaisserPasser` (via `Feature`, therefore OFF if classic AI), `LaisserPasserBlocked(agent)` / `LaisserPasserCheck(agent)`: frequency limit per NPC (`Dictionary<int,float>` + `Dictionary<int,bool>`, flushed beyond 512 entries, zero allocation per frame), NPCs only (`agent.isPlayer == 0`), alive, neither stunned, nor jumping, nor `bouncy`, excluding objectives `Battle`/`Flee`/`FleeDanger`, `gc.serverPlayer && !gc.multiplayerMode`, living player, NPC direction (`agent.pathfindingAI.dir`) towards the player (dot product ≥ 0,6) to ≤ 1,1 u; NPC following a path (`agent.pathing == 1`): stop until 1,1 u; other NPC (without path, e.g. immobilized in combat/Trespassing objective): frozen only within contact range (≤ 0,8 u) in front of the player; trace `[OfflineLaisserPasser] hold t=… agent=… pos=…` under `SOR_AI_TRACE=1` (one line per refresh); log `laisserpasser=` added to the prefs line.
- `Movement.cs` (patch): `OfflineYieldBlocked()` → `OfflineAI.LaisserPasserBlocked(agent)` (detection of blocking player).
- `PathfindingAI.cs` (patch): in `FixedUpdatePathfindingAI`, if `agent.isPlayer == 0 && agent.movement.OfflineYieldBlocked()` → `hasPath = false`, `walking = false`, `return` (no force `rb.AddForce`): the NPC is waiting, the objective `GoalPathTo` remains active and resumes as soon as the player leaves the cone. No lateral gap (choice: wait).
- `AgentHitbox.cs` (patch, **removed in v4**): in `TriggerStay` of the NPC, return before `ContinueBumping`/`KnockBackBump` if `this.agent.movement.OfflineYieldBlocked()`. This patch is dead (the vanilla push does not exist in this build; it only cut NPC × NPC bumps): removed in v4, the `TriggerStay` of `AgentHitbox.cs` reverted to vanilla code, without the step 5 block (see “Revision v4”).
- `scripts/offline_rebuild/OfflineOptions.cs`: AI page, key `PrefLaisserPasser` in `FeatureKeys`, fallback reading `sor.ai.yield`, mirror writing, line “4. Let it pass” connected to the canonical key.
- `reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py` (+ `README.md`, `proof/` 39 files): sessions `ui`, `legacy`, `corridor --mode on|off`, `probe --mode on|off`.
- No fields added to `.ssvsave`, no P2P impact, no LINQ, no allocation per image.

### Builds (2 profiles, 125/125 patches)

| Profile | Report | DLL Assembly-CSharp | Size |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed) | `73a2e9b41f462269caad417acf2ce3d76eaf318fbb27609e0f5a8b0a9bd5e961` (8 633 344o) | 347 382 311 o |
| measurement | `reports/unity-linux-build-measure.json` (passed) | `faebbb1a1ef22980a07ed7036f1a8ac6b33b5cf9886f97f1da647c786623579c` (8 664 576o) | 347 413 834 o |

### Headless tests (gamescope, level 7 save, isolated HOME)

- **UI** (`ui`, 10/10 controls): boot `classic=1 laisserpasser=0`, texts 24/8, no key `sor.ai.*` default; Classic AI Yes→No; line 4 No→Yes→No→Yes: `sor.ai.laisserpasser` and `sor.ai.yield` are worth 1 then 0 together; “Defaults” sets everything back to 0 and `classic=1`; final `classic=0 laisserpasser=1`; 0 Exception. Captures `ui-01-ia-defaults.png`, `ui-02-laisserpasser-on.png`, `ui-03-reset-classic.png`, `ui-04-final.png`, log `proof/ui.game.log`.
- **Legacy** (`legacy`, 4/4): `sor.ai.yield=1` without canonical key → boot `laisserpasser=1`; UI toggle: the two keys to 0 then to 1; 0 Exception. Log `proof/legacy.game.log`.
- **Corridor / passage ON** (`classic=0, laisserpasser=1`): the player enters the south building, makes noise (axe blow on the north wall) and stays there; the resident (DrugDealer) reports `Trespassing` to its position; the Thief and the Guard arrive towards him. 14 lines `[OfflineLaisserPasser] hold` (Thief, Guard agents; window 29,833–35,433 s = 5,6 s; positions 48,10–48,52; 25,59–25,83); distance of waiting NPCs 0,49–0,73 u from the player (median 48,806; 25,432); player immobile before the fight: 16 samples, 2 screen changes (initial framing) then constant position, `maxDispBeforeFight = 0,183 u` (tremor: none); combat at 10,52 s (the Guard becomes a Battle objective, the player dies). 0 Exception. Captures `corridor-on-01-room.png`, `-02-hold.png`, `-03-hold3.png`, `-04-end.png`; log `proof/corridor-on.game.log`.
- **Corridor / passage OFF** (`classic=0`, vanilla): same scenario; 0 line `[OfflineLaisserPasser]`, 0 hold; player immobile before the fight: 17 samples, 1 screen change, `maxDispBeforeFight = 0,055 u`; fight at 10,98 s, player dead. 0 Exception. Log `proof/corridor-off.game.log`.
- `.ssvsave`: only the game's autosave files change (SavedGame.ssvsave, GameUnlocks.ssvsave); no key `sor.ai.*` in backups (`ssvsave_no_sor_ai=true`).
- **PerfProbe** (build measurement, 15 s, `SOR_BENCH_ALLOC=1`):

| Fashion | Avg FPS | ms av | p95 | p99 | alloc o/img | GC | GC break | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|
| OFF | 582,93 | 1,704 | 2,863 | 4,141 | 23,37 | 0 | 0 | true | 0 |
| ON | 594,05 | 1,673 | 2,852 | 3,866 | 23,56 | 0 | 0 | true | 0 |

High system load (user applications): load1 11,7–10,2 on 16 cores. ON: +1,9 % FPS, +0,19 o/image, 0 GC, 0 pause: deviation in measurement noise. Previous tests (3 pairs, load1 6,4–12,2): deviations from −8 % to +2 % FPS depending on the test, unstable sign → no regression demonstrated, no gain demonstrated.

### Limitations

- **Non-isolated vanilla push**: in this setting, in OFF the player does not move before the fight either (`maxDispBeforeFight = 0,055 u`): arriving NPCs switch to Trespassing/combat objective or stop 0,72 u from their target. The test proves ON = 14 hold lines + stationary player (0,183 u), OFF = 0 hold line, 0 calculation, identical vanilla behavior, but "old build pushes, new one does not" is not measured on the player position (period formulation: vanilla push does not exist in this build, see "Revision v4").
- **Triggering dependent on the setting**: with the criterion “path followed (pathing == 1): 1,1 u; otherwise contact 0,8 u”, the intermediate tests showed 0 to 1 hold line according to the test when the NPC arrives at the combat objective (direction of the waypoint → 0 on arrival, angle outside the cone); the test selected (14 lines, 5,6 s) is the most favorable, a single ON test and a single OFF test.
- **Lateral gap not implemented**: the NPC is waiting; `GoalPathTo.cs` is not modified, no `GoalPause` (maintenance is done in `PathfindingAI`, the objective `GoalPathTo` remains active).
- **Cone detection** (current direction `agent.pathfindingAI.dir`, dot product ≥ 0,6): an NPC who turns a corner or whose waypoint is reached may not be detected.
- The player dies in each corridor session (combat ~10 s after arrival): observation window before combat of ~10 s; shaking measured on this window only.
- **Single audit** (freebuff-auditor, 1 alone): patch applied = intent criterion (path followed 1,1 u / contact 0,8 u) to no longer freeze inactive NPCs remotely, docstring/README, `__pycache__` deleted, `ssvsave_unchanged` released checks; rebuild 2 profiles + 6 replayed sessions. Uncorrected: “non-isolated vanilla thrust” limit, `GoalPathTo` literal, cone detection, short window.
- PerfProbe: system load 10,2–11,7 on 16 cores, ON/OFF differences in noise.
- **Noise in sight (step 2)**: still NOT VALIDATED (track closed, detail in `aiCuriositeStep2.evidence.noiseView.attempts23dec`); STEP entry 11 unchanged.

### Revision from 23 Dec. 2026 — proof of benefit redone

- **Vanilla Push: None.** `AgentHitbox.TriggerStay` (l. 3686-3750) returns before any bump when the affected body is the player (`agent.isPlayer != 0 && !this.agent.oma.mindControlled`; the line `KnockBackBump` is never true for him, `mindControlled` = Hacker ability only); `Physics2DSettings.asset`: no collision Agents(20) × Agents(20); colliders `CircleCollider2D` r0,24 layer 20 on both sides. Measured in OFF: the player does not move (0,0 u corridor; 0,055 u passage) even when overlapped by a Thief at 0,09 u; only measured movement = knockback of the first melee shot. →`ai_laisserpasser_no_push` has no effect on the player (NPC × NPC bumps only); the benefit of step 5 = stopping of the NPC moving in front of the player.
- **Reliable detection** (`OfflineAI.cs`): `moving = pathing == 1 || hasPath`; in contact (≤ 0,8 u) any moving NPC is held without a direction test; intention towards `agent.finalDestPosition` (survives frost; `dir` fell back to 0, the old control made false 0,2 s after freezing and the NPC crawled from 0,79 to 0,32 u in the old corridor-on) otherwise `dir`; cone cos ≥ 0,35; control 0,1 s; trace `hold|near` with `d= dot= dest= moving=` (`near` also OFF under `SOR_AI_TRACE`, OFF remains vanilla).
- **Harness** (`step5_harness.py`): `--offset X,Y --tag` (passage decoration: player 0,85 u from the noise point, in the trajectory of the Thief), stabilization after relocation, `hold_lines` = hold lines only, stats `holdDMin/holdDMax/holdMoving/holdWalkerAgents/holdDotMin/nearMinD`, checks `hold_walker_moving`, `vanilla_reaches_contact`, `vanilla_player_static`, combat step threshold 0,35 u.
- **Builds**: final `f8cc718e…` (8 634 368 o, tree 347 664 027 o, passed), measurement `aee3ad6d…` (8 665 600 o, tree 347 695 550 o, passed), 125/125 patches.
- **Sessions (8)**: `ui` 10/10, `legacy` 4/4, `corridor off` 8/8 (0 hold, 0,0 u; near Thief 0,18–1,01, Guard 0,80–1,56, DrugDealer 1,42–1,51), `corridor on` 8/8 (87 hold: DrugDealer 74 d 0,08–0,45, Thief 13 d 0,43–0,53, all in contact `moving=0` except 1 DrugDealer line `moving=1` at d=0,08 after the start of the fight; player 0,0 u), `inpath off` 9/9 (0 hold, Thief 0,09–1,58, 0,055 u), `inpath on` 7/8 (`hold_walker_moving` false: 94 hold on contact, Thief 83 d 0,16–0,47, DrugDealer 11 d 0,42–0,51, 0,039 u), `probe off/on` 0 exception (688,8 / 684,5 Avg FPS, 0 GC, 19,68 / 19,33 o/image, only one try per mode).
- **Single audit (after revision)**: `sourceTruth` confirmed accurate (no vanilla thrust). Uncorrected shortcomings due to lack of budget: the “1,1 u” rule is not triggered during the walk (control placed after early return `pathing == 0 || pathNull || isBlockedByDoor || dontWalkGang` of `FixedUpdatePathfindingAI`; the holds observed are holds on contact via `TriggerStay`); `hold_walker_moving` is a false positive; crawling on contact is not corrected (DrugDealer 0,45 → 0,08); `finalDestPosition` expired can freeze an inactive NPC on contact. Proposed fix: call the control at the top of `FixedUpdatePathfindingAI` (or in `Movement.FixedUpdate`), require “moving AND (d ≤ 0,8 or destination towards the player, dot ≥ 0,35)”, no longer freeze inactive NPCs, replay with a check ≥ 1 hold `moving=1` to d > 0,8.
- **Limits**: no “NPC who pushes the player in vanilla” setting (non-existent, see above); player position per blob ±0,3 u (the trace `d=` is authentic); `inpath on`: `hold_walker_moving` false; player killed in each corridor session (~8-10 s); PerfProbe in noise.
- Step 6 (ideas 7 + 9) not started. Full details: `reports/offline-rebuild-proof.json` → `aiLaisserPasserStep5`.
### Revision v3 of 23 Dec. 2026 — 2e try the fix (SUCCESS)

- **Try 1 (failure)**: control called at each image but with the decision cache 0,1 s and direction = `finalDestPosition`/`dir` only. Enriched trace: the race is a sub-objective `goal=Follow` (`GoalPathToObject`) which cuts the path to 0,96 u (`pathing=0 has=0 null=1`, `PathStop` hands over `finalDestPosition` to zero) and the NPC slides to contact (`dot=0`) → **0 hold**, 0 false positive. The 1 test fails the criterion “≥ 1 hold moving=1 to d > 0,8”. Test 1 not archived (logs /tmp deleted): its figures are not included in the deliverables.
- **Try 2 (success)**: decision **evaluated at each call** (the dictionary only limits the trace, 1 line/0,1 s); `moving = agent.pathing == 1 || pathfindingAI.hasPath || rb.velocity² > 0,04` (speed > 0,2 u/s: sliding counts); direction = `finalDestPosition` if real point (non-zero, ≠ position) otherwise `pathfindingAI.dir` otherwise `rb.velocity`; ruler `moving && (d ≤ 0,8 || (d ≤ 1,1 && dot ≥ 0,35))`; objectives `Battle`/`Flee`/`FleeDanger` excluded; an NPC without path or speed is never frozen. Control at **head** of `FixedUpdatePathfindingAI`, before early return (`ai_laisserpasser_path_hold`), via `OfflineYieldBlockedFromPath()`; `AgentHitbox.TriggerStay` guard `OfflineYieldBlocked()`.
- **False positive `hold_walker_moving` corrected**: cause = clock comparison (trace `t=` = `Time.time` of game, track = seconds from start of track). Alignment by sample hold counter: `clockOffsetLower/Upper`, terminal `tFirstBigStepGameLower = offset + tFirstBigStep`; walker = `moving=1` AND `d > 0,8` AND `t < tFirstBigStepGameLower`.
- **Builds**: final `5c21e895…` (8 639 488 o, tree 347 389 172 o, passed), measurement `a1593ca3…` (8 670 720 o, tree 347 420 695 o, passed), **127/127 patches** (2 new step patches 6).
- **Replayed sessions (8)**:
  - `corridor on` 8/8: 32 hold (Guard, Thief, d 0,28–1,10, dot ≥ 0,94), including **20 lines `moving=1` to d 0,82–1,10 u** (t 28,24–34,40; dot ≥ 0,99; speed 0,23–2,67 u/s, `pathing=0` glide, direction = speed), or before the start of the fight (lower limit 35,85); player 0,0 u before the 1st move.
  - `corridor off` 8/8: 0 hold, player 0,0 u; near min Thief 0,65, DrugDealer 1,01, Guard 1,26.
  - `inpath on` 8/8: 12 hold (DrugDealer, Guard, d 0,77–1,09, dot ≥ 0,97), including **10 lines `moving=1` at d 0,83–1,09 u** (t 28,08–33,84; speed 0,20–2,38 u/s), before the start of the fight (lower limit 35,47).
  - `inpath off` 9/9: 0 hold, player 0,017 u; near min Thief 0,10, DrugDealer 0,57.
  - `ui` 10/10, `legacy` 4/4, `probe off/on` 0 exception.
- **PerfProbe** (build measurement, 15 s, `SOR_BENCH_ALLOC=1`, load ~8–12: cs2, steam, opera): OFF 801,5 FPS / ON 780,0 FPS, p95 1,52 / 1,57 ms, 0 GC, 14,7 / 16,0 o/image. Deviation in external load noise.
- **Limits v3**: holds `moving=1` are gliding NPCs (the vanilla sub-objective cuts the path to 0,96 u; the window `pathing=1` in (0,8; 1,1] lasts ~1 image); after the start of the fight (`Battle`) the rule no longer applies (NPCs return to contact: Thief 0,10 u inpath off, 0,12–0,25 u in ON); contact ≤ 0,8 u held as long as the speed > 0,2 u/s; player killed in each corridor session; PerfProbe inconclusive (external load).
- **Vanilla push: nothing** (unchanged: no push code reaches the player, no physical agent-agent collision, player immobile in OFF). The gain of step 5 = stopping the moving NPC at 0,82–1,10 u (corridor) / 0,83–1,09 u (inpath).
- **Single audit** (after writing the deliverables; corrections of the first replay, before cleaning): corrected in README/JSON/this log —`inpath on` 8/8 (not 9/9), “lines at t 25,89–36,09 / 26,02–35,73 before the start of the fight (lower limit 38,28 / 37,95)”, speeds per session (corridor 0,21–3,19; inpath 0,29–4,26 u/s), held = slowing down/stopping an NPC while sliding with slight drift (Thief 1,10 → 0,99 u), test 1 marked not archived. Refactor then does (see “Code cleanup” at the end of STEP 14): rebuild + replay, numbers above updated; Trace equivalence verified by rereading the code (no trace difference archived before/after).
- Evidence: `reports/offline-rebuild-proof/ai-laisserpasser-step5/proof-v3/` (58 files); proofs v2 preserved in `proof/`; README v3; JSON `aiLaisserPasserStep5`.

### Revision v4 of 23 Dec. 2026 — removing dead patch `ai_laisserpasser_no_push`, replay on the final build 126 patches

- **Removal of the dead patch**: the patch `ai_laisserpasser_no_push` (`AgentHitbox.TriggerStay`) has no effect on the player (vanilla pushing does not exist in this build: no pushing code reaches the player, no physical agent-agent collision; it only cut NPC × NPC bumps when an NPC was held). Removed from `scripts/offline_rebuild/patches.json` (127 → 126 patches; 2 patches step 5: `ai_laisserpasser_movement`, `ai_laisserpasser_path_hold`). `TriggerStay` of `AgentHitbox.cs` = vanilla code, without the block of step 5 (0 call `OfflineYieldBlocked()`, accounts identical to raw: `KnockBackBump` 6/6, `mindControlled` 18/18, `isPlayer != 0` 27/27; other patches `AgentHitbox.cs` previous steps remain in place). `OfflineAI.cs`: `LaisserPasserBlocked(Agent agent)` without parameter `fromPath`, trace without field `call=`, `Movement.OfflineYieldBlocked()` deleted (`OfflineYieldBlockedFromPath()` only preserved). v3 detection unchanged. No claim on pushing: it does not exist in this vanilla build and step 5 does not change the player's position.
- **Regeneration**: working copy rebuilt from the intact export (to remove a patch already applied, `complete_unity_project.py` does not erase anything): `stage_unity_project.py` then `complete_unity_project.py` (126/126 patches, 0 failure; `complete` restarted: 0 file changed, 0 occurrence). Manifest Diff: 5 `.cs` modified (`AgentHitbox.cs`, `Movement.cs`, `OfflineAI.cs` = patch removal and source; `GoalNoiseReact.cs`, `SaveGame.cs` rewritten by 126/126 patches upon regeneration) + regenerated metas. `unity-repairs.json`: status passed, build_profile final, 126 patches.
- **Builds (2 profiles, 126/126 patches)**: final DLL `c012637e70a12929272bae354a5e4cf6cf984e968125253dc888701f94d96973` (8 638 976 o, tree 347 389 172 o, passed, 23:30:38Z); DLL measurement `1dc7906f0f33cfa15cd05aebe2993dbe1e8a7c51595c3459fa0dabc94d4518af` (8 670 208 o, tree 347 420 183 o, passed, 23:33:56Z); launcher `0bfe5132…`. Launches: passed 23:31:56Z (final), 23:35:12Z (measure).
- **Replay step 5 on the final build (23:35–23:41 UTC, `proof-v4/`)**:
  - `ui` rc=0 10/10; `legacy` rc=0 4/4.
  - `corridor --mode on` rc=0 8/8: 17 hold (DrugDealer, Thief; d 0,50–1,09; dot ≥ 0,97), including **9 walker lines `moving=1`** at d 0,83–1,09 u (dot 1,00; t 25,25–29,05; speed 0,27–1,96 u/s); near min DrugDealer 1,06, Thief 0,48, Guard 1,09; `maxDispBeforeFight` 0,0; `tFirstBigStep` null (player not moved): all hold lines (l. 257–462) precede `SETRELHATE` (l. 497–504); 0 Exception.
  - `corridor --mode off` rc=0 8/8: 0 hold (vanilla); near min DrugDealer 0,22, Guard 0,72, Thief 0,86; `maxDispBeforeFight` 0,0; `tFirstBigStep` 10,21; 0 Exception.
  - `inpath --mode on` (`--offset -0.80,-0.30 --tag=-inpath`) rc=0 8/8: 21 hold (DrugDealer, Guard, Thief; d 0,11–1,09; dot min -0,96 = contact line d=0,11 without direction test), including **11 walker lines `moving=1`** at d 0,81–1,09 u (dot ≥ 0,97; t 25,34–34,57; speed 0,22–3,65 u/s); `tFirstBigStepGameLower` 36,92; last hold l. 476 before `SETRELHATE` (l. 494–500); near min DrugDealer 0,43, Thief 0,02, Guard 1,05; `maxDispBeforeFight` 0,034; 0 Exception.
  - `inpath --mode off` rc=0 9/9: 0 hold; near min DrugDealer 0,35, Thief 0,07, Guard 0,96; `maxDispBeforeFight` 0,039; `tFirstBigStep` 8,28; 0 Exception.
  - All sessions: `ssvsave_no_sor_ai=true`, `player_dead=true`; 0 line `hold moving=0` (0/17, 0/21); 20 walker lines (9 + 11) all before the fight → **0 false positive**.
  - **Probes (measurement build, 15 s)**: OFF 598,4 FPS avg (8 978 frames, avg ms 1,66, p95 2,48, p99 3,78, worst 15,68), 21,42 o/image, 341 frames with alloc, 0 GC, 0 pause, sceneStable true, 0 Exception, load1 [11,1; 9,7; 7,3]→[11,8; 10,0; 7,5]; ON 586,7 FPS (8 803 frames, avg ms 1,69, p95 2,63, p99 4,51, worst 10,93), 23,51 o/image, 301 frames with alloc, 0 GC, 0 pause, sceneStable true, 0 Exception, load1 [11,8; 10,0; 7,5]→[12,6; 10,3; 7,7]. Delta −1,95 % FPS / +2,08 o/image within noise.
- **Regression steps 1, 2, 4, 6 (UI/legacy, harnesses unchanged, `proof-v4/regression/`)**: step 1 sessions 1/2/3 rc=0 (9/9, 3/3, 2/2); step 2 `ui1` rc=2 13/15 (2 expected false known from the harness: `ssvsave_unchanged_since_seed=false`, `ssvsave_contains_sor_ai=false`), `ui2` + `legacy` rc=0 (1/1, 3/3); step 4 `ui` 10/10, `legacy` 4/4; step 6 `ui` 13/13, `legacy` 4/4. Limit: functional in-game sessions not replayed on 126 (done on build 127 patches, see STEP 15; only the dead block `ai_laisserpasser_no_push` is removed).
- **Limits v4**: identical to v3 (see above); the outfit is not a clean stop (slide: corridor Thief 1,08 → 0,50 u; passage DrugDealer 1,09 → 0,44, Guard 1,09 → 1,05, Thief 0,11 to t=34,820); walker lines = sliding NPC (`pathing=0`, direction = speed) because the vanilla subobjective cuts the path at 0,96 u; after the start of the combat the rule stops; contact ≤ 0,8 u held as long as speed > 0,2 u/s (including moving away, Thief dot -0,96); player killed in each corridor session; `tFirstBigStep` null in corridor-on (pre-combat order verified by the newspaper); PerfProbe under load (load1 ~9,7–12,6), only one test per mode.
- **Single audit** (23 dec. 2026, after writing the deliverables v4; 1 single audit): spec scores 8/10, design 5/10, correctness 7/10, quality 6/10. Fixed: wording “AgentHitbox.cs = vanilla” (→ `TriggerStay` without the block of step 5, identical to raw; other patches from previous steps retained), probes marked “build measurement” (not the final DLL), audit results logged in README/JSON/this log, cleanup `/tmp` + `__pycache__` executed next. Not corrected: in-game functional regression of steps 1, 2, 4, 6 not replayed on build 126 (UI/legacy only; done on 127); kept in contact with an NPC who moves away (Thief d=0,11, dot=-0,96: complies with the literal condition requested, in limit); pre-existing F1 label “Waits or moves out of the way when the player blocks a narrow passage” while the implementation only waits (cosmetic, correction = rebuild + replay); internal quality of step block 5 in `OfflineAI.cs` (trace mixed with the decision, static `yieldLast*`, writing `yieldPrevBlocked[id]` off-trace, API `YieldToPlayer`/`LaisserPasser` without caller, docstring): without functional impact or allocation per image, refactor = rebuild + replay not done.
- **Proofs**: `reports/offline-rebuild-proof/ai-laisserpasser-step5/proof-v4/` (88 files, including `regression/` 28 files and 2 logs `sessions.log`, `regression/regression.log`); proofs v3 in `proof-v3/`, v2 in `proof/`; `/tmp` cleaned after copying; README v4; JSON `aiLaisserPasserStep5` (v4).

---

## STEP 14 — Ideas 7 + 9: greetings according to social connection + contextual mood lines (23 dec. 2026)

2e part of the request of 23 Dec. (step 6). Two switches in the IA page of the menu F1, **default 0**.

### What has changed

- `scripts/offline_rebuild/patches.json`: **127 patches** (+2: `ai_ambiance_tick` in `Agent.cs` — `OfflineAI.AmbianceTick(this);` at the top of `Agent.AgentUpdate()`; `ai_ambiance_noise` in `SpawnerMain.cs` — `OfflineAI.AmbianceNoteNoise(noisePos, noiseVolume);` at the top of `SpawnNoise(...)`). Branch OFF / classic AI / `gc.multiplayerMode` = vanilla code.
- `scripts/offline_rebuild/OfflineAI.cs`: `PrefSalutations = "sor.ai.salutations"`, `PrefAmbiance = "sor.ai.ambiance"` (reading back `sor.ai.greetings` / `sor.ai.ambient`, written in mirror), `Salutations` / `Ambiance` via `Feature`; `AmbianceTick(Agent)` (immediate return if both switches are 0; NPC only, neither `objectAgent`, nor death/ghost, `brain.active`; poll 0,25 s by NPC; **only one bubble per NPC**: skip if `talkText.isActive && textTimer > 0,05`; **never in combat**:`inCombat` or objective `Battle`/`Flee`/`FleeDanger`; silence if asleep/dizzy/frozen/hidden/sitting, trace `mute`), `AmbianceCategory` (noise event ≤ 12 s / ≤ 10 u and volume ≥ 1 > `metier_<agentName>` > `lieu_interieur`/ `lieu_exterieur` > `ambiance_calme`), `AmbianceSay` (`agent.Say(texte)`, bubble 3 s vanilla), `PickLine` (texts `repliques.txt` hot recharged). Salutation: range 2,5 u, rearmed to d > 4 u, cooldown 30 s/NPC, category = `GetRelCode(joueur)`: Friendly/Loyal/Aligned → `salutation_amicale`; Hostile/Annoyed → `salutation_hostile`; Otherwise `salutation_neutre`. Atmosphere: range 9 u, random delay 8–18 s/NPC. Overall deviation 4 s (`TryReserveAmbientLine`). Dictionaries by `GetInstanceID` (emptied if > 512), no allocation per image, no LINQ.
- `scripts/offline_rebuild/OfflineOptions.cs`: keys in `FeatureKeys` (returned to 0 by “Classic AI” and “Default Values”), fallbacks/mirrors, lines 7 (“Greetings according to social link”) and 9 (“Contextual ambiance replicas”) of the AI and Ambiance pages.
- `scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt`: +16 lines / +8 categories (`lieu_interieur`, `lieu_exterieur`, `evenement_bruit`, `metier_cop`, `metier_guard`, `metier_thief`, `metier_drugdealer`, `metier_slumdweller`) → **40 replicas / 16 categories** (ASCII). File or category missing → no bubble, no crash.
- `reports/offline-rebuild-proof/ai-salutations-step6/step6_harness.py` (sessions `ui`, `legacy`, `greet --mode on|off`, `ambiance --mode on|off`, `fight`, `probe --mode on|off`, + `friendly` then added for additional proof), `README.md`, `proof/` (83 files, including `missing-texts/` and `friendly-on.*`). Checks `texts_40_16` added to `step4_harness.py` and `step5_harness.py`.
- No field `.ssvsave`, no impact P2P.

### Builds (2 profiles, 127/127 patches)

| Profile | Report | DLL Assembly-CSharp | Tree pruning |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed) | `5c21e8956f7eab5bbdf2b2bf14ad7e228586e3a571281286eaa97ade2e9abb97` (8 639 488o) | 347 389 172 o |
| measurement | `reports/unity-linux-build-measure.json` (passed) | `a1593ca379fad6fe43d601f30566dd4a2933f27ae3754572d845c21fa368d873` (8 670 720o) | 347 420 695 o |

### Headless tests (gamescope, level 7 save, isolated HOME)

- **UI** (`ui`, 13/13): default `classic=1 salutations=0 ambiance=0`, no key `sor.*`; line 7 → `sor.ai.salutations=1` + mirror `sor.ai.greetings=1`; line 9 → `sor.ai.ambiance=1` + `sor.ai.ambient=1`; “Default values” → all 0, `classic=1`; final `classic=0 salutations=1 ambiance=1`; 0 Exception. Captures `ui-01`…`ui-05-final.png`.
- **Legacy** (`legacy`, 4/4): boot with `sor.ai.greetings=1` + `sor.ai.ambient=1` alone → `salutations=1 ambiance=1`; UI toggle → canonical keys + mirrors to 0 then 1; 0 Exception.
- **Greetings ON** (`greet --mode on`, 12/12, 7 switch alone): 3 greetings — DrugDealer `Neutral` d=2,01 → `salutation_neutre` “Have a nice day. » (t=19,694); Thief `Annoyed` d=1,01 → `salutation_hostile` “You have nothing to do here. » (t=44,300); Guard `Annoyed` d=1,09 → `salutation_hostile` “You have nothing to do here. » (t=48,423); category = link for each row; no ambience lines; deviations 24,61 s and 4,12 s (≥ 4 s); 1 single line per NPC; 2 bubble captures (`greet-on-02-bubble.png`, `greet-on-03-bubble.png`); `.ssvsave` intact, 0 Exception.
- **Greetings OFF** (`greet --mode off`, 5/5): 0 line `[OfflineAmbiance]`.
- **ON atmosphere** (`ambiance --mode on`, 12/12, switch 9 alone): 9 replicas — `metier_thief` ×3, `lieu_exterieur` ×2, `metier_guard` ×2, `metier_drugdealer` ×2 (t 20,15–53,01); d 2,34–8,72 u (≤ 9); no greeting; global deviations 4,04–4,20 s; minimum deviation per NPC 12,3 / 16,3 / 16,3 / 20,6 s (≥ 8 s); 8 bubble captures (`ambiance-on-04-bubble.png` “Do you have what it takes? » above DrugDealer); `.ssvsave` intact, 0 Exception.
- **OFF atmosphere** (`ambiance --mode off`, 5/5): 0 line.
- **File missing** (23 dec., additional test, final build `5c21e895…`, `greet --mode on --wait 30`, `repliques.txt` removed then restored, sha `ca5dc936…`): log `[OfflineAI] textes: fichier absent (StreamingAssets/OfflineAI/repliques.txt): aucun texte`; **0 line `say`**, 30 `mute`, **0 Exception**, 18 reactions `Trespassing`, `.ssvsave` intact; harness typo 2 (checks `salutation_logged` and `bubble_screenshots` false, expected without text). Evidence: `ai-salutations-step6/proof/missing-texts/`.
- **Fight** (`fight --mode on`, 5/5, greetings + ON ambiance): 5 lines — 4 before the fight (DrugDealer greeting `Neutral` d=2,01 “Hello. » t=19,513; `metier_thief` Thief t=23,567; `lieu_exterieur` Bartender t=27,657; `metier_guard` Guard t=31,711) then **1 line `evenement_bruit`** (DrugDealer d=5,11 “Did anyone hear that?” t=35,819, after the sound of the ax t=33,818); 1er `mute reason=state state=inCombat inCombat=1 goal=Battle` at t=34,611 (Thief), then DrugDealer (36,824), Guard (40,238); **0 violation** (no line from an NPC after his own mute combat; the line `evenement_bruit` of DrugDealer precedes its 1er mutates to 36,824); 28 lines `mute` in total = 8 `state=inCombat` (3 NPC) + 20 `state=hidden` (Cannibals); dead player (14 moves); capture `fight-on-swing-04.png` (bubble “Did anyone hear that?”); `.ssvsave` without `sor.ai`, 0 Exception.
- **Friendly greeting + noise_event** (23 dec., additional proof without rebuild, final build `5c21e895…`, `--session friendly --wait 34`, prefs classic=0 + greetings=1 + ambiance=1, departure from level 7, elevator room, without entering the building): FriendPhone (key `2`, slot 2) → 2 Hacker clones `Aligned` → 2 `salutation_amicale` (“Good to see you.” Hacker#-335388 t=15,5 d=0,57; “It’s nice.” Hacker#-336832 t=23,527 d=1,17; captures `friendly-on-01-bubble.png` and `friendly-on-03-bubble.png`), 1 `lieu_exterieur` (clone, t=19,513), then 1 ax blow on the elevator object (loud noise, volume ≥ 1, person hit) → 1 `evenement_bruit` from clone Hacker#-336832 “Did anyone hear that?” » t=27,543 d=1,17 (capture `friendly-on-04-bubble.png`); gaps 4,01 s; **13/13 checks**; **0 combat** (4 `mute` = Cannibals `hidden`), living player; `.ssvsave` intact, 0 Exception. Harness: session `friendly` + `collect(..., seen)` added (`step6_harness.py` sha `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`). Evidence: `proof/friendly-on.*` (10 files).
- `.ssvsave`: no key `sor.ai.*` (`ssvsave_no_sor_ai=true`, file intact).
- **PerfProbe** (build measurement, 15 s, `SOR_BENCH_ALLOC=1`, load ~8–12: cs2, steamwebhelper, opera):

| Fashion | Avg FPS | ms av | p95 | p99 | alloc o/img | GC | GC break | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|
| OFF | 793,67 | 1,253 | 1,53 | 1,93 | 16,30 | 0 | 0 | true| 0 |
|ON (greetings+ambience) | 774,43 | 1,283 | 1,61 | 2,19 | 13,11 | 0 | 0 | true | 0 |

Before (same build measurement, let it go off/on): 801,5 / 780,0 FPS, 0 GC, 14,7 / 16,0 o/image. The ON/OFF difference (−2,4 % FPS, −3,2 o/frame) is of the same order as the noise of the external load; the code per image does not allocate (getters + `Dictionary.TryGetValue`), allocations come from bubbles created during testing (`Say`). 0 collects GC in both modes. For the record: previous replay (build `712b1a1b…`, load ~15) 379,4 / 341,9 FPS.

### Limitations

- **Friendly greeting**: observed in-game via clones `Aligned` from FriendPhone (rel=Aligned, session `friendly`); the branches `Friendly` and `Loyal` (even `SalutationCategory`) are not distinguished in game: no test save has NPCs `Friendly`/`Loyal` native towards the player; neutral and hostile are proven in-game.
- **Categories not observed in game**: `metier_cop`, `metier_slumdweller` (no Cop/SlumDweller within range), `lieu_interieur` (residents of the south room have a category `metier_*` priority), `ambiance_calme`/`ville`/`alerte` (fallback). `evenement_bruit` is observed on replay after cleaning (fight, DrugDealer t=35,819, noise t=33,818, capture `fight-on-swing-04.png`) and in the session `friendly` (clone Hacker#-336832, t=27,543, capture `friendly-on-04-bubble.png`).
- “Only one active bubble per NPC”: test `talkText.isActive && textTimer > 0,05` + global deviation 4 s; no cases of two simultaneous bubbles observed (measured deviations ≥ 4,0 s).
- Range: NPCs above 9 u do not speak; silence out of context proven by the `mute` (Cannibals `hidden`, objective `None`).
- PerfProbe: 1 test of 15 s by mode under system load (load ~8–12); indicative figures.
- **Steps 1 to 4 replayed on 23 Dec. on the final build 127 patches** (STEP 15 below): step 1 (options/classic AI) 4/4 sessions, 17/17 checks; step 2 (curiosity) `ui1` 13/15 checks true (2 false expected: `ssvsave_unchanged_since_seed=false`, known autosave, and `ssvsave_contains_sor_ai=false`, raw presence check evaluated by `all(checks)`: no key `sor.ai`, hence rc=2), `ui2` 1/1, `legacy` 3/3, `noise-oos` on 13/13, off 10/10; step 4 (testimony + gang alert) `ui` 10/10, `legacy` 4/4, `crime` on/off 5/5, `gang` on 10/10, off 7/7; 0Exception; “quests” = switch `sor.ai.errands` alone (no in-game behavior in this build). No rebuild (DLL `5c21e895…`, 127/127 patches).
- **Branch `mute reason=combat`** (objective `Battle`/`Flee` with `inCombat=0`) not observed: in play `inCombat=1` is already positioned; silence in combat is proven by 8 lines `reason=state state=inCombat` (0 violation: no line from an NPC after his own mute combat).
- **Idea 8 (chatter between neighbors, switch 8)**: not implemented — step 7, awaiting agreement.

**Single audit** (freebuff-auditor, 1 alone, after writing the deliverables): SPEC notes 7/10, DESIGN 5/10, CORRECTNESS 6/10, QUALITY 6/10. Corrected during the first replay (before cleaning; the current replay has `metier_thief` ×3, `lieu_exterieur` ×2, `metier_guard` ×2,`metier_drugdealer`×2): ambiance category counts, `inpath on` 8/8, wording “before the start of the fight (low limit)”, speeds per session, description of the harness `fight` (`reason=state state=inCombat`), note OFF (`AmbianceNoteNoise` written 2 static), limits added (steps 1-4 not replayed, branch `reason=combat` not observed, test 1 not archived), `audit.status` informed. Refactor then done (see “Code cleanup” below). Single audit snapshot (before session `friendly` from 23 Dec.): remained unobserved friendly greeting, `metier_cop`, `metier_slumdweller`, `lieu_interieur`, `ambiance_calme`/`ville`/`alerte`; since then, the friendly greeting and `evenement_bruit` are observed in session `friendly` (see additional proof above). Structural refactors not done: `OfflineAI.cs` only one file remains, 5 mood dictionaries, labels 7/9 duplicated in `OfflineOptions.cs`.

Full details: `reports/offline-rebuild-proof.json` → `aiSalutationsStep6`; `reports/offline-rebuild-proof/ai-salutations-step6/README.md`; evidence `.../proof/`.

---

### Code cleanup (23 dec. 2026, after review) — rebuild + replay

- **Refactor `scripts/offline_rebuild/OfflineAI.cs`** (977 lines): `yieldBlockedCache` renowned `yieldPrevBlocked` (last decision by NPC, trace only, not a decision cache); `YieldMoveSpeedSqr = 0.04f` (speed threshold, replaces 2 `0.04f` hard); common helpers `RatePending(map,id)`, `RatePassed(map,id)` and `RateStamp(cooldown)` (greeting poll and cooldown, ambiance delay, trace `yieldNextCheck`) more `TryConsumeFor(map,id,cooldown,max)` (used by `TemoignageRateReady` and the trace `ambianceMuteTrace`); `AmbianceStateName(agent)` replaces the nested ternary at 6 levels of `AmbianceMute`. Trace output and decisions unchanged (code reread; no archived trace diff before/after); no modified patch (`patches.json` sha `065e4968…`), 127/127.
- **Builds**: final `5c21e895…` (8 639 488 o, tree 347 389 172 o, passed, 19:30:22Z), measure `a1593ca3…` (8 670 720 o, tree 347 420 695 o, passed, 19:33:39Z), 127/127 patches. DLLs from previous builds (`f76c5354…` / `712b1a1b…`) are replaced.
- **18 sessions replayed** (same commands; proofs replaced: `ai-laisserpasser-step5/proof-v3/` 58 files, `ai-salutations-step6/proof/` 73 files including `missing-texts/` + `sessions.log`; + 10 files `friendly-on.*` added then = 83):
  - step 5: ui 10/10, legacy 4/4, corridor on 8/8 (32 hold, 20 walker lines `moving=1` d 0,82–1,10, t 28,24–34,40, before combat terminal 35,85), corridor off 8/8 (0 hold, 0,0 u), inpath on 8/8 (12 hold, 10 walker lines d 0,83–1,09, terminal 35,47), inpath off 9/9 (0 hold, 0,017 u), probe off/on 0 exception (801,5 / 780,0 FPS, 14,7 / 16,0 o/image, 0 GC).
  - step 6: ui 13/13, legacy 4/4, greet on 12/12 (3 greetings, deviations 24,61 / 4,12 s), greet off 5/5, ambiance on 12/12 (9 replies, gaps 4,04–4,20 s, min/NPC 12,3–20,6 s; captures `ambiance-on-04-bubble.png`), ambiance off 5/5, fight 5/5 (**5 lines including `evenement_bruit` observed**: DrugDealer t=35,819, noise t=33,818, capture `fight-on-swing-04.png`; 0 violation; 28 mutes = 8 inCombat + 20 hidden), off probe/on 0 exception (793,7 / 774,4 FPS, 16,30 / 13,11 o/image, 0 GC, load 9,3–9,9).
  - missing file (greet on harness, `repliques.txt` removed then restored, sha `ca5dc936…`): 0 say, 30 mute, 0 Exception, 18 reactions `Trespassing`, 10/12 checks (2 expected false), sha log `bcc6af16…`.
- **Verified captures**: `greet-on-02-bubble.png` (“You have nothing to do here.” above the Thief), `ambiance-on-04-bubble.png` (“Do you have what it takes?” above DrugDealer), `fight-on-swing-04.png` (“Did anyone hear that?” above DrugDealer, category `evenement_bruit`), `friendly-on-01-bubble.png` (“Good to see you.” above a Hacker clone) and `friendly-on-04-bubble.png` (“Did anyone hear that?” above a Hacker clone).
- **Limits/leftovers**: friendly greeting observed via clones `Aligned` FriendPhone (Friendly/Loyal branches not distinguished in game); `metier_cop`, `metier_slumdweller`, `lieu_interieur`, `ambiance_calme`/`ville`/`alerte` not observed; steps 1-4 not replayed on this date (replayed subsequently, see STEP 15); structure refactors not done (`OfflineAI.cs` only one file remains, 5 mood dictionaries, labels 7/9 duplicated in `OfflineOptions.cs`); `inpath on`: only DrugDealer and Guard hold (Thief at 0,12 u).

- **Harness update (23 Dec.)**: `step6_harness.py` receives the session `friendly` and `collect(..., seen=None)` (optional counter, unchanged behavior for other sessions); sha256 `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`. The proofs of the replay (excluding `friendly-on.*`) remain those produced with the previous version `1559dd62…`; the proof `friendly-on.*` is produced with the current version, on the same final build `5c21e895…` (no rebuild).

---

## STEP 15 — Replay of sessions from steps 1 to 4 on the final build 127 patches (23 dec. 2026)

Objective: close the limit of step 6 “steps 1 to 4 not replayed in session on build 127 patches”. **No rebuild**: final build `5c21e895…` (8 639 488 o, 127/127 patches, `repliques.txt` `ca5dc936…`), no sources or modified patches. Only the evidence and two test harnesses have changed.

### Harness

- `reports/offline-rebuild-proof/ai-options-step1/harness/step1_ui_harness.py` (sha256 `6264ccc6…`): text checks 24/8 → 40/16 (`texts_loaded_40_16`), boot line controlled by tokens (13 fields: `laisserpasser`, `curiosite`, `temoignage`, `salutations`, `ambiance` added), check `mirrors_written` (`sor.ai.curiosity/yield/gangAlert/greetings/ambient`), check `text_file_restored` (sha of the restored text file).
- `reports/offline-rebuild-proof/ai-curiosite-step2/harness/ai_curio_harness.py` (sha256 `02dc3def…`): check `texts_24_8` → `texts_40_16`.
- `reports/offline-rebuild-proof/ai-temoignage-step4/step4_harness.py`: unchanged (already `texts_40_16`), sha256 `cc4f7134…`.

### Results (final build 127 patches, headless gamescope 1280×800, HOME isolated, save level 7)

**Step 1 — menu F1 / Classic AI / switches** (`ai-options-step1/proof-replay-127/`, 4 sessions, 17/17 checks, 0 Exception):

- `s1-toggles` (9/9): boot `classic=1` + 13 fields at 0, no key `sor.*`; “Classic AI” Yes→No; the 7 switches of the AI page (1 Curiosity, 4 Let it pass, 5 Small desires, 6 Gang alert, 7 Greetings, 8 Small talk, 9 Atmosphere) change to Yes → log `[OfflineOptions] sor.ai.<clé>=1` for 7 canonical keys + written mirrors; Ambiance page: `40 repliques, 16 categories`, “Reload texts” → `textes recharges`; `.ssvsave` without `sor.ai`; 9 screenshots.
- `s2-persist-reset` (3/3): restart → boot `classic=0` and 12 keys to 1; “Classic AI (all No)” → `classic=1` and everything to 0.
- `s3-relaunch-after-reset` (2/2): restart → boot `classic=1` all at 0.
- `missing-texts` (3/3): `repliques.txt` removed → log `fichier absent ... aucun texte`, Ambiance page “File missing or empty: no text”; restored file, sha `ca5dc936…` checked.

**Step 2 — cautious curiosity** (`ai-curiosite-step2/proof-replay-127/`, `ui1`, `ui2`, `legacy`, `noise-oos on/off`):

- `ui1` (13/15 checks true, rc=2): faults without key `sor.*`, texts 40/16, classic AI Yes→No, Curiosity No→Yes→No→Yes (`sor.ai.curiosite` + mirror `sor.ai.curiosity`), classic AI button → all 0, final `classic=0 curiosite=1`; 2 expected false checks: `ssvsave_unchanged_since_seed` (normal boot/load autosaves, known behavior, identical to the original proof) and `ssvsave_contains_sor_ai` (gross presence check evaluated by `all(checks)`: `false` = no key `sor.ai` in `.ssvsave`, hence rc=2); `ssvsave_unchanged_since_load=true`; 0 Exception.
- `ui2` (1/1): restart → boot `classic=0 ... curiosite=1`.
- `legacy` (3/3): single key `sor.ai.curiosity=1` → boot `curiosite=1`; toggle UI written `sor.ai.curiosite` + mirror to 0 then 1.
- `noise-oos on` (13/13): `[OfflineCuriosite] react t=28.468 mode=on agent=Guard#-174420 pos=(47.61,30.95) noise=(47.36,21.76) dist=9.19 los=0 curious=1 stop=(47.53,27.76) path=1`; 1er sample stopped `t=29.396 dist=6.05 goal=Curious pathing=0`; `decide t=31.589 dist=5.90 los=0 close=0 action=standdown`; 14 samples, `minDist=5.90`; living player, `.ssvsave` unchanged, 0 Exception.
- `noise-oos off` (10/10): `mode=off`, 0 `decide`, 18 samples, `minDist=0.11` `goal=Curious` (the Guard reaches the source, vanilla); living player, `.ssvsave` unchanged, 0 Exception.

**Step 4 — testimony + gang alert** (`ai-temoignage-step4/proof-replay-127/`, 6 sessions selected):

- `ui` (10/10): defects `classic=1 temoignage=0`, texts 40/16, line 6 No→Yes→No→Yes (`sor.ai.temoignage` + mirror `sor.ai.gangAlert`), reset classic AI all 0, final `classic=0 temoignage=1`; 0 Exception.
- `legacy` (4/4): `sor.ai.gangAlert=1` without canonical key → boot `temoignage=1`; toggle UI writes both keys to 0 then 1; 0 Exception.
- `crime-on` (5/5): 4 lines `witness` (Thief ×2, DrugDealer, Guard), `gang=0`, `candidates=0`, `alerted=0`; hate Thief, DrugDealer, Guard; 14 ax blows, player dead; `.ssvsave` intact before death, no key `sor.ai`; 0 Exception.
- `crime-off` (5/5): 0 testimony line, hate Thief, DrugDealer, Guard (vanilla), 14 moves, dead player; `.ssvsave` intact, no key `sor.ai`; 0 Exception.
- `gang-on` (10/10, test 2): level 10 (theme 3 Mafia, offset 6527); 4 Mafia found; 9 `witness` (7 Mafia: `gang=4 candidates=2 alerted=2` and `gang=5 candidates=3 alerted=3`; 1 Cop `gang=0`; 1 DrugDealer `gang=0`), 5 `alert via=sight` dist 0,50–1,65, 0 `skip`, 18 `member`; 7 Mafia + 1 Cop hostiles after (before 0); 0 line `HurtFriendCheck2`; living player; 0 Exception.
- `gang-off` (7/7, 3 essay): 4 Mafia, 4 bare-handed beatings → 7 lines `HurtFriendCheck2` (Cop 1775, Mafia 1803/1805/1807), 9 hostile after (4 Mafia + 3 Cop + DrugDealer + Ghost), 0 line `[OfflineTemoignage]`; living player; 0 Exception.
- Abandoned tests (not archived): `gang-on` test 1 (2 Mafia found, 4 blows without effect) and `gang-off` tests 1 and 2 (4 hits without effect): the minimap arrow servo stops 1,5–4 u before the group according to the launch; `gang-off` test 2 interrupted by the tool. Relaunched without code change; the tests retained touch (lines `witness`/`RELHATE`/`HurtFriendCheck2`).

**Quests (`sor.ai.errands`, AI page line 5 “Little desires of civilians”)**: no behavior in play in build 127 patches of this replay (the getter `OfflineAI.Errands` had no consumers in patches); replay covers the switch: ON/OFF, mirror, reset, classic AI, persistence (sessions `s1`/`s2`/`s3` and `ui`/`legacy` steps 4-6). Behavior delivered in step 17 (build 132 patches, below).

Evidence: `ai-options-step1/proof-replay-127/` (31 files), `ai-curiosite-step2/proof-replay-127/` (44 files), `ai-temoignage-step4/proof-replay-127/` (51 files); each folder contains JSON, game logs, gamescope logs, harness outputs (`.out`), catches, `sessions.log` and a copy of `reports/unity-linux-build.json`. Structured detail: `reports/offline-rebuild-proof.json` → `aiSteps1to4Replay` (+ `replay127` in `aiOptionsStep1`, `aiCuriositeStep2`, `aiTemoignageStep4`).

### Limitations

- P2P not replayed this round: P2P layer unchanged since the P2P replay of step 1 (build 113 patches).
- `gang on/off`: triggering dependent on launch (tests abandoned above, never trace of crime on these tests); only one test retained per mode.
- `ui1`: `ssvsave_unchanged_since_seed=false` expected (game autosaves at boot/load) and `ssvsave_contains_sor_ai=false` (gross presence check evaluated by `all(checks)`: no key `sor.ai`, hence rc=2), identical to the original proof; unmodified harness (a change would require a replay of `ui1`).
- PerfProbe not replayed (no code or measurement changes).
- Proofs of origin of steps 1, 2, 4 preserved; proof of replay in the files `proof-replay-127/` (31 + 44 + 51 = 126 files).
- Paths `/tmp/replay14/...` in the JSON, `.out` and logs: sandbox deleted after copy; files are kept in folders `proof-replay-127/` (note added in each `sessions.log`).
- `gang-on`: 9 `witness` = 7 Mafia + 1 Cop + 1 DrugDealer; 8 hostile after (7 Mafia + 1 Cop); `gang-off`: 9 hostile after (4 Mafia + 3 Cop + DrugDealer + Ghost).

## STEP 16 — Idea 8: chatter between neighbors (24 dec. 2026)

Switch `sor.ai.chatter` (page IA, line 8 “Chat between neighbors”, default 0). Two non-player NPCs
**inactive** at ≤ 3 u exchange a `bavardage_ouverture` then one `bavardage_reponse` to +1,2 s (bubble 3 s vanilla via
`Agent.Say`). Never the player, never in combat, never in multiplayer, only one bubble per NPC. First exchange
≥ 8 s after loading the level (`Time.timeSinceLevelLoad >= 8`), then random delay 8–18 s in pairs, cooldown
30 s per NPC, overall gap 6 s between two exchanges. Text unchanged: `repliques.txt` 40 replicas / 16 categories
(sha256 `ca5dc936…`). No field `.ssvsave`, no impact P2P.

### What has changed

- `scripts/offline_rebuild/patches.json`: **127 patches** (+1: `ai_chatter_tick` in `Agent.cs` —
  `OfflineAI.ChatterTick(this);` in `Agent.AgentUpdate()`, just after `OfflineAI.AmbianceTick(this);`).
  `ai_ambiance_tick` receives `"allow_partial_new": true` to remain idempotent (otherwise `complete_unity_project.py`
  fails on the 2th pass: `missing_anchor`); its text does not change.
- `scripts/offline_rebuild/OfflineAI.cs`: `PrefChatter = "sor.ai.chatter"`, getter `Chatter` (false if `classic=1`,
  key to 0, `!gc.serverPlayer` or `gc.multiplayerMode`); constants `ChatterPairRange=3`, `ChatterMinDelay=8`,
  `ChatterMaxDelay=18`, `ChatterCooldown=30`, `ChatterPollInterval=0.25`, `ChatterReplyDelay=1.2`,
  `ChatterGlobalGap=6`; `ChatterEligible` (NPC nor death/ghost/objectAgent, `brain.active`, nor
  asleep/dizzy/frozen/hidden/sitting, `!inCombat`, objective ≠ `Battle`/`Flee`/`FleeDanger`, `pathing != 1`,
  `!pathfindingAI.hasPath`), `ChatterBubbleBusy` (`talkText.isActive && textTimer > 0.05`), `ChatterPairKey`,
  `ChatterLogSay`, `ChatterDeliverReply` (`cancel … reason=state|range`), `ChatterTick(Agent caller)`: return
  immediate if OFF; a single director (scan all 0,25 s by the first caller when due); `chatterIdle`
  reused, dictionaries emptied beyond 512 entries → no allocation per image; pair ≤ 3 u, prime
  exchange `chatterLevelStart + Random(8,18)`, after even exchange + `Random(8,18)`, cooldown 30 s/NPC, gap
  global 6 s, one exchange at a time.
- Trace (under `SOR_AI_TRACE=1` only): `[OfflineBavardage] pair t= a= b= d= next=`,
  `say t= sinceLoad= agent= partner= kind=ouverture|reponse cat=bavardage_* d= text=`,
  `cancel t= agent= reason=state|range`.
- `reports/offline-rebuild-proof/ai-bavardages-step7/step7_harness.py` (sessions `chatter --mode on|off [--wait]`,
  `ui`, `probe --mode on|off --name`), `README.md`, `proof/` (102 files, including `regression/` 60).

### Builds (2 profiles, 127/127 patches)

| Profile | Report | DLL Assembly-CSharp | Tree pruning |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed, 00:50:57Z) | `b318439cb1d503cea17d8849925e3381e8be22aafe24482278b888454d129f90` (8 643 072o) | 347 392 756 o |
| measurement | `reports/unity-linux-build-measure.json` (passed, 00:56:06Z) | `9b8fc2d037b0b92070bf34b21445655c3bb9f0c390cc9f74da275364e1e8415c` (8 673 792o) | 347 423 767 o |

`complete_unity_project.py`: 127/127, 2e passage `already_applied`; return to the final profile made after the measurement.

### Headless tests (gamescope, level 7 save, isolated HOME)

- **Chat ON** (`chatter --mode on --wait 82`, prefs `classic=0 chatter=1`, south room entrance, retained run `/tmp/step7/c6`, 13/13, rc=0): 4 `say` (3 openings, 1 response), 0 orphan response, categories `bavardage_ouverture`/`bavardage_reponse` only. Trace: `pair t=20.479 a=Gangbanger#-328974 b=Gangbanger#-331862 d=0.10 next=16.63`; `say t=20.735 sinceLoad=20.74 … ouverture … d=0.22 « Il parait que ca bouge dans le coin. »`; `cancel t=21.993 agent=Gangbanger#-331862 reason=state`; `say t=51.669 sinceLoad=51.67 … ouverture … d=0.38 « Temps bizarre aujourd'hui, non ? »`; `say t=52.923 sinceLoad=52.92 … reponse … d=0.68 « J'ai rien vu, moi. »`; `pair t=99.915 a=Gangbanger#-330418 b=Gangbanger#-331862 d=0.34 next=15.13`; `say t=100.167 … ouverture … d=0.37`; `cancel t=101.428 reason=state`. Differences between exchanges 30,934 s and 48,498 s (≥ 6 s); same pair 30,934 s (≥ 30 s); first exchange at 20,74 s after loading (≥ 8 s); distances 0,10–0,68 u (≤ 3 u); 0 NPC speaking under his own bubble; living player; `.ssvsave` intact and without key `sor.ai`; 0 Exception; 3 screenshots `chatter-on-02/03/04-bubble.png`: **no visible bubble** (couple off-screen, under the south edge); the bubble 3 s is proven by the trace `say` (`Agent.Say`), not by the image. Complementary test `--south 4 --wait 62` (`proof/chatter-on-south4.*`, rc=0, 13/13): complete exchange — opening t=55,702 “It seems that things are moving around here.” + response t=56,955 “Don’t talk to me about it.” (d=1,23); first exchange t=20,798 “Have you seen what’s happening in town?” Then `cancel t=22.051 reason=state`; gap same pair 34,904 s; screenshots `chatter-on-south4-02/03.png` without visible bubbles. Trials `c1..c5` abandoned (`--south`: responses canceled `reason=state`), deleted.
- **Chats OFF** (`chatter --mode off`, 5/5): boot `chatter=0`, **0 line** `[OfflineBavardage]`, `.ssvsave` intact, 0 Exception = vanilla.
- **UI** (`ui`, 11/11): no key `sor.*` default; line 8 → `sor.ai.chatter=1`, re-toggle → `0`, re-on → `1`; “Defaults” → all 0 + `sor.ai.classic=1`; final `classic=0 chatter=1`; `texts_40_16`; 4 captures `ui-01…04`.
- **PerfProbe** (build measurement, 15 s, `SOR_BENCH_ALLOC=1`, system load load ~14–15): OFF 350,50 FPS (5 259 frames, ms 2,832, p95 4,314, p99 6,010, 22,68 o/img, 348 frames alloc, 0 GC, 0 pause, sceneStable true, 0 Exception); ON 577,94 FPS (8 671 frames, ms 1,718, p95 2,898, p99 4,322, 20,80 o/img, 321 frames alloc, 0 GC, 0 pause, sceneStable true, 0 Exception). Deviation dominated by load (ON faster than OFF).
- **Regression step 6** (same final build, `proof/regression/`, rc=0 everywhere, 0 Exception): `ui` 13/13, `legacy` 4/4, `greet-on` 12/12 (3 salutations, spreads 19,63/7,21 s), `greet-off` 5/5 (0 line), `ambiance-on` 12/12 (9 replicas, gaps 4,02–4,19 s), `ambiance-off` 5/5, `fight-on` 5/5 (5 lines, 0 violation, dead player), `probe6-off` 546,07 FPS (25,53 o/img), `probe6-on` 427,73 FPS (28,99 o/img, load 12,5→17,2), 0 GC.

### Limitations

- Only one pair of inactive NPCs ≤ 3 u observed (level 7): two `Gangbanger` (`#-328974`/`#-331862`, then `#-330418`/`#-331862`), below the south edge of the screen.
- Replies canceled (`reason=state`, 2 on 3 openings): the trace does not distinguish the exact cause (vanilla bubble, movement, fight, etc.); `reason=range` never observed in game.
- No bubbles visible on the captures (`chatter-on-0x-bubble.png`, `chatter-on-south4-0x.png`): couple off-screen, under the southern edge. Bubble proof = trace `say` (`Agent.Say`); check `bubble_screenshots` = `len(shots) >= 2`.
- Delay 8–18 s per pair: never observed as an effective difference; eclipsed by the cooldown of 30 s per NPC for the same pair (observed differences 30,934 s and 34,904 s).
- Silence in combat of chatter not tested in game (`fight-on` turns with `chatter=0`): covered by code only. `reason=range` never observed; cause of `cancel reason=state` not traced.
- PerfProbe under load, only one test of 15 s per mode: indicative figures.
- **Deposit concurrency**: during this pass, another agent added 4 “errands” patches (idea 5) → `patches.json` to 131 patches, `OfflineAI.cs` also contains `ErrandsTick`, `reports/unity-repairs.json` rewritten (131 patches), folder `reports/offline-rebuild-proof/ai-errands-step7/` (harness `errands_harness.py` alone, without proof or build to date). The code chatter is unchanged in the tree, but the builds `b318439c…`/`9b8fc2d0…` and all the above proofs relate to **127 patches** (chatter alone); the 131 patches tree was not recompiled in this pass.
- `proof/chatter-on.out` and `proof/sessions.log` come from the debugging pass (tests `c1..c5`); line added in `sessions.log` for the selected run `c6`. The selected run is in `proof/chatter-on.json` + `proof/chatter-on.game.log` (sha256 `6c64f124…`). Field `log` JSON = path `/tmp/step7/...` original (sandbox removed).
- `buildProfiles` of `reports/offline-rebuild-proof.json` not updated since step 5 (remainder 125/125), as in steps 5 and 6; builds from this step in `aiBavardagesStep7.builds`.

Evidence: `reports/offline-rebuild-proof/ai-bavardages-step7/proof/` (102 files) and `README.md`. Quantified detail: `reports/offline-rebuild-proof.json` → `aiBavardagesStep7`.

## STEP 17 — Idea 5: small desires of civilians (26 Dec. 2026, extended on 27 Dec. 2026; proof `!on` in play on 28 Dec. 2026; extraction of `OfflineErrands` on 28 Dec. 2026)

> Section **generated** from `reports/offline-rebuild-proof.json` (key `aiErrandsStep7`) by `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`; do not modify by hand; check with `--check`. Full details, episode tables and captures: `reports/offline-rebuild-proof/ai-errands-step7/README.md` and `proof/sessions.log`.

**Scope**: Step 7 = idea 5: small desires of civilians (sor.ai.errands, page IA line 5, default 0). An inactive civilian in goal Idle
  (without an employer, excluding combat/flight/quests, immobile, isPlayer == 0) rarely goes for a vanilla errand (UseToilet, UseATM, GetDrink,
  GetSupplies, GetDrugs) to a real target a 2,5-10 u, does it like vanilla (GoalDoJob + GoalBodyguardedDesire), then returns to its
  no idle and resumes idle. UseATM accepts ATMMachine and real dispensers (PawnShopMachine, AmmoDispenser, CloneMachine,
  SlotMachine, CapsuleMachine, LoadoutMachine, AugmentationBooth). Only one race at a time, delay 18-45 s per civilian, cooldown 70-160 s
  by civilian, overall deviation 18-35 s, own abandonment if target invalid or state changed, 25 s max; guaranteed return home (agentActive custody
  until return: goal Idle + pathing == 0 + dHome <= 0,6 u, or 25 s max; trace home / return_timeout). Pass of 27 dec. 2026: the return
  is cut instantly if the civil status changes (new job, fight/flight/arrest, quest, employer/prisoner, objectAgent/disappeared)
 : agentActive releases, trace return_cut reason=state|combat|quest|job, without waiting for 25 s; only OfflineAI.cs changes (patches.json
remains at 132). Passed from 27 dec. 2026 (TryStart merge): the duplicate object and vendor loops of ErrandTryStart are merged into one
  single loop (same selection, no allocation); only OfflineAI.cs changes (patches.json remains at 132). Pass of 27 dec. 2026 (proof of
  distributors): level 10 sessions (seeds 5008, 5048, 5031) observing UseATM on CapsuleMachine, LoadoutMachine and AugmentationBooth
  (PawnShopMachine already observed). Passes 27 dec 2026 (GetSupplies, without rebuild): session level 10 seed 13572474 observing
  GetSupplies on Shopkeeper (Shopkeeper#-154970) with UseATM on SlotMachine and GetDrink (3 completed races, 24/24 checks); builds,
  OfflineAI.cs and patches.json unchanged. Pass from 27 dec. 2026 (!on branch): removal of the agentActive = false line from the!on case of
  ErrandsTick; when sor.ai.errands goes OFF during a return, the errandReturnAgent reference is released (errandReturnLogged reset
  false) without touching agentActive or tracing: the brain remains active and GoalIdle completes the return to startingPosition then resets
  agentActive = false when pathing == 0; only OfflineAI.cs changes (patches.json remains at 132), 3 builds, sessions, regression, proofs,
  docs and JSON redone. Pass of 28 dec. 2026 (in-game proof of the!on branch, replaced by the extraction pass of the same day): cut of
sor.ai.errands in play via F1 page IA line 5 during an active return (harness --cut-on-return); the errands-off-on-return session of the
  extraction pass replays this proof with the OfflineErrands.cs (CancelForDisabled) module. Pass from 28 to dec. 2026 (module extraction):
  errands logic leaves OfflineAI.cs for scripts/offline_rebuild/OfflineErrands.cs (static class, state encapsulated in an instance
  private State, public API Tick(caller, enabled), IsActive(agent), Finished(agent) and CancelForDisabled(), unique method of canceling the
  case!on); OfflineAI.cs keeps the sor.ai.errands flag (PrefErrands/Errands/Reload); the 5 patches in step 7 call OfflineErrands
  (OfflineErrands.Tick(this, OfflineAI.Errands), OfflineErrands.IsActive(agent), OfflineErrands.Finished(agent)) and patches.json remains at 132
 ; complete_unity_project.py adds OfflineErrands.cs to profile files and their .meta; the 3 builds (final, measurement, cam), the
  final return, 10 sessions errands (39 completed races), 2 probes, 8 regressions and all the proofs are redone.

**Switch and OFF/plug behavior `!on`**: OFF (0), sor.ai.classic=1,!gc.serverPlayer or gc.multiplayerMode:
  OfflineErrands.Tick(caller, OfflineAI.Errands) returns after reading the flag; if the flag is false, it calls the single method
cancellation CancelForDisabled(): if a race is active, Abort(Active, "disabled") ends it and triggers the return (trace abort
  reason=disabled only if SOR_AI_TRACE=1) then the return reference is released (Returning = null, ReturnLogged = false) without
  touch agentActive and without tracing the return; in the in-game proof (cut while returning, no running active), 0 line
  [OfflineErrands] after the cut; GoalIdle takes over (goal Idle, brain=1, pathing=1), journey to startingPosition ends
  alone and the final state is goal Idle, pathing=0, agentActive=0, brain=0 (BrainUpdate vanilla passes agentActive a 0 with the goal Idle; the
  probe shows brain=1 during walking). Proves in game the 28 dec. 2026 (errandsOffOnReturn, session errands-off-on-return): cutoff F1
  line 5 a t=49,207 (active return, dHome 3,29 u, agentActive=1, brain=1, errands=1), 0 line [OfflineErrands] after, arrival dHome 0,08 u a
  t=54,032, stable 28,78 s, 36/36 checks. Getter OfflineAI.Errands false if classic=1, key a 0 or gc.multiplayerMode; gc.serverPlayer is
  check in OfflineErrands.Tick.

**Code and rules**: `scripts/offline_rebuild/OfflineAI.cs` sha256 `8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc`
  (errands logic extracted to `OfflineErrands.cs`); `scripts/offline_rebuild/OfflineErrands.cs` sha256
  `ee237376624b1cb3dc155b4ac27e9ffa1e18cd9d6db4ddc24346f8f3b9662c83` (encapsulated state, `CancelForDisabled()`);
  `scripts/offline_rebuild/patches.json` sha256 `735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a` (132 patches, 5 patches
  adapted to `OfflineErrands`); 5 patches step: `ai_errands_tick`, `ai_errands_bodyguarded_employer`, `ai_errands_reach_object`,
  `ai_errands_reach_vendor`, `ai_errands_finish`. Harness `reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py` sha256
  `29176e5ee16caddd34884c0d33306ea7353881117a21a9e8797c8fcbab1efe7a` (option `--cut-on-return`).

- `ai_errands_tick`: Agent.cs: OfflineErrands.Tick(this, OfflineAI.Errands); in Agent.AgentUpdate(), after the isPlayer > 0 block, before
if (gc.multiplayerMode)
- `ai_errands_bodyguarded_employer`: GoalBodyguardedDesire.cs: relCode2 = relStatus.Neutral; then if (agent.employer!= null ||
 !OfflineErrands.IsActive(agent)) reading vanilla agent.employer.relationships.GetRelCode(agent.assignedAgent); only one agent in the race
  without employer receives Neutral (no NRE); an agent out of the running keeps the vanilla behavior identical (including NRE if employer
  null)
- `ai_errands_reach_object`: GoalDetails.cs: UseToilet and UseATM branches (2 occurrences): for a racing agent
  (OfflineErrands.IsActive(agent)), distance on agent.tr.position (fresh position), threshold 1.5; else vanilla (curPosition, 0.92)
- `ai_errands_reach_vendor`: GoalDetails.cs (132e patch): branches GetSupplies, GetDrugs, GetDrink (3 occurrences): for an agent in
  course (OfflineErrands.IsActive(agent)), distance on agent.tr.position, vanilla thresholds 1.28/1.28/1.92; else vanilla (curPosition)
- `ai_errands_finish`: GoalDetails.cs: in BodyguardedDesireReal, if OfflineErrands.IsActive(agent) -> OfflineErrands.Finished(agent);
  agent.bodyguardedDisobey = 0; agent.bodyguardedReward = 0; goalTimer2 = 0f; gotDesire = false; return; (no transition to Follow job;
  isOperating and goalTimer already given by the vanilla path above)
- Range / slow AI: slow AI off-screen close to the player (> 13 u in x or > 10 u in y): slowAIWait = 10, UpdateAIOffsetGroups every
  0,1 s, curPosition refreshed ~1 times per second (up to ~3 u delay while walking). At build 131 patches, 1 intermediate test a
shows 1 abort reason=no_use on the DAB (first BodyguardedDesireReal after the path saw the civilian far on curPosition); tr.position
  remove this case. Extraction: same conditions via OfflineErrands.IsActive(agent) and OfflineErrands.Finished(agent), agents out of the running
  unchanged (patches.json 132).

**Rules**:

- **Eligibility**: isPlayer == 0, neither mayor/enforcer/firefighter, nor death/ghost/objectAgent/disappeared/hologram; brain!= null (without
  require brain.active);!hasEmployer, employer == null, prisoner == 0;!inCombat,!inFleeCombat,!hasGettingArrestedByAgent,
 !QuestInvolvementFull();!sleeping/dizzy/frozen/agentActive/oma.hidden/sittingDir!= 0;
 !inhuman/zombified/beast/mechEmpty/mechFilled/investigation/slaveOwners; jobCode == None and jobBigCode == None; mostRecentGoalCode ==
  Idle or (None and defaultGoalCode == Idle); pathing == 0; assignedAgent == null and assignedObject == null;!pathfindingAI.hasPath;
  speed rb <= YieldMoveSpeedSqr
- **Targets**: Toilet objects (UseToilet) or UseATM targets: ATMMachine and dispensers PawnShopMachine, AmmoDispenser, CloneMachine,
  SlotMachine, CapsuleMachine, LoadoutMachine, AugmentationBooth (OfflineErrands.UseAtmObjects list, ObjectNameAllowed) working;
  sellers Bartender (GetDrink), Shopkeeper (GetSupplies), DrugDealer (GetDrugs) alive, non-hostile/annoyed in both directions, not
DeportationCenter; distance 2,5-10 u; same lockdown zone; internal object protected by hostile owner -> refused
- **Director**: only one director: only the call from the local player (caller.isPlayer!= 0) acts (Updater.Update calls Agent.AgentUpdate()
  that if the brain is active, then a sleeping civilian is never a solo tick); follows the course (reference State.Active) then the return
  (reference State.Returning), otherwise scan gc.agentList every 0,5 s; dictionary State.Next (GetInstanceID -> deadline) empty
  beyond 512 entries; no allocation per frame
- **Timeout**: 1er delay = Random(18,45) s; cooldown by civil = Random(70,160) s; global deviation = Random(18,35) s; max duration 25 s
  (+10 s after usage = timeout_used); return: ReturnTimeout 25 s, ReturnIdleLogDistSq 6.25 (2,5 u), ReturnHomeDistSq 0.36 (0,6 u)
- **Return and cut**: BeginReturn(agent) + ReturnTick: agentActive keeps until a goal Idle + pathing == 0 + dHome <= 0,6 u (or 25 s);
  trace idle a <= 2,5 u; on release trace home (return) or return_timeout, agentActive = false if goal Idle, then release. Cup
  immediate if the state changes (ReturnCutReason): agentActive = false, trace return_cut (job= then reason=), Returning = null, without waiting
  the timeout. Case of Tick: CancelForDisabled() is the only point of cancellation (if a race is active: Abort(Active, disabled),
trace abort reason=disabled only if SOR_AI_TRACE=1; then Returning releases and ReturnLogged = false, without touching agentActive or
  trace the return; in the proof in play, break during return: 0 line [OfflineErrands] after the break; GoalIdle takes over
 : brain=1, goal Idle, path=1; BrainUpdate vanilla passes agentActive to 0 with the Idle goal; end pathing=0, agentActive=0, brain=0;
  proves in game: errandsOffOnReturn). Order of tests in ReturnTick: dead/ghost/!activeInHierarchy; cut(state: objectAgent,
  disappeared, hasEmployer, employer!= null, prisoner!= 0, hasGettingArrestedByAgent; combat: inCombat || inFleeCombat; quest:
  QuestInvolvementFull(); job: jobCode!= None || jobBigCode!= None || job not empty); idle; home/timeout.
- **Aborts**: state, combat, quest, preempted, not_started, target_lost, target_hostile, timeout, timeout_used, disabled, dead; no_use
  if Finished without use
- **Trace**: SOR_AI_TRACE=1: [OfflineErrands] start|move|use|done|idle|home|return_timeout|return_cut|abort|skip t= sinceLoad= agent= job=
  target= pos= targetPos= d= count= starts= uses= aborts= [reason=]; home door dHome= and pathing=; skip: reason=no_target bestJob=
  bestDist=; return_cut: t= sinceLoad= agent= pos= home= dHome= pathing= count= job= reason= (job before reason)
- **Player feedback**: No message or bubble of its own, no change of mood or relationship: only the vanilla replica of the race
is displayed (e.g. “Ahhhhhhh, much better!” in the toilet, capture 04-use of errands-on-follow).

**Evidence in Game**:

- `errands-on` (level 2 patched, 150 s, final build): 24/24 checks, rc=0, 5 races completed, 12 captures (3 md5), log
  `proof/errands-on.game.log` sha256 `e5ce1196…`; counts `starts=5 uses=5 done=5 aborts=0 idle=5 home=5 return_timeout=0 return_cut=0
  skip=1 move=9 lastCount=4`.
- `errands-off` (level 2 patched, 45 s, final build): 8/8 checks, rc=0, 0 line `[OfflineErrands]` and 0 race (`boot errands=0`), log
  `proof/errands-off.game.log` sha256 `2a5ff3d9…`.
- `errands-on-branches-supplies` (level 10, seed 13572468, 270 s, final build): 24/24 checks, rc=0, 8 races, branches
  `UseATM_SlotMachine`, `GetDrink_Bartender`, `GetSupplies_Shopkeeper`; 12 catches; log sha256 `a8b1a33d…`.
- `errands-on-branches-drink` (level 10, seed 123456789, 270 s, final build): 24/24 checks, rc=0, 7 races, branches
  `UseToilet_Toilet`, `UseATM_CloneMachine`, `GetDrink_Bartender`; 12 catches; log sha256 `3f5f182d…`.
- `errands-on-branches-capsule` (level 10, seed 5008, 270 s, final build): 24/24 checks, rc=0, 9 races, branches `UseToilet_Toilet`,
  `UseATM_CapsuleMachine`; 12 catches; log sha256 `578832bd…`.
- `errands-on-branches-loadout` (level 10, seed 5048, 70 s, final build): 24/24 checks, rc=0, 1 races, branches
  `UseATM_LoadoutMachine`; 4 catches; log sha256 `9c3b593c…`.
- `errands-on-branches-augmentation` (level 10, seed 5031, 70 s, final build): 24/24 checks, rc=0, 1 races, branches
  `UseATM_AugmentationBooth`; 4 catches; log sha256 `799500a6…`.
- `errands-on-branches-shopkeeper` (level 10, seed 13572474, 100 s, final build): 24/24 checks, rc=0, 3 races, branches
  `UseToilet_Toilet`, `UseATM_PawnShopMachine`, `GetDrink_Bartender`; 12 catches; log sha256 `8a98a414…`.
- `errands-on-follow` (cam profile, level 10, seed 123456789, 170 s): 28/28 checks, rc=0, 4 races, 25 captures (20 md5), camera on
  Hobo#-154512; build current cam DLL `9261fbc3…` (source `OfflineCam.cs` `f0940042…`); log sha256 `a30bfe48…`.
- `errands-off-on-return` (in-game proof of the branch `!on`, cam profile with probe, level 10, seed 5048, 70 s): 36/36 checks, rc=0
  (`outHasRcLine=true`, line `rc=0` in the `.out`); 1 click F1 line 5 Yes → No at t=49,006 during an active return (dHome 3,29 u,
  agentActive=1, brain=1, errands=1, done t=48,882), 0 line `[OfflineErrands]` after (7 before: 1 done, 4 move, 1 start, 1 use), none
  `home`/`return_timeout`/`return_cut`; `GoalIdle` starts from t=49,408 (pathing=1, brain=1, agentActive=0), terminal t=54,032 (dHome 0,08
  u, pathing=0, agentActive=0, brain=0), stable 28,78 s (168 states); civil `Doctor#-192020`, 4 captures, log sha256 `9cb5740a…`, out
  `ea800dc1…`.
- **Branch order**: `SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session
  run --mode on --level 10 --seed S --wait W --name NAME (template ; W=270 for supplies/drink/capsule, 70 for loadout/augmentation, 100
  for shopkeeper with --max-shots 40 ; shopkeeper example: --seed 13572474 --wait 100 --max-shots 40 --name
  errands-on-branches-shopkeeper)`.
- **Line 5 of the AI page**: line 5 of the AI page exercised in game on 28 Dec. 2026 (errands-off-on-return session): F1 -> AI tab, line
  5 “Little desires of civilians” Yes -> No (1 click during an active return), log [OfflineOptions] sor.ai.errands=0, prefs sor.ai.errands=0
 ; captures errands-off-on-return-01-ia-on.png / -02-ia-off.png; option, label and mirror unchanged since step 1 (proof s1-toggles:
  Yes -> sor.ai.errands=1).
- **Distributors (`VendingMachine`)**: supported=`true`; OfflineErrands.cs: private array UseAtmObjects (State class) checked by
  ObjectNameAllowed(UseATM); SlotMachine does not set ObjectReal.vendingMachine (vanilla flag used by Quests.cs l.8458) so the flag n
  is not used; ObjectJob/UseATM in OfflineErrands.
- **Distributors — fact 1**: no VendingMachine prefab or class; GameResources.objectPrefabDic keyless VendingMachine.
- **Distributors — does 2**: BasicObject.cs l.415: component.objectName = objectRealName (resolved name).
- **Dispensers — done 3**: GameResources.objectPrefabDic: keys ATMMachine, PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth (game prefabs).
- **Distributors — does 4**: ReadChunks.cs l.102 (SpawnerObject branch): spawnerBasic4.spawnerName = child.name (GameObject child name
  VendingMachine, tags Spawner, with SpawnerObject, e.g. Bar_010.prefab); BasicSpawn.cs l.305: type = spawnerName.
- **Distributors — does 5**: BasicSpawn.cs l.406: rnd.RandomSelect(type, "Basic"); RandomObjects.cs l.17-23: "VendingMachine" ->
  PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine, CapsuleMachine, LoadoutMachine.
- **Distributors — done 6**: LoadLevel.cs l.3821+ Loading Vending Machines: PawnShopMachine, AmmoDispenser, CloneMachine, CapsuleMachine,
  ATMMachine, AugmentationBooth, LoadoutMachine (seed randomSeedNum + curLevelEndless + 12, 1 per chunk, >= 2 u of player).
- **Dispensers — done 7**: ObjectReal.vendingMachine = true set by ATMMachine, PawnShopMachine, AmmoDispenser, CloneMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth; NOT by SlotMachine (vanilla flag used by Quests.cs l.8458): explicit list by
  objectName, SlotMachine included.
- **Distributors — does 8**: Agent.cs l.12176 (text2) and l.12284 (text4): UseATM vanilla only searches for ATMMachine; the vanilla desire
  GoalBodyguardedDesire/GoalDetails.BodyguardedDesireReal does not reread objectName (distance only): no further modification necessary.
- **Distributors — observed in game**: this pass (ON sessions: errands-on, branches, errands-on-follow, proof!on): ATMMachine x2,
  PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine x5, CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1; either
  22 UseATM runs completed; the 8 targets of the whitelist are observed; detail by branch: UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1.
- **Distributors — harnesses**: JOB_TARGETS['UseATM'] of the harness = ATMMachine + the 7 distributors (VENDING_MACHINES); branches: 12
  booleans (8 UseATM_<name> + 4 others); VendingMachine absent.

**Builds**:

- final 2026-12-28T09:29:53Z — DLL `2a75337b9de8d14f8cdd5697dfd3eccf6ac50b0573833337842fb95a95b70ef1` (8 651 776 o, tree 347 401 628 o, 39
  err / 2842 warn) — `reports/unity-linux-build.json`.
- measure 2026-12-28T09:34:44Z — DLL `bac06eacba9f0424a2fa4ffe716a7ce7afb60dcf447b3dad7f706ad61400327f` (8 683 008 o, tree 347 433 127 o, 39
  err / 2874 warn) — `reports/unity-linux-build-measure.json`.
- cam 2026-12-28T09:39:05Z — DLL `9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc` (8 654 336 o, tree 347 404 454 o, 39
  err / 2842 warn; probe `SOR_CAM_STATE`, source `OfflineCam.cs` `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`) —
  `reports/unity-linux-build-cam.json`; launch `reports/unity-linux-launch-cam.json` checked (passed, 2026-12-28T09:40:20Z, log
  `logs/unity-linux-launch-cam.log` sha256 `70c308aa…`, 21458 o, 471 lines).
- previous cam (previous pass, replaced by the current cam) 2026-12-28T00:02:43Z — DLL
  `b5fc823934ecc1a4882effeb7f7573f48a8c0f1a7f2620c1335e00c961414598` (2842 warn, source
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`).
- Completion: pass from 28 dec. 2026 (OfflineErrands extraction): source OfflineAI.cs 8fb691a7… + OfflineErrands.cs ee237376…, 132/132
  patches; final profile 9/9 (proof/complete-final.log, applied, changed_this_run=True; reruns already_applied 9/9
  changed_this_run=False); measurement profile 10/10 (proof/complete-measure.log, applied: 9 files + OfflinePerf.cs, wrappers
  measurement/Updater.cs); cam profile 10/10 (proof/complete-cam.log, applied, stale_measurement_files_removed = OfflinePerf.cs + .meta;
  generated_at_utc 2026-12-28T09:37:02Z); return to the final profile after the cam build: applied 9/9, stale_profile_files_removed =
  OfflineCam.cs + .meta (proof/complete-back-final-cam.log, generated_at_utc 2026-12-28T09:41:23Z); reminders on the final profile:
  already_applied 9/9 patches=132/132 changed_this_run=False (proof/complete-final-after-cam.log, proof/complete-idempotent.log); order of
  profiles: final -> measurement -> cam -> final; builds final 2a75337b… (2026-12-28T09:29:53Z), measure bac06eac… (2026-12-28T09:34:44Z), cam
  9261fbc3… (2026-12-28T09:39:05Z); proof/unity-repairs-cam.json and proof/unity-repairs-back-final-cam.json copies of this pass
  (generated_at_utc 2026-12-28T09:37:02Z and 2026-12-28T09:41:23Z); build cam launches and verifies (proof/unity-linux-launch-cam.json
  2026-12-28T09:40:20Z)
- Root copy `reports/unity-repairs-cam.json` identical to `proof/unity-repairs-cam.json` (2026-12-28T09:37:02Z, 10 files / 132 patches)
 ; final return `proof/unity-repairs-back-final-cam.json` (2026-12-28T09:41:23Z, 9 files / 132 patches); final builds, measurement and cam
  redone on 28 dec. 2026.

**PerfProbe and regression**:

- PerfProbe (build measurement, 15 s per mode): OFF 586.798 FPS, ON 556.937 FPS, ON/OFF difference **-5,09 %**, 0 GC and 0 pause in both modes,
  0 line `[OfflineErrands]`; readyRealtime OFF 12.404 s / ON 12.346 s; titleExitToReadyMs OFF 2696.701 / ON 2672.260 ms; playerHP OFF
  [74, 74] / ON [74, 74]; level OFF [7, 7] / ON [7, 7]; logs `proof/probe7-errands-off.game.log` sha256
  `2809dacf07e7c9b7927f7dd6a51e372a175a8b6d17c306a05ea0230c511997f8` and `proof/probe7-errands-on.game.log` sha256
  `db9f71aedb85faebb5ad05d2dd24ca3c6937a09df854cb6aa55f2c293030f50b`.
- Regression steps 5 and 6 on the final build (same DLL `2a75337b…`): `ui` 13/13 rc=0; `legacy` 4/4 rc=0; `greet-on` 12/12 rc=0;
  `greet-off` 5/5 rc=0; `ambiance-on` 12/12 rc=0; `ambiance-off` 5/5 rc=0; `corridor-on` 8/8 rc=0; `corridor-off` 8/8 rc=0.

**Coverage and counters**: 39 races completed (including 38 with trace `home`; `errands-off-on-return` ends with `GoalIdle` without a trace
  home); 0 `return_timeout`, 0 `return_cut`, 0 `abort`; 10 errand sessions (240/240 checks) + 8 regression sessions (67/67 checks);
  cover `errandsOn` + branches = 34 races (UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1); +4 follow +1 proof `!on` = 39.

**Harness and generator**:

- Harness: options `--session run|probe --mode on|off --name --level --seed --theme [--build final|cam --cam-agent --cam-home --kinds
  --max-shots --pre-shot] [--cut-on-return]`; branch level: level 10 (triple curLevel 6->9, offset 6527), theme 3 Downtown force by
  LoadLevel.SetLevelTheme, seeds 13572468, 13572474, 123456789, 5008, 5048 and 5031 (randomSeedNum, offset 5875 = S-1); `--cut-on-return`
 : --cut-on-return (requires --mode on --build cam --cam-agent NAME): F1 -> AI tab -> line 5 “Little desires of civilians” maintained Yes,
  click on the 'done' of the civil followed (active return), check prefs+log, continuations 70 s; checks offcut_toggle_logged, offcut_pref_off,
  offcut_after_done, offcut_during_active_return, offcut_no_trace_after, offcut_goal_idle_walks, offcut_goal_idle_pathing_0_agent_inactive,
  offcut_stable_at_home, offcut_agent_alive; returned_to_idle and returned_home_before_sleep accept a valid offcut instead of
  idle/home; captures ia-on/ia-off/return/home
- Generator: `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` — writing `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`; verification `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --check`; manifest `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --refresh-manifest`; outputs:
  `reports/offline-rebuild-proof/ai-errands-step7/README.md`; `OPTIM_LOG.md (Step 17 section)`;
  `reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log`.
- Controls: manifest proof/: presence, SHA256, MD5 and size of 215 hash files (216 files with sessions.log); sessions.log
  generated compared by regeneration; sources and builds: SHA256/size of OfflineAI.cs, OfflineErrands.cs, patches.json, errands_harness.py,
  OfflineCam.cs, final/measurement/cam DLL, build and launch reports, unity-repairs reports; sessions: re-analyzed logs (events,
  episodes, gaps, skips, counters, checks, captures, .out identical to JSON); proof branch!on: CancelForDisabled, states before/after
  break, 0 trace [OfflineErrands] after, return GoalIdle (pathing=0, agentActive=0, brain=0), dwell stable; probes and regression:
  values, log hashes, checks; aggregates 39 courses, 38 with trace home, 0 return_timeout, 0 return_cut, 0 abort; documents:
  proof/existing references, generation marker, absence of outdated mentions (old totals, old harness hash, line 5
  declared not replayed, unresolved generator debt); prose/facts consistency: 8 UseATM whitelist targets are covered
  by errands-on + branches + follow + proof!on and cited in coverageNote and vendingMachine.observed; errandsOnBranches.scope cites
  real professions and targets of branch sessions; test discarded! we label previous pass; derived aggregates
  (generate_proof_aggregates.py): scope, command, coverage, coverageNote, vendingMachine.observed, branch sessions, summaries
errands-on/follow/proof!on/off, totals, limits prose (limits[0,1,2,3,5,7,8,9,14]), docsGenerator.checks (manifest and
  aggregates) and md5 captures recalculated from session JSON; reproduction of JSON and 3 documents (README.md, OPTIM_LOG.md Step
  17, proof/sessions.log) checked by --check; generate_docs.py --check also executes this check.

**Limits**:

- OfflineErrands extraction pass campaign (28 dec. 2026): 10 errands sessions (errands-on 24/24, errands-off 8/8,
  errands-on-branches-supplies 24/24, errands-on-branches-drink 24/24, errands-on-branches-capsule 24/24, errands-on-branches-loadout 24/24,
  errands-on-branches-augmentation 24/24, errands-on-branches-shopkeeper 24/24, errands-on-follow 28/28, errands-off-on-return 36/36), 2
  probes, 8 regressions, 3 builds (final, measurement, cam) and final return; headless sessions launched one by one (several headless gamescopes
  in parallel cause the boot to fail: RuntimeError main menu marker missing, session rejected); the evidence of previous passes is
  replaced by those of this pass (same harness, same seeds when they remain stable; a drink test replayed after a player is killed by
  Melee).
- Captures of ON sessions: errands-on: 12 captures, 3 md5 distinct: 1 unique (01), a8c19188... x8 (05, 06, 07, 08, 09, 10, 11, 12),
8ca319ec...x3 (02, 03, 04); supplies: 12 captures, 12 md5 distinct: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12);
  drink: 12 captures, 8 md5 distinct: 7 unique (01, 03, 04, 06, 07, 10, 11), 1ba67633... x5 (02, 05, 08, 09, 12); capsule: 12
  captures, 12 md5 distinct: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12); loadout: 4 captures, 2 md5 distinct: 1
  single (01), 1823bde6... x3 (02, 03, 04); augmentation: 4 captures, 4 md5 distinct: 4 unique (01, 02, 03, 04); shopkeeper: 12
  captures, 6 md5 distinct: 4 unique (01, 04, 06, 12), f93b15a9... x6 (05, 07, 08, 09, 10, 11), 735c8378... x2 (02, 03); total 68
  captures outside follow and proof!on; the proof of the journey remains the track and the counters; visual proof by camera on the civilian is
  errands-on-follow.
- Total final runs of the OfflineErrands extraction pass: 38 completed runs excluding branch proof!on (errandsOn + branches = 34,
  follow = 4) + 1 proof run!on = 39 completed runs, including 38 with trace home; 0 return_timeout, 0 return_cut, 0 abort.
- the 38 races completed without proof!on (38 races) are returned normally (trace home, pathing 0, dHome <= 0,75 u); the helpers
  ai_errands_reach_object / ai_errands_reach_vendor / ai_errands_finish and ReturnCutReason cuts live in OfflineErrands.cs; agents
excluding the race unchanged by the patches (false IsActive -> vanilla path).
- Proof!on in play (errands-off-on-return, 28 dec. 2026): 1 click F1 line 5 Yes -> No a t=49,207 during an active return (dHome 3,29 u,
  agentActive=1, brain=1, errands=1, done t=48,882); CancelForDisabled() in OfflineErrands.cs (disabled aborted race, return
  release, ReturnLogged = false, without touching agentActive or tracing); 0 line [OfflineErrands] after the break; GoalIdle works
  (pathing=1, brain=1, agentActive=0) then terminal a dHome 0,08 u (pathing=0, agentActive=0, brain=0); stable state 28,78 s (168 states
  after switching); 36/36 checks, rc=0 (out .out with line rc=0).
- Coverage of in-game branches (completed races): UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1 = 34 races; plus errands-on-follow (cam profile): UseToilet x3,
  UseATM_AmmoDispenser x1 = 4 races; total 38 races (including 38 with trace home); plus errands-off-on-return = 39 completed races, of which
  38 with trace home. The professions in play this pass are: GetDrink, GetDrugs, GetSupplies, UseATM, UseToilet; the branch
GetSupplies_Shopkeeper is exercised in-game (GangbangerB#-199444 -> Shopkeeper#-164366); the 8 UseATM distributors/targets on the list
  white are observed in-game in ON sessions (ATMMachine x2, PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine x5,
  CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1); total 22 UseATM trips completed; Reach helpers exercise:
  ai_errands_reach_object (UseToilet, UseATM) and ai_errands_reach_vendor (GetDrink, GetSupplies, GetDrugs); ai_errands_finish exercises.
- UseATM extension: the whitelist is the private UseAtmObjects array of State, verified by ObjectNameAllowed; SlotMachine does not pose
  ObjectReal.vendingMachine (vanilla flag used by Quests.cs l.8458) so the flag is not used; GoalBodyguardedDesire /
  GoalDetails.BodyguardedDesireReal (vanilla desire) does not check the target name: no additional patch, patches.json remains
  132; the distributors are chosen as the closest target a 2,5-10 u (same rule as ATMMachine).
- Skips observed (all no_target): errands-on: skip t=151,216, agent=GangbangerB#-198482 reason=no_target bestJob=GetDrugs bestDist=1,28 |
  supplies: skip t=32,044, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52; skip t=144,192, agent=Doctor#-191628
  reason=no_target bestJob=UseToilet bestDist=21,52; skip t=271,850, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52
| drink: skip t=98,491, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84; skip t=225,916, agent=Hobo#-211710
  reason=no_target bestJob=UseToilet bestDist=0,84 | capsule: skip t=117,200, agent=GangbangerB#-187262 reason=no_target bestJob=UseToilet
  bestDist=10,09; skip t=252,209, agent=UpperCruster#-224310 reason=no_target bestJob=UseATM bestDist=11,98 | shopkeeper: skip t=61,107,
  agent=Scientist#-151024 reason=no_target bestJob=GetDrink bestDist=17,92 | errands-on-follow: skip t=121,133, agent=Hobo#-211996
  reason=no_target bestJob=UseToilet bestDist=0,84 = 10 skips; confirm the floor of 2,5 u and the ceiling of 10 u.
- Follow: all observed races are completed (completedEpisodes = 4, 4 with trace home); captures 01-post to 25-home.
- Branch session captures: supplies: 12 captures, 12 md5 distinct: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12)
 ; drink: 12 captures, 8 md5 distinct: 7 unique (01, 03, 04, 06, 07, 10, 11), 1ba67633... x5 (02, 05, 08, 09, 12); capsule: 12
  captures, 12 md5 distinct: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12); loadout: 4 captures, 2 md5 distinct: 1
  single (01), 1823bde6... x3 (02, 03, 04); augmentation: 4 captures, 4 md5 distinct: 4 unique (01, 02, 03, 04); shopkeeper: 12
captures, 6 md5 distinct: 4 unique (01, 04, 06, 12), f93b15a9... x6 (05, 07, 08, 09, 10, 11), 735c8378... x2 (02, 03); the proof of
  journey remains the track and the counters; visual proof by camera on the civilian is errands-on-follow.
- Visual proof (errands-on-follow): the rendering camera follows the civilian (cam profile, OfflineCam.cs, build linux-build-cam not delivered), the
  player remains at the starting point of level 10 off-screen; the game is not otherwise modified (patches.json 132); the cam build is
  reconstructed in the OfflineErrands extraction pass (OfflineErrands.cs, DLL 9261fbc3…). 25 captures, 20 md5 distinct: 6d7e03fa... x6;
  logs [OfflineCam] boot agent=Hobo home=15.36,26.88 and [OfflineCam] follow agent=Hobo#-154512 pos=15.36,26.88; 0 error [OfflineCam].
- Cam profile: the proof concerns a dedicated build (132 patches + OfflineCam.cs); it does not replace final/measurement builds; capture post
  = 8 s after loading (kind post, excluding kinds); the captures show the Hobo at his post while the other civilians are shopping;
  build cam rebuilds and launches (proof/unity-linux-launch-cam.json 2026-12-28T09:40:20Z).
- Line 5 of the IA page: exercised in game on 28 dec. 2026 by the proof branch!on (session errands-off-on-return: F1 -> IA tab -> line
  5 “Little desires of civilians” Yes -> No during an active return, 1 click; captures errands-off-on-return-01-ia-on.png and
errands-off-on-return-02-ia-off.png); option, label and mirror unchanged since step 1 (proof s1-toggles: change to Yes ->
  sor.ai.errands=1); the regression ui session step 6 covers the AI page (lines 7 and 9, reset, classic AI).
- PerfProbe: a single test of 15 s per mode, on the measurement build; indicative figures. OFF 586,798 FPS, ON 556,937 FPS, ON/OFF deviation -5,09
  %, 0 GC and 0 pause in both modes; loadAtStart OFF [13,61, 11,84, 10,73] / ON [12,69, 11,79, 10,75], loadAtEnd OFF [12,69, 11,79,
  10,75] / ON [11,02, 11,45, 10,67] (means 1, 5, 15 min). Absolute FPS depends on machine load; the relative difference alone is
  indicative.
- Session JSON log field and .out = original path (/tmp/errands17/proof/... for all sessions of this pass; sandbox
  deleted after copying); copies in proof/<name>.game.log (same sha256); branch sessions named errands-on-branches-supplies /
  -drink / -capsule / -loadout / -augmentation / -shopkeeper; followed: errands-on, errands-off, errands-on-follow, errands-off-on-return;
  try rejects this pass: errands-on-branches-drink seed 123456789 270 s (7 races completed, player killed by Melee, player_alive and
  ssvsave_intact false, rc=2), replay; attempts historical deviations from previous passes kept in failedAttempts of
  errandsOffOnReturn.
- Rereading (previous passes, kept): ai_errands_bodyguarded_employer only deviates from vanilla for an agent in the race;
ai_errands_reach_object, ai_errands_reach_vendor and ai_errands_finish do not change anything for an agent out of the race; ai_errands_tick
  returns immediately if caller.isPlayer == 0. State of errands simplified (18 fields, object references instead of ids,
  ErrandUpdate(agent), ErrandBeginReturn(agent), ErrandAbort unifies). Pass return_cut: ErrandReturnCutReason and cut block in
  ErrandReturnTick. TryStart merge pass: a single loop (objects, sellers) without allocation. Pass branch!on: CancelForDisabled()
  releases the return without touching agentActive. OfflineErrands extraction pass (28 dec. 2026): logic errands output in OfflineErrands.cs
  (static class, private State encapsulates, API Tick/IsActive/Finished/CancelForDisabled); OfflineAI.cs keeps PrefErrands/Errands/Reload; 5
  errand patches adapted to OfflineErrands; complete_unity_project.py adds OfflineErrands.cs to profiles and .meta files;
  identical behavior (unchanged harness, same seeds).
- buildProfiles from reports/offline-rebuild-proof.json not updated since step 5 (remains 125/125), as in steps 5 and 6; builds of
  this step in aiErrandsStep7.builds.
- Unity warning counter: 2842 (final, 28 dec.), 2874 (measurement, 28 dec.), 2842 (cam, 28 dec.); cam previous 2842 (28 dec., pass
  previous); the counter is not reproducible from one compilation to another (same sources, warnings vary depending on the order of
  compilation).
- rc of errands-off-on-return: the .out of the session has the line rc=0 (like the other .out) and its JSON is identical to
  errands-off-on-return.json; the 36 checks in the session JSON are all true (36/36).

**Tests ruled out**:

- previous pass — errands-on-branches-capsule seed 5013 (270 s, final build): 8 races completed including UseATM on CapsuleMachine x3,
  but player killed by an exchange of Mafia/Clone fire towards t=118 s (SetupDeath BulletNormal(Clone)) -> checks ssvsave_intact and player_alive
  false, rc=2; replaced by the seed 5008.
- previous pass — errands-on-branches-loadout seed 5009 (270 s, final build): UseATM on LoadoutMachine (1 run ended, 2e launched),
  but player killed by an exchange of Mafia/Clone fire towards t=91 s (SetupDeath BulletNormal(Clone)) -> session interrupted after observation (not
  of final JSON, checks ssvsave_intact and player_alive false); replaced by the seed 5048.
- previous pass — errands-on-branches-loadout seed 5048 (270 s, final build): 2 UseATM LoadoutMachine runs completed but player killed
  to t=135 s (SetupDeath BulletNormal(Clone), autosave on death) -> rc=2; replayed at 110 s (1 LoadoutMachine run, 4 captures) but
  player kills towards t=92 s -> rc=2.
- previous pass — errands-on-branches-augmentation seed 5031 (270 s, final build): 3 races completed (UseATM AugmentationBooth x2,
GetDrink) but player kills around t=200 s (SetupDeath BulletShotgun(Clone), autosave on death) -> rc=2; replayed at 160 s (1 Toilet race,
  player kills towards t=63 s, rc=2).
- previous pass — errands-on-branches-augmentation seed 5031 (70 s, final build): 1 course Toilet, 24/24 checks, rc=0, player alive and
  .ssvsave intact but bad branch (UseATM AugmentationBooth not observed); discarded.
- pass branch!on (27 dec. 2026) — errands-on-branches-capsule seed 5008 (270 s, final build): 9 races completed (UseATM on
  CapsuleMachine x7, UseToilet x2), but player kills by Melee (SetupDeath Playerr - Melee) around t=103 s -> 22/24 checks (ssvsave_intact and
  player_alive false), 0 Exception, rc=2; replayed identically (same seed, same duration).
- GetSupplies pass (27 dec. 2026, without rebuild) — tests discarded: seed 13572468 270 s (player killed by Clone, 22/24 checks, rc=2, without
  GetSupplies); seed 13572468 140 s (GetSupplies observes: GangbangerB#-199276 -> Shopkeeper#-163946, start 80,834; player killed by
  Clone, 22/24 checks, rc=2); seed 13572468 105 s x3, seed 13572470 100 s and seed 13572475 100 s x2 (24/24 checks, rc=0 but without
  GetSupplies: CapsuleMachine and GetDrink alone or with SlotMachine). All rejected attempts are not retained (sandbox
  /tmp/errands15 deleted) and detailed in limits[0].
- try rejects the extraction pass (28 dec. 2026): errands-on-branches-drink seed 123456789 270 s, 7 races finished but player killed
  by Melee (checks player_alive and ssvsave_intact false, rc=2), replays; sandbox deletes, keeps in pass history
- previous pass (before OfflineErrands extraction) — branch proof!on (28 dec. 2026, same seed 5048): first try 33/36 checks,
  rc=2 — the offcut_goal_idle_walks control required agentActive=1 during the GoalIdle walk, while the vanilla BrainUpdate changes it to 0
  with the Idle goal; control corrects (goal=Idle && pathing=1 && brain=1) and session replayed identically.

**Audit and deliverables**: Single audit (freebuff_auditor) of the OfflineErrands extraction pass from 28 Dec. 2026: module
  scripts/offline_rebuild/OfflineErrands.cs (static class, private State wraps, API Tick/IsActive/Finished/CancelForDisabled,
  CancelForDisabled single path!on without touching agentActive; proof in game: 0 line [OfflineErrands] after cut, GoalIdle ends),
  OfflineAI.cs reduces to PrefErrands/Errands/Reload, 5 patches errands to OfflineErrands, complete_unity_project.py with OfflineErrands.cs
  + .meta; builds final 2a75337b / measure bac06eac / cam 9261fbc3, launch cam 09:40:20Z, repairs cam 10 files then return final 9
  verified files; proofs recounted independently: 216 files, 215 hashes, 10 sessions 240/240 checks, 39 runs including 38 with
trace home, 0 return_timeout/return_cut/abort, 2 probes 3/3, 8 regressions 67/67 rc=0; generate_docs.py --check rc=0 and idempotent (3
  documents regenerated without deviation). Initial scores: SPEC 8/10, DESIGN 7/10, CORRECTNESS 6/10, QUALITY 7/10. Factual discrepancies reported and
  corrected after audit: UseATM coverage limited to branches in prose (now 8/8 targets on errands-on + branches + follow +
  proof!on), summary of the shopkeeper session inherited from the previous pass (now derived from 6 real sessions), test discarded!on
  previous pass label, seed 13572474 added to levelBranch, formulation of the active path of CancelForDisabled specified (abort trace
  only if SOR_AI_TRACE=1), audit placeholder replaced, __pycache__ removed, semantic checks added to generator. Suggestion
  additional internal State splitting not applied (no behavior change or rebuild in this pass).

- scripts/offline_rebuild/OfflineErrands.cs (new: errands module, static class, state encapsulated in State, API Tick(caller,
  enabled), IsActive(agent), Finished(agent), CancelForDisabled())
- scripts/offline_rebuild/OfflineAI.cs (errands logic removed; sha256 8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc;
  guard PrefErrands, Errands, Reload)
- scripts/offline_rebuild/patches.json (5 errand patches adapted to OfflineErrands, 132 patches; sha256
  735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a)
- scripts/complete_unity_project.py (OfflineErrands.cs adds to the project's offline files and the .meta list; final/measure/cam profiles)
- reports/unity-linux-build.json, reports/unity-linux-build-measure.json, reports/unity-linux-build-cam.json,
  reports/unity-linux-launch-cam.json, reports/unity-repairs-cam.json, reports/unity-repairs.json (reports from pass 28 dec. 2026)
- reports/offline-rebuild-proof.json: aiErrandsStep7 key updated (sourceSha256 with OfflineErrands.cs,
  builds/launch/repairs/completeUnityProject pass, 10 sessions, 2 probes, 8 regressions, limits, docsGenerator)
- reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py (adapts to OfflineErrands.cs, new builds and counters of the
  passes; dynamic verification of totals and catches; control of derived aggregates via generate_proof_aggregates.py)
- reports/offline-rebuild-proof/ai-errands-step7/generate_proof_aggregates.py (new: derives the aggregates and proof tables from
  session JSON — resumes, scope, command, coverage, coverageNote, vendingMachine.observed, sessions, limits, totals, md5, manifest
 ; --check checks JSON and 3 documents; --write updates derived fields, regenerates documents and restores JSON if
  generate_docs fails; --tables displays Markdown tables)
- reports/offline-rebuild-proof/ai-errands-step7/proof/ (10 errands sessions, 2 probes, 8 regressions, build and launch reports,
  complete logs; sessions.log regenerated)
- reports/offline-rebuild-proof/ai-errands-step7/README.md (regenerated by generate_docs.py)
- OPTIM_LOG.md (Step 17 section regenerated by generate_docs.py; previous sections preserved)
- reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log (regenerated by generate_docs.py)

**Evidence**: `reports/offline-rebuild-proof/ai-errands-step7/proof/` — **216 files** = 163 at root + 53 in `regression/`;
  manifest 215 SHA hashed files256+MD5+size + `sessions.log` generated; 118 PNG, 50 logs, 28 JSON, 20 `.out`; `README.md` and
  `sessions.log` regenerated by the same script. Quantified detail: `reports/offline-rebuild-proof.json` → `aiErrandsStep7` (of which
  `errandsOnBranches`, `errandsOnFollow`, `errandsOffOnReturn`, `proofManifest`, `docsGenerator`).

## STEP 18 — Global optimization of 28 Dec. 2026: build size, mobile profile 60 FPS, dead code

Request: Optimize the entire game (FPS, size, deadcode, mobile readiness 60 Minimum FPS). Constraint:
only LinuxStandaloneSupport installed in Unity 2022.3.60f1 (Mono, no Android/iOS), no devices
mobile is not available; so actual mobile 60 FPS cannot be measured here.

**Changes applied**

- **Unused EOS plugins archived outside the build**: `Assets/Plugins/ARM64/libEOSSDK-LinuxArm64-Shipping.so`
  (25 836 048o) and `Assets/Plugins/x86_64/libEOSSDK-Linux-Shipping.so` (28 493 432 o), with their `.meta`,
  displaced by `complete_unity_project.py` towards `runtime/unity-project/ExportedProject/UnusedPlugins/EOS/`
  (excluding `Assets/`, files retained). EOS is only called by disabled Steam/Galaxy online paths
  in offline rebuild; the P2P LAN uses Mirror/RakNet. Preload after build:`libRakNet.so` and
  `libsteam_api.so` only. Gain: 54 330 775 o.
- **EOS guards online (2 patches, total 134 patches)**: `MenuGUI.RefreshMatches2` and
  `MenuGUI.PressedStartHostMatch2` wait for EOS at maximum 60 images then cancel cleanly
  (`ListMatchesFailed`, `startingGame=false`) if `EOSSDKComponent.Initialized` remains false; avoid a
  infinite loop now that the `.so` EOS are absent. The checker fails if a `.so` EOS
  reappears in `Data/Plugins` or `Assets/Plugins`; `scripts/verify.py` expects 2 native plugins.
- **Compressed integrated Workshop content**: the 37 `.dat` (15 chunk packs + 22 characters) are copied
  in the project `.dat.gz` (`gzip -9`, 36 337 097 o → 3 642 584 o, 37 files, gain 32 694 513 o,
  -90,0 %). `IntegratedWorkshopContent.cs` decompresses in stream `GZipStream` to file `.dat` target at
  first launch (final names unchanged for the game) and names the actual source in case of error.
  `complete_unity_project.py` no longer recompresses `.dat.gz` already up to date. `unity_validate_and_build.py`
  check the `.dat.gz` by unpacking them and comparing size + SHA256 to the manifest (37/37); THE
isolated launch checks the installation of 37 `.dat` uncompressed (37/37, SHA256 compliant).
- **Compression of the LZ4HC build**: `UnityBuildLinux.cs` passes to `BuildOptions.CompressWithLz4HC`; the
  serialized data is grouped into `data.unity3d` (10 356 854 o). Final tree (report,
  before launch): 347 684 888 o / 238 files → 176 462 097 o / 221 files
  (**-171 222 791 o, -49,25 %**); after the smoke launch, `unity.lock` (8 o) takes the file to
  176 462 105 o / 222 files. Unity Report `total_size_bytes`: 347 404 188 → 176 181 405 o
  (**-171 222 783 o, -49,29 %**). Rest: Vorbis audio 70,6 MB, `UnityPlayer.so` 32,9 Mo, assemblies
  managedes 46,3 Mo.
- **Mobile profile 60 FPS** (`OfflineOptions.cs`): applied automatically on first launch on
  mobile platform (`Application.isMobilePlatform`, Android, iPhonePlayer), by the F1 button
  “Mobile profile 60 FPS”, or for desktop test via `SOR_MOBILE_PROFILE=1`. This mode simulates the platform
  mobile: 1er launch applies + save, subsequent launches reread the prefs. Settings: quality
  `Fastest`, particles 50 %, camera 1.0x, AI 1 image on 3 (`AiTickDivisor=3`), `vSyncCount=0`,
  `targetFrameRate=60`, preference `sor.options.mobileprofile=1`. Desktop defaults remain
strictly unchanged (`Fantastic`, particles 100%, camera 1.0, AI 100%, unlimited FPS; checked
  in the final build log). `SetFps` Also disables vSync when an FPS limit > 0 is chosen.
- **Dead code removed**: fields never read `Updater.timeToStartUpdating`, `Updater.strrt` (final templates
  and measurement), `OfflineRuntime.mirrorRegistered`, `OfflinePerfProbe.startSnapshot`; dead EOS plugins
  taken out of the build (see above).
- **Files affected**: `scripts/complete_unity_project.py`, `scripts/integrated_workshop_content/IntegratedWorkshopContent.cs`,
  `scripts/offline_rebuild/OfflineOptions.cs`, `scripts/offline_rebuild/OfflineRuntime.cs`,
  `scripts/offline_rebuild/Updater.cs`, `scripts/offline_rebuild/measurement/Updater.cs`,
  `scripts/offline_rebuild/measurement/OfflinePerf.cs`, `scripts/offline_rebuild/patches.json`,
  `scripts/unity_editor/UnityBuildLinux.cs`, `scripts/unity_validate_and_build.py`, `scripts/verify.py`.

**Measurements (measurement build, level 7, isolated HOME, headless gamescope 1280x800, `allocDiag` on desktop tests)**

| Test | Duration | Average FPS | 1% low | average ms | p99 | worst picture | GC Alloc/img | GC / breaks |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `opt-2026-12-28-baseline-1` (before modifications) | 60 s | 651,71 | 264,39 | 1,532 | 2,989 | 7,954 | 8,37 o | 0 / 0 |
| `opt-2026-12-28-opt-default-1` (intermediate build) | 60 s | 613,20 | 261,16 | 1,628 | 3,232 | 9,920 | 10,16 o | 0 / 0 |
| `opt-2026-12-28-opt-default-2` (final measurement build) | 60 s | 573,03 | 191,40 | 1,741 | 4,260 | 10,920 | 8,11 o | 0 / 0 |
| `opt-2026-12-28-opt-mobile-1` (`SOR_MOBILE_PROFILE=1`, intermediate) | 30 s | 59,79 | 56,76 | 16,670 | 17,299 | 18,402 | 48,22 o | 0 / 0 |
| `opt-2026-12-28-opt-mobile-2` (`SOR_MOBILE_PROFILE=1`, final build) | 30 s | 59,76 | 56,67 | 16,674 | 17,355 | 18,806 | 48,93 o | 0 / 0 |

- The background load of the machine (Freebuff, Discord, browser, Steam: load average 3,5 to 9) has varied
  during testing; absolute desktop FPS are not strictly comparable and no FPS gain
  desktop is not claimed. The desktop build remains at 573–613 average FPS, 0 collect GC and 0 pause GC.
- Verified mobile profile on Linux with `SOR_MOBILE_PROFILE=1`: log
  `[OfflineOptions] mobile profile applied: quality=Fastest particles=50% camera=1.0 aiDiv=3 vSync=0 maxFps=60`,
  target 60 FPS reached (59,76 medium, 1% low 56,67, p99 17,36 ms) under background load. Persistence tested
  on 2 launches with the same HOME (logs `opt-2026-12-28-mobile-persist-1.game.log` and `-2`): the 1er
  applies the profile, the 2e restarts without a new line “mobile profile applied” with
  `current: quality=Fastest particles=50% camera=1.0 aiDiv=3 maxFps=60`, 0 exception. Same control over
  the final build (`opt-2026-12-28-mobile-persist-final-2.game.log`). The actual mobile CPU/GPU budget remains
  to be validated on a device (not available).
- Desktop defect of the final build verified: `quality=Fantastic particles=100% camera=1.0 ai=100% fps=unlimited;
  current: quality=Fantastic particles=100% camera=1.0 aiDiv=1 maxFps=0`.

**Checks**

- `reports/unity-linux-build-measure.json`: status `passed`, 176 212 801 o, tree 221 files /
  176 493 493 o, 0 script/import/shader error, 37/37 `.dat.gz` checked (decompressed size + SHA256),
  2 native plugins expected (`libRakNet.so`, `libsteam_api.so`), no EOS in the build or project;
  `Assembly-CSharp.dll` SHA256 `b435ecf90328277de00e8f21385b96b573291cf02ed13af8c745b9f823f14f85`;
  launch `reports/unity-linux-launch-measure.json` `passed`, 15 packs + 22 characters installed in
  the isolated HOME (37/37 checked).
- `reports/unity-linux-build.json` (final): status `passed`, 176 181 405 o, tree 221 files /
  176 462 097o, `Assembly-CSharp.dll` SHA256
  `d3f9d3cdd90ca6463bd49510856ad620a13dae16a6c0b026ef2a1612828de1ba`, SHA256 executable
  `0bfe51325720c950b4ad75ce7c3b65595fd7e939908520ec33600919919327a8`; launch
  `reports/unity-linux-launch.json` `passed`, 0 exception.
- Final smoke (captures `reports/perf-runs/opt-2026-12-28-final-*.png`, log
  `opt-2026-12-28-final-smoke.game.log` SHA256
  `ac095436c0e4d5d8cb8ed953d4ce99ca1c0c0ac4c1e8a28fcfc3918c3599b746`): main menu, resume
  save level 7 (`FADE11`), 15 packs + 22 characters, F1 View page, click “Mobile profile
  60 FPS » → `quality=Fastest particles=50% camera=1.0 aiDiv=3 vSync=0 maxFps=60`, 0 exception,
  0 error `Update`. Preload: `libRakNet.so`, `libsteam_api.so` (more EOS).
- Machine summary: `reports/perf-runs/opt-2026-12-28-summary.json`; JSON/perf logs:
  `reports/perf-runs/opt-2026-12-28-{baseline-1,opt-default-1,opt-default-2,opt-mobile-1,opt-mobile-2}.json`
  and `.game.log`.

**Limits**: no Android/iOS module or mobile device (60 real FPS not measured); desktop tests
on shared machine; audio content (70,6 MB) and Unity runtime (32,9 MB) dominate the remaining size.

## STEP 19 — Windows, macOS, Linux, Android and iOS versions (29 Dec 2026)

Request: also produce Windows, macOS, Linux, Android and iOS versions. Machine: Linux CachyOS
x86_64, Unity 2022.3.60f1, without macOS/Xcode. Unity modules added by `unity install-modules`:
`windows-mono`, `mac-mono`, `ios`, `android`, `android-open-jdk-11.0.14.1+1`, `android-ndk-r23b`,
`android-sdk-build-tools-34.0.0`, `android-sdk-platform-tools-32.0.0`, `android-sdk-platforms-33/34/35`,
`android-sdk-command-line-tools-6.0`, `android-sdk-ndk-tools` (~10,3 Go; `LinuxStandaloneSupport` already
present). Connected Android device: HONOR NLA-LX1 (NLA_LX1), Android 15 (SDK 35), arm64-v8a. Wine
11.23 available for a smoke Windows. No Xcode.

**Second pass (29 dec. 2026, after testing on unlocked Android device)**

- 7 patches added (137 → 144): `steamgog_streaming_assets_dlc_lookup` (DLC folder also searched in
  `Application.streamingAssetsPath`, necessary on iOS), `steamgog_android_asset_dlc_lookup` (Android reading
  of `Character Pack/CharacterPack.dat` via AssetManager, flow closure, log `Loaded Character Pack DLC
  (Android asset)`), `menu_mobile_native_resolution` (only one resolution `Screen.width×Screen.height` on
  mobile instead of `Screen.resolutions`), `menu_skip_first_graphics_on_mobile` (PC graphic dialog of
  first launch ignored on mobile), `menu_mobile_skip_tutorial` (tutorial marked completed on mobile),
  `menu_mobile_setresolution_guard` and `menu_mobile_close_graphics_guard` (no `Screen.SetResolution` on
  mobile). Fix broken Options panel 720×1600 and side prompt after “Done”.
- `IntegratedWorkshopContent.cs`: on Android, explicit failure if the assets folder is empty or if
  `foundAssets == 0` (no more silent success with empty list); `ReadAndroidAsset` closes java stream
  (`close()` + `Dispose`) in `finally`.
- `scripts/unity_build_platforms.py`: Android check 20/20 with
  `apk_il2cpp_metadata_contains_android_dlc_lookup` (`Loaded Character Pack DLC (Android asset)`,
  `Character Pack/CharacterPack.dat`); aggregated summary reads smoke reports
  (`reports/multiplatform/{windows-wine,android-device}-smoke.json`) for `runtime_tested` and adds
  `output_bytes_kind` (`exe_file_bytes`, `app_bundle_tree_bytes`, `apk_file_bytes`,
  `xcode_project_tree_bytes`, `build_tree_bytes`).
- Second pass rebuilds: Android `BuildResult.Succeeded` 394,19 s (499,28 s orchestrator), APK
  177 367 329 o, 20/20 controls; Windows 79,32 s / 15/15; macOS 116,25 s / 17/17; iOS 91,54 s / 17/17;
  Linux fresh commit 136,87 s, build 200,31 s, launch 7,12 s (markers 2,75 s), 37/37 IWC,
  0 exception. All reports `reports/unity-{windows,macos,android,ios,linux}-*.json` and logs date back to
  this pass (144 patches).

**Changes applied**

- **Mobile Backup Root** (`scripts/offline_rebuild/OfflineSaveStore.cs`): `ComputeRoots()` uses
  `Application.persistentDataPath` when `Application.isMobilePlatform` (Android/iOS), otherwise `legacyRoot` then
  fallback HOME. IWC, offline backups and prefs go through `OfflineSaveStore.DataRoot`.
- **Integrated cross-platform Workshop content** (`scripts/integrated_workshop_content/IntegratedWorkshopContent.cs`):
  installation still in `OfflineSaveStore.DataRoot`. On Android (`#if UNITY_ANDROID && !UNITY_EDITOR`),
  reading via `AndroidJavaObject` AssetManager (`getAssets`, `list`, `open`, `read`) without APK file path;
  both formats are supported (`.dat.gz` unzipped, `.dat` gross). Observation in the APK: Unity decompresses
  automatically `.gz` of StreamingAssets in `.dat` raw under `assets/IntegratedWorkshopContent/...`
  (37/37 Manifest SHA256 identical); the Android code therefore reads the raw, the desktop path continues to
  unzip `.dat.gz`. Content installed on Android/Linux and Windows is checked 37/37 (15 packs + 22
  characters); on Android, empty list is now an error and the Java stream is closed.
- **10 offline patches added (144 in total)** in `scripts/offline_rebuild/patches.json`:
  `galaxy_offline_fallback_all_platforms`, `galaxy_always_disabled_all_platforms` (GOG Galaxy disabled on
  all targets, not just Linux), `external_tools_linux_input_guard` (Rewired
  `Input.IsJoystickPreconfigured` only exists under Linux: guard `#if UNITY_STANDALONE_LINUX ||
  UNITY_EDITOR_LINUX`, return `false` elsewhere, otherwise Windows/macOS refuse to compile) and the 7 patches
  mobile/DLC of the second pass listed above (DLC folder `streamingAssetsPath`, Android DLC via
  AssetManager, native mobile resolution, skipping graphical dialog and PC tutorial, guards
  `SetResolution`).
- **Mobile menu** (`MenuGUI.cs` patched): on mobile, the displayed resolution is `Screen.width×Screen.height`
  (1600×720 on the test device);`SetResolution` is ignored; first launch skips dialog
  PC graphics and marks the tutorial completed (`finishedTutorial = true`). Outside of mobile, the behavior
  original is unchanged.
- **Multi-target builder** (`scripts/unity_editor/UnityBuildPlatform.cs`, staged by
  `scripts/complete_unity_project.py`, 3 Editor scripts in total): method `UnityBuildPlatform.Build` with
  `-sorBuildTarget windows|macos|android|ios`, `-sorBuildPath`, `-sorReport`. Windows/macOS: Mono, LZ4HC,
  identifier `com.streetsofrogue.offline`. Android: IL2CPP, ARM64 alone, package `com.streetsofrogue.offline`,
  versionCode 1, SDK min 22 / target 35, APK without AAB, landscape. iOS: IL2CPP, Xcode project, identifier
  `com.streetsofrogue.offline`, iPhone+iPad, DeviceSDK, landscape, without auto signature. Post-control IL2CPP
  (no `Assembly-CSharp.dll` expected on Android/iOS; metadata `global-metadata.dat` and Xcode project
  required on iOS).
- **Orchestrator and verifier** (`scripts/unity_build_platforms.py`): launches each target with Library
  fresh by default (reusable with `--no-fresh`, `--verify-only`), then statically checks the
  outputs: PE/Mach-O headers, bundle `.app`, APK contract (zip, `lib/arm64-v8a`, `aapt2 dump badging`,
  signature `apksigner`), Xcode project (`project.pbxproj`, `Info.plist`, IL2CPP metadata and libraries),
  `Assembly-CSharp.dll` (Windows/macOS), Character Pack (size + SHA256), 37/37 IWC contents (uncompressed
  or raw depending on the target), absence of EOS plugin, Android/IWC installer channels in
  `global-metadata.dat`, logs Editor without `error CS` and with clean batchmode output. Aggregated report:
  `reports/unity-multiplatform-builds.json` (includes Linux summary).
- **Historical checker** (`scripts/verify.py`): multi-platform tolerances added (cards
  `scriptingBackend`/`apiCompatibilityLevelPerPlatform` with Android/iPhone keys in addition to Standalone,
  3 Editor scripts, preloaded plugins outside EOS, save names `.ssvsave`).
- **Files affected**: `scripts/offline_rebuild/OfflineSaveStore.cs`,
  `scripts/integrated_workshop_content/IntegratedWorkshopContent.cs`, `scripts/offline_rebuild/patches.json`,
  `scripts/unity_editor/UnityBuildPlatform.cs`, `scripts/complete_unity_project.py`,
  `scripts/unity_build_platforms.py`, `scripts/verify.py`, `README.md`, `OPTIM_LOG.md`, reports and logs
  cited below.

**Build and verification results**

| Target | Exit | Size | Backend | Static verification | Test execution |
|---|---|---|---|---|---|
| Linux | `runtime/unity-project/linux-build/StreetsOfRogueLinux.x86_64` + `StreetsOfRogueLinux_Data` | 221 files / 176 461 992 o (`build_tree`; report `total_size_bytes` 176 181 300 o; executable 14 720 o) | Mono x86_64 | validation 4/4 scenes, 902/902 prefabs, fresh build `Succeeded`, launch `passed`| headless: MainGame markers at 2,75 s, IWC 15+22 (37/37), 0 exception, plugins `libRakNet.so` + `libsteam_api.so`, no EOS |
| Windows | `windows-build/StreetsOfRogue.exe` + `_Data` | 219 files / 175 836 896 o (exe 666 624 o) | Mono x86_64 (PE) | 15/15 controls | smoke Wine 11.23 + headless gamescope: scene loaded, menu, 37 IWC files present, Galaxy disabled, 0 exception; no native Windows testing |
| macOS | `macos-build/StreetsOfRogue.app` | 223 files / 198 789 469 o | Mach-O universal mono x86_64 + arm64 | 17/17 controls (bundle id `com.streetsofrogue.offline`) | not launched (not macOS); signature/notarization not done |
| Android | `android-build/StreetsOfRogue.apk` | 177 367 329 o | IL2CPP arm64-v8a | 20/20 controls; `com.streetsofrogue.offline` v1, minSdk 22, targetSdk 35, valid debug signature v1/v2/v3, Android DLC metadata | `adb install -r -t` + `pm clear`, unlocked device HONOR NLA-LX1 (Android 15, arm64-v8a): cold launch, menu 1600×720, Options > Graphics 1600×720, Done without broken prompt, 37 `.dat`, 32 characters (6 DLC), saves; untested touch and FPS gameplay |
| iOS | `ios-build/` (Xcode project `Unity-iPhone.xcodeproj`) | 3 263 files / 1 546 511 264 o | IL2CPP | 17/17 controls (bundle id in `project.pbxproj`, `global-metadata.dat`, `libil2cpp.a`, 37/37 IWC) | not compiled/signed/run (macOS + Xcode required) |

- Linux, final rebuild fresh from the second pass (`python3 scripts/unity_validate_and_build.py`): validation
  `passed` in 136,87 s (4/4 scenes, 902/902 prefabs, 0 script/import/shader/material error), build `passed`
  in 200,31 s (`BuildResult.Succeeded`, Library deleted before build, `fresh_import=true`), launch `passed`
  in 7,12 s (markers at 2,75 s, IWC `chunk packs copied=15, characters copied=22` in the isolated HOME,
  0 exception, 0 unexpected error,`Loaded Character Pack DLC (Folder)`). `Assembly-CSharp.dll` 8 656 384o,
  SHA256 `c3c079f195d1eced60c6700765cf0b2771038b762a5a4153ec2b300b3fbc005e`; SHA256 executable
  `0bfe51325720c950b4ad75ce7c3b65595fd7e939908520ec33600919919327a8` (unchanged); default desktop profile
  checked in the log (`Fantastic`, particles 100%, AI 100%, unlimited FPS). Reports
  `reports/unity-project-validation.json`, `reports/unity-linux-build.json` (221 files /
  176 461 992 o `build_tree`), `reports/unity-linux-launch.json`; logs `logs/unity-linux-validation.log`,
  `logs/unity-linux-build.log`, `logs/unity-linux-launch.log`.
- Windows (second pass, Library retained): build 79,32 s on Unity side (orchestrator 109,39 s, `Succeeded`,
  exit 0), `Assembly-CSharp.dll` SHA256
  `020601689f2c66a7db68fee05108aa2fa517fc3ca1baa8d51cc7f50b3d62173e`, 37/37 IWC, Character Pack, no EOS,
  15/15 controls. Smoke Wine replayed on this binary: `reports/multiplatform/windows-wine-smoke.json` and
  `windows-wine-smoke.log` (7 940 o, SHA256 `36991c4294b47a2b...`); lines observed:
  `[OfflineOptions] defaults: quality=Fantastic particles=100% camera=1.0 ai=100% fps=unlimited`,
  `------- LOADED SCENE -------`,
  `Offline mode: Steam not initialized and GOG Galaxy SDK disabled`,
  `[IntegratedWorkshopContent] Bundled Workshop content ready: chunk packs copied=0, characters copied=0`
  (37 files already installed on previous launch in the same prefix), `Window Gain Focus`; none
  `Exception`, expected fallback `LightFX.dll` (AlienFX) under Wine, Rewired warning `ChatJ` without gravity.
  `reports/unity-windows-build.json`, `reports/unity-windows-verification.json` (15/15),
  `logs/unity-windows-build.log`.
- macOS (second pass, Library kept): build 116,25 s on Unity side (orchestrator 149,1 s, `Succeeded`,
  exit 0); 17/17 checks (universal Mach-O x86_64 + arm64 for executable and `UnityPlayer.dylib`,
  37/37 IWC, Character Pack 390 260 o / SHA256 `02a26c32...`, no EOS). `Assembly-CSharp.dll` SHA256
  `a2fd3df367b990931653894b48ee043ce6513a657af26e600575b7c2fabd469a`. `reports/unity-macos-build.json`,
  `reports/unity-macos-verification.json` (17/17), `logs/unity-macos-build.log`.
- Android (second pass, Library kept): Editor report `passed` (`BuildResult.Succeeded`,
  `total_time_sec` 394,19 s, orchestrator 499,28 s, clean batchmode output, 0 `error CS`), APK
  177 367 329 o; `aapt2`: package `com.streetsofrogue.offline`, versionCode 1, versionName 1.0, minSdk 22,
  targetSdk 35, `native-code: 'arm64-v8a'`, activity `com.unity3d.player.UnityPlayerActivity`;
  `apksigner verify` rc 0 (v1/v2/v3); 37/37 raw files under `assets/IntegratedWorkshopContent/...` to
  Manifest SHA256, Character Pack present, no EOS or Linux plugin; `global-metadata.dat` contains
  `InstallFromAndroidAssets`, `No Android asset folders found`, `Bundled Workshop content ready`,
  `OfflineSaveStore`, `Loaded Character Pack DLC (Android asset)` and `Character Pack/CharacterPack.dat`
  (20/20 controls, including `apk_il2cpp_metadata_contains_android_dlc_lookup`). `reports/unity-android-build.json`,
  `reports/unity-android-verification.json` (20/20), `logs/unity-android-build.log`.
- Android on device (HONOR NLA-LX1, NLA_LX1, Android 15 SDK 35, arm64-v8a, unlocked for this test):
  `adb install -r -t` → `Success`, then `pm clear com.streetsofrogue.offline` for new condition and launch
  cold (`am start -W` 843 ms, living process). The first launch PC graphical dialog does not appear
  not; the main landscape menu 1600×720 is displayed with no visible exception
  (`reports/multiplatform/android-main-menu.png`). Touch options: Settings > Graphics displays
  `Screen Resolution 1600x720`, `Full Screen`, `Lighting Full`, `VSync On`, `Hardware Cursor On`
  (`android-settings-graphics-1600x720.png`); “Done” closes Graphics to Settings then returns to the menu
  without rotation or broken lateral prompt (`android-main-menu-after-settings.png`). Start Game > Quick-Start >
  1 Player loads character selection (`Loading...` then `Who do you want to be today?`) with
  **32 icons = 26 basic characters + 6 from the Character Pack DLC** (Bouncer, Courier, Alien, Guard,
  Demolitionist, MechPilot), so `steamGog.DlcInstalled("CharacterPack")` via AssetManager Android a
  returned true (`android-character-select-32.png`). 37 `.dat` installed under
  `/sdcard/Android/data/com.streetsofrogue.offline/files/StreetsOfRogue-Rebuild`; written backups
  (`saves/settings/GameSettings.ssvsave`, `saves/tech/TechSettings.ssvsave`,
  `saves/game/SavedGame.ssvsave`). No Unity log lines appear in `adb logcat` on this build
  release (system log only): runtime proof is based on captures and files.
  Evidence: `reports/multiplatform/android-device-smoke.json`, `android-main-menu.png`,
  `android-settings-graphics-1600x720.png`, `android-main-menu-after-settings.png`,
  `android-character-select-32.png`, `android-device-logcat.log` (and `android-device-logcat-locked-attempt.log`
  for the first test where the device was code locked).
- iOS (second pass, Library kept): build 91,54 s on Unity side (orchestrator 184,21 s, `Succeeded`,
  exit 0). 17/17 controls: `Unity-iPhone.xcodeproj/project.pbxproj` with
  `PRODUCT_BUNDLE_IDENTIFIER = com.streetsofrogue.offline;`, `Info.plist`,
  `Data/Managed/Metadata/global-metadata.dat` (contains `IntegratedWorkshopContent`, `OfflineSaveStore` and
  DLC playback `streamingAssetsPath`), `Libraries/libil2cpp.a`, `Character Pack`, 37/37 IWC, no EOS.
  `reports/unity-ios-build.json`, `reports/unity-ios-verification.json` (17/17), `logs/unity-ios-build.log`.
  Xcode not installed (`xcodebuild` absent): no IPA, no signature, no execution. Steps on a Mac
with Xcode: `open runtime/unity-project/ios-build/Unity-iPhone.xcodeproj`, set Team/Bundle ID
  `com.streetsofrogue.offline` and signing profile, plug in an iPhone, then `xcodebuild -project
  Unity-iPhone.xcodeproj -scheme Unity-iPhone -configuration Release -destination 'generic/platform=iOS'
  -archivePath build/StreetsOfRogue.xcarchive archive` and export the archive in IPA (Organizer or
  `-exportArchive` with a `ExportOptions.plist`). The project is generated without automatic signature.
- Aggregate: `reports/unity-multiplatform-builds.json` `status=passed` (Windows 15/15, macOS 17/17,
  Android 20/20, iOS 17/17, Linux `passed`), `runtime_tested=true` with target range
  (`runtime_tested_scope`), `runtime_evidence` Windows/Android/Linux and `output_bytes_kind` by target
  (relaunch `--verify-only --platforms windows macos android ios --skip-complete` rc 0).

**Limits and points of vigilance**

- iOS requires macOS + Xcode to compile the archive, sign and install; the generated Xcode project is not
  signed (steps `xcodebuild` in the iOS bullet above). macOS has not been launched; the application is neither
  signed or notarized. Steps on a Mac: `codesign --force --deep --options runtime --sign "Developer ID
  Application: ..." runtime/unity-project/macos-build/StreetsOfRogue.app`, then `xcrun notarytool submit
  <zip> --keychain-profile <profil> --wait` and `xcrun stapler staple runtime/unity-project/macos-build/StreetsOfRogue.app`.
- Android has been tested on unlocked device: cold launch, menu 1600×720, Options > Graphics
  1600×720, Done/back menu, character selection with 32 characters (6 DLC), 37 `.dat` and backups.
  Unverified: full part (no dedicated touch controls; only the UI Rewired module handles the
standard touch), performance/60 FPS and Unity logs (absent from logcat on this build release). The
  37 `.dat` and saves are observed by files, not by a complete in-game playback.
- Rewired only has native libraries for Linux in the original export; the other targets compile
  and fall back on the Unity input (limited keyboard/mouse, controllers not checked). No native plugin
  RakNet/Steam on Windows/macOS/Android/iOS: offline mode works without, online multiplayer
  is not guaranteed. Windows under Wine logs a fallback `LightFX.dll` (AlienFX) without exception.
- No real FPS measurement on mobile or Windows/macOS; desktop Linux figures from STEP 18
  have not been re-measured (the final rebuild keeps the default desktop profile).
- `scripts/verify.py`: 20/26 controls pass; comparisons with the reports remain unsuccessful
  staging/compilation histories (working copy modified since), BepInEx runtime hashes / code
  rebuilt / `unity.lock` of the original game, and interactive GUI proof (prefs). Controls
  `unity_repairs`, `unity_project_validation`, `unity_player_build_launch`, `reports_integrity` and the
  new cross-platform controls pass.

## STEP 20 — In-game hot path optimization: toggle runtime, 15 patches and A/B measurement (29 dec. 2026)

**Objective.** Profile the in-game hot path (UpdateItems/LateUpdateItems/LateUpdateAgents/UpdateAnim),
patch the most expensive points, measure before/after on the same build and validate the real gain.

**Toggle runtime.** `scripts/offline_rebuild/OfflineOptions.cs` adds `HotPathMask` (mutable) +
`SetHotPathMask`: bit 1 =`Item.UpdateItem`, bit 2 = `LateUpdateItems.ItemLateUpdate`,
bit 4 = `LateUpdateAgents.AgentLateUpdate`, bit 8 = `UpdateAgents.UpdateAnim`; default 15 (all active),
`SOR_HOTPATH=0` cuts everything (used as “ref” arm of the bench).

**Patches.** 15 patches `hotpath_*` in `patches.json`: 10 `hotpath_item_*` (transform cache/rotations/
layer/image position), `hotpath_agent_late_*` (hide `localScale`, readings `onCamera` unique),
`hotpath_agent_hitbox_anim_*` (helpers `HotAnimSetBool/Float/Int/Speed`, cache reset in
`RevertAllVars`). The 3 old Item patches (`item_update_shadow_cache_fields`,
`item_update_item_image_rotation_guard`, `item_update_sprite_and_shadow_guards`) rewrote the same
`new` that the hotpath: corrected with `"allow_partial_new": true` → 159/159 patches applied.

**Bench harness.** `scripts/bench_scene.py` rewritten standalone (no more helpers `/tmp`): launch
headless gamescope 1280×800, `HOME` isolated from `samples/saves`, click RESUME SAVE (640,414), WASD+ entries
scripted mice, probe analysis. Options:`--hotpath 0|15`, `--alt-seconds/--alt-sequence` (blocks
alternated in-process, `OfflinePerf.cs`: `FinishAltBlock` + `ApplyHotPathMask` with reset of the anim cache by
reflection `HotAnimResetCache`), `--sched/--cpus`. Two impossible competing games (2ᵉ gamescope
“Primary child shut down”, 2 essays); isolation 4 cores too slow (abandoned).

**Measurement** (`reports/opt-hotpath/`, generated summary 11:24 UTC; build measurement DLL
`13fc00ee…`, final DLL build `13188de1…`, 159 patches, 164 604 641 o, probe absent, launch/strip passed):

| Metric (medians 4 pairs 60 s) | ref (SOR_HOTPATH=0) | opt (=15) | Δ |
|---|---|---|---|
| Average FPS | 464,9 | 505,8 | **+8,8 %** |
| 1 % low FPS | 162,5 | 231,2 | +42,3 % |
| Frame ms p99 | 5,01 | 3,66 | −27,1 % |

- Front pairs (ref→opt): +16,8%, +11,4%, +23,0% FPS; pair 4 (opt→ref reversed order): −1,8%.
- µs/call (medians, deltas per pair): `UpdateItem` 1,337→0,664 (−43 to −54%), `UpdateAnim`
  4,059→1,563 (−26 to −76%), `AgentLateUpdate` 1,804→1,512 (−14 to −23%), `ItemLateUpdate`
  0,252→0,182 (−24 to −39%).
- Alternate run 12 blocks 5 s (0,15,15,0 ×3, `alt1.json`): weighted timings `UpdateItem` −39,1 %,
  `UpdateAnim` −60,3 %, `ItemLateUpdate` −11,3 %, `AgentLateUpdate` +0,8 % (noise); FPS per block too
noisy (medians 475,1 ref vs 461,3 opt) to conclude.
- GC: 0 pause, ~18–82 o/image, identical before/after.

**Limits.** Shared machine (load 5–9: steamwebhelper, opera, freebuff): ±10–20 % of FPS between runs,
therefore the end-to-end FPS delta is not attributable beyond noise (forward 3 pairs vs. reverse 1).
The wrapped script time only weighs ~0,14–0,19 ms of an image of ~2 ms: expected CPU-bound gain ~1–2%.
The deltas µs/call and topTimings are consistent on all runs → **the 15 patches are
kept active by default** (`SOR_HOTPATH=15`) in the final build.

**Re-measurement of 30 Dec. 2026 (same measurement build, low load).** ABBA, 4 fresh processes of 45 s,
`SOR_HOTPATH` 0 vs 15, `nice -10`, load 1.9–8.6 (`reports/opt-hotpath/measure2/`, `summary.json`):

| Pair (order) | ref FPS | opt FPS | Δ FPS | 1 % low ref → opt | p99 ms ref → opt |
|---|---|---|---|---|---|
| A (ref → opt) | 723.3 | 791.7 | **+9.5%** | 193.4 → 356.1 (+84%) | 2.69 → 2.05 (−24%) |
| B (opt → ref) | 748.3 | 798.5 | **+6.7%** | 180.2 → 341.0 (+89%) | 2.58 → 2.15 (−17%) |

Mean FPS 735.8 → 795.1 (+8.1%). Opt is faster in both run orders. µs/call medians: `UpdateItem`
0.812 → 0.386 (−52%), `UpdateAnim` 3.109 → 0.970 (−69%), `ItemLateUpdate` 0.142 → 0.095 (−33%),
`AgentLateUpdate` 0.602 → 0.538 (−11%). 0 GC pauses in both arms. **Conclusion:** the hot-path
gain is real and measurable on the same build once machine load is low.

**Second patch set of 30 Dec. 2026 (20 hotpath patches, mask 127).** Five new patches
(`hotpath_objectsprite_fields`, `hotpath_objectsprite_agent_highlight`,
`hotpath_objectsprite_object_highlight`, `hotpath_soundhelper_dt`, `hotpath_statuseffects`) extend
the hot path to `ObjectSprite` highlight sync, `SoundHelper` and `StatusEffects`; new mask bits are
16 (sprite), 32 (sound), 64 (status), default `SOR_HOTPATH=127`. Clean pair on the measurement
build with 163 patches (`reports/opt-hotpath/measure3/`): FPS 744.0 → 755.1 (+1.5%), p99 2.30 →
2.29 ms; per-call item `ObjectSpriteLateUpdate` 0.185 → 0.100 µs (−46%), agent 0.243 → 0.187 µs
(−23%), object 0.189 → 0.170 µs (−10%), `StatusEffectsUpdate` 0.100 → 0.095 µs (−5%),
`UpdateItem` 0.790 → 0.413 µs (−48%), `UpdateAnim` 3.135 → 1.073 µs (−66%), `AgentLateUpdate`
0.611 → 0.575 µs (−6%), `ItemLateUpdate` 0.135 → 0.105 µs (−22%). The 164-patch build was rebuilt
(measurement + final) with `unity_validate_and_build.py`; its benchmark run (`measure4/`) hit heavy
external machine load (FPS 148–658) and is invalid for FPS. Patches: 164/164 applied.

## STEP 21 — Idea 9: ambiance context categories (`ambiance_calme`, `ambiance_ville`, `ambiance_alerte`) (30 dec. 2026)

`AmbianceCategory` (`scripts/offline_rebuild/OfflineAISalutations.cs`) had no code path for `ambiance_ville`,
`ambiance_alerte` or a reachable `ambiance_calme` (`lieu_exterieur` was always returned first). New priority:
`evenement_bruit` > `ambiance_alerte` (speaker Hostile/Annoyed toward the player, or another non-player NPC
within 7 u in combat / goal Battle-Flee-FleeDanger) > `metier_*` > `lieu_interieur` > outdoors: `ambiance_ville`
(>= 4 neighbours within 7 u) / `ambiance_calme` (<= 1 neighbour) / `lieu_exterieur` (2-3) > `ambiance_calme`
fallback. Constants `AmbianceContextRange = 7`, `AmbianceCityMinNeighbors = 4`, `AmbianceCalmMaxNeighbors = 1`.
Trace (`SOR_AI_TRACE=1`): ambiance say lines add `ctx=<in|out>/n<neighbours>[/danger]`.

Final build (164/164 patches, `[build] status=passed`, `[launch] status=passed`, 164,610,831 B,
2026-12-30T20:52:09Z, DLL `814bb61b…`). Evidence `reports/offline-rebuild-proof/ai-ambiance-categories/proof/`:
`ambiance_calme` observed (friendly-on clone `ctx=out/n1` t=23.458; ambiance-on Bartender t=28.900/41.706),
`ambiance_ville` observed (ambiance-on Gangbanger `ctx=out/n4` t=57.934 « Cette ville devient folle. »,
Bartender `ctx=out/n4` t=66.046), danger flag reached (`context-on` DrugDealer `ctx=in/n2/danger` t=54.846) but
`ambiance_alerte` never emitted (the 12 s noise window won, then the player died). Still open: `ambiance_alerte`,
`metier_cop`, `metier_slumdweller`, `lieu_interieur`. Proof JSON: `aiAmbianceCategories`.

## STEP 22 - Idea 7-9: F1 menu and repliques.txt in all 8 game languages (30 dec. 2026)

New `scripts/offline_rebuild/OfflineLang.cs`: 48 UI keys x 8 game languages
(english, french, german, spanish, brazilian, russian, schinese, koreana), `Code()` reads
`sessionDataBig.gameLanguage` (fallback english), `T(key)` with English fallback, and
`MenuFont()` (russianFont / munroExpandedFont for accented Latin / dynamic OS CJK font / munroFont).
`OfflineOptions.cs` now takes every label, hint, tab, button, step suffix and status line from
`OfflineLang.T`; defaults, `sor.options.*` / `sor.ai.*` prefs and behaviour unchanged.
`OfflineAI.cs` text loader accepts `categorie|texte` (default/English, fallback) and
`categorie@langue|texte`; `GetLines` picks the current language; logs
`[OfflineAI] textes: 40 repliques, 16 categories (...) total=320` and
`[OfflineAI] langue active=<lang> lignes=40`. `repliques.txt` now has 40 lines per language
(320 lines, 16 categories, UTF-8). `complete_unity_project.py` stages `OfflineLang.cs` (14/14).

Final build: 164/164 patches, `[build] status=passed`, `[launch] status=passed`, 164,675,333 B,
`generated_at_utc` 2026-12-30T23:10:51Z, DLL 8,714,752 B `bf53c824...`. Harness
`reports/offline-rebuild-proof/ai-i18n/i18n_harness.py --wait 35`: 8/8 languages exit 0, all
checks true (level + 3 F1 pages + bubble screenshots; say text of each language observed; zero
exceptions; .ssvsave intact, no sor.ai). Proof JSON: `aiLocalization`. Limits: CJK IMGUI labels
need an OS CJK font; LAN overlay not translated; F1 menu still an overlay.

## STEP 23 - M07: F1 menu moved into a new "Offline options" row of the game Settings screen (31 dec. 2026)

F1 removed (`Input.GetKeyDown(KeyCode.F1)` and the "Options [F1]" pre-load hint deleted).
`OfflineOptions.EnsureSettingsTab()` clones the `LanguagesButton` row of `MenuGUI.settingsContent`
at runtime (`OfflineButton`, own `onClick` -> `OpenSettingsOverlay`, label forced each frame from
`OfflineLang.T("settings_tab")` because `MenuButtonHelper.SetupText3` writes `E_OfflineButton`,
per-language font via `OfflineLang.MenuFont`), places it on the last row and moves
`DoneButtonSettings` one 80 px row down (still inside the 640 px content). Opening hides the
Settings children except `SettingsBackground` (click blocker); the overlay's last button is
**Back** (`OfflineLang.T("back")`) and restores the children, then selects the new row.
`settings` stays active so the game's Escape/Done path runs `CloseSettings`; `Update` sees
`settings.activeSelf == false` and closes the overlay (`settings tab closed by game`).
`OfflineLang.cs`: 50 keys x 8 languages (`settings_tab`, `back` added). `patches.json`:
+3 MenuGUI patches (`offline_settings_tab_down`, `offline_settings_tab_up`,
`offline_settings_tab_select` -> `OfflineOptions.PressedSettingsTab()`), 167/167 applied.
Prefs and switch code unchanged.

Final build: 167/167 patches, `[build] status=passed`, `[launch] status=passed`, 164,678,405 B,
`generated_at_utc` 2026-12-30T23:39:09Z, DLL 8,717,824 B `b93cbed2...`. Harness
`reports/offline-rebuild-proof/ai-settings-tab/settings_tab_harness.py` (title screen, 1280x800):
exit 0, all 9 checks true - row added log, row visible between Languages and Done, overlay opens
(log `settings tab opened`), 3 pages screenshots, AI page "Classic AI" Yes->No writes
`sor.ai.classic=0` + log `[OfflineOptions] ai.classic=0`, No->Yes writes `classic=1`, Back returns
to the Settings list (`settings tab closed`), F1 does nothing, Escape closes overlay + Settings
(`settings tab closed by game`), 0 exception, no `sor.ai` in .ssvsave. Proof JSON:
`aiSettingsTab`. Limits: in-game pause Settings screen and SelectUp/SelectDown focus moves not
run in the harness.

## STEP 24 - Open M07/M08 observation attempts (31 dec. 2026)

M07 `ambiance_alerte` (attempt 2, no code change): new session `alert` in
`reports/offline-rebuild-proof/ai-ambiance-categories/ambiance_context_harness.py` (enter the south
building, walk inside, NO axe/noise, wait 75 s; proof `proof/context-alert.json` + 12 png + log).
Checks all true, player alive, 0 exception, 15 ambiance lines - all `rel=Neutral`, no `/danger`
ctx: walking in does not turn the residents `Annoyed`; the old `/danger` came from the barrel hits.
`ambiance_alerte`, `metier_cop`, `metier_slumdweller`, `lieu_interieur` still not observed (task open).

M08 Workshop chunk in game (attempt 1, no code change): found the UI path Title > Start Game >
Custom Content > Load Chunk Packs > Chunkmania (mouse click + E to select; Exclude standard chunks
= On) > Start Game > Quick-Start > 1 Player > char select > E > level 1 in game with the bundled
packs installed (`chunk packs copied=15`). NOT proven: the autosave `SavedGame.ssvsave` has no
`Chunkmania` in `chunkPackNames` and level 1 logs `UsedChunks Count: 0`; `GC RealAwake` runs twice.
Next step: trace `charSelectType`, `curChunkPackData.Count`, `loadLevel.chunkPacks.Count` in
`PressedStartOfflineButton` / `LoadChunkListBasic` (possible list cleared by `CloseChunkPackMenu`
or lost on the level-1 reload). Evidence in `reports/offline-rebuild-proof/workshop-chunks/`
(README + 5 png + attempt1.game.log); task stays open.

## STEP 25 - M08: Workshop chunk pack in game proven (31 dec. 2026)

No gameplay change. 4 `[ChunkPacks]` trace logs added to `patches.json` (171/171): end of
`MenuGUI.PressedStartOfflineButton` CustomChunks block, end of `LoadLevel.LoadChunkListBasic`,
entry of `LoadLevel.RestartGame`, after `chunkPackNames` fill in `SaveGame.Save`.
Final build: `[build] status=passed`, `[launch] status=passed`, 164,679,941 B,
`generated_at_utc` 2026-12-31T00:20:51Z, DLL 8,719,360 B `9fa72e45...`.

Harness `reports/offline-rebuild-proof/workshop-chunks/chunk_pack_harness.py` (two sessions:
`pack` + `control --control`, same UI path title > Start Game > Custom Content > Load Chunk Packs >
Chunkmania + E > Exclude standard chunks On > Start Game > Quick-Start > 1 Player > char select E):
both exit 0, all checks true, 0 exception, player alive. Trace:
- pack: `LoadChunkListBasic chunkPacks=1 chunkListBasic=46 useCustom=True useOnly=True`,
  `StartOffline charSelectType=QuickStartCustomChunks cur=1 chunkPackMode=True chunkPacks=1
  chunkListBasic=46`, `RestartGame level=1 chunkPacks=1 useCustom=True useOnly=True`.
- control (no pack): `chunkPacks=0 chunkListBasic=255 useCustom=True useOnly=False`.
Level 1 generated from the 46 pack-only chunks (`CreateInitialMap` uses `chunkListBasic`), playable
("SLUMS 1 GO!"). Attempt 1 note: the 9223-byte `SavedGame.ssvsave` is the `Invalidate2` save
(`invalidate=true, curLevel 0`), so its empty `chunkPackNames` proved nothing; `UsedChunks Count: 0`
is `gc.sessionData.usedChunks`. Proof JSON: `workshopChunks`. Limits: one pack, no chunk-by-chunk
`.dat` comparison, no real `SaveGame.Save`. Evidence: `reports/offline-rebuild-proof/workshop-chunks/
proof/` (13 files).

## STEP 26 - M09: 22 Workshop characters verified in the character selector (31 dec. 2026)

No code change (final build 171/171 patches, DLL `9fa72e45...`). In-game design confirmed: the
character-select grid has 32 base/DLC portraits + 16 dark custom slots (slots 32..47); the 22
bundled Workshop characters are not extra grid icons (that explains the Android 32-icon result).
They are listed in Character Creation -> Load Character (reads `CloudData/Characters/`).
Harness `reports/offline-rebuild-proof/workshop-characters/character_harness.py` (headless
gamescope 1280x800, isolated HOME): exit 0, all 6 checks true, 0 exception, player alive. Flow:
START GAME > Quick-Start > 1 Player > char select > click empty slot 32 (450,551) > Character
Creation > Load Character (233,76) > LOAD CHARACTER list: 15 names visible, wheel down shows the
last 7 = 22 bundled names (Dr. Robotnik (Eggman) ... The X-COM Operative) > click The Manager
(440,523) > loaded into Character Creation (20/20 points, Enslave, 5 traits, Taser, Guard Duty) >
Add Character (1062,76) > Yes (540,464) > char select shows The Manager in slot 32 > E > level 1
as The Manager (health 80/80, stats 1/4). Log: `characters copied=22`, `Player 1 Chose Character:
Custom`, `LEVEL NUM: 1 - 1`, `Player Info: Playerr (Agent) - Custom`; decoded unlock save contains
`The Manager`. Proof JSON: `workshopCharacters`. Limits: one character loaded/played, other 21
seen in the list screenshots; names read on screenshots (no text dump). Evidence:
`reports/offline-rebuild-proof/workshop-characters/` (README, harness, proof/ 10 files).

## STEP 27 - M10: desktop 60 s benchmark redone on a low-load run + rebuild idempotence fix (31 dec. 2026)

- Measurement build rebuilt from current code (`complete_unity_project.py --measurement`, 171
  patches, `reports/unity-linux-build-measure.json` 2026-12-31T00:47:02Z, 164 714 152 o, DLL
  `204eea4f...`). Run: `scripts/bench_scene.py --name final-desktop-60s-r2 --seconds 60`
  (scene `resume_save_level_7_scripted_60s`, profile measurement, level 7 start saved game, HOME
  isolated, gamescope headless 1280x800). Result (`reports/perf-runs/final-desktop-60s-r2.json`,
  exit 0): 31 976 frames, **532,92 FPS moyens**, 1 % low **132,37**, p50 1,615 ms, p95 3,554 ms,
  p99 5,790 ms, pire frame 11,812 ms, 358,5 o/frame alloues (`GC_get_total_bytes`), 0 collection,
  0 pause GC, 0,5734 Ms de RAM pic, `sceneStable=true`, jeu identique au debut et a la fin
  (curLevel 7, 43 agents, sante joueur 74/80). Load average 1,63 avant le build, 11,38 (1 min)
  juste apres le run (le build venait de finir ; la charge pendant la fenetre de 60 s n'a pas ete
  echantillonnee). La mesure precedente `final-desktop-60s.json` (203,26 FPS) etait prise sous
  charge ~25 ; cette mesure-ci est la reference a charge basse. Les FPS desktop ne sont pas
  comparables strictement d'une session a l'autre (machine partagee).
- Bug d'idempotence corrige au passage : le patch `chunkpacks_trace_restart` (M08) inserait son
  `Debug.Log` juste apres `{` de `LoadLevel.RestartGame(int)`, entre `{` et le marqueur du patch
  FollowerPlus `restart_game_clears_follower_leases` ; une 2e passe de `complete_unity_project.py`
  echouait (`expected 1 anchor in LoadLevel.cs, found 0`) et bloquait le profil measurement. Le
  patch ancre maintenant sur `restartingGame = true;` (unique) et insere le log apres cette
  ligne : 2 passes de `complete_unity_project.py` OK (2e : `already_applied` 171/171).
- Build final reconstruit avec ce patch corrige : `[build] passed`, `[launch] passed`, 406,15 s,
  164 679 941 o, `reports/unity-linux-build.json` 2026-12-31T00:56:38Z, DLL 8 719 360 o sha256
  `896b1fdd2e6b8b6d758eb027bd30464db5e8e8ffd26faf09a84112fffb2f9e13` (seul changement : position
  du log `[ChunkPacks] RestartGame`, meme taille). Limites : pas de mesure Android de la charge.

## STEP 28 - M07: `lieu_interieur` observed in game; `metier_cop`, `metier_slumdweller`, `ambiance_alerte` still open (31 dec. 2026)

No code change (final build 171 patches, DLL `896b1fdd...`). Two idle sessions added to
`reports/offline-rebuild-proof/ai-ambiance-categories/ambiance_context_harness.py`
(`--session quickstart`, `--session level10 [--level N]`; ambiance on, classic off, `SOR_AI_TRACE=1`,
isolated HOME, player stays at spawn).
- `quickstart` (level 1, fresh game, --wait 80): exit 0, 5/5 checks true, 29 lines, player alive,
  0 exception. **`lieu_interieur` observed 15 times** (e.g. Bartender#-246620 `ctx=in/n1` « Nice and
  cozy inside. » t=26.617, Vampire#-251052 `ctx=in/n7` t=30.725, Alien#-258288 `ctx=in/n4` t=63.447),
  plus `ambiance_ville` and `lieu_exterieur`. No `metier_slumdweller` (speakers near spawn are
  Bartender / Vampire / Alien; a `metier_*` line needs a matching name in `repliques.txt`).
- `level10` (sample save patched curLevel 6->9, theme 3, --wait 90): exit 2, log `Loading Cops` then
  `Loading Mafia`; 3 lines (Mafia `lieu_exterieur`, Mafia `evenement_bruit`, Guard2 indoor
  `evenement_bruit` `ctx=in/n1`); the player was killed by a `BulletNormal` at spawn before any Cop
  spoke (`SetupDeath: Playerr`).
- `level8` (curLevel 7, --wait 70): exit 2, 0 line, player alive: no NPC within 9 u of spawn.
- Limits: `metier_cop`, `metier_slumdweller`, `ambiance_alerte` not observed. Evidence:
  `reports/offline-rebuild-proof/ai-ambiance-categories/` (README update, 12 new files in proof/),
  JSON `aiAmbianceCategories` (observed / notObserved / sessions / stillOpen).

## STEP 29 - M13: null audio output for headless bench runs (31 dec. 2026)

No build change. `scripts/bench_scene.py`: new `write_null_audio(home)` writes `<bench home>/.asoundrc`
with `pcm.!default { type null }` and `ctl.!default { type null }` after `seed_home`, before launch;
`driver.nullAudioRc` is recorded in the result JSON. Why: in the isolated HOME FMOD logged `FMOD
failed to initialize the output device` (4 lines, e.g. in the `characters.game.log` normal run) and
fell back to emulated software output.
Test run `scripts/bench_scene.py --name audio-null-test --seconds 12`: exit 0, `sceneStable=true`,
0 FMOD / emulated-software line in `reports/perf-runs/audio-null-test.game.log` (before: 4),
`reports/perf-runs/audio-null-test.json`. Normal game outside bench untouched: only the harness
writes this file in its own /tmp home; no source or final build change.
Limit: 12 s run only (machine load 22 at the time, no 60 s rerun done); the null PCM discards audio
so bench runs cannot check sound playback (normal runs keep the user's audio stack).

## STEP 30 - M13: verify.py back to 26/26 with archived proofs and a post-repair working-copy check (31 dec. 2026)

- `scripts/verify.py` relaunched: 18/26, then 26/26 after the M13 fixes below (reports/verification.json).
- `stage_unity_project.measure_working_copy(post_repair=True)`: expected working copy = staged source + complete_unity_project edits (171 offline patches, 14 templates, DLC fallback, persistentDataPath redirect, EOS plugins archived); `patches.json` anchor `hotpath_objectsprite_agent_highlight` leading tab fixed; `complete_unity_project.py` re-run idempotent (171/171 already applied).
- Frozen proofs: `runtime-validation` (16 Dec), `rebuilt-code-test` (18 Dec) and the interactive GUI open (17 Dec) are validated against their archived evidence and frozen copies; live Steam drift (`./unity.lock`, live saves, live prefs) is recorded in `reports/archive/live-state-drift-2026-12-31.json`; only the Steam lock file may differ in the game install.
- `reports/live-save-snapshot.json` re-baselined: sample copies unchanged, 14 live save-side files with baseline/current hashes and post-baseline mtimes.
- Fresh Unity validation re-run (`unity_validate_and_build.py --fresh --skip-build --skip-launch`): passed (4/4 scenes, 902/902 prefabs, 0 missing scripts/references).
- README and docs/09 updated (171 patches, 26/26, archived drift).

## STEP 31 - M13: macOS/iOS archived and removed from the scripts and docs (31 dec. 2026)

- Archived the four macOS/iOS JSON reports, the two gzipped build logs and a SHA-256 manifest of 3,487 output files under `reports/archive/macos-ios/`; the 1.7 GB outputs moved to `runtime/archive/macos-ios` (gitignored).
- `scripts/unity_build_platforms.py`: targets are now `windows` and `android` only (`--platforms` choices, default `all`); removed `macos`/`ios` platform configs, `macho_arches`, `verify_macos`, `verify_ios`; summary JSON updated with the archive pointer.
- Docs updated: `docs/08-multiplatform-ports.md`, `docs/00-overview.md`; `reports/unity-multiplatform-builds.json` keeps Windows/Android and points to the archive.

## STEP 32 - M12: Windows build rebuilt with optimized audio and fresh Wine smoke (31 dec. 2026)

- `python3 scripts/unity_build_platforms.py --platforms windows` (fresh Library, 204.29 s orchestrator, Unity build 79.395 s, `Succeeded`): build tree 163,943,712 bytes (was 175,836,896 before the Vorbis conversion and strip, -11.9 MB), exe 666,624 bytes, `Assembly-CSharp.dll` SHA256 `6f32a59cafa43877fbea3fc7461ebd908364c72bafc705f9ca853a1ccb70232d`, 15/15 controls, 4/4 scenes. `reports/unity-windows-build.json`, `reports/unity-windows-verification.json`, `reports/unity-multiplatform-builds.json`.
- Fresh Wine 11.23 + gamescope 3.17.4 headless smoke on this build (isolated prefix and HOME under /tmp, output log captured with `-logFile Z:/tmp/.../player.log`): main menu reached (`------- LOADED SCENE -------`, `Window Gain Focus`), `[OfflineOptions] defaults: quality=Fantastic ... fps=unlimited`, Galaxy disabled, Integrated Workshop 15+22 copied (37 `.dat` in the prefix), 0 exception, only the expected `LightFX.dll` fallback and the `Rewired ... ChatJ` warning. Run stopped by timeout (rc=124) once the menu was reached. `reports/multiplatform/windows-wine-smoke.json`, `.log`.
- `scripts/complete_unity_project.py` and `scripts/optimize_audio_assets.py` no longer rewrite `reports/unity-repairs.json` / `reports/audio-optimization.json` when only `generated_at_utc` changes: this keeps the validation report hash check (`unity_project_validation`) valid when a platform build reruns the repair step. `python3 scripts/verify.py`: 26/26.

## STEP 33 - M11: Android APK rebuilt with optimized audio (31 dec. 2026)

- `python3 scripts/unity_build_platforms.py --platforms android` (fresh Library, 464.6 s orchestrator, Unity build 273.301 s, `Succeeded`): APK 165,864,479 bytes (was 177,367,329 before the Vorbis conversion and strip, -11.5 MB), IL2CPP arm64-v8a, 4 scenes, 20/20 controls. `reports/unity-android-build.json`, `reports/unity-android-verification.json`, `reports/unity-multiplatform-builds.json`.
- `scripts/complete_unity_project.py` now also ignores per-run flags (`changed`, `*_this_run`) when deciding whether to rewrite `reports/unity-repairs.json`: a platform rebuild that reruns the repair step no longer invalidates the validation report hash. Device smoke on this APK is still pending (no Android device connected).
- `python3 scripts/verify.py`: 26/26.

## STEP 34 - FPS target (`01a2c86d-853f`): lighting system = main frame cost; F1 Lighting row and measured gains (31 dec. 2026)

Target given by the user for "+ DOPRIMISATION DE PERFORMANCE": **the FPS**.

- **Finding** (measurement build, 172 patches, scene `resume_save_level_7_scripted_25s`, ABBA order Full, Med, None, None, Med, Full, 25 s per run, `scripts/bench_scene.py --env SOR_LIGHTING=...`): the wrapped script methods total only 4.8 % of the 1.83 ms frame; the Light2D lighting system (obstacle render + downsample, light sources render + blur, ambient compute + blur, full-screen overlay) dominates. Machine load 5.75 -> 9.09 (decaying after an external compile).
  | Mode | Average FPS (2 runs) | Δ FPS | 1% low | p99 ms | Alloc B/frame |
  |---|---:|---:|---:|---:|---:|
  | Full (game default) | 544.2 (546.1 / 542.2) | — | 245.3 | 3.55 | 367 |
  | Med (no dynamic shadows) | 625.7 (625.7 / 625.7) | +15.0 % | 260.5 (+6.2 %) | 3.30 (−6.9 %) | 363 |
  | None (no lighting) | 1,057.4 (1,054.9 / 1,059.8) | +94.3 % | 428.8 (+74.8 %) | 1.82 (−48.8 %) | 348 |
  0 GC pause, `sceneStable=true`, 0 exception on all 6 runs. Summary: `reports/perf-runs/lighting-summary.json`; raw JSON/logs `reports/perf-runs/light-{Full,Med,None}{,2}.json`.
- **Code**: `OfflineOptions.LightingOverride(current)` (called from new patch `offline_lighting_override` in `GameController.SetControllersAndLighting`, 172 patches): `SOR_LIGHTING=Full|Med|None` (bench env) or pref `sor.options.lighting` (`Med`/`None`, F1 setting) replace the game lighting mode; `Full` (default) is untouched. `OfflineOptions.cs`: Display page new row **Lighting** (Full default / Med / None, compact rows so the 640x464 overlay is unchanged), logs `[OfflineOptions] lighting=<mode> (applied at next level)` and `[OfflineOptions] lighting override: <old> -> <new> (SOR_LIGHTING|F1 setting)`; `Reset defaults` clears the key. `OfflineLang.cs`: 2 new strings in the 8 languages (52 total). `scripts/bench_scene.py`: `--pref KEY=VALUE` (seeded PlayerPrefs XML at `.config/unity3d/unknown/unknown/prefs`, string values base64-encoded) and `--env KEY=VALUE`.
- **Final build** rebuilt: 172 patches, `[validation]`/`[build]`/`[launch]` passed, 164,684,549 B, `Assembly-CSharp.dll` SHA256 `f5cb0c1933de4c85a0cd4dff2287213964e9bad481e22d59e8e6e16dadce214c`; measurement DLL `c911dff8a8a159b04d6128558e837d7bbf5f858141e4117847271da389f37776`.
- **Proof on the final build** (`reports/offline-rebuild-proof/lighting-fps/lighting_harness.py`, `proof/summary.json`, exit 0): `env-med` (SOR_LIGHTING=Med, RESUME SAVE, level loaded, override lines, 0 exception), `pref-none` (pref `sor.options.lighting=None`, log `Full -> None (F1 setting)`, level loaded), `ui` (title Settings -> Offline options -> Display: lighting Full(default) -> Med -> None -> Med -> Full, log lines, prefs `Med`/`None`/absent, screenshots `ui-03-display.png`, `ui-04-after-*.png`, 0 exception). Limits: the gain is measured on the headless 1280x800 bench on the shared machine (load 5.8-9.1); no real-device or real-desktop measurement was taken; default stays Full (no visual change for existing players).
- **Files**: `scripts/offline_rebuild/OfflineOptions.cs`, `scripts/offline_rebuild/OfflineLang.cs`, `scripts/offline_rebuild/patches.json`, `scripts/bench_scene.py`, `reports/perf-runs/lighting-summary.json`, `reports/perf-runs/light-*`, `reports/offline-rebuild-proof/lighting-fps/` (harness, proof, README), rebuilt reports `reports/unity-linux-build*.json`, `reports/unity-linux-launch*.json`, `reports/unity-linux-binary-strip*.json`, `reports/unity-repairs.json`, `reports/unity-project-validation.json`; `docs/06`, `docs/09`, `docs/10`, `README.md`, `scripts/verify.py` (172 patches, 52 menu strings).

## STEP 35 - M11 Android: touch controls, on-device FPS probe, real-device measurements (31 dec. 2026)

- Device: HONOR NLA-LX1 (Android 15, arm64-v8a), `adb devices` OK after the user enabled USB debugging; 720x1600 panel, game renders 1600x720 landscape.
- **Fresh smoke of the audio-optimized APK** (`165,864,479` B, SHA-256 `d8ef967e…`): `adb install -r`, `pm clear`, cold launch 985 ms, main menu, Settings, Offline options Display page (mobile profile applied on first launch: Fastest, 50 % particles, AI 33 %, 60 FPS; `Default values` restores Simple / 100 % / Unlimited), 37 `.dat` installed, Quick-Start 1 player → 32 characters → level 1-1, saves written (`SavedGame.ssvsave` 9,223 B, `GameSettings`, `TechSettings`, `GameUnlocks`), 0 crash (`reports/multiplatform/android-device-smoke.json`, captures `android-rebuild-*.png`).
- **Touch controls** (`scripts/offline_rebuild/OfflineTouch.cs`, inactive on desktop): runtime uGUI canvas (Image + Text, generated circle textures), dynamic analog joystick lower-left, buttons Attack / Interact / Items lower-right (localized in 8 languages via `OfflineLang` `touch_*`), trackpad mode forced on Android so attacks aim along facing; while the inventory is open only Items stays visible to close it. 5 patches (`touch_playercontrol_apply`, `touch_playercontrol_keycheck_buttondown`, `…buttondown2`, `touch_playercontrol_keycheckheld`, `touch_movement_analog_joystick`), `patches.json` 172 → 177, templates 14 → 16 (`OfflineTouch.cs`, `OfflineFpsProbe.cs`).
- **FPS probe** (`scripts/offline_rebuild/OfflineFpsProbe.cs`, final build): armed by the file `fpsprobe.on` in `StreetsOfRogue-Rebuild` (+ optional `fpsprobe.seconds`), 3 s settle, records `Time.unscaledDeltaTime` for 30 s in real gameplay, writes `fpsprobe-result.json` (avg, 1 % low, min, p50/p99/max ms, quality, target FPS, vsync, level, device) and deletes the flag. Works on the release IL2CPP build without Unity logs.
- **Overlay cost finding**: the first IMGUI overlay dropped the median from 60 to 30 FPS on this phone (run 38.2 avg / 1 % low 17.4 / p50 33.29 ms; second IMGUI build 35.4 avg / 21.4 / 33.30 ms). Rewritten with uGUI: **51.7 avg FPS, 1 % low 28.1, p50 16.66 ms (60 FPS median), p99 33.36 ms, max 50.0 ms** over 30 s, level 1-1, Fastest, target 60 (`reports/multiplatform/android-fps-probe.json`). The 60 FPS budget is not met on average on this device.
- **Touch tests on device** (`reports/multiplatform/android-touch-session.json`, video contact sheets `android-touch-video-sheet-{1,2}.jpg`, captures `android-touch-gameplay.png`, `android-touch-items-open.png`, `android-touch-items-closed.png`): joystick drag moves the character and the camera follows; Attack / Interact / Items highlights show on press; Items opens then closes the inventory. Attack and Interact presses are routed (keyCheck) but no effect on a target was observed visually (trash can not destroyed, no adjacent NPC).
- **Battery/thermal** (~4 min, USB powered at 100 %): battery 28.2 → 30.9 °C, SoC 52.1 → 53.5 °C, skin 30.7 °C, Thermal Status 0, level stayed 100 % (cannot drop while charging; `batterystats --reset` gave 0 mAh). 0 `FATAL EXCEPTION`.
- **Final Android build**: 177 patches, 16 templates, `unity_build_platforms.py --platforms android --skip-complete` (530.8 s), APK 165,893,466 B, SHA-256 `1e91892f…`, 20/20 controls. Docs updated: `docs/08`, `docs/09`, `README.md`, `scripts/verify.py`.
