# 04 — Save, settings, prefs, and custom-content persistence formats

All findings are from static code plus workspace copies of the user's saves under `samples/saves/`.
No live save was changed. Sample dumps were produced by `scripts/SaveDump/SaveDump.exe` (Mono
BinaryFormatter with a restricted `SerializationBinder`, reflection walker, cycle guard, depth
limit 64) and summarized in `reports/save-dump-summary.json` (12/12 files, exit code 0).

## 1. Common serialization

- Serializer: `System.Runtime.Serialization.Formatters.Binary.BinaryFormatter` on Mono 6.12 (NRBF).
- Types are plain `[Serializable]` classes with public fields; no custom `ISerializable` code, no
  checksum, encryption, or compression field appears in the save classes or `SaveGame`/`SaveLoad`/
  `Unlocks`/`SaveLoadStreaming` code paths (observed).
- Linux base path: `Application.persistentDataPath` =
  `~/.config/unity3d/Streets of Rogue/Streets of Rogue` (confirmed by the live directory layout).
  `usingMyDocuments` only redirects on non-Linux/non-Mac desktop builds.
- Save-slot prefix: `SessionDataBig.GetSaveSlotText()` (`SessionDataBig.cs:714-729`) returns `""`
  for `saveSlot <= 1` and `"<N>_"` for `saveSlot > 1`; UWP/GDK returns `"playerSlot_<N>"`.
  Slot 1 files are therefore `SavedGame.dat`, `GameSettings.dat`, `GameUnlocks.dat`; slot 2 files
  are `2_SavedGame.dat`, `2_GameSettings.dat`, `2_GameUnlocks.dat`, etc.
- `TechSettings.dat` is stored at the base path, not under `CloudData/`.

## 2. File map

| File (relative to base path) | Root type | Fields | Sample bytes | Sample SHA-256 (prefix) |
|---|---|---:|---:|---|
| `CloudData/SavedGame.dat` | `SaveGameData` | 151 | 391,359 | `6865f2a1…` |
| `CloudData/GameUnlocks.dat` | `UnlockSaveData` | 20 | 211,262 | `196fb91b…` |
| `CloudData/GameSettings.dat` | `SettingsSaveData` | 67 | 2,391 | `1082fe59…` |
| `TechSettings.dat` | `TechSettingsSaveData` | 15 | 2,275 | `4defa127…` |
| `WorldData.dat` | `SaveTileData` | 8 | *(not in sample)* | — |
| `CloudData/SavedGameHost.dat` / `SavedGameClient.dat` | `SaveGameData` | 151 | *(not in sample)* | — |
| `CloudData/Characters/<name>/<name>.dat` | `SaveCharacterData` | 22 | *(not in sample)* | — |
| `CloudData/{RewardConfigs,TraitConfigs,MutatorConfigs}/<name>.dat` | `ConfigSaveData` | 3 | *(not in sample)* | — |
| `ChunkPacks/<name>/<name>.dat` | `ChunkPackData` | 6 | *(not in sample)* | — |
| `Campaigns/<name>/<name>.dat` | `CampaignData` | 20 | *(not in sample)* | — |
| `prefs` | Unity PlayerPrefs XML | — | 49,311 | parsed in `data/saves/prefs.parsed.json` |

Samples present in `samples/saves/`: 4 primary files + `steam_autocloud.vdf` + `prefs` + 8
`BackupData` files = 14 sample save-side files (plus `samples/dlc/CharacterPack.dat` = 15 files in
`analysis/hashes-before-saves.sha256`). Sample backup files:
`BackupData/BackupSavedGame.dat`, `BackupSavedGame2.dat`, `BackupGameUnlocks.dat`,
`BackupGameUnlocks2.dat`, `BackupGameSettings.dat`, `BackupGameSettings2.dat`,
`BackupTechSettings.dat`, `BackupTechSettings2.dat`.

## 3. Save/load code paths (anchors)

### `SaveGame` (`SaveGame.cs`)

- `Save()` writes `CloudData/<slot>SavedGame.dat` (or `SavedGameHost.dat` in multiplayer). The
  normal branch serializes to `CloudData/Temp.dat`, ensures the target exists, calls
  `File.Replace(Temp.dat, target, BackupData/<slot>BackupSavedGame.dat)`, starts
  `BackupSavedGame`, and calls `gc.steamGog.CloudSave(target)` (`SaveGame.cs:503-600`,
  `1535-1598`).
- `BackupSavedGame` waits 1.5 s, serializes again to `BackupData/Temp.dat`, then
  `File.Replace(..., BackupData/<slot>BackupSavedGame.dat, BackupData/<slot>BackupSavedGame2.dat)`
  (`SaveGame.cs:1560-1598`). This produces the two-level backup rotation.
- `Load(secondTry, isMultiplayer)` opens `CloudData/<slot>SavedGame.dat` (or
  `BackupData/<slot>BackupSavedGame2.dat` when `secondTry`), and `Load2`/`IsValid2` use
  `BinaryFormatter.Deserialize`. Multiplayer client path uses `SavedGameClient.dat` /
  `BackupSavedGameClient2.dat` (`SaveGame.cs:635-700`, `803-880`, `1550-1620`, `2344`).
- `IsValid2` checks multiplayer flags and rejects saves containing DLC characters when
  `gc.dcContent` is false (`SaveGame.cs:695` onward).

### `SaveLoad` (`SaveLoad.cs`) and `Unlocks` (`Unlocks.cs`)

- `SaveSettings` / `LoadSettings` handle `CloudData/<slot>GameSettings.dat` plus
  `BackupData/<slot>BackupGameSettings.dat`/`2.dat`; `CloudSave` is called after settings save.
- `SaveTechSettings` / `LoadTechSettings` handle base-path `TechSettings.dat` and
  `BackupData/BackupTechSettings.dat`/`2.dat` (`SaveLoad.cs:349-452`, `668-674`).
- `Unlocks.SaveUnlockData` / `LoadUnlockData` handle `CloudData/<slot>GameUnlocks.dat` with
  `BackupData/<slot>BackupGameUnlocks.dat`/`2.dat` and call `CloudSave` (`Unlocks.cs:584-630`,
  `756`, `1066`).
- Console/UWP/GDK branches delegate to platform storage functions; the Linux path uses the local
  files above.
- `SaveLoad.FindIPAddress()` finds the local LAN IP for the multiplayer screen.

### `SaveLoadStreaming` (`SaveLoadStreaming.cs`)

- `SaveTiles()` creates `SaveTileData` from the six world-data dictionaries (`allWorldDataWall`,
  `Floor`, `Object`, `Agent`, `Item`, `Light`), the scattered chunk object ID, and quest lights,
  then writes `BinaryFormatter.Serialize` to `<base>/WorldData.dat` (`SaveLoadStreaming.cs:805-825`).
- `LoadTiles()` deserializes `<base>/WorldData.dat` and restores those fields/quest lights
  (`SaveLoadStreaming.cs:827-848`). `MenuGUI` calls `LoadTiles` in load flows.
- No `WorldData.dat` exists in the sampled saves; format is documented from code/schema only
  (see gaps).

### Cloud sync

- `SteamGog.CloudSave(absoluteInputPath)` returns immediately unless `gc.usingGalaxy && gc.usingGog`;
  in the GOG branch it reads the file and calls `GalaxyInstance.Storage().FileWrite(...)`
  (`SteamGog.cs:574-600`). No `SteamRemoteStorage` calls were found in game code.
- A sample `CloudData/steam_autocloud.vdf` exists, which is Steam Auto-Cloud metadata. On Steam
  builds, cloud sync of `CloudData/` is therefore attributed to Steam Auto-Cloud (inferred from
  the VDF presence and the absence of explicit Steam Remote Storage calls).

## 4. Schema details

`analysis/save-schema.json` contains all 37 types reachable from the save/custom-content roots
with every field (`name`, `type`, `attributes`) and method list. Main roots:

### `SaveGameData` (151 fields, `SaveGame.cs` / `SaveGameData.cs`)

- Scalar state: `invalidate`, `randomSeedLetter`, `randomSeedNum`, `gameCode`, `curLevel`,
  `curLevelEndless`, `curLevelActual`, `levelTheme`, `didCanalHoles`, `useCustomLevelChunks`,
  `campaignName`, `chunkPackNames`, `useOnlyChunkPackChunks`, `coopMode`, `fourPlayerMode`,
  `threePlayer`, `multiplayerMode`, `continues`.
- Parallel arrays of length 30 (`filled`, `agentName`, `agentOriginalName`, `gender`, `firstName`,
  `lastName`, `health`, `healthMax`, `ghost`, `zombified`, `loud`, `shapeShifter`, `electronic`,
  `bodyGuarded`, `inhuman`, `preventStatusEffects`, `preventsMindControl`, `wontFlee`, `mustFlee`,
  `beast`, `enforcer`, `firefighter`, `shirtless`, `pantsless`, `scary`, `scary2`,
  `ownersNotHostile`, `bigCollider`, `hasMindControl`, `bodyguardedWantsRevenge`,
  `feelingLucky`, `feelingUnlucky`, `confused`, `diminutive`, `upperCrusty`, `aboveTheLaw`,
  `superSpecialAbility`, `hardToSeeFromDistance`, `timeSinceLastTookDrugs`, stats, inventories,
  `statusEffectList`, `traitList`, `invItemList`, equipment, quest fields, appearance fields,
  `customCharacterData`, `endStats`, syringes, chunks, challenges, random-list tables,
  loadouts/starting items, etc.).
- Nested types: `SaveCharacterData`, `EndStats`, `Color32Light`, `InvItemLight`,
  `StatusEffectLight`, `Trait`, `SyringeReference`, `RandomList`, `RandomElement`, plus enums
  `weaponType`, `questStatusType`, `floorMaterialType`, `wallMaterialType`.
- Sample slot 1: `randomSeedLetter="xhbwcmkz"`, `randomSeedNum=-1710104707`,
  `gameCode="08/02/2026 06:33:23"`, `filled` has 1 true entry, `agentName[1]="Hacker"`,
  `health[1]=74`, `curLevel=6`, `levelTheme=1`, `campaignName=""`.
- Backup values: `BackupSavedGame2.dat` has `curLevel=5`, `health[1]=9`;
  `BackupSavedGame.dat` has `curLevel=6`, `health[1]=74` (different bytes from primary; see
  `data/saves/save-summary.json`).

### `UnlockSaveData` (20 fields)

Fields: `unlocks` (`List<Unlock>`), `highScores`, `customCharacterSlots` (16 strings),
`storedItem`…`storedItem5` (`InvItemLight`), `totalDeaths`, `totalWins`, `totalGamesPlayed`,
`nuggets`, `lastDailyRun`, `finishedTutorial`, `viewedReadThis`, `currentVersion`,
`loadoutList` (30 lists of 5), `rewardConfigConsoleList`, `traitConfigConsoleList`,
`mutatorConfigConsoleList`.
Sample: 534 unlocks, 0 high scores, 33 nuggets, 2 deaths, 0 wins, 2 games played,
`currentVersion="v99i"`, `finishedTutorial=true`, `viewedReadThis=true`, all 16 custom character
slots empty. `BackupGameUnlocks2.dat` has different bytes (`90a18596…`) with the same visible
counts.

### `SettingsSaveData` (67 fields)

Fields include audio (`musicVolume`, `SFXVolume`), `gameLanguage`, accessibility/gameplay flags
(`screenShakeDisabled`, `screenShakeHalved`, `freezeFramesDisabled`, `damageNumbersDisabled`,
`objectGlowDisabled`, `autoSortInventory`, `autoAim`, `trackpadMode`, `showPlayerIdentifier`,
`noShowNPCIdentifier`, `timerOn`, `profanityFilter`, `pvp`, `slowMotionMenus`,
`slowMotionCinematic`, `autoEquipWeapons`, `bloodEnabled`, `soundWhenUnfocused`,
`alienFXEnabled`), `fontSelection`, `endLevelTimer`, split-screen/camera/vibration/button image
settings, multiplayer host/client ports (`multHostPort`, `multClientPort`), etc.
Sample values: `musicVolume=30`, `SFXVolume=40`, `gameLanguage="english"`, `autoAim="On"`,
`fontSelection="NormalFont"`, `minimapSetting="AlwaysOn"`.

### `TechSettingsSaveData` (15 fields)

Fields: `setupFirstTime`, `lightingType`, `vSyncEnabled`, `softwareCursor`, `monitorNum`,
`resNum`, `fullScreen`, `fullScreenMode` (`UnityEngine.FullScreenMode`), `player1Controller`,
`player2Controller`, `player1Keyboard`, `player1Gamepad`, `player2Gamepad` (all
`ControllerScheme`), `currentVersion`, `saveSlot`.
Sample: `resNum=30`, `fullScreen=true`, `fullScreenMode=ExclusiveFullScreen`, `saveSlot=1`,
`currentVersion="v99i"`, `vSyncEnabled=false`, `lightingType="Full"`.

### `SaveTileData` (8 fields, `SaveTileData.cs`)

`Dictionary<string, WorldDataWall> saveWorldDataWall`, `WorldDataFloor`, `WorldDataObject`,
`WorldDataAgent`, `WorldDataItem`, `WorldDataLight`; `int streamingChunkObjectIDScattered`;
`List<QuestLight> questLights`. The `WorldData*` classes are in the schema file.

## 5. Backups and sample comparison

- `File.Replace` atomically swaps the temp file into place and moves the previous target to the
  backup path. The extra `BackupSavedGame` coroutine then rotates the backup into `…2.dat`
  (observed in code; sample files show the first/second backup pair on disk).
- Identical sample pairs: `GameSettings.dat` == `BackupGameSettings.dat`;
  `GameUnlocks.dat` == `BackupGameUnlocks.dat` (same SHA-256); `TechSettings.dat` backup copies
  have the same parsed values (sizes differ slightly; see manifest).
- `steam_autocloud.vdf` and `prefs` are included in sample hashes; `prefs` is parsed separately
  below.

## 6. `prefs` (Unity PlayerPrefs XML)

- File: `<base>/prefs`; XML root `<unity_prefs version_major="1" version_minor="1">` with
  `<pref name="…" type="…">value</pref>` elements.
- 29 prefs in the sample: 11 int, 1 JSON, 1 string, 6 text, 10 XML
  (`data/saves/prefs.parsed.json`, decoded payloads in `data/saves/prefs_decoded/`).
- `RewiredSaveData_ControllerAssignments`: base64 of JSON describing players 9999999 (keyboard +
  mouse) and 0–3 (keyboard/mouse assignments, no joysticks).
- `RewiredSaveData|…|dataType=CalibrationMap|…`: base64 XML (`CalibrationMap`).
- `RewiredSaveData|…|dataType=ControllerMap…`: base64 XML (`KeyboardMap`, `MouseMap`);
  `ControllerMap_KnownActionIds` entries are base64 comma-separated action-ID lists.
- `RewiredSaveData|…|dataType=InputBehavior|id=0` for Player1–Player4 and System: base64 XML
  (`InputBehavior`).
- Unity keys: `Screenmanager Fullscreen mode`/`Default`=1, resolution width/height 1920×1080
  (defaults 1024×768), use-native flags, window position, `UnitySelectMonitor=0`,
  `unity.cloud_userid` (32-hex), `unity.player_sessionid`, `unity.player_session_count` (`Mg==` = 2).
- `scripts/parse_prefs.py` is the parser; base64 strings are decoded to text/JSON/XML.

## 7. SaveDump helper and verification

- `scripts/SaveDump/SaveDump.cs` compiled with Mono `mcs` against the game DLLs. It restricts
  `BinaryFormatter` to game-shipped assemblies (`RestrictedBinder`), prevents cycles by reference
  identity, limits depth, and writes JSON plus text summary (`--text`).
- `scripts/run_savedumps.py` ran 12 files (4 primary + 8 backups): all exit 0, root types as
  listed above; summary `reports/save-dump-summary.json`; outputs `data/saves/*.json` and
  `data/saves/*.txt`.
- `CharacterPack.dat` is not included in the successful BinaryFormatter runs; see
  `05-characterpack-custom-content.md`.
- Sample SHA-256 manifests before/after are unchanged (`reports/verification.json`).

## 8. Observed / inferred / unresolved

- **Observed**: file names, paths, roots, field lists, sample values, backup rotation, prefs
  structure, 12/12 successful dumps, cross-version schema links.
- **Inferred**: lack of integrity checks (no signature/checksum field or code found); Steam cloud
  sync via Steam Auto-Cloud (VDF present, no explicit `SteamRemoteStorage`).
- **Unresolved / not in samples**: `WorldData.dat`, multiplayer host/client saves, custom
  characters/configs/chunk packs/campaigns, and live slots > 1. Their formats are documented from
  code and class fields; no sample files were available to deserialize.
