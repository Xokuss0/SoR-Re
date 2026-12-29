# Subsystem 01 — Gameplay core and level pipeline

## Entry and scene flow

- Build scenes (`ProjectSettings/EditorBuildSettings.asset`): `MainGame`, `StartScreen`,
  `BetweenLevels`, `Pools` (all enabled).
- `StartScreen.cs:109`: `SceneManager.LoadSceneAsync("MainGame")`.
- `InitialSceneSwitch.cs:8`: `SceneManager.LoadScene("MainGame")`.
- `BetweenLevels.cs:18/27`: `SceneManager.LoadScene("MainGame")`.
- `LoadLevel.LoadScene(string)` (`LoadLevel.cs:13437-13447`) calls `SceneManager.LoadScene`;
  transitions call `gc.loadLevel.LoadScene("BetweenLevels")` at `LoadLevel.cs:13377`, `13407`.

## Runtime coordinator

- `GameController` (`GameController.cs`, 4,643 lines): singleton with references to
  `gameResources`, `spawnerMain`, `mainGUI`, `menuGUI`, `loadLevel`, `levelTransition`,
  `sessionData`, `sessionDataBig`, `saveLoad`, `saveLoadStreaming`, `unlocks`, `steamGog`,
  `networkManagerUWP`/`networkManagerB`, `galaxyManager`, `characterSelect`, `nameDB`, etc.
- Startup instantiates playfield/chunk managers, audio, A* components
  (`astarPathPrefab`/`astarPathStreamingPrefab`), platform wrappers, and network manager prefab
  variant based on `useKCPTransport`/`useKCPTransportSim`.
- `Updater` (`Updater.cs`): `FixedUpdate` → `FixedUpdateAgents()` (agents, combat, pathfinding);
  `Update` → `UpdateAgents`, `UpdateObjectReals`, `UpdateItems`, `UpdateOther`,
  `UpdateInterface` when not transitioning.
- `SessionDataBig` holds persistent session/settings state (226 serialized fields in the scene
  component), including save slot, language, platform flags (`usingSteam`, `usingSteamReal`,
  `usingGog`, `usingEosMatchmaking`, `dcContent`, `twitchOn`), multiplayer state, ports, and data
  cache.

## Entity and gameplay model

- `PlayfieldObject` → `ObjectReal` → `Agent` hierarchy, with components such as `Movement`,
  `Combat`, `PathfindingAI`, `AgentInteractions`, `AgentHitbox`, `Relationships`.
- `ObjectReal` base for world objects (doors, items, machines); `InvDatabase` defines items;
  `StatusEffects` and `SpawnerMain` handle effects and spawning; `Quests`/`QuestMarker` handle
  quests.
- `ObjectMult` family (see subsystem 04) replicates state over Mirror; `ObjectMult` is 1,569
  methods/113 fields in the index.
- `TileInfo` (143 methods/93 fields), `ChunkLoad`/`ChunkLoadBasic`, `SaveLoadStreaming`, and
  `LoadLevel` implement level/chunk setup and streaming state (see `04-formats-save-settings.md`
  for `WorldData.dat`).
- `Generator`/`Generator2` produce procedural content; `LevelEditor` (311 methods) implements the
  built-in editor and custom content creation; `CharacterCreation` (96 methods) handles custom
  characters and appearance; `MenuGUI` (504 methods) and `MainGUI` implement menus/HUD.

## Data inputs at runtime

- 8 Google2u localization tables (`Google2u.*NameDB`) in `MainGame.unity` supply names/descriptions
  for items, objects, agents, status effects, unlocks, dialogue and interface strings.
- 31 TextAssets supply billing mode, bad-word regex lists, forbidden names, TLD/domain list,
  emoji list and language filter text.
- ScriptableObjects (Joystick maps/templates, tk2d tilemap data, Light2D profile, EosApiKey,
  Rewired settings, etc.) live in the 1,345 `.asset` files and MonoBehaviour records.

## Anchors

- `src/raw/Assembly-CSharp/GameController.cs`, `StartScreen.cs`, `BetweenLevels.cs`,
  `InitialSceneSwitch.cs`, `LoadLevel.cs`, `Updater.cs`, `SessionDataBig.cs`, `Agent.cs`,
  `ObjectReal.cs`, `PlayfieldObject.cs`, `TileInfo.cs`, `SaveLoadStreaming.cs`,
  `LevelEditor.cs`, `CharacterCreation.cs`, `MenuGUI.cs`.
