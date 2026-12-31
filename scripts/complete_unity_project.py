#!/usr/bin/env python3
"""Complete the staged Unity working copy after offline staging.

This script is intentionally separate from stage_unity_project.py: staging is
already verified and must not be redone.  It repairs the remaining gaps in the
working copy in place:

* restores the four Unity 2022.3.60f1 default ProjectSettings files that were
  absent from the AssetRipper export;
* replaces all 35 dummy shaders with real shader source (24 legacy Light2D
  shaders based on the MIT-licensed SSS135/Light2D source and adapted to the
  original compiled shader behavior, 4 tk2d shaders, 6 SFSoftShadows
  functional replacements, and 1 Light2D unlit shader);
* restores original Sprite metadata from the installed game assets with
  scripts/fix_unity_sprite_metadata.py (UnityPy in venv/);
* adds the executable-folder/StreamingAssets Character Pack lookup fallback
  to the working copy's SteamGog.cs while keeping src/raw pristine;
* integrates the FollowerPlus follower inventory management feature directly
  into the working copy's C# source (AgentInteractions, InvSlot, LoadLevel,
  NameDB and a new FollowerInventoryManagement class) without BepInEx or
  RogueLibs; src/raw stays pristine;
* integrates the Cruelty of Rogue v1.1.0 mutators directly into the working
  copy's C# source (Unlocks, NameDB, Agent, Turret, SkillPoints, BasicAgent,
  ItemFunctions, ObjectReal and a new CrueltyOfRogue class) without BepInEx
  or RogueLibs; src/raw stays pristine;
* integrates the Random Chimp Event v1.0.0 mutators directly into the working
  copy's C# source (Unlocks, NameDB, Agent, Relationships, AgentHitbox,
  RandomAgentWeapons, InvDatabase, LoadLevel and a new RandomChimpEvent class)
  without BepInEx or RogueLibs; src/raw stays pristine;
* bundles 15 Steam Workshop chunk packs and the 22 characters of The Carlos
  Agents collection in StreamingAssets and installs them on startup into the
  game's native custom-content folders from a new IntegratedWorkshopContent
  class, with no Steam client or external mod loader required;
* removes all 21 broken missing-script components (20 `fileID: 0` references
  plus the unresolved XboxLiveServicesSettings component), matching the
  original game's runtime behavior, with a per-reference justification; no
  unrelated component type is substituted for a missing script;
* clears the PlayerSettings custom default cursor (`defaultCursor`) so a cached
  Unity 2022.3.60f1 Linux project reopens with `-batchmode -nographics` instead
  of crashing in Xcursor (UUM-142569); runtime cursors still use the game's
  NormalCursor and other Texture2D assets through MouseCursorSet.SetupCursors();
* sets the explicit Linux/Standalone player overrides in ProjectSettings.asset:
  Mono scripting backend (`scriptingBackend: {Standalone: 0}`) and .NET Standard
  2.1 API compatibility (`apiCompatibilityLevelPerPlatform: {Standalone: 6}`).

Build profiles: default prepares the clean final build sources (no OfflinePerf
probe, clean Updater.cs without measurement wrappers and removes stale probe
files from the working copy). Pass --measurement to inject
scripts/offline_rebuild/measurement/OfflinePerf.cs and the instrumented
scripts/offline_rebuild/measurement/Updater.cs for the separate measurement
build.

It writes reports/unity-repairs.json and is idempotent.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_unity_project as sup
import optimize_audio_assets as audio_assets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "runtime", "unity-project", "ExportedProject")
ASSETS = os.path.join(WORK, "Assets")
SHADER_SRC = os.path.join(ROOT, "scripts", "unity_shaders")
REPORT = os.path.join(ROOT, "reports", "unity-repairs.json")
DEFAULT_CURSOR_ASSET = "Assets/Texture2D/NormalCursor.png"
DEFAULT_CURSOR_GUID = "40a7816c77e6d6b49b8efd741402184e"
DEFAULT_CURSOR_CUSTOM_VALUE = "{fileID: 2800000, guid: %s, type: 3}" % DEFAULT_CURSOR_GUID
DEFAULT_CURSOR_CLEARED_VALUE = "{fileID: 0}"
STANDALONE_PLATFORM = "Standalone"
SCRIPTING_BACKEND_MONO = 0
SCRIPTING_BACKEND_MONO_NAME = "Mono2x"
API_COMPATIBILITY_NET_STANDARD = 6
API_COMPATIBILITY_NET_STANDARD_NAME = "NET_Standard"
API_COMPATIBILITY_NET_STANDARD_DESCRIPTION = ".NET Standard 2.1"

DEFAULT_PROJECT_SETTINGS = {
    "ClusterInputManager.asset": """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!236 &1
ClusterInputManager:
  m_ObjectHideFlags: 0
  m_Inputs: []
""",
    "MemorySettings.asset": """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!387306366 &1
MemorySettings:
  m_ObjectHideFlags: 0
  m_EditorMemorySettings:
    m_MainAllocatorBlockSize: -1
    m_ThreadAllocatorBlockSize: -1
    m_MainGfxBlockSize: -1
    m_ThreadGfxBlockSize: -1
    m_CacheBlockSize: -1
    m_TypetreeBlockSize: -1
    m_ProfilerBlockSize: -1
    m_ProfilerEditorBlockSize: -1
    m_BucketAllocatorGranularity: -1
    m_BucketAllocatorBucketsCount: -1
    m_BucketAllocatorBlockSize: -1
    m_BucketAllocatorBlockCount: -1
    m_ProfilerBucketAllocatorGranularity: -1
    m_ProfilerBucketAllocatorBucketsCount: -1
    m_ProfilerBucketAllocatorBlockSize: -1
    m_ProfilerBucketAllocatorBlockCount: -1
    m_TempAllocatorSizeMain: -1
    m_JobTempAllocatorBlockSize: -1
    m_BackgroundJobTempAllocatorBlockSize: -1
    m_JobTempAllocatorReducedBlockSize: -1
    m_TempAllocatorSizeGIBakingWorker: -1
    m_TempAllocatorSizeNavMeshWorker: -1
    m_TempAllocatorSizeAudioWorker: -1
    m_TempAllocatorSizeCloudWorker: -1
    m_TempAllocatorSizeGfx: -1
    m_TempAllocatorSizeJobWorker: -1
    m_TempAllocatorSizeBackgroundWorker: -1
    m_TempAllocatorSizePreloadManager: -1
  m_PlatformMemorySettings: {}
""",
    "PresetManager.asset": """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!1386491679 &1
PresetManager:
  m_ObjectHideFlags: 0
  serializedVersion: 2
  m_DefaultPresets: {}
""",
    "VersionControlSettings.asset": """%YAML 1.1
%TAG !u! tag:unity3d.com,2011:
--- !u!890905787 &1
VersionControlSettings:
  m_ObjectHideFlags: 0
  m_Mode: Visible Meta Files
  m_CollabEditorSettings:
    inProgressEnabled: 1
""",
}

# Unity 2022.3.60f1 fresh empty project ProjectSettings set (19 files).
DEFAULT_PROJECT_SETTINGS_ALL = [
    "AudioManager.asset", "ClusterInputManager.asset", "DynamicsManager.asset",
    "EditorBuildSettings.asset", "EditorSettings.asset", "GraphicsSettings.asset",
    "InputManager.asset", "MemorySettings.asset", "NavMeshAreas.asset",
    "Physics2DSettings.asset", "PresetManager.asset", "ProjectSettings.asset",
    "ProjectVersion.txt", "QualitySettings.asset", "TagManager.asset",
    "TimeManager.asset", "UnityConnectSettings.asset", "VersionControlSettings.asset",
    "VFXManager.asset",
]

SHADER_MAP = {
    "Assets/Resources/blendvertexcolor.shader": "tk2d_blendvertexcolor.shader",
    "Assets/Resources/sffoglayer.shader": "sffoglayer.shader",
    "Assets/Resources/sfhdrclamp.shader": "sfhdrclamp.shader",
    "Assets/Resources/sflightblendlinear.shader": "sflightblendlinear.shader",
    "Assets/Resources/sflightblendsoft.shader": "sflightblendsoft.shader",
    "Assets/Resources/sfshadowmask.shader": "sfshadowmask.shader",
    "Assets/Resources/sfsoftshadow.shader": "sfsoftshadow.shader",
    "Assets/Resources/shaders/alphareplace.shader": "alphareplace.shader",
    "Assets/Resources/shaders/ambientlightcomputer.shader": "ambientlightcomputer.shader",
    "Assets/Resources/shaders/fastblur.shader": "fastblur.shader",
    "Assets/Resources/shaders/light1.shader": "light1.shader",
    "Assets/Resources/shaders/light20.shader": "light20.shader",
    "Assets/Resources/shaders/light30.shader": "light30.shader",
    "Assets/Resources/shaders/light40.shader": "light40.shader",
    "Assets/Resources/shaders/light50.shader": "light50.shader",
    "Assets/Resources/shaders/light60.shader": "light60.shader",
    "Assets/Resources/shaders/light70.shader": "light70.shader",
    "Assets/Resources/shaders/light80.shader": "light80.shader",
    "Assets/Resources/shaders/light9.shader": "light9.shader",
    "Assets/Resources/shaders/light90.shader": "light90.shader",
    "Assets/Resources/shaders/lightauto.shader": "lightauto.shader",
    "Assets/Resources/shaders/lightblender.shader": "lightblender.shader",
    "Assets/Resources/shaders/lightignoreobstacles.shader": "lightignoreobstacles.shader",
    "Assets/Resources/shaders/lightoverlay.shader": "lightoverlay.shader",
    "Assets/Resources/shaders/lightoverlaysinglecamera.shader": "lightoverlaysinglecamera.shader",
    "Assets/Resources/shaders/normalmap.shader": "normalmap.shader",
    "Assets/Resources/shaders/normalmappedlight.shader": "normalmappedlight.shader",
    "Assets/Resources/shaders/obstacletexturepostprocessor.shader": "obstacletexturepostprocessor.shader",
    "Assets/Resources/shaders/transparentdualcolornormalmapped.shader": "transparentdualcolornormalmapped.shader",
    "Assets/Resources/shaders/transparentnormalmapped.shader": "transparentnormalmapped.shader",
    "Assets/Resources/shaders/transparentvertexcolor.shader": "transparentvertexcolor.shader",
    "Assets/Resources/shaders/unlittransparentdualcolor.shader": "unlittransparentdualcolor.shader",
    "Assets/Shader/tk2d_BlendAdditiveVertexColor.shader": "tk2d_blendadditivevertexcolor.shader",
    "Assets/Shader/tk2d_Depth Mask.shader": "tk2d_depthmask.shader",
    "Assets/Shader/tk2d_LitBlendVertexColor.shader": "tk2d_litblendvertexcolor.shader",
}
SHADER_INCLUDES = {
    "Assets/Resources/shaders/LightBase.cginc": "LightBase.cginc",
}

EDITOR_SRC = os.path.join(ROOT, "scripts", "unity_editor")
EDITOR_SCRIPTS = ["UnityProjectValidation.cs", "UnityBuildLinux.cs", "UnityBuildPlatform.cs"]
SPRITE_FIXER = os.path.join(ROOT, "scripts", "fix_unity_sprite_metadata.py")
DLC_FALLBACK_MARKER = "AppDomain.CurrentDomain.BaseDirectory"
DLC_OLD_BLOCK = (
    "\t\t\tbool flag = File.Exists(Path.GetFullPath(\".\") + \"/Character Pack/CharacterPack.dat\");\n"
    "\t\t\tDebug.Log(\"Checking folder for DLC: \" + Path.GetFullPath(\".\") + \"/Character Pack/: \" + flag);\n"
    "\t\t\tif (flag)\n"
    "\t\t\t{\n"
    "\t\t\t\tDebug.Log(\"Loaded Character Pack DLC (Folder)\");\n"
    "\t\t\t\treturn true;\n"
    "\t\t\t}"
)
DLC_NEW_BLOCK = (
    "\t\t\tstring[] array = new string[4]\n"
    "\t\t\t{\n"
    "\t\t\t\tPath.GetFullPath(\".\"),\n"
    "\t\t\t\tPath.GetDirectoryName(Application.dataPath),\n"
    "\t\t\t\tPath.Combine(Application.dataPath, \"StreamingAssets\"),\n"
    "\t\t\t\tAppDomain.CurrentDomain.BaseDirectory\n"
    "\t\t\t};\n"
    "\t\t\tbool flag = false;\n"
    "\t\t\tforeach (string text in array)\n"
    "\t\t\t{\n"
    "\t\t\t\tif (string.IsNullOrEmpty(text))\n"
    "\t\t\t\t{\n"
    "\t\t\t\t\tcontinue;\n"
    "\t\t\t\t}\n"
    "\t\t\t\tstring text2 = Path.Combine(text, \"Character Pack\");\n"
    "\t\t\t\tflag = File.Exists(Path.Combine(text2, \"CharacterPack.dat\"));\n"
    "\t\t\t\tDebug.Log(\"Checking folder for DLC: \" + text2 + \"/: \" + flag);\n"
    "\t\t\t\tif (flag)\n"
    "\t\t\t\t{\n"
    "\t\t\t\t\tDebug.Log(\"Loaded Character Pack DLC (Folder)\");\n"
    "\t\t\t\t\treturn true;\n"
    "\t\t\t\t}\n"
    "\t\t\t}"
)

FOLLOWER_PLUS_SRC = os.path.join(ROOT, "scripts", "follower_plus", "FollowerInventoryManagement.cs")
FOLLOWER_PLUS_RELP = "Assets/Scripts/Assembly-CSharp/FollowerInventoryManagement.cs"
FOLLOWER_PLUS_META = (
    "fileFormatVersion: 2\n"
    "guid: %s\n"
    "MonoImporter:\n"
    "  externalObjects: {}\n"
    "  serializedVersion: 2\n"
    "  defaultReferences: []\n"
    "  executionOrder: 0\n"
    "  icon: {instanceID: 0}\n"
    "  userData: \n"
    "  assetBundleName: \n"
    "  assetBundleVariant: \n"
)

# Direct in-game integration of cf27n/FollowerPlus v0.1.0 (inventory management).
# Each patch must match exactly once; the marker makes re-runs idempotent.
FOLLOWER_PLUS_PATCHES = [
    {
        "file": "Assets/Scripts/Assembly-CSharp/AgentInteractions.cs",
        "name": "determine_buttons_show_follower_inventory",
        "marker": 'AddButton("ShowFollowerInv");',
        "old": (
            "\t\tif (agent.gc.streamingWorld)\n"
            "\t\t{\n"
            "\t\t\tAddButton(\"CreateQuestStreaming\");\n"
            "\t\t}\n"
            "\t}\n"
            "\n"
            "\tpublic void AddButton(string buttonName)\n"
        ),
        "new": (
            "\t\tif (agent.gc.streamingWorld)\n"
            "\t\t{\n"
            "\t\t\tAddButton(\"CreateQuestStreaming\");\n"
            "\t\t}\n"
            "\t\tif ((agent.employer == interactingAgent || agent.mindControlAgent == interactingAgent) && buttons.Count < 11)\n"
            "\t\t{\n"
            "\t\t\t// 12 interaction slots: keep one for \"Done\", added by WorldSpaceGUI.ShowObjectButtons.\n"
            "\t\t\tAddButton(\"ShowFollowerInv\");\n"
            "\t\t}\n"
            "\t}\n"
            "\n"
            "\tpublic void AddButton(string buttonName)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/AgentInteractions.cs",
        "name": "pressed_button_show_follower_inventory",
        "marker": "FollowerInventoryManagement.SetManagedFollower(interactingAgent, agent);",
        "old": (
            "\t\tinteractor = null;\n"
            "\t\tallAttack = false;\n"
            "\t\tallGoHere = false;\n"
            "\t\tswitch (buttonText)\n"
        ),
        "new": (
            "\t\tinteractor = null;\n"
            "\t\tallAttack = false;\n"
            "\t\tallGoHere = false;\n"
            "\t\tif (buttonText == \"ShowFollowerInv\")\n"
            "\t\t{\n"
            "\t\t\tFollowerInventoryManagement.SetManagedFollower(interactingAgent, agent);\n"
            "\t\t\tagent.ShowNPCChest(agent.inventory, isSpecialDatabase: false);\n"
            "\t\t\treturn;\n"
            "\t\t}\n"
            "\t\tFollowerInventoryManagement.SetManagedFollower(interactingAgent, null);\n"
            "\t\tswitch (buttonText)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/AgentInteractions.cs",
        "name": "give_item_records_borrowed_item",
        "marker": "FollowerInventoryManagement.AddBorrowedItem(givenItemName, interactingAgent, agent);",
        "old": (
            "\t\t\t\t\tif (!agent.inventory.hasEmptySlotForItem(item))\n"
            "\t\t\t\t\t{\n"
            "\t\t\t\t\t\tagent.inventory.PlayerFullResponse(agent);\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t\telse\n"
            "\t\t\t\t\t{\n"
            "\t\t\t\t\t\titem.database.GiveItem(item, agent);\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t}\n"
            "\t\t\t\treturn true;\n"
            "\t\t\t}\n"
            "\t\t\treturn false;\n"
            "\t\t}\n"
            "\t\tif (useOnType == \"OfferDrink\""
        ),
        "new": (
            "\t\t\t\t\tif (!agent.inventory.hasEmptySlotForItem(item))\n"
            "\t\t\t\t\t{\n"
            "\t\t\t\t\t\tagent.inventory.PlayerFullResponse(agent);\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t\telse\n"
            "\t\t\t\t\t{\n"
            "\t\t\t\t\t\tstring givenItemName = item.invItemName;\n"
            "\t\t\t\t\t\titem.database.GiveItem(item, agent);\n"
            "\t\t\t\t\t\tFollowerInventoryManagement.AddBorrowedItem(givenItemName, interactingAgent, agent);\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t}\n"
            "\t\t\t\treturn true;\n"
            "\t\t\t}\n"
            "\t\t\treturn false;\n"
            "\t\t}\n"
            "\t\tif (useOnType == \"OfferDrink\""
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/InvSlot.cs",
        "name": "buy_item_follower_inventory",
        "marker": "FollowerInventoryManagement.TakeBackBorrowedItem(this)",
        "old": (
            "\tpublic bool BuyItem()\n"
            "\t{\n"
            "\t\tif (item != null && (!item.questItem || item.questItemCanBuy) && item.invItemName != \"Money\" && item.itemValue != 0)\n"
        ),
        "new": (
            "\tpublic bool BuyItem()\n"
            "\t{\n"
            "\t\tif (FollowerInventoryManagement.IsManagingInventory(agent, invInterface.chestDatabase))\n"
            "\t\t{\n"
            "\t\t\treturn FollowerInventoryManagement.TakeBackBorrowedItem(this);\n"
            "\t\t}\n"
            "\t\tif (item != null && (!item.questItem || item.questItemCanBuy) && item.invItemName != \"Money\" && item.itemValue != 0)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/InvSlot.cs",
        "name": "update_inv_slot_follower_visuals",
        "marker": "FollowerInventoryManagement.UpdateFollowerInventoryVisuals(this);",
        "old": (
            "\t\tif (invInterfaceTr.localScale != Vector3.one && slotType == \"Player\")\n"
            "\t\t{\n"
            "\t\t\toverSlot = false;\n"
            "\t\t}\n"
            "\t\tSetColor();\n"
            "\t}\n"
            "\n"
            "\tprivate void LateUpdate()\n"
        ),
        "new": (
            "\t\tif (invInterfaceTr.localScale != Vector3.one && slotType == \"Player\")\n"
            "\t\t{\n"
            "\t\t\toverSlot = false;\n"
            "\t\t}\n"
            "\t\tSetColor();\n"
            "\t\tFollowerInventoryManagement.UpdateFollowerInventoryVisuals(this);\n"
            "\t}\n"
            "\n"
            "\tprivate void LateUpdate()\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/LoadLevel.cs",
        "name": "load_stuff_resets_follower_inventory_state",
        "marker": "FollowerInventoryManagement.Reset();",
        "old": (
            "\tpublic void loadStuff()\n"
            "\t{\n"
            "\t\tgc.mainGUI.fader.GetComponent<Animator>().Play(\"FadedOut\", -1, 0f);\n"
        ),
        "new": (
            "\tpublic void loadStuff()\n"
            "\t{\n"
            "\t\tFollowerInventoryManagement.Reset();\n"
            "\t\tgc.mainGUI.fader.GetComponent<Animator>().Play(\"FadedOut\", -1, 0f);\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/LoadLevel.cs",
        "name": "restart_game_clears_follower_leases",
        "marker": "\tpublic void RestartGame(int myLevel)\n\t{\n\t\tFollowerInventoryManagement.ResetLeases();",
        "old": (
            "\tpublic void RestartGame(int myLevel)\n"
            "\t{\n"
            "\t\trestartingGame = true;\n"
        ),
        "new": (
            "\tpublic void RestartGame(int myLevel)\n"
            "\t{\n"
            "\t\tFollowerInventoryManagement.ResetLeases();\n"
            "\t\trestartingGame = true;\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/LoadLevel.cs",
        "name": "quit_to_main_menu_clears_follower_leases",
        "marker": "\tpublic void QuitToMainMenuClearStuff()\n\t{\n\t\tFollowerInventoryManagement.ResetLeases();",
        "old": (
            "\tpublic void QuitToMainMenuClearStuff()\n"
            "\t{\n"
            "\t\tgc.sessionDataBig.curLevel = 0;\n"
        ),
        "new": (
            "\tpublic void QuitToMainMenuClearStuff()\n"
            "\t{\n"
            "\t\tFollowerInventoryManagement.ResetLeases();\n"
            "\t\tgc.sessionDataBig.curLevel = 0;\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/InvInterface.cs",
        "name": "tooltip_follower_inventory_action",
        "marker": "FollowerInventoryManagement.IsBorrowedFollowerItem(invSlot)",
        "old": (
            "\t\t\telse if (invSlot.slotType == \"NPCChest\")\n"
            "\t\t\t{\n"
            "\t\t\t\tbool flag = true;\n"
            "\t\t\t\tif (invSlot.item != null && (invSlot.item.questItem || invSlot.item.invItemName == \"Money\" || invSlot.item.itemValue == 0))\n"
            "\t\t\t\t{\n"
            "\t\t\t\t\tflag = false;\n"
            "\t\t\t\t}\n"
            "\t\t\t\tif (flag)\n"
            "\t\t\t\t{\n"
        ),
        "new": (
            "\t\t\telse if (invSlot.slotType == \"NPCChest\")\n"
            "\t\t\t{\n"
            "\t\t\t\tbool flag = true;\n"
            "\t\t\t\tif (invSlot.item != null && (invSlot.item.questItem || invSlot.item.invItemName == \"Money\" || invSlot.item.itemValue == 0))\n"
            "\t\t\t\t{\n"
            "\t\t\t\t\tflag = false;\n"
            "\t\t\t\t}\n"
            "\t\t\t\tif (FollowerInventoryManagement.IsManagingInventory(invSlot.agent, invSlot.invInterface.chestDatabase))\n"
            "\t\t\t\t{\n"
            "\t\t\t\t\tbool borrowed = FollowerInventoryManagement.IsBorrowedFollowerItem(invSlot);\n"
            "\t\t\t\t\tstring takeKey = mainGUI.agent.controllerType == \"Keyboard\" ? \"TooltipTakeKey\" : \"TooltipTakeJoy\";\n"
            "\t\t\t\t\ttooltipText2[num].text = borrowed ? gc.nameDB.GetName(takeKey, \"Interface\") : \"\";\n"
            "\t\t\t\t\tif (mainGUI.agent.controllerType != \"Keyboard\")\n"
            "\t\t\t\t\t{\n"
            "\t\t\t\t\t\ttooltipButtonImageCanvas[num].enabled = borrowed;\n"
            "\t\t\t\t\t\ttooltipButtonImageCanvas2[num].enabled = false;\n"
            "\t\t\t\t\t\ttooltipButtonImageCanvas3[num].enabled = false;\n"
            "\t\t\t\t\t\ttooltipButtonImageCanvas4[num].enabled = false;\n"
            "\t\t\t\t\t}\n"
            "\t\t\t\t\ttooltipText3[num].text = \"\";\n"
            "\t\t\t\t\ttooltipText4[num].text = \"\";\n"
            "\t\t\t\t\ttooltipText5[num].text = \"\";\n"
            "\t\t\t\t}\n"
            "\t\t\t\telse if (flag)\n"
            "\t\t\t\t{\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/NameDB.cs",
        "name": "interface_name_show_follower_inventory",
        "marker": 'myName == "ShowFollowerInv"',
        "old": (
            "\tpublic string GetName(string myName, string type)\n"
            "\t{\n"
            "\t\tswitch (type)\n"
        ),
        "new": (
            "\tpublic string GetName(string myName, string type)\n"
            "\t{\n"
            "\t\tif (type == \"Interface\" && myName == \"ShowFollowerInv\")\n"
            "\t\t{\n"
            "\t\t\treturn FollowerInventoryManagement.GetInterfaceName(language);\n"
            "\t\t}\n"
            "\t\tswitch (type)\n"
        ),
        },
]

CRUELTY_OF_ROGUE_SRC = os.path.join(ROOT, "scripts", "cruelty_of_rogue", "CrueltyOfRogue.cs")
CRUELTY_OF_ROGUE_RELP = "Assets/Scripts/Assembly-CSharp/CrueltyOfRogue.cs"
CRUELTY_OF_ROGUE_META = (
    "fileFormatVersion: 2\n"
    "guid: %s\n"
    "MonoImporter:\n"
    "  externalObjects: {}\n"
    "  serializedVersion: 2\n"
    "  defaultReferences: []\n"
    "  executionOrder: 0\n"
    "  icon: {instanceID: 0}\n"
    "  userData: \n"
    "  assetBundleName: \n"
    "  assetBundleVariant: \n"
)

# Direct in-game integration of the eight Cruelty of Rogue v1.1.0 mutators.
# Each patch must match exactly once; the marker makes re-runs idempotent.
CRUELTY_OF_ROGUE_PATCHES = [
    {
        "file": "Assets/Scripts/Assembly-CSharp/Unlocks.cs",
        "name": "register_cruelty_mutators",
        "marker": '"InstaDeath", "Challenge", isUnlocked: true',
        "old": (
            "\t\t}\n"
            "\t\tUnlock myUnlock2 = new Unlock(\"Assassin\", \"Agent\", isUnlocked: false, 0, 0, 0);\n"
        ),
        "new": (
            "\t\t}\n"
            "\t\tUnlock crueltyInstaDeath = AddUnlock(new Unlock(\"InstaDeath\", \"Challenge\", isUnlocked: true));\n"
            "\t\tcrueltyInstaDeath.cancellations.Add(\"LowHealth\");\n"
            "\t\tcrueltyInstaDeath.cancellations.Add(\"HalfHealth\");\n"
            "\t\tcrueltyInstaDeath.cancellations.Add(\"FullHealth\");\n"
            "\t\tAddUnlock(new Unlock(\"KillerRollerSkates\", \"Challenge\", isUnlocked: true));\n"
            "\t\tAddUnlock(new Unlock(\"RocketTurret\", \"Challenge\", isUnlocked: true));\n"
            "\t\tAddUnlock(new Unlock(\"VMMalfunction\", \"Challenge\", isUnlocked: true));\n"
            "\t\tAddUnlock(new Unlock(\"LevelUpCurse\", \"Challenge\", isUnlocked: true));\n"
            "\t\tAddUnlock(new Unlock(\"SuperGoonLand\", \"Challenge\", isUnlocked: true));\n"
            "\t\tAddUnlock(new Unlock(\"SpoiledExpired\", \"Challenge\", isUnlocked: true));\n"
            "\t\tAddUnlock(new Unlock(\"IncreaseStatsLittle\", \"Challenge\", isUnlocked: true));\n"
            "\t\tUnlock crueltyLowHealth = GetUnlock(\"LowHealth\", \"Challenge\");\n"
            "\t\tif (crueltyLowHealth != null && !crueltyLowHealth.cancellations.Contains(\"InstaDeath\"))\n"
            "\t\t{\n"
            "\t\t\tcrueltyLowHealth.cancellations.Add(\"InstaDeath\");\n"
            "\t\t}\n"
            "\t\tUnlock crueltyFullHealth = GetUnlock(\"FullHealth\", \"Challenge\");\n"
            "\t\tif (crueltyFullHealth != null && !crueltyFullHealth.cancellations.Contains(\"InstaDeath\"))\n"
            "\t\t{\n"
            "\t\t\tcrueltyFullHealth.cancellations.Add(\"InstaDeath\");\n"
            "\t\t}\n"
            "\t\tUnlock crueltyHalfHealth = GetUnlock(\"HalfHealth\", \"Challenge\");\n"
            "\t\tif (crueltyHalfHealth != null && !crueltyHalfHealth.cancellations.Contains(\"InstaDeath\"))\n"
            "\t\t{\n"
            "\t\t\tcrueltyHalfHealth.cancellations.Add(\"InstaDeath\");\n"
            "\t\t}\n"
            "\t\tUnlock myUnlock2 = new Unlock(\"Assassin\", \"Agent\", isUnlocked: false, 0, 0, 0);\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/NameDB.cs",
        "name": "cruelty_mutator_names_and_descriptions",
        "marker": "CrueltyOfRogue.GetName(myName, language)",
        "old": (
            "\t\tif (type == \"Interface\" && myName == \"ShowFollowerInv\")\n"
            "\t\t{\n"
            "\t\t\treturn FollowerInventoryManagement.GetInterfaceName(language);\n"
            "\t\t}\n"
            "\t\tswitch (type)\n"
        ),
        "new": (
            "\t\tif (type == \"Interface\" && myName == \"ShowFollowerInv\")\n"
            "\t\t{\n"
            "\t\t\treturn FollowerInventoryManagement.GetInterfaceName(language);\n"
            "\t\t}\n"
            "\t\tif (type == \"Unlock\")\n"
            "\t\t{\n"
            "\t\t\tstring crueltyOfRogueName = CrueltyOfRogue.GetName(myName, language);\n"
            "\t\t\tif (crueltyOfRogueName != null)\n"
            "\t\t\t{\n"
            "\t\t\t\treturn crueltyOfRogueName;\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tswitch (type)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/Agent.cs",
        "name": "setup_agent_stats_cruelty_mutators",
        "marker": "CrueltyOfRogue.OnAgentSetupStats(this);",
        "old": (
            "\t\tif (!(bigQuest == \"Comedian\") && !(bigQuest == \"Werewolf\") && !(bigQuest == \"Athlete\") && !(bigQuest == \"Thief\") && !(bigQuest == \"Businessman\"))\n"
            "\t\t{\n"
            "\t\t\t_ = bigQuest == \"Shopkeeper\";\n"
            "\t\t}\n"
            "\t}\n"
            "\n"
            "\tpublic void AddMoneyAtPlayerStart()\n"
        ),
        "new": (
            "\t\tif (!(bigQuest == \"Comedian\") && !(bigQuest == \"Werewolf\") && !(bigQuest == \"Athlete\") && !(bigQuest == \"Thief\") && !(bigQuest == \"Businessman\"))\n"
            "\t\t{\n"
            "\t\t\t_ = bigQuest == \"Shopkeeper\";\n"
            "\t\t}\n"
            "\t\tCrueltyOfRogue.OnAgentSetupStats(this);\n"
            "\t}\n"
            "\n"
            "\tpublic void AddMoneyAtPlayerStart()\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/Agent.cs",
        "name": "set_endurance_insta_death",
        "marker": 'gc.challenges.Contains("InstaDeath") && isPlayer > 0',
        "old": (
            "\t\tif (gc.challenges.Contains(\"LowHealth\"))\n"
            "\t\t{\n"
            "\t\t\thealthMax = Mathf.Round(healthMax / 4f);\n"
            "\t\t}\n"
            "\t\tif (health > healthMax)\n"
            "\t\t{\n"
            "\t\t\thealth = healthMax;\n"
            "\t\t}\n"
        ),
        "new": (
            "\t\tif (gc.challenges.Contains(\"LowHealth\"))\n"
            "\t\t{\n"
            "\t\t\thealthMax = Mathf.Round(healthMax / 4f);\n"
            "\t\t}\n"
            "\t\tif (gc.challenges.Contains(\"InstaDeath\") && isPlayer > 0)\n"
            "\t\t{\n"
            "\t\t\thealthMax = 1f;\n"
            "\t\t}\n"
            "\t\tif (health > healthMax)\n"
            "\t\t{\n"
            "\t\t\thealth = healthMax;\n"
            "\t\t}\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/Turret.cs",
        "name": "fire_gun_rocket_turret",
        "marker": "rocketTurret ? bulletStatus.Rocket",
        "old": (
            "\t\tBullet bullet = gc.spawnerMain.SpawnBullet(tr.position, bulletStatus.Normal, this);\n"
            "\t\tbullet.movement.RotateToObjectOffsetTr(opponent.go);\n"
            "\t\tbullet.movement.MoveForwardTransform(0.48f);\n"
            "\t\tgc.audioHandler.Play(this, \"MachineGunFire\");\n"
        ),
        "new": (
            "\t\tbool rocketTurret = gc.challenges.Contains(\"RocketTurret\");\n"
            "\t\tBullet bullet = gc.spawnerMain.SpawnBullet(tr.position, rocketTurret ? bulletStatus.Rocket : bulletStatus.Normal, this);\n"
            "\t\tbullet.movement.RotateToObjectOffsetTr(opponent.go);\n"
            "\t\tbullet.movement.MoveForwardTransform(0.48f);\n"
            "\t\tgc.audioHandler.Play(this, rocketTurret ? \"RocketLauncherFire\" : \"MachineGunFire\");\n"
            "\t\tif (rocketTurret)\n"
            "\t\t{\n"
            "\t\t\tgc.spawnerMain.SpawnLightTemp(tr.position, null, \"GunFlash\");\n"
            "\t\t}\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/SkillPoints.cs",
        "name": "level_up_curse_no_full_heal",
        "marker": 'if (!gc.challenges.Contains("LevelUpCurse") && this.agent.health > 0f && !gc.menuGUI.demoOver)',
        "old": (
            "\t\t\tif (this.agent.health > 0f && !gc.menuGUI.demoOver)\n"
        ),
        "new": (
            "\t\t\tif (!gc.challenges.Contains(\"LevelUpCurse\") && this.agent.health > 0f && !gc.menuGUI.demoOver)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/SkillPoints.cs",
        "name": "level_up_curse_no_resurrect_heal",
        "marker": 'else if (!gc.challenges.Contains("LevelUpCurse"))',
        "old": (
            "\t\t\telse\n"
            "\t\t\t{\n"
            "\t\t\t\tthis.agent.fullHealthAfterResurrect = true;\n"
            "\t\t\t}\n"
        ),
        "new": (
            "\t\t\telse if (!gc.challenges.Contains(\"LevelUpCurse\"))\n"
            "\t\t\t{\n"
            "\t\t\t\tthis.agent.fullHealthAfterResurrect = true;\n"
            "\t\t\t}\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/BasicAgent.cs",
        "name": "spawn_guard_maximum_security",
        "marker": 'gc.challenges.Contains("SuperGoonLand")',
        "old": (
            "\t\tif (((!gc.challenges.Contains(\"QuickGame\") && gc.sessionDataBig.curLevelEndless > 9) || (gc.challenges.Contains(\"QuickGame\") && gc.sessionDataBig.curLevelEndless > 6)) && agentName == \"Guard\")\n"
        ),
        "new": (
            "\t\tif (((!gc.challenges.Contains(\"QuickGame\") && gc.sessionDataBig.curLevelEndless > 9) || (gc.challenges.Contains(\"QuickGame\") && gc.sessionDataBig.curLevelEndless > 6) || gc.challenges.Contains(\"SuperGoonLand\")) && agentName == \"Guard\")\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/ItemFunctions.cs",
        "name": "determine_health_change_spoiled_expired",
        "marker": 'gc.challenges.Contains("SpoiledExpired")',
        "old": (
            "\t\tif (gc.challenges.Contains(\"DoctorsMoreImportant\") && (item.Categories.Contains(\"Health\") || item.Categories.Contains(\"Food\") || item.Categories.Contains(\"Alcohol\")))\n"
            "\t\t{\n"
            "\t\t\tnum /= 2.5f;\n"
            "\t\t}\n"
            "\t\treturn (int)num;\n"
        ),
        "new": (
            "\t\tif (gc.challenges.Contains(\"DoctorsMoreImportant\") && (item.Categories.Contains(\"Health\") || item.Categories.Contains(\"Food\") || item.Categories.Contains(\"Alcohol\")))\n"
            "\t\t{\n"
            "\t\t\tnum /= 2.5f;\n"
            "\t\t}\n"
            "\t\tif (item.itemType == \"Food\" && (item.Categories.Contains(\"Food\") || item.Categories.Contains(\"Alcohol\")) && gc.challenges.Contains(\"SpoiledExpired\"))\n"
            "\t\t{\n"
            "\t\t\tnum = 0f - num;\n"
            "\t\t}\n"
            "\t\treturn (int)num;\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/ObjectReal.cs",
        "name": "vending_machine_malfunction_interact",
        "marker": "CrueltyOfRogue.OnVendingMachineInteract(this);",
        "old": (
            "\tpublic override void Interact(Agent agent)\n"
            "\t{\n"
            "\t\tbase.Interact(agent);\n"
            "\t\tplayerInvDatabase = agent.GetComponent<InvDatabase>();\n"
            "\t}\n"
        ),
        "new": (
            "\tpublic override void Interact(Agent agent)\n"
            "\t{\n"
            "\t\tbase.Interact(agent);\n"
            "\t\tplayerInvDatabase = agent.GetComponent<InvDatabase>();\n"
            "\t\tCrueltyOfRogue.OnVendingMachineInteract(this);\n"
            "\t}\n"
        ),
    },
]

RANDOM_CHIMP_EVENT_SRC = os.path.join(ROOT, "scripts", "random_chimp_event", "RandomChimpEvent.cs")
RANDOM_CHIMP_EVENT_RELP = "Assets/Scripts/Assembly-CSharp/RandomChimpEvent.cs"

# Direct in-game integration of the two Random Chimp Event v1.0.0 mutators.
# Each patch must match exactly once; the marker makes re-runs idempotent.
# Patches depend on the Cruelty of Rogue patches being applied first.
RANDOM_CHIMP_EVENT_PATCHES = [
    {
        "file": "Assets/Scripts/Assembly-CSharp/Unlocks.cs",
        "name": "register_random_chimp_event_mutators",
        "marker": '"RandomChimpEvent", "Challenge", isUnlocked: true',
        "old": (
            "\t\tUnlock crueltyHalfHealth = GetUnlock(\"HalfHealth\", \"Challenge\");\n"
            "\t\tif (crueltyHalfHealth != null && !crueltyHalfHealth.cancellations.Contains(\"InstaDeath\"))\n"
            "\t\t{\n"
            "\t\t\tcrueltyHalfHealth.cancellations.Add(\"InstaDeath\");\n"
            "\t\t}\n"
            "\t\tUnlock myUnlock2 = new Unlock(\"Assassin\", \"Agent\", isUnlocked: false, 0, 0, 0);\n"
        ),
        "new": (
            "\t\tUnlock crueltyHalfHealth = GetUnlock(\"HalfHealth\", \"Challenge\");\n"
            "\t\tif (crueltyHalfHealth != null && !crueltyHalfHealth.cancellations.Contains(\"InstaDeath\"))\n"
            "\t\t{\n"
            "\t\t\tcrueltyHalfHealth.cancellations.Add(\"InstaDeath\");\n"
            "\t\t}\n"
            "\t\tUnlock randomChimpEvent = AddUnlock(new Unlock(\"RandomChimpEvent\", \"Challenge\", isUnlocked: true));\n"
            "\t\trandomChimpEvent.cancellations.Add(\"RandomChimpEvent2\");\n"
            "\t\tUnlock randomChimpEvent2 = AddUnlock(new Unlock(\"RandomChimpEvent2\", \"Challenge\", isUnlocked: true));\n"
            "\t\trandomChimpEvent2.cancellations.Add(\"RandomChimpEvent\");\n"
            "\t\tUnlock myUnlock2 = new Unlock(\"Assassin\", \"Agent\", isUnlocked: false, 0, 0, 0);\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/NameDB.cs",
        "name": "random_chimp_event_names_and_descriptions",
        "marker": "RandomChimpEvent.GetName(myName, language)",
        "old": (
            "\t\tif (type == \"Unlock\")\n"
            "\t\t{\n"
            "\t\t\tstring crueltyOfRogueName = CrueltyOfRogue.GetName(myName, language);\n"
            "\t\t\tif (crueltyOfRogueName != null)\n"
            "\t\t\t{\n"
            "\t\t\t\treturn crueltyOfRogueName;\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tswitch (type)\n"
        ),
        "new": (
            "\t\tif (type == \"Unlock\")\n"
            "\t\t{\n"
            "\t\t\tstring crueltyOfRogueName = CrueltyOfRogue.GetName(myName, language);\n"
            "\t\t\tif (crueltyOfRogueName != null)\n"
            "\t\t\t{\n"
            "\t\t\t\treturn crueltyOfRogueName;\n"
            "\t\t\t}\n"
            "\t\t\tstring randomChimpEventName = RandomChimpEvent.GetName(myName, language);\n"
            "\t\t\tif (randomChimpEventName != null)\n"
            "\t\t\t{\n"
            "\t\t\t\treturn randomChimpEventName;\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tswitch (type)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/Agent.cs",
        "name": "setup_agent_stats_random_chimp_event",
        "marker": "RandomChimpEvent.OnAgentSetupStats(this);",
        "old": (
            "\t\tCrueltyOfRogue.OnAgentSetupStats(this);\n"
            "\t}\n"
            "\n"
            "\tpublic void AddMoneyAtPlayerStart()\n"
        ),
        "new": (
            "\t\tCrueltyOfRogue.OnAgentSetupStats(this);\n"
            "\t\tRandomChimpEvent.OnAgentSetupStats(this);\n"
            "\t}\n"
            "\n"
            "\tpublic void AddMoneyAtPlayerStart()\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/Relationships.cs",
        "name": "setup_relationship_original_random_chimp_event",
        "marker": "RandomChimpEvent.OnSetupRelationshipOriginal(this, agent, otherAgent, gc)",
        "old": (
            "\tpublic void SetupRelationshipOriginal(Agent otherAgent)\n"
            "\t{\n"
            "\t\tif (gc.levelType == \"HomeBase\")\n"
        ),
        "new": (
            "\tpublic void SetupRelationshipOriginal(Agent otherAgent)\n"
            "\t{\n"
            "\t\tif (RandomChimpEvent.OnSetupRelationshipOriginal(this, agent, otherAgent, gc))\n"
            "\t\t{\n"
            "\t\t\treturn;\n"
            "\t\t}\n"
            "\t\tif (gc.levelType == \"HomeBase\")\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/AgentHitbox.cs",
        "name": "setup_body_strings_random_chimp_event",
        "marker": "RandomChimpEvent.ReplaceGorillaBodyStrings(agentBodyStrings, gc);",
        "old": (
            "\t\t\telse\n"
            "\t\t\t{\n"
            "\t\t\t\teyesWideStrings.Add(\"EyesWide\" + text);\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t}\n"
            "\n"
            "\tpublic Color32 chooseSkinColor(string agentName)\n"
        ),
        "new": (
            "\t\t\telse\n"
            "\t\t\t{\n"
            "\t\t\t\teyesWideStrings.Add(\"EyesWide\" + text);\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\tRandomChimpEvent.ReplaceGorillaBodyStrings(agentBodyStrings, gc);\n"
            "\t}\n"
            "\n"
            "\tpublic Color32 chooseSkinColor(string agentName)\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/RandomAgentWeapons.cs",
        "name": "fill_agent_weapons_random_chimp_event",
        "marker": "RandomChimpEvent.AddChimpWeaponLists();",
        "old": (
            "\t\trList = component.CreateRandomList(\"ZombieWeapon5\", \"AgentWeapons\", \"\");\n"
            "\t\tcomponent.CreateRandomElement(rList, \"Empty\", 8);\n"
            "\t}\n"
            "}\n"
        ),
        "new": (
            "\t\trList = component.CreateRandomList(\"ZombieWeapon5\", \"AgentWeapons\", \"\");\n"
            "\t\tcomponent.CreateRandomElement(rList, \"Empty\", 8);\n"
            "\t\tRandomChimpEvent.AddChimpWeaponLists();\n"
            "\t}\n"
            "}\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/InvDatabase.cs",
        "name": "add_rand_weapon_random_chimp_event",
        "marker": "RandomChimpEvent.AddChimpWeapon(this, gc);",
        "old": (
            "\tpublic InvItem AddRandWeapon()\n"
            "\t{\n"
            "\t\tif (gc.levelType == \"Tutorial\")\n"
        ),
        "new": (
            "\tpublic InvItem AddRandWeapon()\n"
            "\t{\n"
            "\t\tRandomChimpEvent.AddChimpWeapon(this, gc);\n"
            "\t\tif (gc.levelType == \"Tutorial\")\n"
        ),
    },
    {
        "file": "Assets/Scripts/Assembly-CSharp/LoadLevel.cs",
        "name": "setup_more3_3_random_chimp_event",
        "marker": "RandomChimpEvent.SpawnChimps(gc);",
        "old": (
            "\t\tgc.tileInfo.SetupOrganicTiles(singleChunk: false);\n"
            "\t\tgc.tileInfo.SetupOrganicTiles2(singleChunk: false);\n"
            "\t\ttilemapFloors4.Build();\n"
            "\t\tminimap.UpdateMiniMap();\n"
            "\t\tInvoke(\"SetupMore4\", 0.1f);\n"
        ),
        "new": (
            "\t\tgc.tileInfo.SetupOrganicTiles(singleChunk: false);\n"
            "\t\tgc.tileInfo.SetupOrganicTiles2(singleChunk: false);\n"
            "\t\ttilemapFloors4.Build();\n"
            "\t\tminimap.UpdateMiniMap();\n"
            "\t\tRandomChimpEvent.SpawnChimps(gc);\n"
            "\t\tInvoke(\"SetupMore4\", 0.1f);\n"
        ),
    },
]

INTEGRATED_WORKSHOP_SRC_DIR = os.path.join(ROOT, "scripts", "integrated_workshop_content")
INTEGRATED_WORKSHOP_CS_SRC = os.path.join(INTEGRATED_WORKSHOP_SRC_DIR, "IntegratedWorkshopContent.cs")
INTEGRATED_WORKSHOP_CS_RELP = "Assets/Scripts/Assembly-CSharp/IntegratedWorkshopContent.cs"
OFFLINE_REBUILD_SRC_DIR = os.path.join(ROOT, "scripts", "offline_rebuild")
OFFLINE_REBUILD_PATCHES_FILE = os.path.join(OFFLINE_REBUILD_SRC_DIR, "patches.json")
OFFLINE_REBUILD_MEASUREMENT_ONLY_RELP = [
    "Assets/Scripts/Assembly-CSharp/OfflinePerf.cs",
    "Assets/Scripts/Assembly-CSharp/OfflinePerf.cs.meta",
]
OFFLINE_REBUILD_CAM_ONLY_RELP = [
    "Assets/Scripts/Assembly-CSharp/OfflineCam.cs",
    "Assets/Scripts/Assembly-CSharp/OfflineCam.cs.meta",
]
OFFLINE_REBUILD_NEW_FILES = [
    ("OfflineSaveStore.cs", "OfflineSaveStore.cs", "Assets/Scripts/Assembly-CSharp/OfflineSaveStore.cs"),
    ("OfflineRuntime.cs", "OfflineRuntime.cs", "Assets/Scripts/Assembly-CSharp/OfflineRuntime.cs"),
    ("OfflineOptions.cs", "OfflineOptions.cs", "Assets/Scripts/Assembly-CSharp/OfflineOptions.cs"),
    ("OfflineLang.cs", "OfflineLang.cs", "Assets/Scripts/Assembly-CSharp/OfflineLang.cs"),
    ("OfflineFast.cs", "OfflineFast.cs", "Assets/Scripts/Assembly-CSharp/OfflineFast.cs"),
    ("OfflineOverlay.cs", "OfflineOverlay.cs", "Assets/Scripts/Assembly-CSharp/OfflineOverlay.cs"),
    ("OfflineTouch.cs", "OfflineTouch.cs", "Assets/Scripts/Assembly-CSharp/OfflineTouch.cs"),
    ("OfflineFpsProbe.cs", "OfflineFpsProbe.cs", "Assets/Scripts/Assembly-CSharp/OfflineFpsProbe.cs"),
    ("OfflineLoadTiming.cs", "OfflineLoadTiming.cs", "Assets/Scripts/Assembly-CSharp/OfflineLoadTiming.cs"),
    ("OfflineAI.cs", "OfflineAI.cs", "Assets/Scripts/Assembly-CSharp/OfflineAI.cs"),
    ("OfflineAITemoignage.cs", "OfflineAITemoignage.cs", "Assets/Scripts/Assembly-CSharp/OfflineAITemoignage.cs"),
    ("OfflineAILaisserPasser.cs", "OfflineAILaisserPasser.cs", "Assets/Scripts/Assembly-CSharp/OfflineAILaisserPasser.cs"),
    ("OfflineAISalutations.cs", "OfflineAISalutations.cs", "Assets/Scripts/Assembly-CSharp/OfflineAISalutations.cs"),
    ("OfflineAIChatter.cs", "OfflineAIChatter.cs", "Assets/Scripts/Assembly-CSharp/OfflineAIChatter.cs"),
    ("OfflineErrands.cs", "OfflineErrands.cs", "Assets/Scripts/Assembly-CSharp/OfflineErrands.cs"),
    ("Updater.cs", "Updater.cs", "Assets/Scripts/Assembly-CSharp/Updater.cs"),
    ("MeleeColliders.cs", "MeleeColliders.cs", "Assets/Scripts/Assembly-CSharp/MeleeColliders.cs"),
]
OFFLINE_REBUILD_STREAMING_FILES = [
    ("StreamingAssets/OfflineAI/repliques.txt", "Assets/StreamingAssets/OfflineAI/repliques.txt"),
]
def offline_rebuild_profile_files(profile):
    """Return (template_name, dst_name, relp) tuples for the requested build profile.

    final: clean Updater.cs, no OfflinePerf probe, no OfflineCam.
    measurement: instrumented measurement/Updater.cs plus measurement/OfflinePerf.cs.
    cam: final sources plus cam/OfflineCam.cs (visual proof spectator, inactive without SOR_CAM_AGENT).
    """
    if profile == "final":
        return list(OFFLINE_REBUILD_NEW_FILES)
    if profile == "cam":
        files = list(OFFLINE_REBUILD_NEW_FILES)
        files.append(("cam/OfflineCam.cs", "OfflineCam.cs", "Assets/Scripts/Assembly-CSharp/OfflineCam.cs"))
        return files
    files = []
    for template_name, dst_name, relp in OFFLINE_REBUILD_NEW_FILES:
        if template_name == "Updater.cs":
            files.append(("measurement/Updater.cs", dst_name, relp))
        else:
            files.append((template_name, dst_name, relp))
    files.append(("measurement/OfflinePerf.cs", "OfflinePerf.cs", "Assets/Scripts/Assembly-CSharp/OfflinePerf.cs"))
    return files


INTEGRATED_WORKSHOP_PAYLOAD_DIR = os.path.join(INTEGRATED_WORKSHOP_SRC_DIR, "payload")
INTEGRATED_WORKSHOP_MANIFEST = os.path.join(INTEGRATED_WORKSHOP_SRC_DIR, "manifest.json")
INTEGRATED_WORKSHOP_STREAM_RELP = "Assets/StreamingAssets/IntegratedWorkshopContent"


def default_asset_meta(guid, is_folder):
    lines = ["fileFormatVersion: 2", "guid: " + guid]
    if is_folder:
        lines.append("folderAsset: yes")
    lines.extend([
        "DefaultImporter:",
        "  externalObjects: {}",
        "  userData: ",
        "  assetBundleName: ",
        "  assetBundleVariant: ",
    ])
    return "\n".join(lines) + "\n"

# Direct integration of 15 Steam Workshop chunk packs and the 22 custom
# characters from The Carlos Agents collection. The bundled payload is copied
# on startup into the folders scanned by the native custom-content menus.
INTEGRATED_WORKSHOP_PATCHES = [
    {
        "file": "Assets/Scripts/Assembly-CSharp/GameController.cs",
        "name": "install_integrated_workshop_content_at_startup",
        "marker": "IntegratedWorkshopContent.Install(this);",
        "old": (
            "\t\t\tif (sessionDataBig.usingSteamReal)\n"
            "\t\t\t{\n"
            "\t\t\t\tsteamGog.CopyWorkshopItems();\n"
            "\t\t\t}\n"
            "\t\t}\n"
            "\t\telse if (!sessionDataBig.loaded && debugMode)\n"
        ),
        "new": (
            "\t\t\tif (sessionDataBig.usingSteamReal)\n"
            "\t\t\t{\n"
            "\t\t\t\tsteamGog.CopyWorkshopItems();\n"
            "\t\t\t}\n"
            "\t\t\tIntegratedWorkshopContent.Install(this);\n"
            "\t\t}\n"
            "\t\telse if (!sessionDataBig.loaded && debugMode)\n"
        ),
    },
]

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def source_monoscript_ref(relp):
    p = os.path.join(WORK, *relp.split("/"))
    meta = p + ".meta"
    if not os.path.isfile(p) or not os.path.isfile(meta):
        return None
    guid = sup.game_source_guid(relp)
    if ("guid: " + guid) not in read_text(meta):
        return None
    return "{fileID: 11500000, guid: %s, type: 3}" % guid


def load_previous_report():
    if os.path.isfile(REPORT):
        try:
            with open(REPORT, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def repair_default_cursor(errors):
    """Clear the custom PlayerSettings default cursor that crashes cached
    Linux batchmode -nographics Editor startup in Xcursor (UUM-142569)."""
    result = {
        "path": "ProjectSettings/ProjectSettings.asset",
        "setting": "defaultCursor",
        "original_value": DEFAULT_CURSOR_CUSTOM_VALUE,
        "current_value": None,
        "cleared": False,
        "changed_this_run": False,
        "asset": DEFAULT_CURSOR_ASSET,
        "asset_guid": DEFAULT_CURSOR_GUID,
        "reason": (
            "Unity 2022.3.60f1 on Linux segfaults at Editor startup in "
            "XcursorImageLoadCursor/XAddExtension via PlayerSettings::InitDefaultCursors "
            "when a cached Library resolves the custom default cursor and the Editor runs "
            "with -batchmode -nographics (UUM-142569). A fresh copy without Library does "
            "not resolve the imported cursor on its first startup. GameController calls "
            "MouseCursorSet.SetupCursors() to set the game's runtime cursors from "
            "GameResources.mouseCursors, and the NormalCursor asset and meta stay intact."
        ),
        "idempotent": True,
    }
    ps_path = os.path.join(WORK, "ProjectSettings", "ProjectSettings.asset")
    if not os.path.isfile(ps_path):
        errors.append("ProjectSettings.asset missing for default cursor repair")
        return result
    lines = read_text(ps_path).splitlines(keepends=True)
    idx = [i for i, line in enumerate(lines) if re.match(r"^\s*defaultCursor:", line)]
    if len(idx) != 1:
        errors.append("expected exactly one defaultCursor line in ProjectSettings.asset, found %d" % len(idx))
        return result
    line = lines[idx[0]]
    current = line.split(":", 1)[1].strip()
    result["current_value"] = current
    if current == DEFAULT_CURSOR_CUSTOM_VALUE:
        indent = line[:len(line) - len(line.lstrip())]
        nl = "\r\n" if line.endswith("\r\n") else ("\n" if line.endswith("\n") else "")
        lines[idx[0]] = f"{indent}defaultCursor: {DEFAULT_CURSOR_CLEARED_VALUE}{nl}"
        write_text(ps_path, "".join(lines))
        result["changed_this_run"] = True
        result["current_value"] = DEFAULT_CURSOR_CLEARED_VALUE
    elif current != DEFAULT_CURSOR_CLEARED_VALUE:
        errors.append("unexpected defaultCursor value in ProjectSettings.asset: " + current)
        return result
    result["cleared"] = result["current_value"] == DEFAULT_CURSOR_CLEARED_VALUE
    asset = os.path.join(WORK, *DEFAULT_CURSOR_ASSET.split("/"))
    meta = asset + ".meta"
    if (not os.path.isfile(asset) or not os.path.isfile(meta)
            or ("guid: " + DEFAULT_CURSOR_GUID) not in read_text(meta)):
        errors.append("NormalCursor asset/meta with default cursor GUID is missing")
        result["cleared"] = False
    return result


def set_unity_platform_map(text, key, platform, value):
    """Set one platform entry in a top-level Unity PlayerSettings map.

    Returns (new_text, changed). Existing entries for other platforms are kept.
    """
    lines = text.splitlines(keepends=True)
    pat = re.compile(r"^(\s*)" + re.escape(key) + r":\s*(.*?)\s*(\r?\n)?$")
    matches = [i for i, line in enumerate(lines) if pat.match(line)]
    if len(matches) != 1:
        raise ValueError("expected exactly one %s line in ProjectSettings.asset, found %d" % (key, len(matches)))
    i = matches[0]
    m = pat.match(lines[i])
    indent = m.group(1)
    inline = m.group(2).strip()
    nl = "\r\n" if lines[i].endswith("\r\n") else "\n"
    if inline not in ("", "{}"):
        raise ValueError("unexpected inline value for %s in ProjectSettings.asset: %s" % (key, inline))
    # Stop at the first blank line or line indented at/below the map key so blank
    # lines after the map stay byte-for-byte intact.
    j = i + 1
    block = []
    while j < len(lines):
        line = lines[j]
        if line.strip() == "":
            break
        cur_indent = len(line) - len(line.lstrip(" "))
        if cur_indent <= len(indent):
            break
        block.append(line)
        j += 1
    entries = []
    for line in block:
        if not line.strip():
            continue
        em = re.match(r"^\s*([A-Za-z0-9_]+):\s*(.*?)\s*$", line)
        if not em:
            raise ValueError("unexpected line in %s map: %r" % (key, line))
        entries.append([em.group(1), em.group(2)])
    found = False
    for entry in entries:
        if entry[0] == platform:
            entry[1] = str(value)
            found = True
    if not found:
        entries.append([platform, str(value)])
    child = indent + "  "
    replacement = [f"{indent}{key}:{nl}"] + [f"{child}{k}: {v}{nl}" for k, v in entries]
    old = lines[i:j]
    if old == replacement:
        return text, False
    lines[i:j] = replacement
    return "".join(lines), True


def get_unity_platform_map_entry(text, key, platform):
    lines = text.splitlines()
    pat = re.compile(r"^(\s*)" + re.escape(key) + r":\s*(.*?)\s*$")
    matches = [i for i, line in enumerate(lines) if pat.match(line)]
    if len(matches) != 1:
        raise ValueError("expected exactly one %s line in ProjectSettings.asset, found %d" % (key, len(matches)))
    i = matches[0]
    m = pat.match(lines[i])
    indent = len(m.group(1))
    inline = m.group(2).strip()
    if inline == "{}":
        return None
    if inline:
        raise ValueError("unexpected inline value for %s in ProjectSettings.asset: %s" % (key, inline))
    for line in lines[i + 1:]:
        if not line.strip():
            continue
        cur_indent = len(line) - len(line.lstrip(" "))
        if cur_indent <= indent:
            break
        em = re.match(r"^\s*([A-Za-z0-9_]+):\s*(.*?)\s*$", line)
        if em and em.group(1) == platform:
            raw = em.group(2)
            try:
                return int(raw)
            except ValueError:
                return raw
    return None


def repair_player_settings(errors):
    """Set explicit Linux/Standalone Mono backend and .NET Standard 2.1 API compatibility."""
    result = {
        "path": "ProjectSettings/ProjectSettings.asset",
        "platform": STANDALONE_PLATFORM,
        "scripting_backend": {
            "key": "scriptingBackend",
            "value": SCRIPTING_BACKEND_MONO,
            "name": SCRIPTING_BACKEND_MONO_NAME,
            "live_value": None,
        },
        "api_compatibility_level": {
            "key": "apiCompatibilityLevelPerPlatform",
            "value": API_COMPATIBILITY_NET_STANDARD,
            "name": API_COMPATIBILITY_NET_STANDARD_NAME,
            "description": API_COMPATIBILITY_NET_STANDARD_DESCRIPTION,
            "live_value": None,
        },
        "changed_this_run": False,
        "idempotent": True,
        "note": (
            "Explicit Linux/Standalone overrides in ProjectSettings.asset: Mono scripting "
            "backend (Standalone: 0) and .NET Standard 2.1 API compatibility "
            "(Standalone: 6). Global apiCompatibilityLevel stays 3; Unity reads the "
            "Standalone override as value 6."
        ),
    }
    ps_path = os.path.join(WORK, "ProjectSettings", "ProjectSettings.asset")
    if not os.path.isfile(ps_path):
        errors.append("ProjectSettings.asset missing for player settings repair")
        return result
    text = read_text(ps_path)
    new_text = text
    idempotent = True
    for key, value in (
        (result["scripting_backend"]["key"], SCRIPTING_BACKEND_MONO),
        (result["api_compatibility_level"]["key"], API_COMPATIBILITY_NET_STANDARD),
    ):
        try:
            new_text, _ = set_unity_platform_map(new_text, key, STANDALONE_PLATFORM, value)
            _, second_changed = set_unity_platform_map(new_text, key, STANDALONE_PLATFORM, value)
        except ValueError as exc:
            errors.append(str(exc))
            return result
        if second_changed:
            idempotent = False
    result["idempotent"] = idempotent
    if not idempotent:
        errors.append("player settings map update is not idempotent")
    if new_text != text:
        write_text(ps_path, new_text)
        result["changed_this_run"] = True
    live = read_text(ps_path)
    for spec in (result["scripting_backend"], result["api_compatibility_level"]):
        try:
            spec["live_value"] = get_unity_platform_map_entry(live, spec["key"], STANDALONE_PLATFORM)
        except ValueError as exc:
            errors.append(str(exc))
            return result
        if spec["live_value"] != spec["value"]:
            errors.append("%s %s is %r, expected %d" % (
                spec["key"], STANDALONE_PLATFORM, spec["live_value"], spec["value"]))
    return result


UNUSED_EOS_PLUGIN_RELPATHS = [
    "Assets/Plugins/ARM64/libEOSSDK-LinuxArm64-Shipping.so",
    "Assets/Plugins/x86_64/libEOSSDK-Linux-Shipping.so",
]


def relocate_unused_eos_plugins(errors):
    """Move the unused Epic Online Services native SDKs out of Assets/ (offline build).

    EOS is only called by the online Steam/Galaxy lobby paths, which the offline
    rebuild disables. Keeping the ARM64 library in an x86_64 player wastefully
    ships 25.8 MB, and the x86_64 library is never loaded in offline play. The
    files are archived under ExportedProject/UnusedPlugins/EOS (outside Assets/)
    so Unity does not copy them into the player; nothing is deleted.
    """
    result = {
        "archive_dir": "runtime/unity-project/ExportedProject/UnusedPlugins/EOS",
        "archived_this_run": [],
        "already_archived": [],
        "archived_bytes": 0,
        "status": "failed",
        "changed_this_run": False,
    }
    archive_dir = os.path.join(WORK, "UnusedPlugins", "EOS")
    failed = False
    for relp in UNUSED_EOS_PLUGIN_RELPATHS:
        for src_rel in (relp, relp + ".meta"):
            src = os.path.join(WORK, *src_rel.split("/"))
            dest = os.path.join(archive_dir, os.path.basename(src_rel))
            if os.path.isfile(src):
                try:
                    os.makedirs(archive_dir, exist_ok=True)
                    if os.path.isfile(dest):
                        os.remove(dest)
                    os.replace(src, dest)
                    result["archived_this_run"].append(src_rel)
                    result["changed_this_run"] = True
                    result["archived_bytes"] += os.path.getsize(dest)
                except Exception as exc:
                    errors.append("could not archive unused EOS plugin %s: %s" % (src_rel, exc))
                    failed = True
            elif os.path.isfile(dest):
                result["already_archived"].append(src_rel)
            else:
                errors.append("missing unused EOS plugin and archive copy: " + src_rel)
                failed = True
    if not failed:
        result["status"] = "applied" if result["changed_this_run"] else "already_applied"
    return result


def repair_project_settings(errors):
    ps_dir = os.path.join(WORK, "ProjectSettings")
    os.makedirs(ps_dir, exist_ok=True)
    restored = []
    present = []
    matches = {}
    for name, content in DEFAULT_PROJECT_SETTINGS.items():
        p = os.path.join(ps_dir, name)
        if not os.path.isfile(p):
            write_text(p, content)
            restored.append(name)
        present.append(name)
        matches[name] = os.path.isfile(p) and read_text(p) == content
    missing_all = [n for n in DEFAULT_PROJECT_SETTINGS_ALL
                   if not os.path.isfile(os.path.join(ps_dir, n))]
    if missing_all:
        errors.append("missing default ProjectSettings files: " + ", ".join(missing_all))
    extra = sorted(n for n in os.listdir(ps_dir)
                   if os.path.isfile(os.path.join(ps_dir, n))
                   and n not in DEFAULT_PROJECT_SETTINGS_ALL)
    return {
        "default_files_expected": DEFAULT_PROJECT_SETTINGS_ALL,
        "default_files_present": [n for n in DEFAULT_PROJECT_SETTINGS_ALL
                                  if os.path.isfile(os.path.join(ps_dir, n))],
        "missing_default_files": missing_all,
        "restored_this_run": restored,
        "restored_defaults": sorted(DEFAULT_PROJECT_SETTINGS),
        "restored_defaults_match_fresh_2022_3_60f1": matches,
        "extra_files": extra,
        "file_count": len([n for n in os.listdir(ps_dir)
                           if os.path.isfile(os.path.join(ps_dir, n))]),
        "note": ("Unity 2022.3.60f1 fresh defaults are 19 files and do not include "
                 "PackageManagerSettings.asset. The four defaults absent from the "
                 "AssetRipper export were ClusterInputManager.asset, MemorySettings.asset, "
                 "PresetManager.asset and VersionControlSettings.asset; all four are present. "
                 "An interactive graphical Editor open can add PackageManagerSettings.asset as an extra file."),
    }


def repair_shaders(errors, previous):
    replaced = []
    includes = []
    for relp, src_name in SHADER_MAP.items():
        src = os.path.join(SHADER_SRC, src_name)
        dst = os.path.join(WORK, *relp.split("/"))
        if not os.path.isfile(src):
            errors.append("missing shader template: " + src_name)
            continue
        text = read_text(src)
        # The legacy Light2D source includes the cginc by its original asset path.
        text = text.replace("Assets/Light2D/Resources/Shaders/LightBase.cginc", "LightBase.cginc")
        if "//DummyShaderTextExporter" in text:
            errors.append("shader template still contains dummy marker: " + src_name)
        old = read_text(dst) if os.path.isfile(dst) else ""
        changed = old != text
        if changed:
            write_text(dst, text)
        replaced.append({
            "path": relp,
            "template": "scripts/unity_shaders/" + src_name,
            "bytes": len(text.encode("utf-8")),
            "sha256": sha256_bytes(text.encode("utf-8")),
            "changed": changed,
        })
    for relp, src_name in SHADER_INCLUDES.items():
        src = os.path.join(SHADER_SRC, src_name)
        dst = os.path.join(WORK, *relp.split("/"))
        if not os.path.isfile(src):
            errors.append("missing shader include template: " + src_name)
            continue
        text = read_text(src)
        old = read_text(dst) if os.path.isfile(dst) else ""
        if old != text:
            write_text(dst, text)
        includes.append({
            "path": relp,
            "template": "scripts/unity_shaders/" + src_name,
            "bytes": len(text.encode("utf-8")),
            "sha256": sha256_bytes(text.encode("utf-8")),
            "changed": old != text,
        })

    all_shaders = []
    dummy = []
    for dp, _, fs in os.walk(ASSETS):
        for n in fs:
            if n.endswith(".shader"):
                p = os.path.join(dp, n)
                relp = os.path.relpath(p, WORK).replace(os.sep, "/")
                all_shaders.append(relp)
                if "//DummyShaderTextExporter" in read_text(p):
                    dummy.append(relp)
    all_shaders.sort()
    unmapped = sorted(set(all_shaders) - set(SHADER_MAP))
    if unmapped:
        errors.append("unmapped shader files: " + ", ".join(unmapped))
    if dummy:
        errors.append("dummy shaders remain: " + ", ".join(dummy))
    if len(all_shaders) != 35:
        errors.append(f"expected 35 shader files, found {len(all_shaders)}")
    if not replaced and previous.get("shaders", {}).get("replaced"):
        replaced = previous["shaders"]["replaced"]
    if not includes and previous.get("shaders", {}).get("includes"):
        includes = previous["shaders"]["includes"]
    return {
        "shader_files_total": len(all_shaders),
        "dummy_shaders_before": previous.get("shaders", {}).get("dummy_shaders_before", 35),
        "dummy_shaders_after": len(dummy),
        "all_real": len(dummy) == 0 and len(all_shaders) == 35 and not unmapped,
        "replaced": replaced,
        "includes": includes,
        "unmapped": unmapped,
        "dummy_remaining": dummy,
    }


def deterministic_editor_meta(name):
    guid = hashlib.md5(("sor-unity-editor:" + name).encode("utf-8")).hexdigest()
    return ("fileFormatVersion: 2\n"
            f"guid: {guid}\n"
            "MonoImporter:\n"
            "  externalObjects: {}\n"
            "  serializedVersion: 2\n"
            "  defaultReferences: []\n"
            "  executionOrder: 0\n"
            "  icon: {instanceID: 0}\n"
            "  userData: \n"
            "  assetBundleName: \n"
            "  assetBundleVariant: \n")


def repair_editor_scripts(errors):
    dst_dir = os.path.join(ASSETS, "Editor")
    os.makedirs(dst_dir, exist_ok=True)
    items = []
    for name in EDITOR_SCRIPTS:
        src = os.path.join(EDITOR_SRC, name)
        if not os.path.isfile(src):
            errors.append("missing editor script template: " + name)
            continue
        text = read_text(src)
        dst = os.path.join(dst_dir, name)
        old = read_text(dst) if os.path.isfile(dst) else ""
        changed = old != text
        if changed:
            write_text(dst, text)
        meta = dst + ".meta"
        meta_created = False
        if not os.path.isfile(meta):
            write_text(meta, deterministic_editor_meta(name))
            meta_created = True
        meta_text = read_text(meta)
        mm = re.search(r"^guid: ([0-9a-f]{32})$", meta_text, re.M)
        if not mm:
            errors.append("editor script meta missing guid: " + name)
        relp = os.path.relpath(dst, WORK).replace(os.sep, "/")
        items.append({
            "path": relp,
            "bytes": len(text.encode("utf-8")),
            "sha256": sha256_bytes(text.encode("utf-8")),
            "changed": changed,
            "meta_path": relp + ".meta",
            "meta_created": meta_created,
            "meta_guid": mm.group(1) if mm else None,
        })
    return {"count": len(items), "scripts": items}


def split_unity_yaml(text):
    parts = re.split(r"(?m)(?=^--- !u!)", text)
    header = parts[0]
    blocks = []
    for part in parts[1:]:
        m = re.match(r"^--- !u!(\d+) &(-?\d+)\n", part)
        if not m:
            continue
        blocks.append({"cls": m.group(1), "fid": m.group(2), "text": part})
    return header, blocks


def join_unity_yaml(header, blocks):
    return header + "".join(b["text"] for b in blocks)


def find_go_name(byid, go_fid):
    b = byid.get(go_fid)
    if not b:
        return ""
    m = re.search(r"^  m_Name: ?(.*)$", b["text"], re.M)
    return m.group(1).strip() if m else ""


def find_transform_fid(byid, go_fid):
    b = byid.get(go_fid)
    if not b:
        return None
    for c in re.findall(r"^  - component: \{fileID: (-?\d+)\}", b["text"], re.M):
        cb = byid.get(c)
        if cb and cb["cls"] in ("4", "224"):
            return c
    return None


def remove_component(header, blocks, fid):
    out = []
    for b in blocks:
        if b["fid"] == fid:
            continue
        if b["cls"] == "1":
            b = dict(b)
            b["text"] = re.sub(
                r"^  - component: \{fileID: " + re.escape(fid) + r"\}\n", "", b["text"], flags=re.M)
        out.append(b)
    return out


def repair_missing_scripts(errors, previous):
    removed = []
    files = []
    for dp, _, fs in os.walk(ASSETS):
        for n in fs:
            if n.endswith((".unity", ".prefab")):
                p = os.path.join(dp, n)
                if "m_Script: {fileID: 0}" in read_text(p) or "d98c1dd4008f04b2e9800998ecf8427e" in read_text(p):
                    files.append(p)
    files.sort()
    for p in files:
        relp = os.path.relpath(p, WORK).replace(os.sep, "/")
        text = read_text(p)
        header, blocks = split_unity_yaml(text)
        byid = {b["fid"]: b for b in blocks}
        changed = False
        # Every missing-script component is removed. The missing classes are
        # editor/legacy scripts that are absent from the shipped game itself
        # (the original-game baseline logs the same warnings), so no component
        # type is invented or substituted.
        for b in list(blocks):
            if b["cls"] != "114":
                continue
            is_zero = "m_Script: {fileID: 0}" in b["text"]
            is_unresolved_xbox = "d98c1dd4008f04b2e9800998ecf8427e" in b["text"]
            if not (is_zero or is_unresolved_xbox):
                continue
            go_m = re.search(r"^  m_GameObject: \{fileID: (-?\d+)\}", b["text"], re.M)
            go_fid = go_m.group(1) if go_m else ""
            go_name = find_go_name(byid, go_fid) if go_fid else ""
            script_m = re.search(r"^  m_Script: (.*)$", b["text"], re.M)
            script_line = script_m.group(1).strip() if script_m else ""
            if is_unresolved_xbox:
                reason = ("Original MonoScript XboxLiveServicesSettings has an empty class/assembly "
                          "and its GUID d98c1dd4008f04b2e9800998ecf8427e has no .meta in the project; "
                          "the prefab is referenced only by an unused GameController field and has no "
                          "recoverable existing MonoBehaviour target.")
            elif relp == "Assets/Scenes/MainGame.unity":
                reason = ("Original m_Script was fileID 0 with no serialized fields; the original "
                          "game baseline logs the same missing-script warning and no runtime class "
                          "for it exists in the 26 assemblies. Removed instead of mapping it to an "
                          "unrelated Mirror component.")
            elif relp == "Assets/Resources/Lights.prefab":
                reason = ("Original m_Script was fileID 0 with no serialized fields; the prefab has "
                          "ParticleSystem + SortingOrderSetter and no existing MonoBehaviour type "
                          "matches the missing legacy component; no asset references the prefab.")
            elif relp.startswith("Assets/GameObject/LevelEditorTile"):
                reason = ("Original m_Script was fileID 0 with no serialized fields; LevelEditorTile "
                          "is a plain [Serializable] data class, not a MonoBehaviour, and no existing "
                          "MonoBehaviour matches the legacy UI tile component; the prefab is only "
                          "held by unused serialized fields in LevelEditor.prefab.")
            elif relp == "Assets/GameObject/XboxLiveServices.prefab":
                reason = ("Original m_Script was fileID 0 with no serialized fields; the prefab is "
                          "referenced only by an unused GameController field and no existing "
                          "MonoBehaviour matches the legacy Xbox Live service component.")
            else:
                reason = ("Original m_Script was fileID 0 with no serialized fields and no existing "
                          "MonoBehaviour target could be identified.")
            blocks = remove_component(header, blocks, b["fid"])
            byid.pop(b["fid"], None)
            changed = True
            removed.append({
                "file": relp,
                "component_file_id": b["fid"],
                "game_object_file_id": go_fid,
                "game_object_name": go_name,
                "original_script": script_line,
                "reason": reason,
            })
        if changed:
            write_text(p, join_unity_yaml(header, blocks))

    # Re-scan all scenes/prefabs for remaining missing-script references and
    # unresolved GUID references.
    remaining_zero = {}
    unresolved_guids = []
    meta_guids = set()
    for dp, _, fs in os.walk(ASSETS):
        for n in fs:
            if n.endswith(".meta"):
                m = re.search(r"^guid: ([0-9a-f]{32})$", read_text(os.path.join(dp, n)), re.M)
                if m:
                    meta_guids.add(m.group(1))
    for dp, _, fs in os.walk(ASSETS):
        for n in fs:
            if n.endswith((".unity", ".prefab")):
                p = os.path.join(dp, n)
                relp = os.path.relpath(p, WORK).replace(os.sep, "/")
                txt = read_text(p)
                z = txt.count("m_Script: {fileID: 0}")
                if z:
                    remaining_zero[relp] = z
                for m in re.finditer(r"guid: ([0-9a-f]{32})", txt):
                    g = m.group(1)
                    if g.startswith("0000000000000000"):
                        continue
                    if g not in meta_guids:
                        unresolved_guids.append({"file": relp, "guid": g})
    if remaining_zero:
        errors.append("missing-script references remain: " + json.dumps(remaining_zero))
    if unresolved_guids:
        errors.append("unresolved GUID references remain: " + json.dumps(unresolved_guids[:10]))
    if not removed and previous.get("missing_scripts", {}).get("removed"):
        removed = previous["missing_scripts"]["removed"]
    return {
        "before": {"files": 7, "references": 21,
                   "file_id_zero_references": 20,
                   "unresolved_guid_components": 1},
        "after": {"files": len(remaining_zero), "references": sum(remaining_zero.values())},
        "mapped": [],
        "removed": removed,
        "mapped_count": 0,
        "removed_count": len(removed),
        "unresolved_guid_references_after": len(unresolved_guids),
        "unresolved_guid_references": unresolved_guids,
        "remaining_missing_script_files": remaining_zero,
    }


def repair_sprite_metadata(errors):
    entry = {
        "script": "scripts/fix_unity_sprite_metadata.py",
        "python": None,
        "returncode": None,
        "status": "failed",
        "output": [],
    }
    if not os.path.isfile(SPRITE_FIXER):
        errors.append("sprite metadata fixer missing: scripts/fix_unity_sprite_metadata.py")
        return entry
    python = os.path.join(ROOT, "venv", "bin", "python")
    if not os.path.isfile(python):
        python = sys.executable
    entry["python"] = os.path.relpath(python, ROOT).replace(os.sep, "/") if os.path.isabs(python) else python
    proc = subprocess.run([python, SPRITE_FIXER], cwd=ROOT, capture_output=True, text=True)
    entry["returncode"] = proc.returncode
    entry["output"] = proc.stdout.strip().splitlines()
    if proc.returncode == 0:
        entry["status"] = "passed"
    else:
        detail = (proc.stderr or proc.stdout or "").strip()[-500:]
        errors.append("sprite metadata repair failed (exit %d): %s" % (proc.returncode, detail))
    return entry


def repair_dlc_folder_fallback(errors):
    relp = "Assets/Scripts/Assembly-CSharp/SteamGog.cs"
    path = os.path.join(WORK, *relp.split("/"))
    entry = {
        "path": "runtime/unity-project/ExportedProject/" + relp,
        "status": "missing_anchor",
        "changed_this_run": False,
    }
    if not os.path.isfile(path):
        errors.append("SteamGog.cs missing from working copy: " + relp)
        return entry
    txt = read_text(path)
    if DLC_FALLBACK_MARKER in txt:
        entry["status"] = "already_applied"
        return entry
    if DLC_OLD_BLOCK not in txt:
        errors.append("SteamGog.cs DLC folder lookup anchor not found: " + relp)
        return entry
    write_text(path, txt.replace(DLC_OLD_BLOCK, DLC_NEW_BLOCK, 1))
    entry["status"] = "applied"
    entry["changed_this_run"] = True
    return entry


def repair_follower_plus(errors):
    entry = {
        "source_template": "scripts/follower_plus/FollowerInventoryManagement.cs",
        "status": "failed",
        "changed_this_run": False,
        "changes": [],
    }
    if not os.path.isfile(FOLLOWER_PLUS_SRC):
        errors.append("FollowerPlus template missing: scripts/follower_plus/FollowerInventoryManagement.cs")
        return entry
    source_text = read_text(FOLLOWER_PLUS_SRC)
    dst = os.path.join(WORK, *FOLLOWER_PLUS_RELP.split("/"))
    old = read_text(dst) if os.path.isfile(dst) else ""
    changed = old != source_text
    if changed:
        write_text(dst, source_text)
        entry["changed_this_run"] = True
    entry["source"] = {
        "path": "runtime/unity-project/ExportedProject/" + FOLLOWER_PLUS_RELP,
        "status": "applied" if changed else "already_applied",
        "changed_this_run": changed,
        "bytes": len(source_text.encode("utf-8")),
        "sha256": sha256_bytes(source_text.encode("utf-8")),
    }
    meta_path = dst + ".meta"
    guid = hashlib.md5(("sor-follower-plus:FollowerInventoryManagement.cs").encode("utf-8")).hexdigest()
    meta_text = FOLLOWER_PLUS_META % guid
    meta_old = read_text(meta_path) if os.path.isfile(meta_path) else ""
    meta_changed = meta_old != meta_text
    if meta_changed:
        write_text(meta_path, meta_text)
        entry["changed_this_run"] = True
    entry["meta"] = {
        "path": "runtime/unity-project/ExportedProject/" + FOLLOWER_PLUS_RELP + ".meta",
        "status": "applied" if meta_changed else "already_applied",
        "changed_this_run": meta_changed,
        "guid": guid,
    }
    failed = False
    for patch in FOLLOWER_PLUS_PATCHES:
        relp = patch["file"]
        path = os.path.join(WORK, *relp.split("/"))
        change = {
            "path": "runtime/unity-project/ExportedProject/" + relp,
            "patch": patch["name"],
            "status": "missing_anchor",
            "changed_this_run": False,
        }
        if not os.path.isfile(path):
            errors.append("FollowerPlus patch %s: missing file %s" % (patch["name"], relp))
            failed = True
            entry["changes"].append(change)
            continue
        txt = read_text(path)
        if patch["marker"] in txt:
            change["status"] = "already_applied"
            entry["changes"].append(change)
            continue
        anchor_count = txt.count(patch["old"])
        if anchor_count != 1:
            errors.append("FollowerPlus patch %s: expected 1 anchor in %s, found %d" % (
                patch["name"], relp, anchor_count))
            failed = True
            change["anchor_count"] = anchor_count
            entry["changes"].append(change)
            continue
        txt = txt.replace(patch["old"], patch["new"], 1)
        write_text(path, txt)
        change["status"] = "applied"
        change["changed_this_run"] = True
        entry["changed_this_run"] = True
        entry["changes"].append(change)
    if not failed:
        entry["status"] = "applied" if entry["changed_this_run"] else "already_applied"
    return entry


def repair_cruelty_of_rogue(errors):
    entry = {
        "source_template": "scripts/cruelty_of_rogue/CrueltyOfRogue.cs",
        "status": "failed",
        "changed_this_run": False,
        "changes": [],
    }
    if not os.path.isfile(CRUELTY_OF_ROGUE_SRC):
        errors.append("CrueltyOfRogue template missing: scripts/cruelty_of_rogue/CrueltyOfRogue.cs")
        return entry
    source_text = read_text(CRUELTY_OF_ROGUE_SRC)
    dst = os.path.join(WORK, *CRUELTY_OF_ROGUE_RELP.split("/"))
    old = read_text(dst) if os.path.isfile(dst) else ""
    changed = old != source_text
    if changed:
        write_text(dst, source_text)
        entry["changed_this_run"] = True
    entry["source"] = {
        "path": "runtime/unity-project/ExportedProject/" + CRUELTY_OF_ROGUE_RELP,
        "status": "applied" if changed else "already_applied",
        "changed_this_run": changed,
        "bytes": len(source_text.encode("utf-8")),
        "sha256": sha256_bytes(source_text.encode("utf-8")),
    }
    meta_path = dst + ".meta"
    guid = hashlib.md5(("sor-cruelty-of-rogue:CrueltyOfRogue.cs").encode("utf-8")).hexdigest()
    meta_text = CRUELTY_OF_ROGUE_META % guid
    meta_old = read_text(meta_path) if os.path.isfile(meta_path) else ""
    meta_changed = meta_old != meta_text
    if meta_changed:
        write_text(meta_path, meta_text)
        entry["changed_this_run"] = True
    entry["meta"] = {
        "path": "runtime/unity-project/ExportedProject/" + CRUELTY_OF_ROGUE_RELP + ".meta",
        "status": "applied" if meta_changed else "already_applied",
        "changed_this_run": meta_changed,
        "guid": guid,
    }
    failed = False
    for patch in CRUELTY_OF_ROGUE_PATCHES:
        relp = patch["file"]
        path = os.path.join(WORK, *relp.split("/"))
        change = {
            "path": "runtime/unity-project/ExportedProject/" + relp,
            "patch": patch["name"],
            "status": "missing_anchor",
            "changed_this_run": False,
        }
        if not os.path.isfile(path):
            errors.append("CrueltyOfRogue patch %s: missing file %s" % (patch["name"], relp))
            failed = True
            entry["changes"].append(change)
            continue
        txt = read_text(path)
        if patch["marker"] in txt:
            change["status"] = "already_applied"
            entry["changes"].append(change)
            continue
        anchor_count = txt.count(patch["old"])
        if anchor_count != 1:
            errors.append("CrueltyOfRogue patch %s: expected 1 anchor in %s, found %d" % (
                patch["name"], relp, anchor_count))
            failed = True
            change["anchor_count"] = anchor_count
            entry["changes"].append(change)
            continue
        txt = txt.replace(patch["old"], patch["new"], 1)
        write_text(path, txt)
        change["status"] = "applied"
        change["changed_this_run"] = True
        entry["changed_this_run"] = True
        entry["changes"].append(change)
    if not failed:
        entry["status"] = "applied" if entry["changed_this_run"] else "already_applied"
    return entry


def repair_random_chimp_event(errors):
    entry = {
        "source_template": "scripts/random_chimp_event/RandomChimpEvent.cs",
        "status": "failed",
        "changed_this_run": False,
        "changes": [],
    }
    if not os.path.isfile(RANDOM_CHIMP_EVENT_SRC):
        errors.append("RandomChimpEvent template missing: scripts/random_chimp_event/RandomChimpEvent.cs")
        return entry
    source_text = read_text(RANDOM_CHIMP_EVENT_SRC)
    dst = os.path.join(WORK, *RANDOM_CHIMP_EVENT_RELP.split("/"))
    old = read_text(dst) if os.path.isfile(dst) else ""
    changed = old != source_text
    if changed:
        write_text(dst, source_text)
        entry["changed_this_run"] = True
    entry["source"] = {
        "path": "runtime/unity-project/ExportedProject/" + RANDOM_CHIMP_EVENT_RELP,
        "status": "applied" if changed else "already_applied",
        "changed_this_run": changed,
        "bytes": len(source_text.encode("utf-8")),
        "sha256": sha256_bytes(source_text.encode("utf-8")),
    }
    meta_path = dst + ".meta"
    guid = hashlib.md5(("sor-random-chimp-event:RandomChimpEvent.cs").encode("utf-8")).hexdigest()
    meta_text = CRUELTY_OF_ROGUE_META % guid
    meta_old = read_text(meta_path) if os.path.isfile(meta_path) else ""
    meta_changed = meta_old != meta_text
    if meta_changed:
        write_text(meta_path, meta_text)
        entry["changed_this_run"] = True
    entry["meta"] = {
        "path": "runtime/unity-project/ExportedProject/" + RANDOM_CHIMP_EVENT_RELP + ".meta",
        "status": "applied" if meta_changed else "already_applied",
        "changed_this_run": meta_changed,
        "guid": guid,
    }
    failed = False
    for patch in RANDOM_CHIMP_EVENT_PATCHES:
        relp = patch["file"]
        path = os.path.join(WORK, *relp.split("/"))
        change = {
            "path": "runtime/unity-project/ExportedProject/" + relp,
            "patch": patch["name"],
            "status": "missing_anchor",
            "changed_this_run": False,
        }
        if not os.path.isfile(path):
            errors.append("RandomChimpEvent patch %s: missing file %s" % (patch["name"], relp))
            failed = True
            entry["changes"].append(change)
            continue
        txt = read_text(path)
        if patch["marker"] in txt:
            change["status"] = "already_applied"
            entry["changes"].append(change)
            continue
        anchor_count = txt.count(patch["old"])
        if anchor_count != 1:
            errors.append("RandomChimpEvent patch %s: expected 1 anchor in %s, found %d" % (
                patch["name"], relp, anchor_count))
            failed = True
            change["anchor_count"] = anchor_count
            entry["changes"].append(change)
            continue
        txt = txt.replace(patch["old"], patch["new"], 1)
        write_text(path, txt)
        change["status"] = "applied"
        change["changed_this_run"] = True
        entry["changed_this_run"] = True
        entry["changes"].append(change)
    if not failed:
        entry["status"] = "applied" if entry["changed_this_run"] else "already_applied"
    return entry


def repair_integrated_workshop_content(errors):
    entry = {
        "source_template": "scripts/integrated_workshop_content/IntegratedWorkshopContent.cs",
        "payload_manifest": "scripts/integrated_workshop_content/manifest.json",
        "status": "failed",
        "changed_this_run": False,
        "changes": [],
        "payload": {},
    }
    if not os.path.isfile(INTEGRATED_WORKSHOP_CS_SRC):
        errors.append("IntegratedWorkshopContent template missing: scripts/integrated_workshop_content/IntegratedWorkshopContent.cs")
        return entry
    source_text = read_text(INTEGRATED_WORKSHOP_CS_SRC)
    dst = os.path.join(WORK, *INTEGRATED_WORKSHOP_CS_RELP.split("/"))
    old = read_text(dst) if os.path.isfile(dst) else ""
    changed = old != source_text
    if changed:
        write_text(dst, source_text)
        entry["changed_this_run"] = True
    entry["source"] = {
        "path": "runtime/unity-project/ExportedProject/" + INTEGRATED_WORKSHOP_CS_RELP,
        "status": "applied" if changed else "already_applied",
        "changed_this_run": changed,
        "bytes": len(source_text.encode("utf-8")),
        "sha256": sha256_bytes(source_text.encode("utf-8")),
    }
    meta_path = dst + ".meta"
    guid = hashlib.md5(("sor-integrated-workshop:IntegratedWorkshopContent.cs").encode("utf-8")).hexdigest()
    meta_text = CRUELTY_OF_ROGUE_META % guid
    meta_old = read_text(meta_path) if os.path.isfile(meta_path) else ""
    meta_changed = meta_old != meta_text
    if meta_changed:
        write_text(meta_path, meta_text)
        entry["changed_this_run"] = True
    entry["meta"] = {
        "path": "runtime/unity-project/ExportedProject/" + INTEGRATED_WORKSHOP_CS_RELP + ".meta",
        "status": "applied" if meta_changed else "already_applied",
        "changed_this_run": meta_changed,
        "guid": guid,
    }
    failed = False
    for patch in INTEGRATED_WORKSHOP_PATCHES:
        relp = patch["file"]
        path = os.path.join(WORK, *relp.split("/"))
        change = {
            "path": "runtime/unity-project/ExportedProject/" + relp,
            "patch": patch["name"],
            "status": "missing_anchor",
            "changed_this_run": False,
        }
        if not os.path.isfile(path):
            errors.append("IntegratedWorkshopContent patch %s: missing file %s" % (patch["name"], relp))
            failed = True
            entry["changes"].append(change)
            continue
        txt = read_text(path)
        if patch["marker"] in txt:
            change["status"] = "already_applied"
            entry["changes"].append(change)
            continue
        anchor_count = txt.count(patch["old"])
        if anchor_count != 1:
            errors.append("IntegratedWorkshopContent patch %s: expected 1 anchor in %s, found %d" % (
                patch["name"], relp, anchor_count))
            failed = True
            change["anchor_count"] = anchor_count
            entry["changes"].append(change)
            continue
        txt = txt.replace(patch["old"], patch["new"], 1)
        write_text(path, txt)
        change["status"] = "applied"
        change["changed_this_run"] = True
        entry["changed_this_run"] = True
        entry["changes"].append(change)
    payload = {
        "entries": 0,
        "chunk_packs": 0,
        "characters": 0,
        "bytes": 0,
        "compressed_bytes": 0,
        "files_copied_this_run": 0,
        "meta_files_written_this_run": 0,
        "stale_files_removed": 0,
    }
    stream_root = os.path.join(WORK, *INTEGRATED_WORKSHOP_STREAM_RELP.split("/"))
    expected_files = set()
    expected_dirs = set()
    expected_meta = {}

    def register_dir(path):
        expected_dirs.add(os.path.abspath(path))
        meta = os.path.abspath(path) + ".meta"
        relp = os.path.relpath(meta, WORK).replace(os.sep, "/")
        mguid = hashlib.md5(("sor-integrated-workshop:" + relp).encode("utf-8")).hexdigest()
        expected_meta[meta] = default_asset_meta(mguid, True)

    manifest_entries = []
    try:
        with open(INTEGRATED_WORKSHOP_MANIFEST, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        manifest_entries = manifest.get("entries", [])
    except Exception as e:
        errors.append("IntegratedWorkshopContent manifest invalid: %s" % e)
        failed = True
    if not failed:
        payload["entries"] = len(manifest_entries)
        register_dir(stream_root)
        for item in manifest_entries:
            category = item.get("category")
            folder = item.get("folder")
            filename = item.get("filename")
            if category not in ("ChunkPacks", "Characters") or not folder or not filename:
                errors.append("IntegratedWorkshopContent manifest entry invalid: %r" % (item,))
                failed = True
                continue
            if (not filename.endswith(".dat") or folder != filename[:-4]
                    or folder.strip() != folder or filename.strip() != filename
                    or folder in (".", "..") or filename in (".", "..")
                    or "/" in folder or "\\" in folder or "/" in filename or "\\" in filename):
                errors.append("IntegratedWorkshopContent manifest path invalid: %s/%s" % (folder, filename))
                failed = True
                continue
            kind = item.get("kind")
            if kind == "chunk_pack":
                payload["chunk_packs"] += 1
            elif kind == "character":
                payload["characters"] += 1
            else:
                errors.append("IntegratedWorkshopContent manifest kind invalid: %r" % (kind,))
                failed = True
                continue
            source_file = os.path.join(INTEGRATED_WORKSHOP_PAYLOAD_DIR, category, folder, filename)
            if not os.path.isfile(source_file):
                errors.append("IntegratedWorkshopContent payload missing: %s/%s/%s" % (category, folder, filename))
                failed = True
                continue
            source_bytes = open(source_file, "rb").read()
            if len(source_bytes) != item.get("bytes") or sha256_bytes(source_bytes) != item.get("sha256"):
                errors.append("IntegratedWorkshopContent payload checksum mismatch: %s/%s/%s" % (category, folder, filename))
                failed = True
                continue
            payload["bytes"] += len(source_bytes)
            category_dir = os.path.join(stream_root, category)
            folder_dir = os.path.join(category_dir, folder)
            target_file = os.path.join(folder_dir, filename + ".gz")
            register_dir(category_dir)
            register_dir(folder_dir)
            abs_target = os.path.abspath(target_file)
            if abs_target in expected_files:
                errors.append("IntegratedWorkshopContent duplicate target: %s/%s" % (category, filename))
                failed = True
                continue
            expected_files.add(abs_target)
            relp = os.path.relpath(abs_target, WORK).replace(os.sep, "/")
            mguid = hashlib.md5(("sor-integrated-workshop:" + relp).encode("utf-8")).hexdigest()
            expected_meta[abs_target + ".meta"] = default_asset_meta(mguid, False)
            up_to_date = False
            if os.path.isfile(target_file):
                try:
                    with open(target_file, "rb") as f:
                        existing_gz = f.read()
                    if gzip.decompress(existing_gz) == source_bytes:
                        up_to_date = True
                        payload["compressed_bytes"] += len(existing_gz)
                except Exception:
                    up_to_date = False
            if not up_to_date:
                compressed_bytes = gzip.compress(source_bytes, compresslevel=9, mtime=0)
                payload["compressed_bytes"] += len(compressed_bytes)
                os.makedirs(folder_dir, exist_ok=True)
                with open(target_file, "wb") as f:
                    f.write(compressed_bytes)
                payload["files_copied_this_run"] += 1
                entry["changed_this_run"] = True
        if manifest.get("chunk_packs") != payload["chunk_packs"] or manifest.get("characters") != payload["characters"]:
            errors.append("IntegratedWorkshopContent manifest counts mismatch: declared chunk_packs=%r characters=%r, entries chunk_packs=%d characters=%d" % (
                manifest.get("chunk_packs"), manifest.get("characters"), payload["chunk_packs"], payload["characters"]))
            failed = True
    if not failed:
        for meta_path_abs, content in expected_meta.items():
            old_meta = read_text(meta_path_abs) if os.path.isfile(meta_path_abs) else ""
            if old_meta != content:
                os.makedirs(os.path.dirname(meta_path_abs), exist_ok=True)
                write_text(meta_path_abs, content)
                payload["meta_files_written_this_run"] += 1
                entry["changed_this_run"] = True
        payload["meta_files"] = len(expected_meta)
        if os.path.isdir(stream_root):
            keep = expected_files | set(expected_meta.keys())
            for dirpath, dirnames, filenames in os.walk(stream_root, topdown=False):
                for name in filenames:
                    full = os.path.abspath(os.path.join(dirpath, name))
                    if full not in keep:
                        os.remove(full)
                        payload["stale_files_removed"] += 1
                        entry["changed_this_run"] = True
                if os.path.abspath(dirpath) not in expected_dirs:
                    try:
                        os.rmdir(dirpath)
                    except OSError:
                        pass
    entry["payload"] = payload
    if not failed:
        entry["status"] = "applied" if entry["changed_this_run"] else "already_applied"
    return entry


def repair_offline_rebuild(errors, profile="final"):
    entry = {
        "source_dir": "scripts/offline_rebuild",
        "patches_file": "scripts/offline_rebuild/patches.json",
        "build_profile": profile,
        "file_count": 0,
        "stale_measurement_files_removed": [],
        "stale_profile_files_removed": [],
        "patch_count": 0,
        "streaming_assets": [],
        "status": "failed",
        "changed_this_run": False,
        "files": [],
        "patches": [],
        "persistent_data_path_redirect": {
            "replacement": "OfflineSaveStore.DataRoot",
            "files_changed_this_run": [],
            "occurrences_replaced_this_run": 0,
        },
    }
    failed = False
    profile_files = offline_rebuild_profile_files(profile)
    entry["file_count"] = len(profile_files)
    for stale_relp in OFFLINE_REBUILD_MEASUREMENT_ONLY_RELP:
        if profile == "measurement":
            continue
        stale = os.path.join(WORK, *stale_relp.split("/"))
        if os.path.isfile(stale):
            os.remove(stale)
            entry["changed_this_run"] = True
            entry["stale_measurement_files_removed"].append(stale_relp)
            entry["stale_profile_files_removed"].append(stale_relp)
    for stale_relp in OFFLINE_REBUILD_CAM_ONLY_RELP:
        if profile == "cam":
            continue
        stale = os.path.join(WORK, *stale_relp.split("/"))
        if os.path.isfile(stale):
            os.remove(stale)
            entry["changed_this_run"] = True
            entry["stale_profile_files_removed"].append(stale_relp)
    for template_name, dst_name, relp in profile_files:
        src = os.path.join(OFFLINE_REBUILD_SRC_DIR, *template_name.split("/"))
        dst = os.path.join(WORK, *relp.split("/"))
        rec = {
            "path": "runtime/unity-project/ExportedProject/" + relp,
            "template": "scripts/offline_rebuild/" + template_name,
            "status": "failed",
            "changed_this_run": False,
        }
        if not os.path.isfile(src):
            errors.append("OfflineRebuild template missing: scripts/offline_rebuild/" + template_name)
            failed = True
            entry["files"].append(rec)
            continue
        source_bytes = open(src, "rb").read()
        old_bytes = open(dst, "rb").read() if os.path.isfile(dst) else b""
        changed = old_bytes != source_bytes
        if changed:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, "wb") as f:
                f.write(source_bytes)
            entry["changed_this_run"] = True
        rec["status"] = "applied" if changed else "already_applied"
        rec["changed_this_run"] = changed
        rec["bytes"] = len(source_bytes)
        rec["sha256"] = sha256_bytes(source_bytes)
        entry["files"].append(rec)
        if dst_name in ("OfflineSaveStore.cs", "OfflineRuntime.cs", "OfflinePerf.cs", "OfflineOptions.cs", "OfflineLang.cs", "OfflineFast.cs", "OfflineOverlay.cs", "OfflineTouch.cs", "OfflineFpsProbe.cs", "OfflineLoadTiming.cs", "OfflineAI.cs", "OfflineErrands.cs", "OfflineCam.cs"):
            meta_path = dst + ".meta"
            guid = hashlib.md5(("sor-offline-rebuild:" + dst_name).encode("utf-8")).hexdigest()
            meta_text = default_asset_meta(guid, False)
            meta_old = read_text(meta_path) if os.path.isfile(meta_path) else ""
            if meta_old != meta_text:
                write_text(meta_path, meta_text)
                entry["changed_this_run"] = True
            rec["guid"] = guid
    for src_rel, dst_rel in OFFLINE_REBUILD_STREAMING_FILES:
        src = os.path.join(OFFLINE_REBUILD_SRC_DIR, *src_rel.split("/"))
        dst = os.path.join(WORK, *dst_rel.split("/"))
        rec = {
            "path": "runtime/unity-project/ExportedProject/" + dst_rel,
            "template": "scripts/offline_rebuild/" + src_rel,
            "status": "failed",
            "changed_this_run": False,
        }
        if not os.path.isfile(src):
            errors.append("OfflineRebuild streaming template missing: scripts/offline_rebuild/" + src_rel)
            failed = True
            entry["streaming_assets"].append(rec)
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        source_bytes = open(src, "rb").read()
        old_bytes = open(dst, "rb").read() if os.path.isfile(dst) else b""
        changed = old_bytes != source_bytes
        if changed:
            with open(dst, "wb") as f:
                f.write(source_bytes)
            entry["changed_this_run"] = True
        rec["status"] = "applied" if changed else "already_applied"
        rec["changed_this_run"] = changed
        rec["bytes"] = len(source_bytes)
        rec["sha256"] = sha256_bytes(source_bytes)
        folder_rel = dst_rel.rsplit("/", 1)[0]
        folder_meta = os.path.join(WORK, *folder_rel.split("/")) + ".meta"
        folder_guid = hashlib.md5(("sor-offline-rebuild:" + folder_rel).encode("utf-8")).hexdigest()
        folder_meta_text = default_asset_meta(folder_guid, True)
        if (read_text(folder_meta) if os.path.isfile(folder_meta) else "") != folder_meta_text:
            write_text(folder_meta, folder_meta_text)
            entry["changed_this_run"] = True
        file_guid = hashlib.md5(("sor-offline-rebuild:" + dst_rel).encode("utf-8")).hexdigest()
        file_meta_text = default_asset_meta(file_guid, False)
        if (read_text(dst + ".meta") if os.path.isfile(dst + ".meta") else "") != file_meta_text:
            write_text(dst + ".meta", file_meta_text)
            entry["changed_this_run"] = True
        rec["guid"] = file_guid
        rec["folder_guid"] = folder_guid
        entry["streaming_assets"].append(rec)
    try:
        with open(OFFLINE_REBUILD_PATCHES_FILE, "r", encoding="utf-8") as f:
            patches = json.load(f)
    except Exception as e:
        errors.append("OfflineRebuild patches file invalid: %s" % e)
        patches = []
        failed = True
    entry["patch_count"] = len(patches)
    for patch in patches:
        relp = patch["file"]
        path = os.path.join(WORK, *relp.split("/"))
        change = {
            "path": "runtime/unity-project/ExportedProject/" + relp,
            "patch": patch["name"],
            "status": "missing_anchor",
            "changed_this_run": False,
        }
        if not os.path.isfile(path):
            errors.append("OfflineRebuild patch %s: missing file %s" % (patch["name"], relp))
            failed = True
            entry["patches"].append(change)
            continue
        txt = read_text(path)
        if patch["marker"] in txt:
            # Re-run guard: a marker alone can be a generic fragment. For patches without
            # allow_partial_new, also require the patched fragment to be present; otherwise
            # fall through to the old/new anchor check (and fail loudly if it cannot apply).
            if patch.get("allow_partial_new") or patch["new"] in txt:
                change["status"] = "already_applied"
                entry["patches"].append(change)
                continue
        anchor_count = txt.count(patch["old"])
        if patch.get("all"):
            if anchor_count < 1:
                errors.append("OfflineRebuild patch %s: expected at least 1 anchor in %s, found %d" % (
                    patch["name"], relp, anchor_count))
                failed = True
                entry["patches"].append(change)
                continue
            txt = txt.replace(patch["old"], patch["new"])
            change["replaced_count"] = anchor_count
        else:
            if anchor_count != 1:
                errors.append("OfflineRebuild patch %s: expected 1 anchor in %s, found %d" % (
                    patch["name"], relp, anchor_count))
                failed = True
                change["anchor_count"] = anchor_count
                entry["patches"].append(change)
                continue
            txt = txt.replace(patch["old"], patch["new"], 1)
        write_text(path, txt)
        change["status"] = "applied"
        change["changed_this_run"] = True
        entry["changed_this_run"] = True
        entry["patches"].append(change)
    # All direct reads/writes of Application.persistentDataPath in game scripts go to the new root.
    # OfflineSaveStore.cs keeps Application.persistentDataPath only as read-only legacy source.
    scripts_dir = os.path.join(WORK, "Assets", "Scripts", "Assembly-CSharp")
    skip = {"OfflineSaveStore.cs", "OfflineRuntime.cs"}
    if os.path.isdir(scripts_dir):
        for name in sorted(os.listdir(scripts_dir)):
            if not name.endswith(".cs") or name in skip:
                continue
            path = os.path.join(scripts_dir, name)
            if not os.path.isfile(path):
                continue
            txt = read_text(path)
            count = txt.count("Application.persistentDataPath")
            if count < 1:
                continue
            txt = txt.replace("Application.persistentDataPath", "OfflineSaveStore.DataRoot")
            write_text(path, txt)
            entry["persistent_data_path_redirect"]["occurrences_replaced_this_run"] += count
            entry["persistent_data_path_redirect"]["files_changed_this_run"].append(name)
            entry["changed_this_run"] = True
    if not failed:
        entry["status"] = "applied" if entry["changed_this_run"] else "already_applied"
    return entry


def main():
    ap = argparse.ArgumentParser(description="Repair/complete the staged Unity project copy.")
    ap.add_argument("--measurement", action="store_true",
                    help="inject OfflinePerf.cs and measurement/Updater.cs for the separate measurement build; default is the clean final build")
    ap.add_argument("--cam", action="store_true",
                    help="inject cam/OfflineCam.cs for the separate cam build (visual proof spectator, inactive without SOR_CAM_AGENT); default is the clean final build")
    args = ap.parse_args()
    if args.cam and args.measurement:
        ap.error("--cam and --measurement are mutually exclusive")
    profile = "cam" if args.cam else ("measurement" if args.measurement else "final")
    errors = []
    previous = load_previous_report()
    if not os.path.isdir(WORK):
        print("ERROR: working copy missing: " + WORK, file=sys.stderr)
        return 1
    ps = repair_project_settings(errors)
    default_cursor = repair_default_cursor(errors)
    player_settings = repair_player_settings(errors)
    unused_plugins = relocate_unused_eos_plugins(errors)
    shaders = repair_shaders(errors, previous)
    sprites = repair_sprite_metadata(errors)
    dlc_folder = repair_dlc_folder_fallback(errors)
    follower_plus = repair_follower_plus(errors)
    cruelty_of_rogue = repair_cruelty_of_rogue(errors)
    random_chimp_event = repair_random_chimp_event(errors)
    audio_optimization = audio_assets.optimize_audio_assets()
    errors.extend("audio optimization: " + e for e in audio_optimization.get("errors", []))
    integrated_workshop_content = repair_integrated_workshop_content(errors)
    offline_rebuild = repair_offline_rebuild(errors, profile)
    missing = repair_missing_scripts(errors, previous)
    editor = repair_editor_scripts(errors)
    status = "passed" if not errors else "failed"
    report = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": status,
        "errors": errors,
        "working_copy": os.path.relpath(WORK, ROOT).replace(os.sep, "/"),
        "build_profile": profile,
        "project_settings": ps,
        "default_cursor": default_cursor,
        "player_settings": player_settings,
        "unused_plugins": unused_plugins,
        "shaders": shaders,
        "sprites": sprites,
        "dlc_folder_fallback": dlc_folder,
        "follower_plus": follower_plus,
        "cruelty_of_rogue": cruelty_of_rogue,
        "random_chimp_event": random_chimp_event,
        "audio_optimization": audio_optimization,
        "integrated_workshop_content": integrated_workshop_content,
        "offline_rebuild": offline_rebuild,
        "missing_scripts": missing,
        "editor_scripts": editor,
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    keep_old = False
    try:
        prev = json.load(open(REPORT, encoding="utf-8"))
        VOLATILE = ("generated_at_utc", "changed", "converted_this_run", "copied_this_run",
                    "restored_this_run", "applied_this_run", "moved_this_run")
        def _stable(node):
            if isinstance(node, dict):
                return {k: _stable(v) for k, v in node.items() if k not in VOLATILE}
            if isinstance(node, list):
                return [_stable(v) for v in node]
            return node
        keep_old = _stable(prev) == _stable(report)
    except Exception:
        keep_old = False
    if not keep_old:
        with open(REPORT, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
        print("report: written")
    print("status=" + status)
    print("project settings: %d files, missing defaults=%d, restored this run=%s" % (
        ps["file_count"], len(ps["missing_default_files"]), ps["restored_this_run"]))
    print("default cursor: cleared=%s changed_this_run=%s" % (
        default_cursor["cleared"], default_cursor["changed_this_run"]))
    print("player settings: backend=%s (%s) api=%s (%s) changed_this_run=%s" % (
        player_settings["scripting_backend"]["live_value"],
        player_settings["scripting_backend"]["name"],
        player_settings["api_compatibility_level"]["live_value"],
        player_settings["api_compatibility_level"]["name"],
        player_settings["changed_this_run"]))
    print("unused EOS plugins archived: status=%s moved=%d bytes=%d changed_this_run=%s" % (
        unused_plugins["status"], len(unused_plugins["archived_this_run"]),
        unused_plugins["archived_bytes"], unused_plugins["changed_this_run"]))
    print("shaders: %d files, dummy after=%d, all_real=%s" % (
        shaders["shader_files_total"], shaders["dummy_shaders_after"], shaders["all_real"]))
    sprite_line = sprites["output"][0] if sprites.get("output") else "sprites: status=" + sprites["status"]
    print(sprite_line)
    print("dlc folder fallback: status=%s changed_this_run=%s" % (
        dlc_folder["status"], dlc_folder["changed_this_run"]))
    applied_follower_patches = sum(1 for c in follower_plus["changes"] if c["status"] == "applied")
    print("follower plus: status=%s applied=%d changed_this_run=%s" % (
        follower_plus["status"], applied_follower_patches, follower_plus["changed_this_run"]))
    cruelty_ok = sum(1 for c in cruelty_of_rogue["changes"] if c["status"] in ("applied", "already_applied"))
    print("cruelty of rogue: status=%s patches=%d/%d changed_this_run=%s" % (
        cruelty_of_rogue["status"], cruelty_ok, len(CRUELTY_OF_ROGUE_PATCHES), cruelty_of_rogue["changed_this_run"]))
    rce_ok = sum(1 for c in random_chimp_event["changes"] if c["status"] in ("applied", "already_applied"))
    print("random chimp event: status=%s patches=%d/%d changed_this_run=%s" % (
        random_chimp_event["status"], rce_ok, len(RANDOM_CHIMP_EVENT_PATCHES), random_chimp_event["changed_this_run"]))
    audio_ok = audio_optimization.get("converted_clips_total", 0)
    print("audio optimization: status=%s converted_this_run=%d converted_total=%d skipped_short_adpcm=%d" % (
        audio_optimization["status"], audio_optimization.get("converted_this_run", 0), audio_ok,
        audio_optimization.get("skipped_short_adpcm_count", 0)))
    iwc_ok = sum(1 for c in integrated_workshop_content["changes"] if c["status"] in ("applied", "already_applied"))
    iwc_payload = integrated_workshop_content.get("payload", {})
    print("integrated workshop content: status=%s patches=%d/%d payload=%d files (%d chunk packs, %d characters) raw=%d compressed=%d copied_this_run=%d changed_this_run=%s" % (
        integrated_workshop_content["status"], iwc_ok, len(INTEGRATED_WORKSHOP_PATCHES),
        iwc_payload.get("entries", 0), iwc_payload.get("chunk_packs", 0), iwc_payload.get("characters", 0),
        iwc_payload.get("bytes", 0), iwc_payload.get("compressed_bytes", 0),
        iwc_payload.get("files_copied_this_run", 0), integrated_workshop_content["changed_this_run"]))
    ofr_files = sum(1 for c in offline_rebuild["files"] if c["status"] in ("applied", "already_applied"))
    ofr_patches = sum(1 for c in offline_rebuild["patches"] if c["status"] in ("applied", "already_applied"))
    ofr_redirect = offline_rebuild.get("persistent_data_path_redirect", {})
    ofr_streaming = offline_rebuild.get("streaming_assets", [])
    ofr_streaming_ok = sum(1 for c in ofr_streaming if c["status"] in ("applied", "already_applied"))
    print("offline rebuild: status=%s files=%d/%d patches=%d/%d streaming=%d/%d persistentDataPath->DataRoot files_changed=%d occurrences=%d changed_this_run=%s" % (
        offline_rebuild["status"], ofr_files, offline_rebuild.get("file_count", len(OFFLINE_REBUILD_NEW_FILES)), ofr_patches, offline_rebuild.get("patch_count", 0),
        ofr_streaming_ok, len(OFFLINE_REBUILD_STREAMING_FILES),
        len(ofr_redirect.get("files_changed_this_run", [])), ofr_redirect.get("occurrences_replaced_this_run", 0),
        offline_rebuild["changed_this_run"]))
    print("missing scripts: mapped=%d removed=%d remaining=%d unresolved_guids=%d" % (
        missing["mapped_count"], missing["removed_count"],
        missing["after"]["references"], missing["unresolved_guid_references_after"]))
    print("editor scripts: %d staged" % editor["count"])
    if errors:
        for e in errors:
            print("error: " + e, file=sys.stderr)
    print("wrote " + os.path.relpath(REPORT, ROOT))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
