# 01 — Architecture

## 1. Runtime shape

Streets of Rogue is a Unity 2022.3.60f1 Mono game. The shipped runtime consists of:

- **4 build scenes** (`EditorBuildSettings.asset`, all enabled): `Assets/Scenes/MainGame.unity`,
  `StartScreen.unity`, `BetweenLevels.unity`, `Pools.unity`.
- **26 game assemblies** under `StreetsOfRogueLinux_Data/Managed/`; main game code is
  `Assembly-CSharp.dll` (4,246 metadata TypeDefs, 30,525 fields, 35,432 methods) and
  `Assembly-CSharp-firstpass.dll` (111 types, 770 fields, 1,211 methods).
- **Unity data files**: 11 serialized files (`globalgamemanagers`, `globalgamemanagers.assets`,
  `resources.assets`, `sharedassets0.assets`, `sharedassets1.assets`, `sharedassets2.assets`,
  `sharedassets3.assets`, `level0`, `level1`, `level2`, `level3`) holding 181,372 objects; plus
  `Character Pack/CharacterPack.dat` outside the Unity data directory.

`MainGame.unity` is the 26.3 MB core scene. It contains the `GameController`, `MainGUI`,
`SessionDataBig`, `SessionData`, `LoadLevel`, `TileInfo`, `CharacterSelect`, `Updater`, and the
Google2u database components. `StartScreen` is the entry scene: `StartScreen.cs:109` calls
`SceneManager.LoadSceneAsync("MainGame")`; `InitialSceneSwitch.cs:8` and `BetweenLevels.cs:18/27`
also load `MainGame`. `BetweenLevels` is a small transition scene loaded by `LoadLevel.LoadScene`
(`LoadLevel.cs:13377`, `13437`, `13447`).

## 2. Assembly layout

Counts come from `reports/code-index-summary.json` (all 26 assemblies; 11,422 types, 67,308 fields,
95,512 methods in total).

| Assembly | Types | Fields | Methods | Role |
|---|---:|---:|---:|---|
| `Assembly-CSharp` | 4,246 | 30,525 | 35,432 | All game logic, UI, data tables, wrappers, embedded Mirror/Epic/Google2u/Rewired glue |
| `Assembly-CSharp-firstpass` | 111 | 770 | 1,211 | cInput, GalaxyCSharp manager, Crosstales BWF, Vectrosity, Google2u row interfaces |
| `Mirror.BouncyCastle.Cryptography` | 2,630 | 12,031 | 21,100 | Mirror dependency (crypto) |
| `Rewired_Core` | 1,364 | 7,462 | 14,081 | Input system core and controller maps |
| `Rewired_Linux` | 259 | 3,181 | 2,459 | Rewired Linux native backend wrapper |
| `com.rlabrecque.steamworks.net` | 505 | 2,881 | 3,050 | Steamworks.NET bindings |
| `Newtonsoft.Json` | 496 | 2,195 | 4,181 | JSON library |
| `GalaxyCSharp` | 417 | 928 | 3,745 | GOG Galaxy SDK bindings |
| `AstarPathfindingProject` | 404 | 2,263 | 3,065 | A* pathfinding (4.2.18) |
| `Mirror.Examples` | 263 | 1,216 | 1,708 | Mirror sample code shipped in build |
| `Mirror` | 170 | 552 | 1,358 | Mirror networking core (weaver-generated RPCs/SyncVars) |
| `Pathfinding.Ionic.Zip.Reduced` | 124 | 958 | 1,202 | Zip helper |
| `Mirror.Components` | 90 | 482 | 726 | Mirror components/discovery |
| `Mirror.Transports` | 80 | 413 | 539 | Transport base/helpers |
| `SimpleWebTransport` | 50 | 159 | 205 | WebSocket transport |
| `Pathfinding.ClipperLib` / `Pathfinding.Poly2Tri` | 26 / 33 | 134 / 90 | 220 / 258 | A* geometry dependencies |
| `TwitchChatter` | 29 | 137 | 151 | Twitch IRC chat client library |
| `kcp2k` | 27 | 173 | 141 | KCP reliable transport |
| `Telepathy` | 26 | 63 | 69 | TCP transport |
| `Purchasing.Common` | 16 | 27 | 58 | Unity purchasing helper |
| `Mirror.Authenticators` | 16 | 28 | 88 | Mirror basic/device authenticators |
| `XInputDotNetPure` | 16 | 70 | 46 | XInput wrapper |
| `SonyPS4SavedGames` | 11 | 54 | 69 | PS4 save helper |
| `AlienFXManagedWrapper3.5` | 8 | 59 | 41 | AlienFX lighting |
| `cInput` | 5 | 457 | 309 | Legacy input wrapper |

The table lists all 26 assemblies (the `Pathfinding.ClipperLib` / `Pathfinding.Poly2Tri` row
covers two); the figures match `reports/code-index-summary.json`.

Embedded inside `Assembly-CSharp` are also the Epic Online Services generated bindings
(~1,000+ types), Google2u tables, Rewired demo/glyph code, Unity Standard Assets, Light2D,
tk2d runtime code, and Mirror example namespaces. Decompiled source is in
`src/raw/<assembly>/` (7,805 files, 67 MB) and indexed in `analysis/02-code-index.jsonl`.

Build check (`reports/build-check.json`): 26/26 assemblies compile with `dotnet build` against
`Managed/*.dll` from a fresh `runtime/build-check-src` copy. The harness applies 167 deterministic
source patches (`reports/build-check-patches.json`) and generates 26 project files from
`analysis/build-check-projects.json` using the `SOR_GAME` Managed path. The patches resolve ILSpy
artifacts such as access-modifier differences on `SerializeSyncVars`/`DeserializeSyncVars`
overrides (Mirror weaver-generated overrides), parameterized-property/indexer emissions, and
placeholder parameter names. `src/raw` stays byte-identical to fresh ILSpy output
(`analysis/src-raw-ilspy.sha256`); build logs are in `logs/build_<assembly>.log`.

## 3. Core runtime architecture

### Bootstrap and game loop

- `GameController` is the central singleton (4,643-line decompiled class, serialized fields for
  prefabs and managers). Its startup instantiates `gameResources`, chunk loaders, audio handler,
  A* (`astarPathPrefab` or `astarPathStreamingPrefab`, `GameController.cs:1118-1122`), platform
  managers, `SessionData`/`SessionDataBig`, and network manager (`InstantiateNetworkManager`,
  `GameController.cs:2258-2270`) as needed.
- `Updater` owns the frame loop: `FixedUpdate` calls `FixedUpdateAgents` (agents, combat,
  pathfinding) and `Update` calls `UpdateAgents`, `UpdateObjectReals`, `UpdateItems`,
  `UpdateOther`, `UpdateInterface` (`Updater.cs`).
- `GameController` coordinates level transitions, save/load, UI (`MainGUI`, `MenuGUI`),
  unlocks, platform services, and multiplayer (`multiplayerMode`, `networkManagerUWP`,
  `networkManagerB`).

### Gameplay model

Top `Assembly-CSharp` classes by method count (from CodeIndex):

- `ObjectMult` (1,569 methods, 113 fields) — the shared networked object component; 425 RPC
  attributes and 31 SyncVars. It derives from `ObjectMultPlayfield` (Mirror `NetworkBehaviour`).
  Related: `ObjectMultAgent` (283 methods), `ObjectMultObject` (164), `ObjectMultItem` (65),
  `ObjectMultFire`/`Gas` (42 each), `ObjectMultGeneric`/`Hole` (36 each).
- `MenuGUI` (504 methods, 247 fields), `MainGUI`, `LevelEditor` (311 methods) — menu, HUD, and
  in-game level editor/custom content creation.
- `Agent` (242 methods, 745 fields; base `PlayfieldObject`) — characters/NPCs/player;
  `ObjectReal` (165 methods, 162 fields) and `PlayfieldObject` (116 methods) are the world object
  hierarchy; `Movement`, `TileInfo` (143 methods), `InvDatabase` (148 methods),
  `SpawnerMain` (114 methods), `StatusEffects` (192 methods), `AgentInteractions` (142 methods),
  `CharacterCreation` (96 methods), `Door` (94).
- `LoadLevel` (13,377 decompiled lines) orchestrates level loading/generation and calls
  `SaveLoadStreaming.LoadTiles()` during load; `Generator`/`Generator2`, `TileInfo`, and
  `SpawnerMain` create tile/object/agent content.
- `ChunkLoad`/`ChunkLoadBasic` and `SaveLoadStreaming` perform streaming chunk load/save for
  tiles, objects, agents, items, lights and quest lights (`WorldData.dat`).

### Data and asset architecture

- **Prefabs/scenes**: `MainGame.unity` references prefab instances and holds singleton scene
  components; 902 prefabs in the AssetRipper export (`Assets/GameObject/*.prefab` + 10 under
  `Resources/`). 48,751 MonoBehaviours exist in the serialized data; 48,365 decoded with
  UnityPy + generated typetrees, 365 recovered via AssetRipper YAML, 21 have missing scripts.
- **MonoScript mapping**: 2,997 MonoScript assets; 2,247 map to indexed classes (all 2,247 have a
  decompiled source file), 742 belong to framework/package assemblies outside the 26 game
  assemblies, 8 are dangling references to types absent from indexed assemblies
  (`reports/monoscripts-mapping-summary.json`).
- **ScriptableObjects**: 32 declared SO classes across the 26 assemblies; 13 have serialized
  instances (72 from UnityPy + 173 `HardwareJoystickMap` records from AssetRipper = 245).
  `data/tables/` contains per-class JSON including Rewired joystick maps, `tk2dTileMapData`,
  `Light2D`, EosApiKey, and Rewired templates.
- **Localization/data tables**: 8 Google2u table components in `MainGame.unity` carry
  5,228 rows (Description 709, Item 235, Unlock 392, Dialogue 1,173, Interface 1,865,
  Agent 118, Object 352, StatusEffect 384) with columns `_English`, `_Spanish`, `_Chinese`,
  `_German`, `_Brazilian`, `_French`, `_Russian`, `_Korean`, `_Translation` (empty/null in
  samples). Extracted to `data/tables/<Name>DB.json`.
- **TextAssets**: 31 text assets (BillingMode JSON, empty `fndid`, `domains`, `emoji`, `names`,
  bad-word regex lists and language filter files); index in `data/textassets-index.json`,
  decoded files in `assets/text/`.

### Serialization and persistence

`BinaryFormatter` (Mono) serializes `[Serializable]` classes. The main roots are
`SaveGameData` (`SavedGame.dat`), `UnlockSaveData` (`GameUnlocks.dat`), `SettingsSaveData`
(`GameSettings.dat`), `TechSettingsSaveData` (`TechSettings.dat`), and `SaveTileData`
(`WorldData.dat`). Custom content uses `SaveCharacterData`, `ChunkPackData`/`ChunkData`,
`CampaignData`/`LevelData`, and `ConfigSaveData`. See `04-formats-save-settings.md` and
`05-characterpack-custom-content.md`.

### Multiplayer and platform layer

Gameplay networking is Mirror-based: `NetworkManagerUWP : Mirror.NetworkManager` plus
`NetworkManagerB`, with prefab variants `NetworkManagerUWP`, `NetworkManagerKCP`,
`NetworkManagerKCPSim`. Gameplay state uses generated Mirror RPCs/SyncVars on the `ObjectMult`
family (`analysis/network-catalog.json`). Matchmaking/lobby/platform integration spans Steam,
GOG Galaxy, Epic Online Services, UWP/GDK/Xbox, PlayStation, Twitch chat, and community URLs.
See `06-network-platform.md` and `subsystems/04-networking.md`,
`subsystems/05-platform-services.md`.

## 4. Subsystem documents

- `subsystems/01-gameplay-core.md`
- `subsystems/02-saves-and-loading.md`
- `subsystems/03-assets-and-data.md`
- `subsystems/04-networking.md`
- `subsystems/05-platform-services.md`
