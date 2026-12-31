# Hot-Path Optimization

This document describes the in-game hot-path optimization work: profiling, a runtime toggle, 20 patches,
a standalone benchmark harness and the A/B measurements. Journal entry: [`../OPTIM_LOG.md`](../OPTIM_LOG.md)
(STEP 20). Raw numbers: `reports/opt-hotpath/`.

## 1. Profiling

The measurement probe (`scripts/offline_rebuild/measurement/OfflinePerf.cs`) wraps the four hottest
script entry points and reports per-call timings and topTimings over 60-second runs:

- `Item.UpdateItem` — top cost, ~702 ms over a 60 s run.
- `Item.ItemLateUpdate`, `Agent.AgentLateUpdate`, `AgentHitbox.UpdateAnim`.

The wrapped script time is ≈0.14–0.19 ms of a ~2 ms frame, so the expected CPU-bound gain is ~1–2%;
the point of the work was to reduce per-call cost and frame-time tail, not to chase headline FPS.

## 2. Runtime toggle

`scripts/offline_rebuild/OfflineOptions.cs` exposes `HotPathMask` (mutable) and `SetHotPathMask`:

| Bit | Patched path |
|---|---|
| 1 | `Item.UpdateItem` |
| 2 | `ItemLateUpdate.ItemLateUpdate` |
| 4 | `LateUpdateAgents.AgentLateUpdate` |
| 8 | `UpdateAgents.UpdateAnim` |
| 16 | `ObjectSprite.SetAgentHighlight` / `SetObjectHighlight` (highlight sync) |
| 32 | `SoundHelper.UpdateSoundHelper` (cached `Time.deltaTime`) |
| 64 | `StatusEffects.StatusEffectsUpdate` (cached `Time.deltaTime`) |

Default mask is 127 (all active); `SOR_HOTPATH=0` disables everything — this is the reference arm of the
benchmark. Masks 0–15 keep the original 15-patch set.

## 3. Patches

20 `hotpath_*` patches in `scripts/offline_rebuild/patches.json`:

- 10 `hotpath_item_*` — cached transform/rotation/layer/image-position reads inside `Item.UpdateItem`.
- `hotpath_agent_late_*` — cached `localScale`, single `onCamera` reads in `AgentLateUpdate`.
- `hotpath_agent_hitbox_anim_*` — `HotAnimSetBool/Float/Int/Speed` helpers that only write when the value
  changes; the cache is reset in `RevertAllVars` so state changes still propagate.
- 3 `hotpath_objectsprite_*` — per-frame sprite scale cache, redundant `Renderer`/layer/material write
  guards in `SetAgentHighlight`, and change-guarded highlight transform sync in `SetObjectHighlight`.
- `hotpath_soundhelper_dt` — one `Time.deltaTime` read per `UpdateSoundHelper` call.
- `hotpath_statuseffects` — one `Time.deltaTime` read per `StatusEffectsUpdate` call.

Three older Item patches (`item_update_shadow_cache_fields`, `item_update_item_image_rotation_guard`,
`item_update_sprite_and_shadow_guards`) rewrote the same `new` expression as the hot-path patches; they
were fixed with `"allow_partial_new": true` so all apply (164/164).

## 4. Benchmark harness

`scripts/bench_scene.py` is standalone (no `/tmp` helpers):

- gamescope headless 1280×800, isolated `HOME` (from `samples/saves`), scripted WASD + mouse inputs,
  level 7 save, probe parsing.
- A/B protocol: `--hotpath 0|15` pairs of 60-second runs, plus an alternating run
  (`--alt-seconds 5 --alt-sequence 0,15,15,0`) that switches arms in-process via `OfflinePerf`.
- The alternating run **needs the reflection cache reset (`HotAnimResetCache`) on arm switch** — without
  it the opt arm silently degrades to ref behaviour.
- Constraints found: a second concurrent gamescope instance fails ("Primary child shut down"), and
  4-core CPU isolation is too slow to be usable — both were abandoned.

## 5. Measurements

Source: `reports/opt-hotpath/summary.json` (generated 2026-12-29T11:24:09Z). Measurement build DLL
SHA256 `13fc00ee…`; final build DLL SHA256 `13188de1…`, 164,604,641 bytes, probe symbols absent,
launch and strip checks passed.

Medians over the 4 forward 60 s pairs:

| Metric | ref (`SOR_HOTPATH=0`) | opt (=15) | Δ |
|---|---|---|---|
| Average FPS | 464.9 | 505.8 | +8.8% |
| 1% low FPS | 162.5 | 231.2 | +42.3% |
| p99 frame time | 5.01 ms | 3.66 ms | −27.1% |

Forward pairs: +16.8%, +11.4%, +23.0% FPS; the reversed-order pair shows −1.8%, so the end-to-end FPS
delta is **not attributable beyond machine noise** (shared machine, load average 5–9, ±10–20% FPS
run-to-run).

Per-call medians (µs/call, deltas per pair):

| Call | ref | opt | Δ |
|---|---|---|---|
| `UpdateItem` | 1.337 | 0.664 | −52% (−43…−54%) |
| `UpdateAnim` | 4.059 | 1.563 | −61% (−26…−76%) |
| `AgentLateUpdate` | 1.804 | 1.512 | −14…−23% |
| `ItemLateUpdate` | 0.252 | 0.182 | −24…−39% |

The alternating run (12 blocks of 5 s, sequence 0,15,15,0 ×3, `reports/opt-hotpath/alt1.json`) confirms
the timing deltas (`UpdateItem` −39.1%, `UpdateAnim` −60.3%, `ItemLateUpdate` −11.3%,
`AgentLateUpdate` +0.8% ≈ noise) but its per-block FPS is too noisy to conclude (medians 475.1 ref vs
461.3 opt). GC: 0 pauses, ~18–82 bytes/frame, identical in both arms.

### Same-build re-measurement (2026-12-30, low machine load)

A second ABBA pass on the same measurement build (DLL `13fc00ee…`, 159 patches, `SOR_HOTPATH`
0 vs 15, 45 s per fresh process, `nice -10`, machine load 1.9–8.6 instead of 5–9) removes the
shared-machine noise from the earlier session. Raw runs and summary:
`reports/opt-hotpath/measure2/` (`m2a-ref`, `m2a-opt`, `m2b-opt`, `m2b-ref`, `summary.json`).

| Pair (order) | ref FPS | opt FPS | Δ FPS | 1% low ref → opt | p99 ms ref → opt |
|---|---|---|---|---|---|
| A (ref → opt) | 723.3 | 791.7 | **+9.5%** | 193.4 → 356.1 (+84%) | 2.69 → 2.05 (−24%) |
| B (opt → ref) | 748.3 | 798.5 | **+6.7%** | 180.2 → 341.0 (+89%) | 2.58 → 2.15 (−17%) |

Mean FPS: 735.8 ref vs 795.1 opt (+8.1%). Both pairs show opt faster regardless of run order.
Per-call medians in the same runs: `UpdateItem` 0.812 → 0.386 µs (−52%), `UpdateAnim`
3.109 → 0.970 µs (−69%), `ItemLateUpdate` 0.142 → 0.095 µs (−33%), `AgentLateUpdate`
0.602 → 0.538 µs (−11%). 0 GC pauses in both arms.

## 6. Decision

Per-call and timing deltas are consistent across all runs. The 2026-12-29 pass at high machine load was
dominated by noise; the 2026-12-30 low-load ABBA pass at the same build confirms a real end-to-end gain
(+8.1% mean FPS, +84–89% 1% low, −17–24% p99).

### Second patch set (30 Dec. 2026, 20 patches)

Five more patches extend the hot path to the next most expensive wrapped calls (`ObjectSprite` highlight sync,
`SoundHelper`, `StatusEffects`). Clean pair on the new measurement build (DLL with 163 patches, 30 s runs,
`SOR_HOTPATH` 0 vs 127): FPS 744.0 → 755.1 (+1.5%), p99 2.30 → 2.29 ms. Per-call: item
`ObjectSpriteLateUpdate` 0.185 → 0.100 µs (−46%), agent `ObjectSpriteLateUpdate` 0.243 → 0.187 µs (−23%),
object `ObjectSpriteLateUpdate` 0.189 → 0.170 µs (−10%), `StatusEffectsUpdate` 0.100 → 0.095 µs (−5%),
`UpdateItem` 0.790 → 0.413 µs (−48%), `UpdateAnim` 3.135 → 1.073 µs (−66%), `AgentLateUpdate` 0.611 →
0.575 µs (−6%), `ItemLateUpdate` 0.135 → 0.105 µs (−22%). The later run on the 164-patch build hit heavy
external machine load (FPS 148–658, invalid for FPS); raw files are in `reports/opt-hotpath/measure3/` and
`measure4/`. A second 45 s run (`reports/opt-hotpath/measure5/`) was also noisy (load 4–10; FPS pair
658.3 → 655.8, reverse pair invalid) and confirms no FPS conclusion, only the stable per-call deltas
(`UpdateItem` −49%, `UpdateAnim` −64%, `StatusEffectsUpdate` −22%, `ItemLateUpdate` −22%).
**All 20 patches are kept active by default** (`SOR_HOTPATH=127`, also the default when
`SOR_HOTPATH` is unset) in the final build.

![Level 7 gameplay during the final run](../reports/perf-runs/opt-2026-12-28-final-level7.png)
![Display options page](../reports/perf-runs/opt-2026-12-28-final-options-display.png)
![GC allocation diagnostics and fix](../reports/perf-runs/fix-alloc-1.png)

The third screenshot shows the allocation-diagnostic run that led to the GC fixes; the benchmark
sessions recorded 0 GC pauses and ~18–82 bytes allocated per frame in both arms.

## Desktop 60 s run on the current code (31 Dec. 2026)

`reports/perf-runs/final-desktop-60s-r2.json` (harness `scripts/bench_scene.py --seconds 60`,
scene `resume_save_level_7_scripted_60s`, measurement build of the 171-patch code, 60.002 s):

| Metric | Value |
|---|---:|
| Frames | 31,976 |
| Average FPS | 532.92 |
| 1% low FPS | 132.37 |
| Frame p50 / p95 / p99 | 1.615 / 3.554 / 5.790 ms |
| Worst frame | 11.812 ms |
| Allocated bytes / frame | 358.5 |
| GC collections / pauses | 0 / 0 |
| RAM RSS peak | 1,505,656 KB |
| Scene stable | true |

The earlier run `final-desktop-60s.json` (203.26 FPS average, 71.52 1% low) was taken under an
external machine load of about 25 and is not comparable. The load average was 1.63 before this
build and 11.38 just after the run; it was not sampled inside the 60 s window. Desktop FPS on
this shared machine still vary between sessions.

The final build was rebuilt with the idempotence fix of the `chunkpacks_trace_restart` patch
(log moved after `restartingGame = true;`): 164,679,941 B, DLL SHA-256 `896b1fdd…`.

## Frame-time cost of the lighting system (31 Dec. 2026, STEP 34)

Target of task `01a2c86d-853f` “+ DOPRIMISATION DE PERFORMANCE”: FPS.
`scripts/bench_scene.py` now accepts `--pref KEY=VALUE` (writes the seeded PlayerPrefs XML at
`.config/unity3d/unknown/unknown/prefs`, string values base64-encoded like Unity does) and
`--env KEY=VALUE` (game environment). `OfflineOptions.LightingOverride` (patch
`offline_lighting_override` in `GameController.SetControllersAndLighting`) replaces the game
lighting mode from `SOR_LIGHTING=Full|Med|None` (bench) or from the F1 Display > Lighting setting.

Same measurement build (172 patches, DLL `c911dff8…`), scene `resume_save_level_7_scripted_25s`,
ABBA order Full, Med, None, None, Med, Full, 25 s each (`reports/perf-runs/lighting-summary.json`):

| Lighting mode | Average FPS (2 runs) | Δ FPS | 1% low FPS | p99 ms | Alloc B/frame |
|---|---:|---:|---:|---:|---:|
| Full (game default) | 544.2 (546.1 / 542.2) | — | 245.3 | 3.55 | 367 |
| Med (no dynamic shadows) | 625.7 (625.7 / 625.7) | **+15.0 %** | 260.5 (+6.2 %) | 3.30 (−6.9 %) | 363 |
| None (no lighting) | 1,057.4 (1,054.9 / 1,059.8) | **+94.3 %** | 428.8 (+74.8 %) | 1.82 (−48.8 %) | 348 |

0 GC pause and `sceneStable=true` on all 6 runs; machine load (1 min) 5.75 → 9.09 (decaying after
an external compile), the two runs of each mode agree within 1 %. The Light2D lighting system
(obstacle render + downsample, light sources render + blur, ambient compute + blur, full-screen
overlay) costs about 0.49 ms/frame (Med) or 0.89 ms/frame (None vs Full) of the 1.83 ms frame;
the wrapped script methods total only 4.8 % of the frame time.

Player access: F1 Display page new row **Lighting** (Full default / Med / None, pref
`sor.options.lighting`, applied at the next level; the game's own Lighting option also still
applies). The default stays Full (no visual change for existing players). Proof on the final
build (DLL `f5cb0c19…`, 172 patches, 164,684,549 B): `reports/offline-rebuild-proof/lighting-fps/`
(`summary.json`: `env-med`, `pref-none` and `ui` sessions — log lines, prefs, screenshots, 0 exception).

## Null audio output for headless bench runs (31 Dec. 2026)

In an isolated HOME the headless bench has no sound device, so FMOD logged `FMOD failed to
initialize the output device` (4 lines) and fell back to emulated software output.
`scripts/bench_scene.py` now writes `.asoundrc` in the isolated bench HOME (`pcm.!default` and
`ctl.!default` = `type null`) before launch: the 12 s test run `reports/perf-runs/audio-null-test.json`
(exit 0, `sceneStable=true`) has **0** FMOD or emulated-output lines, and the result JSON records the
file in `driver.nullAudioRc`. The normal game is not touched (no build change); a normal isolated
run without this file still shows the 4 FMOD lines (e.g. `characters.game.log`).

## References

- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — how patches are applied.
- [`07-build-size-and-audio.md`](07-build-size-and-audio.md) — the final build the patches ship in.
- [`09-verification-and-reproducibility.md`](09-verification-and-reproducibility.md) — how to re-run checks.
- [`../OPTIM_LOG.md`](../OPTIM_LOG.md) — STEP 20 (full protocol and limits), STEP 27 (desktop 60 s run), STEP 29 (null audio for bench), STEP 34 (lighting cost, 31 Dec. 2026).
- [`../scripts/bench_scene.py`](../scripts/bench_scene.py),
  [`../scripts/offline_rebuild/OfflineOptions.cs`](../scripts/offline_rebuild/OfflineOptions.cs),
  [`../scripts/offline_rebuild/measurement/OfflinePerf.cs`](../scripts/offline_rebuild/measurement/OfflinePerf.cs)
- [`../reports/opt-hotpath/`](../reports/opt-hotpath/) — all pair and alternating-run JSON files.
