# Reverse-Engineering Method

This document describes how the shipped *Streets of Rogue* build was decompiled, indexed and verified
before any rebuild work started. The rule of the whole project applies here too: the installed Steam
game and the real saves are never modified; everything is measured and written to reports.

## Target

- Game: *Streets of Rogue*, Steam build, installed at
  `~/.local/share/Steam/steamapps/common/Streets of Rogue`.
- Engine: Unity 2022.3.60f1, Mono scripting backend, .NET Standard 2.1 API level.
- The install was hashed first: 239 files manifest (`analysis/hashes-before-game.sha256`), re-hashed after
  each analysis pass (`analysis/hashes-after-game.sha256`) to prove nothing was touched.

## Decompilation

- Tool: ILSpy (`ilspycmd`), whole-assembly decompilation of **26 assemblies**
  (Assembly-CSharp, Assembly-CSharp-firstpass, Mirror, Mirror.Transports, Rewired_Core,
  com.rlabrecque.steamworks.net, and the remaining plugin/DLL set).
- Output: **7,805 `.cs` files** under `src/raw/` (gitignored; regenerated on demand).
- Per-file hashes: `analysis/src-raw-ilspy.sha256`.
- Tool provenance (versions, commands, timestamps) is recorded in `reports/tool-provenance.json`.

## Code index

`analysis/02-code-index.jsonl` (+ summary in `reports/code-index-summary.json`):

| Metric | Value |
|---|---|
| Assemblies | 26 |
| Types | 11,422 (7,229 classes, 2,393 structs, 849 enums, 339 interfaces, 612 delegates) |
| Fields | 67,308 |
| Methods | 95,512 |

The largest assembly is `Assembly-CSharp` with 4,246 types, 30,525 fields and 35,432 methods.

## Asset inventory

- `analysis/03-assets-inventory.csv` lists **181,372 objects** extracted from the asset bundles
  (count verified against the extraction manifest: `total_matches: true`).
- Type breakdown includes 48,751 MonoBehaviours, 33,342 GameObjects, 26,855 Transforms,
  24,182 MeshFilters, 24,129 MeshRenderers, plus UI and audio types.
- MonoBehaviour failures and retries are tracked separately (`reports/monobehaviour-failures.json`,
  `reports/monobehaviour-retry-summary.json`); fields that could not be decoded are listed there
  instead of being silently dropped.

## Domain analyses

The findings are organised as long-form notes plus JSON evidence:

- `analysis/01-architecture.md` — assembly and namespace map, key singletons, update loop entry points.
- `analysis/subsystems/01-gameplay-core.md` … `05-platform-services.md` — per-subsystem deep dives
  (gameplay core, saves, assets/data, networking, platform services).
- [`03-save-system-and-formats.md`](03-save-system-and-formats.md) — saves and settings (from
  `analysis/04-formats-save-settings.md`, `analysis/05-characterpack-custom-content.md`).
- [`04-network-and-platform.md`](04-network-and-platform.md) — network catalogue and URLs
  (from `analysis/06-network-platform.md`).

## IL verification

- The 13 assemblies that carry game logic were re-verified after decompilation:
  `analysis/il-verify/` + `analysis/il-verify-summary.json` — **13/13 valid**, so the `.cs` tree is a
  faithful round-trip of the shipped IL at the statement level.
- `analysis/rea-inspect-*.json` files record type-level inspections of the critical assemblies
  (Assembly-CSharp, -firstpass, Mirror, Mirror.Transports, Rewired_Core, Steamworks.NET).

## Evidence ledger

`analysis/07-evidence-ledger.md` links every claim to a file: manifests, dumps, JSON reports and hashes.
The ledger also records the sample saves used for format analysis and the hash manifests of those saves
(`analysis/hashes-before-saves.sha256`, `analysis/hashes-after-saves.sha256`).

## References

- [`00-overview.md`](00-overview.md) — project overview.
- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — what was built from this analysis.
- [`../analysis/00-target.md`](../analysis/00-target.md), [`../analysis/01-architecture.md`](../analysis/01-architecture.md)
- [`../analysis/07-evidence-ledger.md`](../analysis/07-evidence-ledger.md)
- [`../analysis/subsystems/`](../analysis/subsystems/) — subsystem deep dives.
- [`../reports/code-index-summary.json`](../reports/code-index-summary.json),
  [`../reports/inventory-summary.json`](../reports/inventory-summary.json),
  [`../reports/tool-provenance.json`](../reports/tool-provenance.json)
