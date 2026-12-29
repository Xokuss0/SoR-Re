# Subsystem 02 — Saves and loading

## Serialization mechanism

- `BinaryFormatter` (Mono 6.12) over `[Serializable]` classes; roots `SaveGameData`,
  `UnlockSaveData`, `SettingsSaveData`, `TechSettingsSaveData`, `SaveTileData`; custom content
  `SaveCharacterData`, `ChunkPackData`, `CampaignData`, `ConfigSaveData`.
- All save paths derive from `Application.persistentDataPath`
  (`~/.config/unity3d/Streets of Rogue/Streets of Rogue` on Linux) with `CloudData/` for primary
  files and `BackupData/` for backups. Save slot prefix from `SessionDataBig.GetSaveSlotText()`:
  empty for slot 1, `<N>_` for slot N > 1.

## Code paths

| Operation | Code | Path / behavior |
|---|---|---|
| Save game | `SaveGame.Save` (`SaveGame.cs:503-600`, `1535-1573`) | `CloudData/<slot>SavedGame[Host].dat`, `Temp.dat` → `File.Replace` → backup rotation → `CloudSave` |
| Load game | `SaveGame.Load`/`Load2`/`IsValid2` (`SaveGame.cs:635-700`, `803-880`) | primary file, `secondTry` reads `BackupData/<slot>BackupSavedGame2.dat`; LZ? none; validates multiplayer/DLC flags |
| Multiplayer client save | `SaveGame.LoadClient`/`CreateSavedGameClient` | `SavedGameClient.dat`, `BackupSavedGameClient2.dat` |
| Settings | `SaveLoad.SaveSettings`/`LoadSettings` | `CloudData/<slot>GameSettings.dat`, `BackupData/<slot>BackupGameSettings[2].dat` |
| Tech settings | `SaveLoad.SaveTechSettings`/`LoadTechSettings` | base-path `TechSettings.dat`, `BackupData/BackupTechSettings[2].dat` |
| Unlocks | `Unlocks.SaveUnlockData`/`LoadUnlockData` | `CloudData/<slot>GameUnlocks.dat`, `BackupData/<slot>BackupGameUnlocks[2].dat` |
| Streaming world | `SaveLoadStreaming.SaveTiles`/`LoadTiles` (`805-848`) | base-path `WorldData.dat` (`SaveTileData`) |
| Character save | `CharacterCreation.SaveCharacter`/`LoadCharacter*` (`5807`, `5973-6155`) | `CloudData/Characters/<name>/<name>.dat` |
| Configs | `SaveConfigs.SaveConfig2`/`LoadConfig` (`37-105`, `178`, `234`, `387`) | `CloudData/<configType>/<name>.dat` |
| Chunk packs / campaigns | `LevelEditor.SaveChunkPack`, `LoadCampaignData` (`5484`, `5867`, `9331`) | `ChunkPacks/<name>/<name>.dat`, `Campaigns/<name>/<name>.dat` |
| Workshop import | `SteamGog.CopyWorkshopItems` (`844-965`) | copies downloaded items to `CampaignDownloads/`, `ChunkPackDownloads/`, `CloudData/Characters/` |

## Backup rotation (observed)

`BinaryFormatter` writes to `Temp.dat`; `File.Replace(temp, target, BackupData/…Backup….dat)`
atomically replaces target and creates/updates backup 1. A delayed coroutine writes a second
copy via `BackupData/Temp.dat` and `File.Replace(..., BackupFile, BackupFile2.dat)`. Samples
contain the resulting pairs for SavedGame, GameUnlocks, GameSettings and TechSettings.

## Cloud sync

`SteamGog.CloudSave` only writes through GOG Galaxy local storage and returns early for other
platforms. `steam_autocloud.vdf` in the sample CloudData directory is consistent with Steam
Auto-Cloud handling Steam builds (inferred). No explicit `SteamRemoteStorage` call was found.

## Sample verification

12/12 sample files deserialized (`reports/save-dump-summary.json`); schema captured in
`analysis/save-schema.json` (37 classes); details and values in
`analysis/04-formats-save-settings.md`. Live save directory was not modified; after-hashes match
before-manifests.

## Runtime confirmation and gaps

Isolated BepInEx validation (workspace copies and isolated XDG roots) confirmed `RestoreGame`
loading `SavedGame.dat`, `SaveSettings`,
`SaveUnlockData`, `SaveTechSettings`, `SaveGame.Save`, backup rotation, and a `SaveTiles`/
`LoadTiles` round-trip through `WorldData.dat`; the LAN run wrote `SavedGameHost.dat` and
`SavedGameClient.dat` (`analysis/09-runtime-validation.md`, `reports/runtime-validation.json`).
Custom characters/configs/chunk packs/campaigns and slot > 1 files were absent from samples and
were not exercised at runtime; their formats are from code and schema only.
