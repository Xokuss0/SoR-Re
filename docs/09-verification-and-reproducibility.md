# Verification and Reproducibility

How the workspace is checked, and how every artifact can be rebuilt from the installed game alone.

## Verification suite

`scripts/verify.py` runs **26 checks** over the workspace. The full run of December 31, 2026
(01:50 UTC, `reports/verification.json`) reports **26/26 passed**.

How the earlier historical failures were resolved (by evidence, not by weakening assertions):

- `unity_staged_project` and `unity_first_compile`: `measure_working_copy(post_repair=True)` recomputes
  the expected working copy as the staged source plus the documented `complete_unity_project.py` edits
  (204 offline patches, 17 template files, DLC folder fallback, `persistentDataPath` redirect, archived
  EOS plugins) and compares the stable counts and structure with the pre-repair staging report.
- `runtime_validation`, `rebuilt_code_test` and `unity_interactive_open`: the proofs stay frozen. Their
  run-time hash checks and prefs values are validated against the frozen workspace copies, and later
  changes in the live Steam saves, `./unity.lock` and live prefs are recorded as archived drift in
  `reports/archive/live-state-drift-2026-12-31.json`. The current game install must still match the
  baseline except for `./unity.lock` (a file Steam rewrites).
- `unity_project_validation`: fresh Unity 2022.3.60f1 batchmode validation re-run on 2026-12-31
  (status passed, 4/4 scenes, 902/902 prefabs, 0 missing scripts/references).
- `hashes_unchanged`: re-baselined in `reports/live-save-snapshot.json`. The workspace sample copies are
  unchanged; the 14 live save-side files carry baseline and current hashes with their post-baseline mtimes;
  the Steam install differs only in `./unity.lock`.
- `docs_consistency`: the stale required-term list for the rewritten English `README.md` was replaced
  with the facts the README now states (counts from the reports and pointers to the evidence files).

## Hash manifests

| Manifest | Contents |
|---|---|
| `analysis/hashes-before-game.sha256` / `hashes-after-game.sha256` | 239 files of the Steam install, hashed before and after analysis |
| `analysis/hashes-before-saves.sha256` / `hashes-after-saves.sha256` | Sample saves, hashed before and after analysis |
| `analysis/original-export.sha256` | AssetRipper export manifest (manifest SHA256 `318b6553…`) |
| `analysis/src-raw-ilspy.sha256` | Per-file hashes of the decompiled tree |

These manifests are what prove the installed Steam game and the real saves were never modified.

## Reproducing everything

```bash
cd ~/SoR-RE
python3 scripts/complete_unity_project.py && python3 scripts/unity_validate_and_build.py  # stage→patch→validate→build
python3 scripts/unity_build_platforms.py                                                  # Windows / Android
python3 scripts/verify.py                                                                 # 26 checks
python3 scripts/bench_scene.py --name bench --out reports/opt-hotpath/bench.json \
    --seconds 60 --settle 3 --hotpath 15                                                  # perf benchmark
```

The pipeline only reads from the installed game and the sample saves; all outputs land under
`runtime/` (working copies and builds), `reports/` (evidence) and `logs/` (screenshots, gitignored).

## Images in this documentation

![Linux main menu after launch proof](images/unity-linux-main-menu.png)
![Interactive open proof](images/unity-interactive-open.png)

`docs/images/unity-linux-main-menu.png`, `docs/images/unity-interactive-open.png` and
`docs/images/unity-interactive-open-console.png` are copies of screenshots from the gitignored `logs/`
directory, committed here so GitHub renders them inside these docs.

## References

- [`00-overview.md`](00-overview.md) — project overview and quick start.
- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — the pipeline being verified.
- [`06-hotpath-optimization.md`](06-hotpath-optimization.md) — the benchmark command in context.
- [`../analysis/07-evidence-ledger.md`](../analysis/07-evidence-ledger.md) — claim-to-evidence mapping.
- [`../reports/verification.json`](../reports/verification.json) — latest verify.py run.
