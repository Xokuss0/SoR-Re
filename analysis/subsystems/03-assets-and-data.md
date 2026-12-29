# Subsystem 03 — Assets, scenes, and typed data

## Inventory

`scripts/asset_inventory.py` streamed every serialized object from 11 Unity data files into
`analysis/03-assets-inventory.csv` (181,372 rows; exact expected counts match
`reports/inventory-summary.json`). Main counts:

- 48,751 MonoBehaviour, 33,442 GameObject, 26,855 Transform, 24,182 MeshFilter,
  24,129 MeshRenderer, 6,587 RectTransform, 5,905 CanvasRenderer, 3,150 CanvasGroup,
  2,997 MonoScript, 1,132 Texture2D, 1,082 Sprite, 419 AudioClip, 31 TextAsset, 14 Font,
  169 AnimationClip, 53 Material, 42 Shader, 0 Mesh.
- 181,372 total rows across 11 sources (`globalgamemanagers`, `globalgamemanagers.assets`,
  `resources.assets`, `sharedassets0.assets`, `sharedassets1.assets`, `sharedassets2.assets`,
  `sharedassets3.assets`, `level0`, `level1`, `level2`, `level3` — see
  `reports/inventory-summary.json` per-source list).

## MonoScripts and MonoBehaviours

- `analysis/monoscripts.jsonl` holds 2,997 MonoScripts.
- `scripts/map_monoscripts.py` → `analysis/monoscripts-mapped.jsonl`:
  2,247 map to indexed classes, all 2,247 with a source file; 742 are framework/package
  assemblies outside the 26 game assemblies; 8 are dangling references in indexed assemblies
  (`Galaxy.RedistInstall`, `Galaxy.RedistCopy`, `Testing`, `Microsoft.Xbox.Services.ConnectedStorage.GameSaveHelper`,
  `Edgegap.LobbyServiceCreateDialogue`, `Mirror.SimpleWeb.Editor.ClientWebsocketSettingsDrawer`,
  `Edgegap.EncryptionTransportInspector`, `Pathfinding.EditorResourceHelper`).
- `scripts/dump_monobehaviours.py` parsed all 48,751 MonoBehaviour objects with UnityPy +
  generated typetrees from `Managed/`; 48,365 decoded (`data/monobehaviours.jsonl.gz`, 4.07 MB)
  and 386 failed (`reports/monobehaviour-failures.json`).
- `scripts/retry_monobehaviours.py` parsed AssetRipper YAML for the failures
  (`data/monobehaviours_retry.jsonl.gz`, 1.33 MB, 367 records, 0 errors):
  - 12 level0 scene components matched exactly by original `path_id` in `MainGame.unity`;
  - 173 `Rewired.Data.Mapping.HardwareJoystickMap` assets matched by `m_Name` in
    `Assets/MonoBehaviour/*.asset`;
  - 180 `ObjectSprite` prefab blocks across `Assets/GameObject/*.prefab` (covering the 178 failed
    components; 2 were already decoded by UnityPy; prefab anchors are AssetRipper-synthesized so
    no exact path_id mapping);
  - 2 `AstarPath` blocks in `Astar.prefab` / `AstarStreaming.prefab` identified by
    `showNavGraphs`/`scanOnStartup` fields;
  - 21 failures have missing script references (no data).

## Extracted assets

- `scripts/extract_assets.py`: 1,118 Texture2D PNGs, 1,082 Sprite PNGs, 31 TextAssets,
  14 TTF fonts; 0 errors. 14 `Font Texture` Texture2D objects are 0×0 placeholders
  (unreadable) and recorded in `reports/asset-extraction-summary.json`.
- `scripts/extract_audio.py` (separate process to avoid UnityPy image-state/FMOD interference):
  419 WAV clips, 832,197,004 decoded bytes, 0 errors
  (`reports/audio-extraction-summary.json`).
- Outputs: `assets/textures/`, `assets/sprites/`, `assets/audio/`, `assets/text/`, `assets/fonts/`.

## AssetRipper reconstruction

Headless AssetRipper 2.0.0 exported a Unity project to `reconstructed/assetripper_unityproject/`:

- 13,054 files total (12,906 under `ExportedProject`, 148 auxiliary files including 147 game
  assemblies); settings: Hybrid scripts, ScriptContentLevel=Level3, PNG textures, YAML sprites,
  Dummy shaders, Txt text, WAV audio, ExportUnreadableAssets=true.
- 4 scenes (`Pools`, `BetweenLevels`, `StartScreen`, `MainGame`), 892 prefabs under
  `Assets/GameObject/` + 10 under `Resources/`, 1,345 `.asset`, 1,115 PNG, 419 WAV, 31 TXT,
  14 TTF, 3,019 `.cs` (2,936 Assembly-CSharp + 82 Assembly-CSharp-firstpass + 1 AssetRipper
  editor patch), 57 ExportedProject DLLs (204 including auxiliary game assemblies).
- Reconciliation in `analysis/assetripper-reconciliation.json` (includes ScriptableObject
  instance and AssetRipper `.asset` directory comparisons); AssetRipper reconstructs assets
  and prefabs rather than emitting one file per serialized object, so the 181,372-object
  inventory remains the canonical object count.

## Typed data and tables

- ScriptableObjects: 32 SO-derived classes in indexed assemblies (Assembly-CSharp 15,
  Assembly-CSharp-firstpass 1, Mirror.Examples 1, Rewired_Core 15). 13 classes have serialized instances:
  72 decoded via UnityPy + 173 HardwareJoystickMap records via AssetRipper = 245 total.
  `data/scriptableobjects.jsonl.gz` and `data/tables/` (25 JSON files) contain them, including
  `HardwareJoystickMap-index.json`, `HardwareJoystickTemplateMap.json`, `Source.json`,
  `tk2dTileMapData.json`, `LanguageData.json`, `ThemeSettings.json`.
- Google2u data tables: 8 `NameDB` components (in `MainGame.unity`, recovered via AssetRipper
  retry) → `data/tables/<Name>DB.json`: Description 709 rows, Item 235, Unlock 392,
  Dialogue 1,173, Interface 1,865, Agent 118, Object 352, StatusEffect 384 = 5,228 rows total,
  with English/Spanish/Chinese/German/Brazilian/French/Russian/Korean columns. `_Translation` is
  empty/null in the sample. Scene config components (`SessionDataBig` 226 fields, `LoadLevel`
  140, `CharacterSelect` 78, `TileInfo` 79) are also in `data/tables/`.
- TextAssets (`data/textassets-index.json`): 31 total — JSON 1 (`BillingMode`), bad-word regex
  lists 16, empty 1 (`fndid`), text 10, TLD list 1 (`domains`, 1,380 entries), emoji list 1,
  forbidden-names list 1.
- Save/custom-content class schema (`analysis/save-schema.json`): 37 classes, field-level.

## Gaps

See `analysis/08-coverage-gaps.md`: 21 missing-script objects, 14 unreadable font placeholder
textures, no Mesh objects in serialized data, AssetRipper prefab anchor loss, dummy shaders,
build-check patches kept outside `src/raw`, and no sample custom content.
