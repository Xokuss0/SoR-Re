# M08 — Workshop chunk pack in game (attempt 1, 31 Dec. 2026)

Status: **in-game path found and run once, chunk usage NOT yet proven. Task stays open.**

## What was done (game built with 167/167 patches, DLL sha256 `b93cbed2…`)

Headless gamescope 1280×800, isolated HOME (the 15 bundled chunk packs are copied to
`~/.local/share/StreetsOfRogue-Rebuild/ChunkPackDownloads` at boot by
`IntegratedWorkshopContent`, log line `[IntegratedWorkshopContent] Bundled Workshop content
ready: chunk packs copied=15, characters copied=22`).

UI path, all steps captured (`01` … `05`):

1. Title → **START GAME** (640,458) → **Custom Content** (640,480) → **Load Chunk Packs** (640,376).
   The CHUNK PACKS menu lists the bundled packs (Chunkmania, Elevator Centers of Variety,
   Elevators of Variety 2, Flavor Pack Beautification, Flavor Pack Forgotten Corners, …).
2. Click **Chunkmania** (640,222) then press **E** (`SelectButton` → `MenuButtonHelper.PressedLoadChunkPack`
   → `MenuGUI.PressedLoadChunkPackReal`): the row becomes the "selected" blue (`01` → `02`,
   pixel (800,222): (66,62,187) → (75,71,212)). A mouse click alone does not select the pack.
3. Toggle **Exclude standard chunks** to **On** (915,481) → `chunkPackMode = true`.
4. **Start Game** (390,450) → **Quick-Start** (640,357) → **1 Player** (640,314) → loading →
   character select ("Who do you want to be today?", `04`) → **E** → level 1 in game (`05`).
5. Log: `STARTING GAME`, `InitialCharacterSelect3 HomeBase`, `Character Accepted: 0`,
   `Player 1 Chose Character: Hobo`, `LEVEL NUM: 1 - 1 (Endless)`, `LEVEL SIZE: 20`, 0 exception.

## Why it is not proven

- The autosaved `SavedGame.ssvsave` (9223 B, data base64 → BinaryFormatter `SaveGameData`)
  has fields `useCustomLevelChunks`, `useOnlyChunkPackChunks`, `chunkPackNames` but the
  decoded data has **no** `Chunkmania` string, so `chunkPackNames` was empty when the
  autosave ran (`summary.curLevel = 0`). `SaveGame.cs` fills it from
  `gc.loadLevel.chunkPacks` only when `useCustomLevelChunks` is true.
- The log shows `GC RealAwake` twice (title, then level 1) and no second `LOADED SCENE` line,
  and level 1 logs `CREATING INITIAL MAP WITH SEED NUM: 736914008 - UsedChunks Count: 0`.
  The offline start path is `MenuGUI.PressedStartGame` → `if (gc.noSceneChangeMainMenu)
  StartCoroutine(PressedStartOfflineButton(numPlayers))` (`noSceneChangeMainMenu: 1` in the
  saved scene). The `CustomChunks` chunk-pack block in `PressedStartOfflineButton`
  (`charSelectType.Contains("CustomChunks")` → `gc.loadLevel.chunkPacks.Add(curChunkPackData[j])`,
  `LoadChunkListBasic()`) did not leave a trace in the save.

## Next step (not done)

Add a temporary trace (or a permanent `Debug.Log("[ChunkPacks] …")`) in
`PressedStartOfflineButton` after the `CustomChunks` block and in `LoadLevel.LoadChunkListBasic`
to print `charSelectType`, `curChunkPackData.Count`, `loadLevel.chunkPacks.Count` and
`chunkListBasic.Count`; check whether `curChunkPackData` is the list that
`CloseChunkPackMenu()` clears (`selectedChunkPacksReal.Clear()`, same reference), or whether
the level-1 scene reload drops `loadLevel.chunkPacks`. Then prove with a level generated
with `Exclude standard chunks = On` on a single pack and keep the screenshots, the log lines
and the saved `chunkPackNames`.

Files: `01-chunkmania-hover.png`, `02-chunkmania-selected.png`, `03-quickstart-modal.png`,
`04-char-select.png`, `05-level1.png`, `attempt1.game.log`.
