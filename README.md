# SoR-RE — an offline rebuild of Streets of Rogue

**SoR-RE** reverse-engineers the installed Steam Linux build of **Streets of Rogue**
(app `512900`, buildid `19266903`, Unity `2022.3.60f1` Mono) and rebuilds it as a fully
offline, self-contained game. The original game installation and live saves are never
modified; every run uses workspace copies and isolated save directories.

![Linux main menu](docs/images/unity-linux-main-menu.png)
![F1 AI menu](docs/images/f1-ai-menu.png)
![Character select](docs/images/character-select.png)

## What it does

- **Complete static extraction**: decompiled source of all 26 game assemblies
  (7,805 `.cs` files), a code index of 11,422 types, an inventory of all 181,372
  serialized Unity objects, 48,365 decoded MonoBehaviours, save/settings formats,
  and a full network catalogue (659 RPCs, 176 SyncVars, 176 URLs).
- **Offline rebuild pipeline**: the decompiled source is staged into a fresh Unity
  project, converted (C# 10 → 9, 4,544 namespace rewrites), repaired, patched with
  **204 offline patches** (Steam/GOG/EOS disabled, offline saves, Settings > Offline options menu,
  AI features, chunk packs, Workshop characters), compiled, validated
  (4/4 scenes, 902/902 prefabs, 0 errors) and built.
- **Playable Linux build** (164.6 MB after audio + strip optimization): launches to
  the rendered main menu with 0 exceptions, loads saves, and runs a scripted
  headless benchmark harness.
- **Offline options menu (Settings screen, was F1) and optional AI behaviours** (`sor.ai.*`, classic AI by default):
  cautious curiosity, let-others-pass, gang alerts on witness, greetings, ambient
  lines, neighbour chatter, civilian small wants — see
  [docs/10-ai-features-and-f1-menu.md](docs/10-ai-features-and-f1-menu.md).
- **Hot-path optimization** with a runtime toggle (`SOR_HOTPATH`, 20 patches):
  A/B measured on the same build — per-call `UpdateItem` −52 %, `UpdateAnim` −69 %,
  `AgentLateUpdate` −11 %, `ItemLateUpdate` −33 %; low-load ABBA runs: mean FPS
  735.8 → 795.1 (+8.1 %), 1% low +84–89 %, p99 −17–24 % (see
  [docs/06-hotpath-optimization.md](docs/06-hotpath-optimization.md)).
- **Multi-platform builds**: Windows (Wine smoke test), Android (tested on a real
  HONOR NLA-LX1: boot, menu, saves, virtual joystick + Attack / Interact / Items
  touch controls, on-device FPS probe). macOS/iOS targets are retired.

![Optimized level 7 run](docs/images/gameplay-chatter.png)

## Documentation

The detailed documentation lives in [`docs/`](docs/) — start with
[the overview](docs/00-overview.md). Raw evidence stays in [`analysis/`](analysis/),
[`reports/`](reports/) and [`OPTIM_LOG.md`](OPTIM_LOG.md) (the optimization journal,
referenced in the table below).

| Doc | Contents |
|---|---|
| [00 · Overview](docs/00-overview.md) | Project goals, current status, quick facts, index of all docs |
| [01 · Reverse-engineering method](docs/01-reverse-engineering-method.md) | ILSpy decompilation, code index, asset inventory, evidence ledger |
| [02 · Offline rebuild pipeline](docs/02-offline-rebuild-pipeline.md) | Staging, source conversion, repairs, `patches.json`, build & validation |
| [03 · Save system and formats](docs/03-save-system-and-formats.md) | BinaryFormatter NRBF saves, settings, CharacterPack DLC, Workshop content |
| [04 · Network and platform](docs/04-network-and-platform.md) | Mirror/RakNet catalogue, disabled online paths, LAN P2P kept |
| [05 · Runtime validation](docs/05-runtime-validation.md) | BepInEx proofs: boot, save/load round-trip, LAN host/client |
| [06 · Hot-path optimization](docs/06-hotpath-optimization.md) | Profiling, `SOR_HOTPATH` toggle, A/B benchmark protocol and numbers |
| [07 · Build size and audio](docs/07-build-size-and-audio.md) | ADPCM→Vorbis conversion, Mono strip, 176 → 164.6 MB |
| [06 · Hot-path and FPS](docs/06-hotpath-optimization.md) | hot-path patches, 60 s bench, lighting = main FPS cost: Med +15 %, None +94 % |
| [08 · Multi-platform ports](docs/08-multiplatform-ports.md) | Windows, Android on-device test, retired macOS/iOS |
| [09-verification-and-reproducibility.md](docs/09-verification-and-reproducibility.md) | `verify.py` suite, hash manifests, reproduction commands |
| [10 · AI features and offline options menu](docs/10-ai-features-and-f1-menu.md) | Settings > Offline options menu (was F1) and the optional `sor.ai.*` NPC behaviours |
| [OPTIM_LOG.md](OPTIM_LOG.md) | The optimization journal: every step, fix and measured number (STEPS 0–29) |

## Repository layout

```
~/SoR-RE/
├── README.md            this presentation
├── docs/                English documentation (see table above)
├── OPTIM_LOG.md         optimization journal (STEPS 0–20, measured numbers)
├── analysis/            detailed reverse-engineering reports + manifests + JSON/CSV deliverables
├── reports/             machine-readable proof reports + screenshots (perf-runs/, multiplatform/, opt-hotpath/)
├── scripts/             all pipeline scripts, patches (scripts/offline_rebuild/patches.json), bench harness
├── src/raw/             decompiled game code (7,805 .cs, byte-identical to ILSpy output) — gitignored, rebuilt
├── runtime/             Unity working copy, builds, BepInEx validation — gitignored, rebuilt
└── data/, samples/, assets/, reconstructed/, logs/, venv/   — gitignored, rebuilt from the installed game
```

Heavy generated or third-party data stay local and are rebuilt from the installed
game (see `.gitignore`); the repository tracks scripts, patches, documentation,
reports and proof screenshots.

![Android main menu](docs/images/unity-interactive-open.png)

## Quick start

Requires the game at the default Steam path, `ilspycmd` 9.1, .NET 9, Mono 6.12,
`python3` + PyYAML, and the workspace venv.

```bash
cd ~/SoR-RE
# Rebuild the offline Unity project from scratch, validate, build, launch:
python3 scripts/complete_unity_project.py && python3 scripts/unity_validate_and_build.py
# Full verification suite (26 checks; reports are only rewritten when their content changes):
python3 scripts/verify.py && cat reports/verification.json
# Re-hash the retired macOS/iOS archive and compare it with its manifest:
python3 scripts/check_macos_ios_archive.py
# Multi-platform builds (Windows / Android; macOS/iOS retired):
python3 scripts/unity_build_platforms.py
# Headless A/B benchmark of the hot-path toggle:
python3 scripts/bench_scene.py --name myrun --out reports/opt-hotpath/myrun.json \
  --seconds 60 --settle 3 --hotpath 15
```

Reproduction commands for every earlier phase (decompilation, inventory, save
dumps, network scan, BepInEx runtime validation) are in
[docs/09-verification-and-reproducibility.md](docs/09-verification-and-reproducibility.md).

## Scope and limits

- Personal-use reverse engineering; the Steam install (239-file SHA-256 manifest)
  and real saves stay byte-identical, checked by `scripts/verify.py`.
- `verify.py` checks the frozen proofs of the earlier phases against their archived
  evidence; later changes in the live Steam saves, `./unity.lock` and live prefs are
  recorded as drift in `reports/archive/live-state-drift-2026-12-31.json` (see
  [docs/09-verification-and-reproducibility.md](docs/09-verification-and-reproducibility.md)).
- Gameplay input, audio/UI behavior and Play mode in the rebuilt player are not
  tested; coverage gaps are listed in
  [`analysis/08-coverage-gaps.md`](analysis/08-coverage-gaps.md) and
  [docs/05-runtime-validation.md](docs/05-runtime-validation.md).
- Benchmark FPS deltas carry ±10–20 % shared-machine noise; conclusions there rest
  on per-call timings ([docs/06-hotpath-optimization.md](docs/06-hotpath-optimization.md)).
