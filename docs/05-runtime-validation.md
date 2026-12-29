# Runtime Validation

The rebuilt code is validated at runtime with a BepInEx 5.4.23.6 harness installed in a throwaway copy of
the game. The harness applies 44 runtime patches to observe the game without touching the Steam install.

## Harness

- Copy of the Steam game under `runtime/bepinex-validation/game` (never the original install).
- BepInEx 5.4.23.6, 44 patches: logging hooks, save/load tracing, network session tracing,
  AI observation hooks used by the optional AI features (see [`00-overview.md`](00-overview.md)).
- Report: `reports/runtime-validation.json` (scope, safety, tooling, runs, dumps, findings, artifacts).

## Proofs

| Proof | What it shows |
|---|---|
| Boot | The game reaches the main menu with the harness active; no blocking exceptions |
| Save load | A real `SaveGameData` (151 fields) deserialises and the level loads |
| LAN host + client | A host and a client connect over kcp2k loopback and sync a session |
| Rebuilt-code runtime test | The rebuilt assemblies run in place of the shipped ones |

## Rebuilt-code runtime test

`reports/rebuilt-code-runtime-test.json` (December 18, 2026, status `passed`, 39.5 s): the game copy is
switched to the rebuilt DLL set and driven through boot + menu, proving that the decompiled-and-repaired
code actually executes, not just compiles.

## Coverage gaps

`analysis/08-coverage-gaps.md` lists what the runtime proofs do not cover (full campaign progression,
every agent archetype, long sessions, platform-specific paths). The remaining gaps feed the verification
tasks in [`09-verification-and-reproducibility.md`](09-verification-and-reproducibility.md).

![Interactive open proof](images/unity-interactive-open.png)

![Interactive open proof — console](images/unity-interactive-open-console.png)

The screenshots show an interactive Editor open of the staged project and the harness console
during the same proof. Like the other images in
`docs/images/`, it is a copy of a gitignored `logs/` capture kept so GitHub renders it
(see [`09-verification-and-reproducibility.md`](09-verification-and-reproducibility.md)).

## References

- [`03-save-system-and-formats.md`](03-save-system-and-formats.md) — the save format used by the proofs.
- [`04-network-and-platform.md`](04-network-and-platform.md) — the LAN path used by the session proof.
- [`../analysis/09-runtime-validation.md`](../analysis/09-runtime-validation.md)
- [`../analysis/10-rebuild-readiness.md`](../analysis/10-rebuild-readiness.md)
- [`../analysis/08-coverage-gaps.md`](../analysis/08-coverage-gaps.md)
- [`../reports/runtime-validation.json`](../reports/runtime-validation.json),
  [`../reports/rebuilt-code-runtime-test.json`](../reports/rebuilt-code-runtime-test.json),
  [`../reports/offline-rebuild-proof.json`](../reports/offline-rebuild-proof.json)
