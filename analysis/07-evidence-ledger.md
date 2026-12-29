# 07 — Evidence ledger

Every claim in the docs maps to an artifact in the workspace. Confidence: **High** = directly
observed in files/IL/data; **Medium** = inferred from code or counts with a stated assumption;
**Low/Unresolved** = no sample/runtime evidence.

## A. Inputs, method, and integrity

| ID | Finding | Evidence | Confidence |
|---|---|---|---|
| E01 | Game is Streets of Rogue Steam app 512900, buildid 19266903, Unity 2022.3.60f1 (5f63fdee6d95), Linux x86_64 Mono | Steam install metadata/manifests; `globalgamemanagers`/inventory; `StreetsOfRogueLinux_Data/Managed`; earlier target check | High |
| E02 | Original install and sample saves were not modified; 14 live save-data files match sample hashes; runtime runs used isolated XDG roots and workspace game copies | `analysis/hashes-before-game.sha256` (239 files), `analysis/hashes-before-saves.sha256` (15 files: 14 save-side + CharacterPack.dat), after-manifests, `reports/live-save-snapshot.json` (8 non-save log/Analytics files recorded; all mtimes predate session start), `reports/runtime-validation.json` (safety/isolation), `reports/verification.json` | High |
| E03 | Static analysis plus isolated runtime validation with Steam/Galaxy/EOS native paths blocked; network scope is derived from filtered `ss` socket snapshots (not a packet capture) | `scripts/network_scan.py` reads local DLLs/source only; runtime logs show platform block events/patch labels and `lan-ss.txt` (filtered to 7777/Streets) captures the `*:7777` listener and `127.0.0.1` connection (`reports/runtime-validation.json`) | High |
| E04 | Decompiled source complete for 26 game assemblies; `src/raw` holds 7,805 `.cs` files plus 26 `.csproj` and 1 XML doc file (7,832 files), byte-identical to fresh `ilspycmd -p` output | `scripts/decompile_code.sh`, `logs/decompile.log`, `src/raw/<asm>/`, `analysis/src-raw-ilspy.sha256`, `reports/verification.json` | High |
| E05 | Metadata index: 11,422 types, 67,308 fields, 95,512 methods; 11,191 types resolve to decompiled source files (231 compiler-generated/embedded attribute types have no standalone `.cs` file) | `scripts/CodeIndex/Program.cs`, `analysis/02-code-index.jsonl`, `reports/code-index-summary.json`, `reports/verification.json` | High |
| E06 | `Assembly-CSharp` type counts reconcile with `ilspycmd -l c` | `analysis/ilspycmd-classes-Assembly-CSharp.txt` (2,127 lines: 2,125 `Class` lines, 2,122 unique, 2 tool-update banner lines); CodeIndex `Assembly-CSharp`: 4,246 TypeDefs = class 2,125 / struct 1,467 / delegate 427 / enum 209 / interface 18. After stripping generic arity, all 2,122 ILSpy names are in CodeIndex (0 missing); the 2,121 normalized names only in CodeIndex are exactly the non-class kinds; raw-name differences are generic/nested naming syntax and 3 duplicated ILSpy lines | High |
| E07 | Build check: 26/26 assemblies compile cleanly from a fresh `runtime/build-check-src` copy via 167 deterministic source patches plus 26 generated project files; `src/raw` remains unchanged | `scripts/build_check.py`, `reports/build-check.json`, `reports/build-check-patches.json`, `analysis/build-check-projects.json`, `analysis/src-raw-ilspy.sha256`, `logs/build_<asm>.log`; `Assembly-CSharp` and `Assembly-CSharp-firstpass` build with 0 errors | High |

## B. Assets, scenes, typed data

| ID | Finding | Evidence | Confidence |
|---|---|---|---|
| E08 | Unity data has 181,372 objects across 11 files, exact count match | `scripts/asset_inventory.py`, `analysis/03-assets-inventory.csv` (181,372 rows), `reports/inventory-summary.json` (`total_matches=true`, `expected_type_counts_match=true`); key counts: 48,751 MB, 2,997 MonoScript, 1,132 Texture2D, 1,082 Sprite, 419 AudioClip, 31 TextAsset, 14 Font, 0 Mesh | High |
| E09 | 2,997 MonoScripts: 2,247 mapped (all with source), 742 package/framework assemblies, 8 dangling | `analysis/monoscripts.jsonl`, `analysis/monoscripts-mapped.jsonl`, `reports/monoscripts-mapping-summary.json` | High |
| E10 | 48,365/48,751 MonoBehaviours decoded; 386 failures | `scripts/dump_monobehaviours.py`, `data/monobehaviours.jsonl.gz` (4.07 MB), `reports/monobehaviour-failures.json`: 386 = 178 ObjectSprite + 173 HardwareJoystickMap + 12 scene components + 2 AstarPath + 21 missing scripts | High |
| E11 | 365 failed components recovered via AssetRipper YAML (+2 already-decoded ObjectSprite blocks); 21 have no data | `scripts/retry_monobehaviours.py`, `data/monobehaviours_retry.jsonl.gz` (367 records, 0 errors), `reports/monobehaviour-retry-summary.json`: 12 exact path IDs in `MainGame.unity`, 173 joystick maps by name, 180 ObjectSprite prefab blocks (covers 178), 2 AstarPath prefab blocks | High |
| E12 | Extracted assets: 1,118 textures, 1,082 sprites, 419 WAV, 31 text, 14 fonts; 0 errors; 14 `Font Texture` 0×0 placeholders | `scripts/extract_assets.py`, `scripts/extract_audio.py`, `reports/asset-extraction-summary.json`, `reports/audio-extraction-summary.json`; filesystem counts in `assets/` | High |
| E13 | AssetRipper 2.0.0 export complete: 13,054 files, 4 scenes, 902 prefabs, 1,345 `.asset`, 1,115 PNG, 419 WAV, 31 TXT, 14 TTF, 3,019 `.cs` (2,936 Assembly-CSharp + 82 Assembly-CSharp-firstpass + 1 AssetRipper patch), 204 DLLs; installed binary SHA-256 and version receipt recorded (release archive not retained) | `logs/assetripper.log` (`Finished post-export`), `reports/tool-provenance.json`, `reconstructed/assetripper_unityproject/`, `analysis/assetripper-reconciliation.json` | High |
| E14 | 32 ScriptableObject classes, 13 with instances; 72 UnityPy + 173 AR retry = 245 SO instances; 25 table files | `scripts/extract_tables.py`, `data/scriptableobjects.jsonl.gz`, `data/tables/`, `data/data-tables-summary.json` | High |
| E15 | 8 Google2u localization tables hold 5,228 rows × 9 language columns | `data/tables/{Description,Item,Unlock,Dialogue,Interface,Agent,Object,StatusEffect}NameDB.json`; retry records from 12 level0 scene components | High |
| E16 | 31 TextAssets: 1 JSON, 16 badword regex lists, 1 empty, 10 text, 1 TLD list, 1 emoji list, 1 name list | `scripts/parse_textassets.py`, `data/textassets-index.json`, `assets/text/` | High |

## C. Saves, settings, prefs, custom content, CharacterPack

| ID | Finding | Evidence | Confidence |
|---|---|---|---|
| E17 | 12/12 save/backup samples deserialize with Mono BinaryFormatter (exit 0); roots/fields match code | `scripts/SaveDump/SaveDump.cs`, `scripts/run_savedumps.py`, `reports/save-dump-summary.json`, `data/saves/*.json`/`*.txt`; SaveGameData 151 fields, UnlockSaveData 20, SettingsSaveData 67, TechSettingsSaveData 15, SaveTileData 8 | High |
| E18 | Save schema has 37 classes reachable from save/custom-content roots | `analysis/save-schema.json` (`class_count: 37`, field lists) | High |
| E19 | Slot naming and paths: `""` for slot ≤1, `"N_"` for N>1; CloudData/BackupData layout; WorldData.dat at base path | `SessionDataBig.cs:714-729`, `SaveGame.cs`, `SaveLoad.cs`, `Unlocks.cs`, `SaveLoadStreaming.cs:805-848` | High |
| E20 | Backup rotation uses `Temp.dat` + `File.Replace` and delayed second backup coroutine | `SaveGame.cs:1535-1598`, `SaveLoad.cs:354-452`, `Unlocks.cs:584-630`; backup files present in samples and parsed 8/8 | High |
| E21 | `prefs` is Unity XML with 29 prefs; Rewired payloads decode to JSON/XML | `scripts/parse_prefs.py`, `data/saves/prefs.parsed.json`, `data/saves/prefs_decoded/` | High |
| E22 | `SteamGog.CloudSave` writes only for GOG Galaxy (`GalaxyInstance.Storage().FileWrite`); no `SteamRemoteStorage` calls found | `SteamGog.cs:574-600`; grep of source for Steam remote storage; sample `steam_autocloud.vdf` | High for code path; Medium for Steam Auto-Cloud inference |
| E23 | Character Pack DLC check uses Steam `BIsDlcInstalled(1285810)`, GOG `IsDlcInstalled(1138017190)`, or `File.Exists("Character Pack/CharacterPack.dat")` only; IL `DlcInstalled` has no `BinaryFormatter` | `SteamGog.cs:62-130`; `analysis/il-verify/SteamGog.il`, `analysis/il-verify-summary.json` (`DlcInstalled.has_BinaryFormatter=false`, `has_File_Exists=true`) | High |
| E24 | Six DLC characters are hard-coded (`Bouncer`, `Courier`, `Alien`, `Guard`, `Demolitionist`, `MechPilot`; `Guard2` in complete list) | `CharacterSelect.cs:271-313`, `AddDLCCharactersSeparate`; IL slice `CharacterSelect.il`; `transform-summary.json` | High |
| E25 | CharacterPack.dat: 390,260 B, SHA-256 `02a26c32…`, root `CharacterPackData`, declared name len 12 vs actual 17, 149 members = SaveGameData minus `copsDontCare`,`mechHealth`, type enums `{7:68,3:24,6:21,32:20,4:13,1:3}`, 0 bytes count 0 / 0x20 count 169,493, longest text at 118,148 | `scripts/decode_characterpack.py`, `data/characterpack/transform-summary.json`, `data/characterpack/CharacterPack.{naive_inverse,repaired}.dat` | High |
| E26 | CharacterPack.dat is not directly BinaryFormatter-loadable; repaired header still fails; transform 0x00→0x20 is lossy; `CharacterPackData` type is absent from all 26 assemblies | `decode_characterpack.py` output (`binaryformatter_deserializable=false`, `invertible=false`); CodeIndex search 0 hits for `CharacterPackData` | High for observed; Medium for interpretation as placeholder marker |
| E27 | Custom content classes/paths: `SaveCharacterData` (22 fields) in `CloudData/Characters/<name>/<name>.dat`; `ConfigSaveData` (3) in `CloudData/{RewardConfigs,TraitConfigs,MutatorConfigs}/<name>.dat`; `ChunkPackData` (6)/`ChunkData` (7) in `ChunkPacks/...`; `CampaignData` (20)/`LevelData` (13) in `Campaigns/...`; all BinaryFormatter | `CharacterCreation.cs:5807-5940`, `SaveConfigs.cs`, `LevelEditor.cs:5484/5867/9331`, class files, `analysis/save-schema.json` | High |
| E28 | Workshop import decodes `CampaignData` → `ChunkPackData` → `SaveCharacterData` in order and copies to `CampaignDownloads/`, `ChunkPackDownloads/`, `CloudData/Characters/` | `SteamGog.cs:844-965`; IL `CopyWorkshopItems` has one `castclass` for each of the three types (`analysis/il-verify-summary.json`) | High |

## D. Network and platform

| ID | Finding | Evidence | Confidence |
|---|---|---|---|
| E29 | Mirror catalogue: 82 NetworkBehaviours (10 game), 659 RPC/callback methods (464 game), 176 SyncVars (140 game), 28 NetworkMessage types (0 game), 8 Server/Client callbacks | `scripts/network_scan.py`, `analysis/network-catalog.json`; counts consistent with CodeIndex | High |
| E30 | RPC direction counts: 266 Command, 246 ClientRpc, 19 TargetRpc, 87 ServerCallback, 41 ClientCallback; 652 default reliable channel, 5 channel `1`, 2 channel `0` | `analysis/network-catalog.json` summary and `rpc_methods[]` | High |
| E31 | `ObjectMult` family has 13 classes; `ObjectMult` has 425 RPC/callback methods and 31 SyncVars; generated `Cmd...`/`Rpc...` methods exist | `analysis/network-catalog.json`, `analysis/il-verify/ObjectMult.il` (4.23 MB), IL check `CmdAttackMeleeObject`/`RpcAttackMeleeObject` and attribute counts 212/198/31 | High |
| E32 | Transports/managers: `NetworkManagerUWP` prefab (sendRate 30, maxConnections 4, offline/online scene MainGame, transport fields), `NetworkManagerKCP` (KcpTransport port 7777, NoDelay 1, Timeout 10000), `NetworkManagerKCPSim`; LAN default port 7777 | `Assets/GameObject/NetworkManager*.prefab` (AR export), `NetworkManagerUWP.cs:227-232`, `MenuGUI.cs:4129/4137`, `GameController.cs:1124-1127/2258-2270` | High |
| E33 | Platform APIs mapped: Steam (SteamManager, DLC, Matchmaking, Friends, UserStats, UGC, language), GOG Galaxy (hardcoded client credentials, auth/lobby/storage), EOS (`EOSLobby`, bindings), UWP/GDK/PS, Twitch IRC | `SteamManager.cs`, `SteamGog.cs`, `GalaxyManager.cs`, `EOSLobby.cs`, `NetworkManagerUWP.cs`, `TwitchChatServerConnection.cs:21-28`, platform DLLs | High |
| E34 | 176 unique URLs/endpoints extracted from DLLs (ASCII+UTF-16LE) and source; categories 10 steam, 7 official, 2 discord, 3 twitch, 3 mailchimp/forms, 2 google-forms, 149 other (mostly library docs) | `scripts/network_scan.py`, `analysis/network-urls.json` | High |

## E. IL verification and final checks

| ID | Finding | Evidence | Confidence |
|---|---|---|---|
| E35 | 13/13 critical types IL-verified: SaveGame, SaveLoad, Unlocks, SaveLoadStreaming, SaveConfigs, CharacterCreation, CharacterSelect, SteamGog, GameController, StartScreen, BetweenLevels, LoadLevel, ObjectMult | `scripts/il_verify.py`, `analysis/il-verify-summary.json`, `analysis/il-verify/*.il` (assembly IL 91,222,726 B + slices) | High |
| E36 | SaveDump exited 0 on all 12 samples; CharacterPack and dangling MonoScripts documented; 21 missing-script MonoBehaviours have no data | `reports/save-dump-summary.json`, `reports/monobehaviour-failures.json`, `reports/monobehaviour-retry-summary.json` | High |
| E37 | All deliverable checks pass and originals unchanged | `scripts/verify.py`, `reports/verification.json`, `analysis/hashes-after-{game,saves}.sha256` | High |

## F. Runtime validation (BepInEx, isolated)

| ID | Finding | Evidence | Confidence |
|---|---|---|---|
| E38 | BepInEx 5.4.23.6 loads the validation plugin; 44 Harmony patches apply with 0 failures; Steam restart/init and EOS initialize/lobby-start block events fire, while Galaxy patch labels are installed with `usingGalaxy=false` and 0 `blocked_galaxy` events | `runtime/bepinex-validation/logs/{observe,save,host,client}.jsonl` (`patches_applied`, `blocked_*`), `reports/runtime-validation.json` R01, `analysis/09-runtime-validation.md` | High |
| E39 | Isolated boot reaches the main menu with sample settings/unlocks loaded (`offlineSaveValid=2`, `onlineHostSaveValid=1`, `onlineClientSaveValid=1`, `unlocksCount=534`, `nuggets=33`, `deaths=2`, `wins=0`, `gamesPlayed=2`); `usingSteam`/`usingSteamReal`/`usingGalaxy`/`usingGog` are false | `runtime/bepinex-validation/logs/observe.jsonl` (`menu_ready`, `final_snapshot`), `reports/runtime-validation.json` R02 | High |
| E40 | `RestoreGame` loads `CloudData/SavedGame.dat` (curLevel 6 → 7, Hacker, health 74/80, gameCode `08/02/2026 06:33:23`) and reaches `loadComplete=true`; `SaveSettings`, `SaveUnlockData`, `SaveTechSettings`, and `SaveGame.Save` write the expected files and rotate backups | `runtime/bepinex-validation/logs/save.jsonl` (`savegame_load2_returned`, `level_loaded`, `save_files_state`), `reports/runtime-validation.json` R03 | High |
| E41 | SaveDump confirms persisted mutations: SavedGame `health[1]=55`, `healthMax[1]=100`, `firstName[1]=ValTest`, `curLevel=7`; GameSettings `musicVolume=55`, `SFXVolume=65`, `autoAim=Off`; GameUnlocks `nuggets=1337`, `totalDeaths=9`, `totalWins=3`, `totalGamesPlayed=4`; TechSettings `fullScreen=true`/`ExclusiveFullScreen`; WorldData root `SaveTileData` contains the runtime marker | `data/runtime/{SavedGame,GameSettings,GameUnlocks,TechSettings,WorldData}.json`, `reports/runtime-validation.json` dumps/R04 | High |
| E42 | `SaveLoadStreaming.SaveTiles`/`LoadTiles` round-trip restores key `runtime,validation` with wall x `[11,33]`, y `[22,44]`, destroyed `[false,true]`, types `[Wood,Door]` and the object marker | `runtime/bepinex-validation/logs/save.jsonl` (`worlddata_roundtrip`), `data/runtime/WorldData.json`, `reports/runtime-validation.json` R05 | High |
| E43 | LAN host uses `kcp2k.KcpTransport` on UDP 7777, accepts a local connection plus a remote `127.0.0.1` connection, adds 2 players, and reaches `loadComplete=true` with playerAgent Hobo, `multiplayerMode=true`, `serverPlayer=true`; `ss` shows `*:7777` listening | `runtime/bepinex-validation/logs/host.jsonl` (`host_success`), `lan-ss.txt`, `reports/runtime-validation.json` R06 | High |
| E44 | LAN client connects to `127.0.0.1:7777` over KcpTransport, reaches `loadComplete=true` with playerAgent Hobo, `multiplayerMode=true`, `serverPlayer=false`, and writes `CloudData/SavedGameClient.dat` (`invalidate=false`, `multiplayerMode=true`, `curLevel=1`); host writes `SavedGameHost.dat` (`invalidate=true`, `curLevel=0`); `StopHost` triggers client disconnect | `runtime/bepinex-validation/logs/{host,client}.jsonl`, `data/runtime/{SavedGameHost,SavedGameClient,HostGameSettings,ClientGameSettings}.json`, `reports/runtime-validation.json` R07 | High |
| E45 | Per-role snapshot error counts, gamelog error/exception lines and categories, exception types, and harness error event counts are computed from the logs in `reports/runtime-validation.json` R08 and `analysis/09-runtime-validation.md`; the report lists any `action_error`/`update_error` events and EOS exception/error lines found in the current logs | `runtime/bepinex-validation/logs/{observe,save,host,client}.{jsonl,gamelog}`, `reports/runtime-validation.json` R08 | High |
| E46 | Runtime validation limits: network scope is derived from filtered `ss` snapshots in `lan-ss.txt` (not a packet capture); the runs do not exercise external network play, Steam/Galaxy/EOS service tests, lobby matchmaking, or a full gameplay session; LAN runs windowed because Mirror treats a null graphics device as headless and auto-starts a server; original install/live saves unchanged per report hash checks | `reports/runtime-validation.json` R09 and safety hash checks, `analysis/09-runtime-validation.md`, `reports/verification.json` | High |

## Observed / inferred / unresolved (summary)

- **Observed**: all counts, hashes, paths, field lists, sample values, IL strings/calls, file
  layouts, extraction results, URL list, DLC marker behavior, custom-content encodings; isolated
  runtime boot/menu, save/load and WorldData round-trip, and loopback LAN host/client behavior.
- **Inferred**: absence of save integrity checks; Steam Auto-Cloud for Steam builds; CharacterPack.dat
  as a legacy/placeholder marker; build-check repairs address ILSpy decompiler artifacts (167
  source patches plus 26 generated project files, verified by clean 26/26 builds while `src/raw`
  stays at fresh ILSpy hashes);
  `NetworkManagerUWP` default transport identity not needed for behavior map.
- **Unresolved**: exact original byte stream of CharacterPack.dat before 0x00→0x20 transform;
  runtime behavior of external platforms/lobbies and custom content (only loopback LAN and
  offline save/load were exercised); missing sample custom-content files; contents of the 21
  missing-script components; native plugin internals (UnityPlayer/Steamworks native code); full
  buildable Unity project.
