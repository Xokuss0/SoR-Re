# 09 — Runtime validation (BepInEx, isolated)

This document is generated from `reports/runtime-validation.json` by `scripts/record_runtime_validation.py`; every runtime claim, finding, network-scope statement and safety flag is derived from the recorded logs, SaveDump outputs, isolated XDG roots and before/after hash checks.

- Evidence timestamp: `2026-12-16T21:39:51Z` (latest raw-evidence mtime)
- Scope: Isolated BepInEx 5.4.23.6 runtime validation of Streets of Rogue (Unity 2022.3.60f1 Mono): boot/menu, save/load + WorldData round-trip, and LAN host/client validation.
- Network scope from captured socket evidence: captured ss listener *:7777 (process=StreetsOfRogueL); captured connected socket path(s): 127.0.0.1:50621 -> 127.0.0.1:7777; captured non-wildcard endpoints are loopback addresses: 127.0.0.1; lan-ss.txt has 23 ss sample block(s) and 9 parsed socket line(s) filtered to port 7777/StreetsOfRogueL; no packet-capture files are present in the logs directory.
- Safety flags: `original_game_install_modified=false`, `live_save_dir_modified=false`, `sample_saves_modified=false`.

Machine-readable evidence: `reports/runtime-validation.json`; summary log: `logs/runtime-validation.log`; raw logs: `runtime/bepinex-validation/logs/`; dumps: `data/runtime/`.

## 1. Tooling, isolation and hash checks

| Item | Value |
|---|---|
| BepInEx runtime | `5.4.23.6` Linux x64; archive runtime/bepinex-validation/download/BepInEx_linux_x64_5.4.23.6.zip (646739 B, SHA-256 `f8ac87a97fb1ef85451c04ace1fddb7dd7eb0b079c179b989d6bc462c98bd365`) |
| Plugin | SoR Runtime Validation v1.0.0; source `runtime/bepinex-validation/plugin-src/SoRRuntimeValidation.cs` (SHA-256 `d6509fe437a5eaf4f90cccd9967012fe46da342aafb6354258a72a5080840456`); DLL `runtime/bepinex-validation/plugin-out/SoRRuntimeValidation.dll` (66048 B, SHA-256 `c727289be3d09daba99de189e286c3b533716649c5186eb5e4805787b7d9d0af`) |
| Harmony patches | applied per run {"client": 44, "host": 44, "observe": 44, "save": 44}; failed per run {"client": 0, "host": 0, "observe": 0, "save": 0}; failed union [] |
| Unity version from `plugin_loaded` | `2022.3.60f1` |
| Game copies | ["game-observe", "game-save", "game-host", "game-client"] |
| Isolated XDG roots | ["runtime/bepinex-validation/xdg-observe", "runtime/bepinex-validation/xdg-save", "runtime/bepinex-validation/xdg-host", "runtime/bepinex-validation/xdg-client"] |
| Plugin-logged `expectRoot` | ["/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-observe", "/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-save", "/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-host", "/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-client"] |
| Plugin-logged `persistentDataPath` | ["/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-observe/unity3d/Streets of Rogue/Streets of Rogue", "/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-save/unity3d/Streets of Rogue/Streets of Rogue", "/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-host/unity3d/Streets of Rogue/Streets of Rogue", "/home/dadounipattate/SoR-RE/runtime/bepinex-validation/xdg-client/unity3d/Streets of Rogue/Streets of Rogue"] |
| Prefs edits in isolated roots | top-level {"Screenmanager Fullscreen mode": 3, "Screenmanager Resolution Height": 540, "Screenmanager Resolution Use Native": 0, "Screenmanager Resolution Width": 960}; consistent across roles true |
| Launch batch flags by role | {"client": [], "host": [], "observe": ["-batchmode", "-nographics"], "save": ["-batchmode", "-nographics"]}; LAN windowed true |
| Launch flags by role | {"client": [], "host": [], "observe": ["-batchmode", "-nographics"], "save": ["-batchmode", "-nographics"]} |

Hash checks (before-session manifests compared with current original/sample/live files):

| Check | Files checked | Missing | Mismatched | Unchanged |
|---|---:|---|---|---|
| Original game install | 239 | 0 | 0 | true |
| Workspace sample saves | 15 | 0 | 0 | true |
| Live save directory | 14 | 0 | 0 | true |

Platform-block counts from parsed log events and applied patch labels:

| Platform block field | Value |
|---|---|
| `eos_initialize_blocked` | 1 |
| `eos_lobby_start_blocked` | 1 |
| `eos_tick_prefix_installed` | true |
| `galaxy_blocked_events` | 0 |
| `galaxy_prefix_installed` | true |
| `steam_init` | 4 |
| `steam_manager_initialized` | false |
| `steam_restart` | 4 |

At startup the plugin logs `expectRoot` and `persistentDataPath` and refuses to run if `persistentDataPath` is outside the expected isolated XDG root; these values are shown above from `plugin_loaded` and final snapshots. Steam/Galaxy/EOS native paths are handled by the logged patch labels and block events listed in R01.

## 2. Observe run — boot and main menu

Log: `runtime/bepinex-validation/logs/observe.jsonl`; exit 0; 21 events; patches applied 44, failed 0; gamelog error lines 1, exception lines 0.

- `menu_ready`: `menuGUI.onMenu=true`, `offlineSaveValid=2`, `onlineHostSaveValid=1`, `onlineClientSaveValid=1`, `loaded=true`, `loadedUnlockData=true`, `unlocksCount=534`, `nuggets=33`, `totalDeaths=2`, `totalWins=0`, `totalGamesPlayed=2`.
- `final_snapshot`: scene MainGame, `usingGalaxy=false`, `usingGog=false`, `usingSteam=false`, `usingSteamReal=false`, `steamInitialized=false`, `gameLogErrors=1`, `gameLogExceptions=0`.
- Steam manager awake: {"initialized": false, "m_bInitialized": false}; load returns: `load_tech_settings` {"foundFile": true, "fullScreen": true, "fullScreenMode": "ExclusiveFullScreen", "lightingType": "Full", "loadedTechSettings": true, "saveSlot": 1, "secondTry": false, "vSyncEnabled": false, "version": "v99i"}, `load_settings` {"SFXVolume": 40, "autoAim": "On", "fontSelection": "NormalFont", "foundFile": true, "gameLanguage": "english", "loadedSettings": true, "minimapSetting": "AlwaysOn", "musicVolume": 30, "secondTry": false}, `load_unlocks` {"finishedTutorial": true, "foundFile": true, "loadedUnlockData": true, "nuggets": 33, "saveSlot": 1, "secondTry": false, "totalDeaths": 2, "totalGamesPlayed": 2, "totalWins": 0, "unlocksCount": 534, "viewedReadThis": true}.

## 3. Save/load run

Log: `runtime/bepinex-validation/logs/save.jsonl`; exit 0; 42 events; patches applied 44, failed 0; gamelog error lines 1, exception lines 0.

- `savegame_load2_returned`: {"agentName1": "Hacker", "curLevel": 6, "firstName1": "", "foundFile": true, "gameCode": "08/02/2026 06:33:23", "health1": 74, "healthMax1": 80, "isMultiplayer": false, "loadedGame": true, "loadingSavedGame": true, "randomSeedLetter": "xhbwcmkz", "randomSeedNum": -1710104707, "secondTry": false}
- `level_loaded`: `loadComplete=true`, `loadCompleteEarly=true`, `playerAgentName=Hacker`, `multiplayerMode=false`, `serverPlayer=true`.
- `save_actions_prepared`: {"SFXVolume": 65, "autoAim": "Off", "firstName1": "ValTest", "health1": 55, "healthMax1": 100, "musicVolume": 55, "nuggets": 1337, "totalDeaths": 9, "totalGamesPlayed": 4, "totalWins": 3}

### WorldData round-trip

| Check | Value |
|---|---|
| `afterSave` | {"agentSave": 0, "floors": 0, "items": 0, "lights": 0, "objects": 1, "walls": 1} |
| `savedFile` | {"bytes": 17281, "exists": true, "mtimeUtc": "2026-12-16T21:39:17.498Z", "sha256": "ba494358817663f39dd98e377604a7163b508d8807a0608010b75dcbc574e130"} |
| `afterClear` | {"agentSave": 0, "floors": 0, "items": 0, "lights": 0, "objects": 0, "walls": 0} |
| `afterLoad` | {"agentSave": 0, "floors": 0, "items": 0, "lights": 0, "objects": 1, "walls": 1} |
| `keyRestored` | true |
| `restoredWallX` | [11, 33] |
| `restoredWallY` | [22, 44] |
| `restoredWallDestroyed` | [false, true] |
| `restoredWallTypes` | ["Wood", "Door"] |
| `objectKeyRestored` | true |

### Written files, backups and SaveDump values

| File state key | Exists | Bytes | SHA-256 |
|---|---|---:|---|
| `BackupData/BackupGameSettings.dat` | true | 2392 | d52407662a40c8c86c27db57a49a71dfadb1f58ce120f66ad29a919caec2a14c |
| `BackupData/BackupGameSettings2.dat` | true | 2391 | 1082fe59d1ee5ed889e52215831cc1ea8aaab52d353a1d2737d189a0b7a45a2d |
| `BackupData/BackupGameUnlocks.dat` | true | 211262 | 50eeec2ad985d2ba48ff23aadd8986ca0205bd9085655d58cd36115d35e5e731 |
| `BackupData/BackupGameUnlocks2.dat` | true | 211262 | 196fb91b2b5c1760fc0208c29c94edcb446c0dd321b554b4a93be941f3f2bcf4 |
| `BackupData/BackupSavedGame.dat` | true | 379375 | 16e9ecd83a6230084d8e205e7f2809290fbe391b567bd12810ed653d4f344077 |
| `BackupData/BackupSavedGame2.dat` | true | 391359 | 6865f2a150463fcfb3b8d68607f38c305acf07449f6def1ceee9ac3c6b415e15 |
| `BackupData/BackupTechSettings.dat` | true | 2275 | 144d6b81ada01dd1c613cd4229cfbd922da121980d3bfe012b7bd10f512c9943 |
| `BackupData/BackupTechSettings2.dat` | true | 2275 | 4defa127ada5384ab53a23d0984688df164014611c2ffeff01d60aecaadd855b |
| `BackupData/Temp.dat` | false | null | null |
| `CloudData/GameSettings.dat` | true | 2392 | d52407662a40c8c86c27db57a49a71dfadb1f58ce120f66ad29a919caec2a14c |
| `CloudData/GameUnlocks.dat` | true | 211262 | 50eeec2ad985d2ba48ff23aadd8986ca0205bd9085655d58cd36115d35e5e731 |
| `CloudData/SavedGame.dat` | true | 379375 | 16e9ecd83a6230084d8e205e7f2809290fbe391b567bd12810ed653d4f344077 |
| `CloudData/SavedGameClient.dat` | false | null | null |
| `CloudData/SavedGameHost.dat` | false | null | null |
| `CloudData/Temp.dat` | false | null | null |
| `TechSettings.dat` | true | 2275 | 144d6b81ada01dd1c613cd4229cfbd922da121980d3bfe012b7bd10f512c9943 |
| `Temp.dat` | false | null | null |
| `WorldData.dat` | true | 17281 | ba494358817663f39dd98e377604a7163b508d8807a0608010b75dcbc574e130 |

Backup listing: ["BackupGameSettings.dat:2392", "BackupGameSettings2.dat:2391", "BackupGameUnlocks.dat:211262", "BackupGameUnlocks2.dat:211262", "BackupSavedGame.dat:379375", "BackupSavedGame2.dat:391359", "BackupTechSettings.dat:2275", "BackupTechSettings2.dat:2275"]. CloudData listing: ["GameSettings.dat:2392", "GameUnlocks.dat:211262", "SavedGame.dat:379375", "steam_autocloud.vdf:53"].

| Dump | Root type | Values |
|---|---|---|
| `SavedGame.json` | SaveGameData | {"agentName1": "Hacker", "curLevel": 7, "curLevelActual": 7, "curLevelEndless": 7, "filled1": true, "firstName1": "ValTest", "gameCode": "08/02/2026 06:33:23", "health1": 55, "healthMax1": 100, "levelTheme": 2, "randomSeedLetter": "xhbwcmkz", "randomSeedNum": -1710104707} |
| `GameSettings.json` | SettingsSaveData | {"SFXVolume": 65, "autoAim": "Off", "fontSelection": "NormalFont", "gameLanguage": "english", "minimapSetting": "AlwaysOn", "musicVolume": 55} |
| `GameUnlocks.json` | UnlockSaveData | {"currentVersion": "v99i", "finishedTutorial": true, "nuggets": 1337, "totalDeaths": 9, "totalGamesPlayed": 4, "totalWins": 3, "unlocksCount": 534, "viewedReadThis": true} |
| `TechSettings.json` | TechSettingsSaveData | {"currentVersion": "v99i", "fullScreen": true, "fullScreenMode": "ExclusiveFullScreen", "lightingType": "Full", "saveSlot": 1, "vSyncEnabled": false} |
| `WorldData.json` | SaveTileData | {"objectCount": 1, "objectKeys": ["runtime,validation"], "objectMarker": {"__type__": "WorldDataObject", "boolList": [true], "boolList2": [], "boolList3": [], "boolList4": [], "damageTotalList": [], "destroyedList": [], "disappearedList": [], "functionalList": [], "intList": [], "intList2": [], "invItemCountList": [null, null, null], "invItemList": [null, null, null], "objectNameList": ["RuntimeMarker"], "playerAddedList": [], "streamingChunkObjectIDList": [], "stringList": [], "stringList2": [], "wallDownListX": [], "wallDownListY": [], "xList": [3.5], "yList": [4.5]}, "wallCount": 1, "wallKeys": ["runtime,validation"], "wallMarker": {"__type__": "WorldDataWall", "destroyedList": [false, true], "wallTypeList": ["Wood", "Door"], "xList": [11, 33], "yList": [22, 44]}} |

Final snapshot: `loadComplete=true`, `playerAgentName=Hacker`, `gameLogErrors=1`, `gameLogExceptions=0`. Worker/dump input bytes and SHA-256 are recorded in the report.

## 4. LAN host/client run

Both processes ran windowed with separate isolated XDG roots and the same plugin DLL. The plugin accepts the default initial character in-process when the selection screen is ready; `character_select_accepted` events are recorded below.

### Host

Log: `runtime/bepinex-validation/logs/host.jsonl`; exit 0; 79 events; patches applied 44, failed 0; gamelog error lines 24, exception lines 1.

- `character_select_accepted`: {"curSelected": "Hobo", "curSelectedNum": 0, "doingInitialCharacterSelect": true, "openedCharacterSelect": true, "slotNumber": 0}
- `server_active`: {"multiplayerMode": true, "networkServerActive": true, "networkServerConnections": 1, "networkServerListen": true, "networkServerLocalConnection": true, "transportActive": "kcp2k.KcpTransport"}
- `server_connect`: [{"address": "localhost", "connType": "LocalConnectionToClient", "connectionId": 0, "currentNum": null, "hasIdentity": false, "isAuthenticated": true, "isLocal": true, "isReady": false, "playerNum": null}, {"address": "127.0.0.1", "connType": "NetworkConnectionToClient", "connectionId": 1883316204, "currentNum": null, "hasIdentity": false, "isAuthenticated": true, "isLocal": false, "isReady": false, "playerNum": null}]
- `server_add_player`: [{"address": "localhost", "connType": "LocalConnectionToClient", "connectionId": 0, "currentNum": 1, "hasIdentity": null, "isAuthenticated": null, "isLocal": null, "isReady": null, "playerNum": 3}, {"address": "127.0.0.1", "connType": "NetworkConnectionToClient", "connectionId": 1883316204, "currentNum": 2, "hasIdentity": null, "isAuthenticated": null, "isLocal": null, "isReady": null, "playerNum": 3}]
- `host_success`: counts {"remoteServerConnectCount": 1, "serverAddPlayerCount": 2, "serverConnectCount": 2, "serverReadyCount": 2}; snapshot fields `loadComplete=true`, `loadCompleteEarly=true`, `playerAgentName=Hobo`, `multiplayerMode=true`, `serverPlayer=true`, `playerAgentListCount=2`, `agentListCount=52`, `networkServerConnections=2`, `transportActive=kcp2k.KcpTransport`, `gameLogErrors=4`, `gameLogExceptions=0`, networkManager {"activeSelf": true, "agentListNames": ["Playerr", "PlayerrX"], "canAddPlayer": true, "currentNum": 2, "hasEosLobbyExtra": false, "hasKcpTransport": true, "kcpDualMode": true, "kcpMaxRetransmit": 40, "kcpNoDelay": true, "kcpPort": 7777, "kcpTimeout": 10000, "matchCreated": true, "maxConnections": 4, "networkAddress": "localhost", "networkConnectionList": ["connection(0)@localhost", "connection(1883316204)@127.0.0.1", null, null], "playerNum": 3, "type": "NetworkManagerUWP", "usingNATTraversal": true, "wireClientVerified": false}.
- `host_stop_returned`: `networkServerActive=false`, `networkServerConnections=0`, `patchCounters={"clientConnectCount": 1, "clientDisconnectCount": 1, "clientSceneChangedCount": 0, "remoteServerConnectCount": 1, "serverAddPlayerCount": 2, "serverConnectCount": 2, "serverDisconnectCount": 2, "serverReadyCount": 2, "serverSceneChangedCount": 0}`; final snapshot `gameLogErrors=24`, `gameLogExceptions=1`.

### Client

Log: `runtime/bepinex-validation/logs/client.jsonl`; exit 0; 52 events; patches applied 44, failed 0; gamelog error lines 239, exception lines 1.

- `character_select_accepted`: {"curSelected": "Hobo", "curSelectedNum": 0, "doingInitialCharacterSelect": true, "openedCharacterSelect": true, "slotNumber": 0}
- `client_connected`: {"networkClientActive": true, "networkClientConnected": true, "networkClientConnecting": false, "networkClientConnectionType": "NetworkConnectionToServer", "transportActive": "kcp2k.KcpTransport"}
- `create_saved_game_client_returned`: {"bytes": 6510, "exists": true, "mtimeUtc": "2026-12-16T21:39:33.691Z", "sha256": "7817aa88af7797ce16ae0ed7fd56ad57dd023a9dc249c736eab9124095abe1d6"}
- `savegame_save_returned`: {"loadComplete": true, "multiplayerMode": true, "playerAgentName": "Hobo", "savedGameFile": {"bytes": 391359, "exists": true, "mtimeUtc": "2026-11-15T20:31:46.638Z", "sha256": "6865f2a150463fcfb3b8d68607f38c305acf07449f6def1ceee9ac3c6b415e15"}, "scene": "MainGame"}
- `client_level_loaded`: `loadComplete=true`, `loadCompleteEarly=true`, `playerAgentName=Hobo`, `multiplayerMode=true`, `serverPlayer=false`, `playerAgentListCount=2`, `agentListCount=48`, `networkClientActive=true`, `networkClientConnected=true`, `transportActive=kcp2k.KcpTransport`, `gameLogErrors=228`, `gameLogExceptions=0`, networkManager {"activeSelf": true, "agentListNames": [], "canAddPlayer": false, "currentNum": 0, "hasEosLobbyExtra": false, "hasKcpTransport": true, "kcpDualMode": true, "kcpMaxRetransmit": 40, "kcpNoDelay": true, "kcpPort": 7777, "kcpTimeout": 10000, "matchCreated": false, "maxConnections": 4, "networkAddress": "127.0.0.1", "networkConnectionList": [null, null, null, null], "playerNum": 0, "type": "NetworkManagerUWP", "usingNATTraversal": true, "wireClientVerified": true}.
- `client_saw_disconnect`: `networkClientActive=false`, `networkClientConnected=false`; final snapshot `gameLogErrors=239`, `gameLogExceptions=1`.

### Socket evidence

Capture file: `runtime/bepinex-validation/logs/lan-ss.txt`; samples 23, parsed socket lines 9, processes ["StreetsOfRogueL"].

- Listener line: UNCONN 0      0                  *:7777             *:*    users:(("StreetsOfRogueL",pid=1867906,fd=81))
- Connection line: 475200 0               127.0.0.1:50621      127.0.0.1:7777  users:(("StreetsOfRogueL",pid=1868404,fd=82))
- Connection pairs: ["127.0.0.1:50621 -> 127.0.0.1:7777"]
- Non-wildcard endpoints: ["127.0.0.1"]; non-loopback endpoints: []; all captured non-wildcard endpoints loopback: true; packet-capture files: [].
- Derived network scope: captured ss listener *:7777 (process=StreetsOfRogueL); captured connected socket path(s): 127.0.0.1:50621 -> 127.0.0.1:7777; captured non-wildcard endpoints are loopback addresses: 127.0.0.1; lan-ss.txt has 23 ss sample block(s) and 9 parsed socket line(s) filtered to port 7777/StreetsOfRogueL; no packet-capture files are present in the logs directory.

### Runtime-written multiplayer files

| Dump | Root type | Bytes | Input SHA-256 | Values |
|---|---|---:|---|---|
| `SavedGameHost.json` | SaveGameData | 6510 | `7817aa88af7797ce16ae0ed7fd56ad57dd023a9dc249c736eab9124095abe1d6` | {"curLevel": 0, "curLevelActual": 0, "gameCode": null, "invalidate": true, "multiplayerMode": false, "randomSeedLetter": null} |
| `SavedGameClient.json` | SaveGameData | 389112 | `4f8a17caa42fbab6c00f486c5f01c7eb9ec5d3b545cdcca0b6b096f57408fc23` | {"curLevel": 1, "curLevelActual": 1, "gameCode": "16/12/2026 21:39:27", "invalidate": false, "multiplayerMode": true, "randomSeedLetter": "jippktpz"} |
| `HostGameSettings.json` | SettingsSaveData | 2413 | `65037838d3a6e27670e6e3dfc2ae8edde943bbf4a8caae5d3b8cce507a81b56d` | {"SFXVolume": 40, "autoAim": "On", "multClientPort": "7777", "multHostPort": "7777", "multIPAddress": "192.168.1.25", "multLANPlayerName": "HostTest", "musicVolume": 30} |
| `ClientGameSettings.json` | SettingsSaveData | 2404 | `63e2a9b60a3f3d79956b45f07994b38c3a7c260e995512f842938a6d831f55e4` | {"SFXVolume": 40, "autoAim": "On", "multClientPort": "7777", "multHostPort": "7777", "multIPAddress": "127.0.0.1", "multLANPlayerName": "ClientTest", "musicVolume": 30} |

## 5. Observed noise, findings and limitations

Per-role gamelog analysis from parsed log lines:

| Run | Snapshot errors/exceptions | Final errors/exceptions | Gamelog error lines | Exception lines | Error categories | Exception categories |
|---|---|---|---:|---:|---|---|
| observe | 1/0 | 1/0 | 1 | 0 | {"steam_init_blocked": 1} | {} |
| save | 1/0 | 1/0 | 1 | 0 | {"steam_init_blocked": 1} | {} |
| host | 4/0 | 24/1 | 24 | 1 | {"pool_object_null": 3, "runtime_error:AgentUpdate": 2, "runtime_error:GunUpdate": 1, "runtime_error:LateUpdate Agents": 10, "runtime_error:LateUpdate WeaponSelectImage": 2, "runtime_error:Update Agents": 3, "runtime_error:UpdateAnim": 2, "steam_init_blocked": 1} | {"NullReferenceException": 1} |
| client | 228/0 | 239/1 | 239 | 1 | {"inactive_coroutine:Door(Clone)": 43, "inactive_coroutine:LaserEmitter(Clone)": 2, "inactive_coroutine:SwitchFloor(Clone)": 2, "inactive_coroutine:WindowHelper": 180, "runtime_error:AgentUpdate": 2, "runtime_error:GunUpdate": 1, "runtime_error:LateUpdate Agents": 4, "runtime_error:LateUpdate WeaponSelectImage": 2, "runtime_error:UpdateAnim": 2, "steam_init_blocked": 1} | {"NullReferenceException": 1} |

### Findings (computed from logs, dumps, sockets and hash checks)

| ID | Finding |
|---|---|
| R01 | BepInEx 5.4.23.6 (Unity 2022.3.60f1) loaded plugin SoR Runtime Validation v1.0.0 in 4/4 runs; Harmony patches applied per run={'observe': 44, 'save': 44, 'host': 44, 'client': 44}, failed per run={'observe': 0, 'save': 0, 'host': 0, 'client': 0}. Platform events across runs: blocked_steam_restart=4, blocked_steam_init=4, SteamManager.initialized=False; galaxy patch labels=5 and blocked_galaxy=0; EOS patch labels=3 (tick label present=True), blocked_eos_initialize=1, blocked_eos_lobby_start=1; EOS exception/error lines in gamelogs=0. Observe final flags: usingSteam=False, usingSteamReal=False, usingGalaxy=False, usingGog=False, steamInitialized=False. |
| R02 | Isolated observe run exit=0 reached main menu (menuGUI.onMenu=True, titleScreen=True, scene=MainGame) with loaded=True, loadedUnlockData=True, save validity flags offline=2/host=1/client=1, unlocksCount=534, nuggets=33, totalDeaths=2, totalWins=0, totalGamesPlayed=2; observe final gameLogErrors=1, gameLogExceptions=0. |
| R03 | Save/load run exit=0; RestoreGame SaveGame.Load2 returned foundFile=True, curLevel=6, agentName1=Hacker, health1=74, healthMax1=80, gameCode=08/02/2026 06:33:23; level_loaded loadComplete=True, playerAgentName=Hacker; final sessionDataBig curLevel=7; save invocation events present=['save_settings_invoked', 'save_unlocks_invoked', 'save_tech_invoked', 'save_game_invoked', 'save_tiles_returned', 'load_tiles_returned']; backup files present=['BackupData/BackupGameSettings.dat', 'BackupData/BackupGameSettings2.dat', 'BackupData/BackupGameUnlocks.dat', 'BackupData/BackupGameUnlocks2.dat', 'BackupData/BackupSavedGame.dat', 'BackupData/BackupSavedGame2.dat', 'BackupData/BackupTechSettings.dat', 'BackupData/BackupTechSettings2.dat']; final sessionData health1=55, healthMax1=100, firstName1=ValTest; final gameLogErrors=1, gameLogExceptions=0. |
| R04 | SaveDump confirms persisted values: SavedGame root=SaveGameData health1=55, healthMax1=100, firstName1=ValTest, curLevel=7; GameSettings root=SettingsSaveData musicVolume=55, SFXVolume=65, autoAim=Off; GameUnlocks root=UnlockSaveData nuggets=1337, totalDeaths=9, totalWins=3, totalGamesPlayed=4, unlocksCount=534; TechSettings root=TechSettingsSaveData fullScreen=True, fullScreenMode=ExclusiveFullScreen; WorldData root=SaveTileData wallKeys=['runtime,validation'], objectKeys=['runtime,validation']. |
| R05 | WorldData SaveTiles/LoadTiles round-trip: keyRestored=True, objectKeyRestored=True, afterSave={'walls': 1, 'floors': 0, 'objects': 1, 'agentSave': 0, 'items': 0, 'lights': 0}, afterClear={'walls': 0, 'floors': 0, 'objects': 0, 'agentSave': 0, 'items': 0, 'lights': 0}, afterLoad={'walls': 1, 'floors': 0, 'objects': 1, 'agentSave': 0, 'items': 0, 'lights': 0}, restoredWallX=[11, 33], restoredWallY=[22, 44], restoredWallDestroyed=[False, True], restoredWallTypes=['Wood', 'Door']. |
| R06 | LAN host exit=0; server_active networkServerActive=True, transportActive=kcp2k.KcpTransport, networkServerListen=True; server_connect entries=[LocalConnectionToClient@localhost(local=True), NetworkConnectionToClient@127.0.0.1(local=False)]; server_add_player entries=[currentNum=1/playerNum=3, currentNum=2/playerNum=3]; host_success counts={'remoteServerConnectCount': 1, 'serverAddPlayerCount': 2, 'serverReadyCount': 2, 'serverConnectCount': 2}, loadComplete=True, playerAgentName=Hobo, multiplayerMode=True, serverPlayer=True, networkServerConnections=2, networkServerLocalConnection=True, kcpPort=7777, matchCreated=True; host_stop_returned networkServerActive=False; captured listener='UNCONN 0      0                  *:7777             *:*    users:(("StreetsOfRogueL",pid=1867906,fd=81))'. |
| R07 | LAN client exit=0; client_connected networkClientActive=True, networkClientConnected=True, transportActive=kcp2k.KcpTransport, connectionType=NetworkConnectionToServer; client_level_loaded loadComplete=True, playerAgentName=Hobo, multiplayerMode=True, serverPlayer=False, playerAgentListCount=2, agentListCount=48, kcpPort=7777, networkAddress=127.0.0.1; savegame_save_returned savedGameFile.exists=True; SavedGameClient dump invalidate=False, multiplayerMode=True, curLevel=1; SavedGameHost dump invalidate=True, curLevel=0; host_stop_returned present=True, client_saw_disconnect networkClientActive=False, networkClientConnected=False; captured connection path(s)=['127.0.0.1:50621 -> 127.0.0.1:7777']. |
| R08 | Observed game-side noise (derived from snapshots and gamelogs): observe: final_snapshot gameLogErrors=1/gameLogExceptions=0; gamelog error_lines=1, exception_lines=0, error_categories={"steam_init_blocked": 1}, exception_categories={}; save: final_snapshot gameLogErrors=1/gameLogExceptions=0; gamelog error_lines=1, exception_lines=0, error_categories={"steam_init_blocked": 1}, exception_categories={}; host: host_success gameLogErrors=4/gameLogExceptions=0; gamelog error_lines=24, exception_lines=1, error_categories={"pool_object_null": 3, "runtime_error:AgentUpdate": 2, "runtime_error:GunUpdate": 1, "runtime_error:LateUpdate Agents": 10, "runtime_error:LateUpdate WeaponSelectImage": 2, "runtime_error:Update Agents": 3, "runtime_error:UpdateAnim": 2, "steam_init_blocked": 1}, exception_categories={"NullReferenceException": 1}; client: client_level_loaded gameLogErrors=228/gameLogExceptions=0; gamelog error_lines=239, exception_lines=1, error_categories={"inactive_coroutine:Door(Clone)": 43, "inactive_coroutine:LaserEmitter(Clone)": 2, "inactive_coroutine:SwitchFloor(Clone)": 2, "inactive_coroutine:WindowHelper": 180, "runtime_error:AgentUpdate": 2, "runtime_error:GunUpdate": 1, "runtime_error:LateUpdate Agents": 4, "runtime_error:LateUpdate WeaponSelectImage": 2, "runtime_error:UpdateAnim": 2, "steam_init_blocked": 1}, exception_categories={"NullReferenceException": 1}. Harness error event counts={"action_error": 0, "path_guard_failed": 0, "plugin_awake_error": 0, "update_error": 0}; EOS exception/error lines=0. |
| R09 | Limitations: captured ss listener *:7777 (process=StreetsOfRogueL); captured connected socket path(s): 127.0.0.1:50621 -> 127.0.0.1:7777; captured non-wildcard endpoints are loopback addresses: 127.0.0.1; lan-ss.txt has 23 ss sample block(s) and 9 parsed socket line(s) filtered to port 7777/StreetsOfRogueL; no packet-capture files are present in the logs directory; LAN launch flags host=[], client=[] (batch mode flags absent=True); prefs edits={"Screenmanager Fullscreen mode": 3, "Screenmanager Resolution Height": 540, "Screenmanager Resolution Use Native": 0, "Screenmanager Resolution Width": 960}; safety from before/after hash checks: original_game_install_modified=False (game_unchanged=True, files_checked=239), live_save_dir_modified=False (live_saves_unchanged=True, files_checked=14), sample_saves_unchanged=True. Recorded event counts={"client": 52, "host": 79, "observe": 21, "save": 42}; recorded event tails={"client": ["quit_scheduled", "open_main_menu_hook", "quit_now"], "host": ["final_snapshot", "quit_scheduled", "quit_now"], "observe": ["save_files_state", "quit_scheduled", "quit_now"], "save": ["final_snapshot", "quit_scheduled", "quit_now"]}; failure events present={"client": [], "host": [], "observe": [], "save": []}. Validation coverage is limited to the recorded event sequence above; gameplay-session, external-network-play, platform-service and lobby-matchmaking coverage are not claimed beyond these events. |

### Socket/network scope

captured ss listener *:7777 (process=StreetsOfRogueL); captured connected socket path(s): 127.0.0.1:50621 -> 127.0.0.1:7777; captured non-wildcard endpoints are loopback addresses: 127.0.0.1; lan-ss.txt has 23 ss sample block(s) and 9 parsed socket line(s) filtered to port 7777/StreetsOfRogueL; no packet-capture files are present in the logs directory.

## 6. Reproduction and artifacts

Documented command sequence (run from `~/SoR-RE`):

```bash
bash runtime/bepinex-validation/build-plugin.sh
bash runtime/bepinex-validation/run-observe-save.sh
bash runtime/bepinex-validation/run-lan.sh
python3 scripts/record_runtime_validation.py
python3 scripts/verify.py
```

- `build-plugin.sh` compiles the plugin with `mcs` and installs it into the four game copies.
- `run-observe-save.sh` resets the observe/save XDG roots, runs both `-batchmode -nographics` modes, dumps the five save-run files with SaveDump, and checks exits/patches/events.
- `run-lan.sh` resets the host/client XDG roots, checks UDP 7777 is free, runs windowed host/client, captures filtered `ss` output, dumps four host/client files, and checks exits/patches/events/socket lines.
- `record_runtime_validation.py` regenerates `reports/runtime-validation.json`, this document and `logs/runtime-validation.log` from the logs/dumps/XDG/hash checks.
- `verify.py` cross-checks the report, fresh recomputation, raw logs/dumps/XDG files, this document, the summary log, hash manifests and artifact hashes.

Artifacts:

- `reports/runtime-validation.json` — structured report (safety, tooling, runs, dumps, findings R01–R09, artifact hashes).
- `logs/runtime-validation.log` — one-page summary.
- `runtime/bepinex-validation/logs/{observe,save,host,client}.{jsonl,gamelog,bepinex.log,stdout,exit}` and `lan-ss.txt`.
- `data/runtime/` — SaveDump JSON/TXT outputs for the save run (`SavedGame`, `GameSettings`, `GameUnlocks`, `TechSettings`, `WorldData`) and the LAN run (`SavedGameHost`, `SavedGameClient`, `HostGameSettings`, `ClientGameSettings`).
- `runtime/bepinex-validation/xdg-{observe,save,host,client}/...` — isolated runtime-written files and prefs.
- `analysis/hashes-before-{game,saves}.sha256` and `analysis/hashes-after-{game,saves}.sha256` — before/after hashes for the original game install and sample/live saves.

