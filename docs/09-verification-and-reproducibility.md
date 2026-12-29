# Verification and Reproducibility

How the workspace is checked, and how every artifact can be rebuilt from the installed game alone.

## Verification suite

`scripts/verify.py` runs **26 checks** over the workspace: latest full pass on December 29, 2026
(01:07 UTC, before the audio optimization) reports **20/26 passed** (`reports/verification.json`).

The 6 failures are historical and documented, not silent:

- `hashes_unchanged` derives from the baseline taken before live saves/logs/analytics drifted; it needs a
  documented re-baseline, not a masking.
- `runtime_validation` and `rebuilt_code_test` reports are older than the drift and are archived or
  re-baselined separately.
- `unity_staged_project` and `unity_first_compile` reports predate the offline edits and need updated
  reports.
- `unity_interactive_open` GUI proof is obsolete and needs a current proof or an archived note.

Rule for all fixes: update the check or re-baseline with evidence — never weaken an assertion to make it
pass.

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
