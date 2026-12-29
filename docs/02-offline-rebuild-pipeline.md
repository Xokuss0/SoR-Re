# Offline Rebuild Pipeline

This document describes the pipeline that turns the decompiled source tree into a working offline Unity
project and player. Every step writes a JSON report under `reports/`; the numbers below come from the
latest runs (December 29, 2026).

## Pipeline overview

```
src/raw/ (ILSpy output, untouched)
  └─ stage_unity_project.py        → runtime/unity-project/ExportedProject (staging)
       └─ namespace conversion (C# 10 → C# 9), MonoScript GUID rewriting
            └─ complete_unity_project.py   → repairs + patches.json (159 offline patches)
                 └─ unity_validate_and_build.py → validation + Unity CLI build + launch proof
```

## 1. Staging

`scripts/stage_unity_project.py` copies the reference export (`reconstructed/assetripper_unityproject/`,
produced by AssetRipper 2.0.0) into a working copy and normalises it:

- Namespace conversion from C# 10 syntax down to C# 9 (Unity 2022.3 compiler surface).
- MonoScript rewriting so scripts keep their original GUIDs and fileIDs
  (`analysis/monoscripts-mapped.jsonl`), which is what keeps scene and prefab references intact.
- Report: `reports/unity-staging.json` (status `passed`, export manifest
  `analysis/original-export.sha256`, manifest SHA256 `318b6553…`).

## 2. Repairs and patches

`scripts/complete_unity_project.py` repairs the project and applies the offline patch set:

- `scripts/offline_rebuild/patches.json` — **159 offline patches** (as of December 29, 2026),
  including the **15 hot-path patches** documented in [`06-hotpath-optimization.md`](06-hotpath-optimization.md).
- Patches are declarative: file, anchor, `new` body, and optional flags such as `allow_partial_new`
  (used when two patches must coexist on the same `new` expression).
- Runtime options injected by the pipeline live in `scripts/offline_rebuild/OfflineOptions.cs`
  (F1 menu, mobile profile, `SOR_HOTPATH` mask) and `scripts/offline_rebuild/measurement/OfflinePerf.cs`
  (measurement probe, stripped from final builds).
- Report: `reports/unity-repairs.json` (status `passed`, 159/159 patches).

## 3. Validation

`scripts/unity_validate_and_build.py` runs project validation inside Unity 2022.3.60f1:

- 4/4 scenes load, 902/902 prefabs intact, Mono scripting backend (code 0) and .NET Standard 2.1
  API level (code 6) confirmed.
- Report: `reports/unity-project-validation.json` (status `passed`).

## 4. Build and launch proof

- Unity CLI build → `runtime/unity-project/linux-build/StreetsOfRogueLinux.x86_64`
  (`reports/unity-linux-build.json`, build result `Succeeded`).
- Launch proof: the built player is started headless via gamescope, the main menu is reached and
  screenshotted (`reports/unity-linux-launch.json`); measurement builds additionally run the
  perf probe (`reports/unity-linux-launch-measure.json`).
- Final build (December 29, 2026, 11:30 UTC): 164,604,641 bytes, no probe symbols, strip passed
  (`reports/unity-linux-binary-strip.json`, `reports/unity-linux-binary-strip-measurement.json`).

![Linux main menu after launch proof](images/unity-linux-main-menu.png)

The screenshot above is a copy of a gitignored `logs/` capture, kept in `docs/images/` so it renders on
GitHub (see [`09-verification-and-reproducibility.md`](09-verification-and-reproducibility.md)).

## Reproduction

```bash
python3 scripts/complete_unity_project.py && python3 scripts/unity_validate_and_build.py
```

The commands are idempotent: staging, repairs, patches, validation and build can be re-run from the
installed game alone. See [`09-verification-and-reproducibility.md`](09-verification-and-reproducibility.md)
for the full verification suite.

## References

- [`01-reverse-engineering-method.md`](01-reverse-engineering-method.md) — where the source comes from.
- [`06-hotpath-optimization.md`](06-hotpath-optimization.md) — the hot-path patch subset and benchmarks.
- [`07-build-size-and-audio.md`](07-build-size-and-audio.md) — what the final build contains and its size.
- [`../analysis/11-unity-install-and-first-compile.md`](../analysis/11-unity-install-and-first-compile.md)
- [`../analysis/12-unity-offline-staging.md`](../analysis/12-unity-offline-staging.md)
- [`../analysis/13-unity-project-repair-and-player.md`](../analysis/13-unity-project-repair-and-player.md)
- [`../reports/unity-staging.json`](../reports/unity-staging.json),
  [`../reports/unity-repairs.json`](../reports/unity-repairs.json),
  [`../reports/unity-project-validation.json`](../reports/unity-project-validation.json),
  [`../reports/unity-linux-build.json`](../reports/unity-linux-build.json),
  [`../reports/unity-linux-launch.json`](../reports/unity-linux-launch.json)
- [`../OPTIM_LOG.md`](../OPTIM_LOG.md) — step-by-step journal of this pipeline.
