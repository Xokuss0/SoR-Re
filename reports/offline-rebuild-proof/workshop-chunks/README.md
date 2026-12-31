# M08 — Workshop chunk pack in game (proof, 31 Dec. 2026)

Status: **proven**. A level 1 was created with a bundled Workshop chunk pack only
(Chunkmania, Exclude standard chunks = On).

## What changed

Four small `Debug.Log("[ChunkPacks] …")` traces added to `scripts/offline_rebuild/patches.json`
(171/171 patches, build profile final):

- `MenuGUI.PressedStartOfflineButton` (after the `CustomChunks` block): logs `charSelectType`,
  `curChunkPackData.Count`, `chunkPackMode`, `loadLevel.chunkPacks.Count`,
  `chunkListBasic.Count`, `useCustomLevelChunks`, `useOnlyChunkPackChunks`.
- `LoadLevel.LoadChunkListBasic` (end of method): logs `chunkPacks`, `chunkListBasic`, flags.
- `LoadLevel.RestartGame` (entry): logs level, `chunkPacks`, flags.
- `SaveGame.Save` (after `chunkPackNames` is filled): logs the name count, flags, current level.

No gameplay code was changed: the Workshop chunk-pack path already worked in the game code. The
traces make it observable and are kept for future regressions.

## Harness

`reports/offline-rebuild-proof/workshop-chunks/chunk_pack_harness.py` (headless gamescope
1280x800, isolated HOME, XTest clicks, bundled packs copied at boot:
`[IntegratedWorkshopContent] Bundled Workshop content ready: chunk packs copied=15, characters copied=22`).

Two sessions, same UI path:

| step | pack run | control run (`--control`, no pack selected) |
|---|---|---|
| Title → START GAME (640,458) → Custom Content (640,480) → Load Chunk Packs (640,376) | yes | yes |
| Chunkmania (640,222) + `E` (row turns blue), Exclude standard chunks On (915,481) | yes | skipped |
| Start Game (390,450) → Quick-Start (640,357) → 1 Player (640,314) | yes | yes |
| HomeBase level 0 shows char select → `E` (accept Hobo) → level 1 | yes | yes |

## Result

Trace lines (`pack.game.log` / `control.game.log`):

```
pack:
[ChunkPacks] LoadChunkListBasic chunkPacks=1 chunkListBasic=46 useCustom=True useOnly=True
[ChunkPacks] StartOffline charSelectType=QuickStartCustomChunks cur=1 chunkPackMode=True chunkPacks=1 chunkListBasic=46 useCustom=True useOnly=True
[ChunkPacks] RestartGame level=1 chunkPacks=1 useCustom=True useOnly=True

control:
[ChunkPacks] LoadChunkListBasic chunkPacks=0 chunkListBasic=255 useCustom=True useOnly=False
[ChunkPacks] StartOffline charSelectType=QuickStartCustomChunks cur=0 chunkPackMode=False chunkPacks=0 chunkListBasic=255 useCustom=True useOnly=False
[ChunkPacks] RestartGame level=1 chunkPacks=0 useCustom=True useOnly=False
```

- `chunkPacks=1` (Chunkmania) added to `gc.loadLevel.chunkPacks`, `useOnlyChunkPackChunks=True`.
- `LoadChunkListBasic` then builds **46 chunks** = only the pack chunks, instead of **255** standard
  chunks in the control run. `CreateInitialMap` picks its chunks from `chunkListBasic`
  (`LoadLevel.cs` ~10649), so level 1 was generated from Chunkmania chunks only.
- `RestartGame level=1` keeps `chunkPacks=1 useCustom=True useOnly=True`; level 1 is created
  (`LEVEL NUM: 1 - 1`, "SLUMS 1 GO!", player alive, 0 exception).
- Both sessions: harness exit 0, all checks true, 0 exception, player alive.

Note on the earlier attempt 1: the 9223-byte `SavedGame.ssvsave` written at that point is the
game's **invalidate** save (`Invalidate2` → `SaveGameData.invalidate=true`, `curLevel 0`), not the
real game save. Its empty `chunkPackNames` was therefore not evidence; the harness now records
`saved_game.summary.invalidate=true` for that file. `UsedChunks Count: 0` is
`gc.sessionData.usedChunks` (per-run history of already used chunks), also not evidence.

## Limits

- The map was not compared chunk-by-chunk against the Chunkmania `.dat`; the proof is the
  `chunkListBasic` content (46 pack-only chunks vs 255 standard) plus the map generator code path.
- Only one pack (Chunkmania) was tested, with Exclude standard chunks = On.
- No real game save (`SaveGame.Save` → `chunkPackNames`) was triggered in this session; the trace
  patch is in place if a later test needs it.

## Files

- `chunk_pack_harness.py` — harness (sessions `pack` and `control`).
- `proof/pack.json`, `proof/control.json` — harness results (all checks true).
- `proof/pack.game.log`, `proof/control.game.log` — full game logs (trace lines, 0 exception).
- `proof/pack-*.png`, `proof/control-*.png` — screenshots of the steps (pack selection, Exclude
  On, player count, char select, level 1).
- `attempt1.game.log` and `01-chunkmania-hover.png` … `05-level1.png` (top level) — attempt 1
  (kept, superseded; its save check was wrong, see note above).
