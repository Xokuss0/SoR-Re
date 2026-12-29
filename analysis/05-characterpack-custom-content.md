# 05 — CharacterPack.dat, DLC, and custom content formats

## 1. Character Pack DLC loader (observed + IL-verified)

`SteamGog.DlcInstalled("CharacterPack")` (`SteamGog.cs:62-130`) is the only code path that checks
for the DLC:

1. If `gc.usingGalaxy && gc.usingGog`: call `GalaxyInstance.Apps().IsDlcInstalled(1138017190uL)`.
2. If `gc.sessionDataBig.usingSteamReal`: call `SteamApps.BIsDlcInstalled((AppId_t)1285810u)`.
3. Fallback: `File.Exists(Path.GetFullPath(".") + "/Character Pack/CharacterPack.dat")`; on Mac
   also `StreetsOfRogueMac.app/Character Pack/CharacterPack.dat` and
   `Streets of Rogue.app/Character Pack/CharacterPack.dat`.

The file is **only checked for existence**; the return value sets `GameController.dcContent = true`
and `sessionDataBig.dcContent = true` (`GameController.cs:1805-1809`). No `BinaryFormatter`,
`File.Read*`, or loader call touches the file's contents.

IL verification (`analysis/il-verify/SteamGog.il`; slice check in
`analysis/il-verify-summary.json`): `DlcInstalled` is 7,040 IL bytes, contains `File::Exists` and
`"Character Pack/CharacterPack.dat"`, and contains **no** `BinaryFormatter`.

DLC characters are hard-coded in `CharacterSelect.cs`:

- `AddDLCCharactersSeparate()` (`CharacterSelect.cs:305-313`) adds `Bouncer`, `Courier`, `Alien`,
  `Guard`, `Demolitionist`, `MechPilot`.
- The normal init block (`CharacterSelect.cs:271-279`) adds the same six when
  `GameController.gameController.dcContent` is true; `slotAgentTypesComplete` also adds `Guard2`
  when DLC is active.
- `GameController` shows/hides the DLC banner and `MenuGUI`/`SaveGame` check `dcContent` for
  DLC character availability; a save with DLC characters is rejected when `dcContent` is false
  (`SaveGame.cs:695`).

## 2. CharacterPack.dat byte-level analysis

Source sample: `samples/dlc/CharacterPack.dat` (copy of the game file). Size 390,260 bytes;
SHA-256 `02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec`.
Summary in `data/characterpack/transform-summary.json`; script `scripts/decode_characterpack.py`.

### Header / structure (observed)

First bytes:

```
20 01 20 20 20 ff ff ff ff 01 20 20 20 20 20 20 20 20 0c 02 20 20 20
0f 41 73 73 65 6d 62 6c 79 2d 43 53 68 61 72 70 05 01 20 20 20
0c 43 68 61 72 61 63 74 65 72 50 61 63 6b 44 61 74 61 95 20 20 20 ...
```

- Root record class name: `CharacterPackData`.
- Declared class-name length byte: `0x0c` (12), while `"CharacterPackData"` is 17 bytes. This
  mismatch alone makes the stream invalid for standard `BinaryFormatter`.
- Assembly name string appears as `Assembly-CSharp` (0x0f followed by 15 bytes; note the preceding
  name length is also corrupted-looking because every `0x00` byte in the stream appears as
  `0x20`).
- Member count: 149. The 149 member names were read directly from the stream; they match the
  current `SaveGameData` member list (151 fields) minus exactly `copsDontCare` and `mechHealth`
  (no extra members).
- Member type-enum bytes (offset 2250..): `{7: 68, 3: 24, 6: 21, 32: 20, 4: 13, 1: 3}`. Enum 7
  (PrimitiveArray), 3 (SystemClass), 6 (StringArray), 1 (Primitive), 4 (Class) are normal NRBF
  BinaryTypeEnum values; byte `32` (`0x20`) is where a `0` (Null) would be expected after the
  global byte transform below.
- Longest natural-language run at offset 118,148:
  `"  8Gives you just about any item your little heart desires."`; other readable strings exist
  in the payload.

### Byte transform and invertibility (observed)

- The file contains 169,493 `0x20` bytes and **zero** `0x00` bytes. Every `0x00` byte of a
  normal NRBF stream appears stored as `0x20`, while genuine `0x20` bytes (spaces in strings) also
  remain `0x20`. The transform is lossy/ambiguous and cannot be inverted exactly without knowing
  which spaces are structural zeros versus string data.
- Working copies produced:
  - `data/characterpack/CharacterPack.naive_inverse.dat` — every `0x20` mapped back to `0x00`
    (SHA-256 `9ffdaf3b794f1561ea8ce66ff2c75d4118b8f96985a81469d3ca99bb302e092e`).
  - `data/characterpack/CharacterPack.repaired.dat` — naive inverse plus class-name length byte
    corrected to `0x11` (17) (SHA-256 `6deef970273c585f40abda52e0a9f9fea369086c04445deaa780fe30300d24e0`).
- Mono `BinaryFormatter` still fails on the repaired copy (`DecoderFallbackException` /
  `ArgumentOutOfRangeException`), consistent with the lossy 0x20/0x00 ambiguity and the fact that
  the root class has no deserializer in the shipped code.
- `CharacterPackData` does not exist as a type in any of the 26 decompiled assemblies
  (`analysis/02-code-index.jsonl` contains no such type). The record resembles a legacy or
  placeholder `SaveGameData`-shaped payload, not an active data format.
- **Conclusion**: on the tested Linux Steam build, `Character Pack/CharacterPack.dat` is a DLC
  marker/presence file. Functional DLC content (six characters) is built into the game code and
  enabled by `dcContent` from Steam/GOG ownership checks or the file-existence fallback.

## 3. Other custom content formats

All are Mono `BinaryFormatter` files under `Application.persistentDataPath`; none were present in
`Character Pack` or in the save samples, so schemas and paths come from code and IL verification.

### Custom characters (`SaveCharacterData`, 22 fields)

Fields: `characterName`, `characterDescription`, `bodyType`, `bodyColorName`, `hairType`,
`hairColorName`, `facialHair`, `skinColorName`, `legsColorName`, `eyesType`, `eyesColorName`,
`endurance`, `strength`, `accuracy`, `speed`, `specialAbility`, `bigQuest`, `traits` (list),
`items` (list), `startingHeadPiece`, `exceededPoints`, `publishedFileID`
(`Steamworks.PublishedFileId_t`).

- Save: `CharacterCreation.SaveCharacter()` (`CharacterCreation.cs:5807`); serialize via
  `BinaryFormatter` into `CloudData/Characters/<name>/<name>.dat` (or `Temp.dat` then
  `File.Replace`, backup to `BackupData/Backup<name>.dat`; backup coroutine rotates to
  `Backup<name>2.dat`). Calls `gc.steamGog.CloudSave(...)` and updates
  `sessionDataBig.customCharacterSlots[slot]`.
- Load: `LoadCharacterLight` / `LoadCharacter` (`CharacterCreation.cs:5973`, `6083`, `6127`),
  reading `CloudData/Characters/<name>/<name>.dat`, fallback `BackupData/Backup<name>2.dat`.
- `UnlockSaveData.customCharacterSlots` holds 16 slot names (`List<string>`, all empty in sample).
- Models also carry `publishedFileID` for Workshop-published characters.

### Reward/Trait/Mutator configs (`ConfigSaveData`, 3 fields)

`configName`, `configType`, `activeElements` (`List<string>`). `configType` values observed in
code: `RewardConfigs`, `TraitConfigs`, `MutatorConfigs` (menu/agent interactions and
`SaveConfigs.SaveElements`/`LoadElements`).

- Path: `CloudData/<configType>/<name>.dat`; `SaveConfigs.SaveConfig2()` serializes via
  `BinaryFormatter` to `Temp.dat`, `File.Replace(..., BackupData/Backup<name>.dat)`, backup
  coroutine (`SaveConfigs.cs:37-105`, `214`), `CloudSave`.
- Load: `LoadConfig`/`LoadConfig2` (`SaveConfigs.cs:178`, `234`), scans
  `CloudData/<configType>/` (`OpenLoadConfig` at line 387), reads each `.dat` and filters by
  `configType`.
- Console storage prefixes names with `RC_`.

### Chunk packs (`ChunkPackData`, 6 fields) and chunks (`ChunkData`, 7 fields)

`ChunkPackData`: `chunkPackName`, `chunkPackDescription`, `chunkList` (`List<ChunkData>`),
`publishedFileID` (`PublishedFileId_t`), `publishedFileName`, `versionNum`.

`ChunkData`: `chunkName`, `shape` (int), `description`, `functionType`, `spawnerList`
(`List<SpawnerBasic>`), `customCharacterList` (`List<SaveCharacterData>`), `userCreated` (bool).

- Path: `ChunkPacks/<chunkPackName>/<chunkPackName>.dat`; created/read by `LevelEditor.SaveChunkPack`
  and `RefreshChunkPacks`/`LoadChunkPack` logic (`LevelEditor.cs:5867-5890`, `2629-2660`,
  `2086-2110`). LevelEditor saves via `BinaryFormatter`; extracted packs also use
  `ChunkPacks/`.
- Downloads: Workshop copies go to `/ChunkPackDownloads/<item>/` (`SteamGog.CopyWorkshopItems`,
  `SteamGog.cs:844-965`); UI menu types `LoadChunkPackDownloads`.

### Campaigns (`CampaignData`, 20 fields; `LevelData`, 13 fields)

`CampaignData`: `campaignName`, `campaignDescription`, `numLevels`, `levelNameList`,
`levelThemeList`, `levelList` (`List<LevelData>`), `chunkPackToCampaignList`
(`List<ChunkPackData>`), `mutatorList`, `useOnlyChunkPacks`, `character`…`character4`,
`customCharacterData`…`customCharacterData4` (`SaveCharacterData`), `publishedFileID`,
`publishedFileName`, `versionNum`.

`LevelData`: `levelName`, `levelTitle`, `chunkList` (`List<ChunkData>`), `chunkTiles`
(`List<LevelEditorTileChunk>`), `levelFeatures`, `levelMutators`, `levelDisaster`, `levelMusic`,
`levelDifficulty`, `randomizeLevelContent`, `randomizeQuests`, `allowTeleport`, `levelTheme`.

- Path: `Campaigns/<campaignName>/<campaignName>.dat`; `LevelEditor.LoadCampaignData` and campaign
  save code (`LevelEditor.cs:5484-5492`, `9331-9358`, `1979`, `2185`, `2284`).
- Downloads: Workshop copies go to `/CampaignDownloads/<item>/`.

### Workshop integration (observed + IL-verified)

- `SteamGog.CopyWorkshopItems()` (`SteamGog.cs:844-965`) enumerates
  `SteamUGC.GetNumSubscribedItems`/`GetSubscribedItems`/`GetItemInstallInfo`; for each `.dat` in
  the Workshop folder it tries `BinaryFormatter.Deserialize` in order:
  `CampaignData` → `/CampaignDownloads/`; on failure `ChunkPackData` →
  `/ChunkPackDownloads/`; on failure `SaveCharacterData` → `/CloudData/Characters/`. It then
  copies the item's files into `<base><dir>/<itemName>/` (checking timestamps) and sets
  `sessionDataBig.copiedWorkshopItems = true`.
- IL verification for `CopyWorkshopItems` (17,499 IL bytes) finds one `castclass` each for
  `CampaignData`, `ChunkPackData`, `SaveCharacterData` (`analysis/il-verify-summary.json`).
- Publishing: `SteamGog.CreateItem`, `StartItemUpdate`, `SetItemContent`, `SetItemPreview`,
  `SetItemTags`, `SubmitItemUpdate` use Steam UGC (`SteamUGC`, `SteamAPICall_t`); item page opened
  via `steam://url/CommunityFilePage/` (`SteamGog.cs:611-843`).
- `OnItemInstalled` only logs the installed item ID (`SteamGog.cs:967-974`).

## 4. Observed / inferred / unresolved

- **Observed**: DLC checks and hard-coded characters; CharacterPack.dat size/hash/header/member
  names/type enums/byte counts; transform ambiguity; BinaryFormatter failures on repaired copy;
  custom content classes, paths, backup patterns, Workshop copy/deserialization order; IL checks.
- **Inferred**: CharacterPack.dat is a placeholder/legacy save-shaped marker not consumed beyond
  existence; 0x00→0x20 byte transform is deliberate obfuscation or corruption; original
  un-transformed file cannot be reconstructed exactly (genuine spaces make the inverse lossy).
- **Unresolved**: intended semantics of the 149-member CharacterPack.dat payload; no sample of
  custom characters/configs/chunk packs/campaigns/Workshop downloads to deserialize and verify
  runtime behavior; no GOG/UWP/GDK runtime test of DLC paths.
