# Save System and Formats

This document summarises the save and settings formats found in the shipped game, and how the offline
rebuild handles them. Full details: `analysis/04-formats-save-settings.md` and
`analysis/05-characterpack-custom-content.md`; schema dump: `analysis/save-schema.json`.

## Saves: BinaryFormatter / NRBF

- Saves are .NET `BinaryFormatter` NRBF streams, produced by `SaveGame.cs` / `SaveGameData.cs`.
- The main record is `SaveGameData` with **151 fields** (`analysis/save-schema.json`); the observed
  sample `CloudData/SavedGame.dat` is 391,359 bytes, SHA256 `6865f2a1…`.
- Host and client LAN saves use the same schema (`CloudData/SavedGameHost.dat`,
  `CloudData/SavedGameClient.dat` — 151 fields, not present in the analysed sample).
- Sample saves were hashed before and after analysis
  (`analysis/hashes-before-saves.sha256`, `analysis/hashes-after-saves.sha256`).
- The offline rebuild reads and writes these files as-is; no format conversion is involved.

## Settings: `.ssvsave`

- Video, audio and gameplay settings live in a `.ssvsave` file in the save directory.
- The offline build ships its own settings defaults (display page of the F1 menu writes there);
  see [`00-overview.md`](00-overview.md) for the feature list.

## Player prefs: XML

- `prefs.xml`-style player preferences complement the `.ssvsave` settings (control bindings,
  per-user flags). Both are treated as user data: never edited in place by the pipeline.

## DLC marker: `CharacterPack.dat`

- The DLC characters are gated by a `CharacterPack.dat` marker file in the save directory.
- The Android device test confirmed the marker path works on a real device (32 characters selectable,
  including the 6 DLC characters) — see [`08-multiplatform-ports.md`](08-multiplatform-ports.md).

## Integrated Workshop Content (IWC)

- 37 files (`.dat` and `.dat.gz`): 15 chunk packs + 22 characters, shipped inside the game data.
- The offline rebuild integrates them directly, so no Steam Workshop subscription or download is needed.
- Chunk packs and characters load through the same content pipeline as user Workshop items; the
  character-select proof on Android (32 icons = 26 base + 6 DLC) and the 37 installed `.dat` files
  are recorded in `reports/multiplatform/`.
- Workshop characters (31 Dec. 2026): the character-select grid keeps 32 base/DLC portraits and 16
  custom slots; the 22 bundled characters are listed in Character Creation -> Load Character and
  can be loaded, saved in a custom slot and played (The Manager proof). See
  [`../reports/offline-rebuild-proof/workshop-characters/README.md`](../reports/offline-rebuild-proof/workshop-characters/README.md).
- In-game chunk pack proof (31 Dec. 2026): Chunkmania selected with "Exclude standard chunks = On"
  makes `LoadLevel.LoadChunkListBasic` build 46 pack-only chunks instead of 255 standard chunks,
  and level 1 is generated from that list. Traces `[ChunkPacks] …` (4 patches in
  `scripts/offline_rebuild/patches.json`); see
  [`../reports/offline-rebuild-proof/workshop-chunks/README.md`](../reports/offline-rebuild-proof/workshop-chunks/README.md).

## References

- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — how the rebuild is produced.
- [`05-runtime-validation.md`](05-runtime-validation.md) — save-load runtime proofs.
- [`08-multiplatform-ports.md`](08-multiplatform-ports.md) — saves written on Android.
- [`../analysis/04-formats-save-settings.md`](../analysis/04-formats-save-settings.md)
- [`../analysis/05-characterpack-custom-content.md`](../analysis/05-characterpack-custom-content.md)
- [`../analysis/save-schema.json`](../analysis/save-schema.json)
- [`../analysis/subsystems/02-saves-and-loading.md`](../analysis/subsystems/02-saves-and-loading.md)
- [`../reports/save-dump-summary.json`](../reports/save-dump-summary.json),
  [`../reports/live-save-snapshot.json`](../reports/live-save-snapshot.json)
