# 06 — Network and platform map (static + LAN runtime check)

Steam/Galaxy/EOS native paths were blocked in the isolated runtime runs; captured filtered `ss`
socket evidence and the derived network-scope wording are recorded in
`reports/runtime-validation.json` (the capture is not a packet capture). This document maps code,
attributes, prefabs, DLL strings, and data tables in the installed build. An isolated LAN host/client
run on `127.0.0.1:7777` with KcpTransport is recorded in
`analysis/09-runtime-validation.md` and `reports/runtime-validation.json`.

## 1. Multiplayer stack

- **Library**: Mirror, with gameplay state replicated by generated RPCs and SyncVars.
  `NetworkManagerUWP : Mirror.NetworkManager` (`NetworkManagerUWP.cs`) is the game's network
  manager; `NetworkManagerB` is a per-game wrapper holding connection/player/agent/lobby lists.
- **Manager prefabs** (AssetRipper export under `Assets/GameObject/`):
  - `NetworkManagerUWP.prefab` — default (non-KCP) manager. Serialized settings: `sendRate: 30`,
    `offlineScene`/`onlineScene: Assets/Scenes/MainGame.unity`, `maxConnections: 4`,
    `disconnectInactiveTimeout: 60`, `networkAddress: localhost`, snapshot settings
    (`bufferTimeMultiplier: 2`, `bufferLimit: 32`, etc.). Its transport component has fields
    `Channels: 0200000000000000`, `timeout: 25`, `maxFragments: 55`,
    `ignoreCachedMessagesAtStartUpInSeconds: 2`, `relayControl: 1`.
  - `NetworkManagerKCP.prefab` — adds `KcpTransport` (`kcp2k`) with `port: 7777`,
    `NoDelay: 1`, `Timeout: 10000`.
  - `NetworkManagerKCPSim.prefab` — KCP manager plus a simulator component, same `port: 7777`.
- **Selection**: `GameController.useKCPTransport` / `useKCPTransportSim` select
  `networkManagerKCPPrefab` / `networkManagerKCPSimPrefab` / `networkManagerUWPPrefab`
  (`GameController.cs:53-55`, `207-213`, `2258-2270`). `MenuGUI` toggles `useKCPTransport` and
  calls `SetPort()` (`NetworkManagerUWP.cs:227-232`).
- **LAN/direct screen**: `MenuGUI.OpenMultiplayerLAN()` defaults host and client ports to `7777`
  (`MenuGUI.cs:4129`, `4137`), with host/client address fields and a local IP lookup
  (`SaveLoad.FindIPAddress`).
- **Matchmaking**: `usingEosMatchmaking = true` when not using KCP/KCP-sim and not console
  (`GameController.cs:1124-1127`). Steam and GOG use platform lobbies (see section 3); EOS uses
  `EOSLobby`/`EOSLobbyExtra` via `NetworkManagerUWP` (`JoinMatchEos`); legacy UNet matchmaking
  endpoints appear in `MenuGUI` (`eu1-mm.unet.unity3d.com`, `ap1-mm.unet.unity3d.com`,
  `MenuGUI.cs:3627/3630`).
- **Invites**: Steam `SteamFriends.InviteUserToGame` (`ObjectMult.cs:7078-7108`), GOG
  `GalaxyInstance.Friends().ShowOverlayInviteDialog("lobby_<id>")` (`SteamGog.cs:561-570`).
- **Lobby port data**: Steam/GOG lobby data stores a `"port"` key (`MenuGUI.cs:3911`).

## 2. RPC, SyncVar, NetworkBehaviour, and message catalogue

Generated from `analysis/02-code-index.jsonl` + source attributes by `scripts/network_scan.py`
(`analysis/network-catalog.json`). Attribute arguments were read from decompiled source where
present.

### Counts

| Metric | Total | In `Assembly-CSharp` |
|---|---:|---:|
| Types indexed | 11,422 | 4,246 |
| `NetworkBehaviour`-derived types | 82 | 10 |
| RPC/callback methods with Mirror attributes | 659 | 464 |
| — `[Command]` (client → server) | 266 | — |
| — `[ClientRpc]` (server → all clients) | 246 | — |
| — `[TargetRpc]` (server → one client) | 19 | — |
| — `[ServerCallback]` | 87 | — |
| — `[ClientCallback]` | 41 | — |
| `[Server]` / `[Client]` callbacks (without send) | 8 | — |
| `[SyncVar]` fields | 176 | 140 |
| Mirror `NetworkMessage` types | 28 | 0 |

- 652 attributed methods use the Mirror default reliable channel; 5 specify channel `1` and 2
  specify channel `0` (raw attribute text retained in the catalogue).
- `Assembly-CSharp` has 10 `NetworkBehaviour` classes: `ObjectMultPlayfield`,
  `ObjectMultReliableFragmented`, `ObjectMultUnreliable`, `Chatlog`, `Combat`, `Multiplayer`,
  `NetworkLerpRigidbodyCustom`, `QuestMarker`, `QuestMarkerSmall`, `QuestMarkerText`.
- All 28 `NetworkMessage` structs are from Mirror/Mirror.Examples/Mirror.Components/
  Mirror.Authenticators; no custom game `NetworkMessage` struct is defined in `Assembly-CSharp`.

### ObjectMult family

`ObjectMult` derives from `ObjectMultPlayfield` (Mirror `NetworkBehaviour`); `ObjectMultAgent` and
`ObjectMultExtra` derive from `ObjectMult`; `ObjectMultFire`, `Gas`, `Generic`, `Hole`, `Item`,
`Object` derive from `ObjectMultPlayfield`.

| Class | Base | RPC/callback methods | Methods | SyncVars |
|---|---|---:|---:|---:|
| `ObjectMult` | `ObjectMultPlayfield` | 425 | 1,569 | 31 |
| `ObjectMultPlayfield` | `Mirror.NetworkBehaviour` | 23 | 93 | 0 |
| `ObjectMultAgent` | `ObjectMult` | 5 | 283 | 0 |
| `ObjectMultObject` | `ObjectMultPlayfield` | 6 | 164 | 31 |
| `ObjectMultItem` | `ObjectMultPlayfield` | 1 | 65 | 19 |
| `ObjectMultUnreliable` | `Mirror.NetworkBehaviour` | 1 | 17 | 2 |
| `ObjectMultFire` | `ObjectMultPlayfield` | 0 | 42 | 10 |
| `ObjectMultGas` | `ObjectMultPlayfield` | 0 | 42 | 10 |
| `ObjectMultGeneric` | `ObjectMultPlayfield` | 0 | 36 | 7 |
| `ObjectMultHole` | `ObjectMultPlayfield` | 0 | 36 | 7 |
| `ObjectMultReliableFragmented` | `Mirror.NetworkBehaviour` | 0 | 3 | 0 |
| `ObjectMultExtra` / `ObjectMultExtraVars` | `ObjectMult` / `ObjectMultExtra` | 0 | 3 / 3 | 0 |

Top SyncVar classes overall: `ObjectMult` 31, `ObjectMultObject` 31, `ObjectMultItem` 19,
`QuestMarker` 12, `ObjectMultFire` 10, `ObjectMultGas` 10, `ObjectMultGeneric` 7,
`ObjectMultHole` 7, `NetworkLerpRigidbodyCustom` 4, `QuestMarkerSmall` 4, `QuestMarkerText` 3.

Representative RPCs (full parameters/direction/channel/source line in `network-catalog.json`):

- `ObjectMult.CmdProvideWalkingToServer(bool isWalking)` — `[Command]`, client → server.
- `ObjectMult.CmdAttackMeleeObject(uint attackObjectID, bool specialAbility, bool specialLunge)`
  — `[Command]`, `ObjectMult.cs:1351`.
- `ObjectMult.CmdNPCAttackMeleeObject(uint myAgentID, uint attackObjectID, bool specialLunge)`
  — `[Command]`, `ObjectMult.cs:1362`.
- `ObjectMult.RpcAttackMeleeObject(uint attackObjectID, bool specialAbility, bool specialLunge)`
  — `[ClientRpc]`, `ObjectMult.cs:1373`.
- `ObjectMult.CmdAttackMeleePos(Vector2 aimPosition, bool specialAbility, bool specialLunge)`
  — `[Command]`, `ObjectMult.cs:1400`.

IL verification (`ObjectMult.il`, 4.23 MB slice): contains generated method names
`CmdAttackMeleeObject` and `RpcAttackMeleeObject`, plus 212 `Mirror.Command`, 198
`Mirror.ClientRpc`, and 31 `Mirror.SyncVar` attribute references. (`RemoteCallHelper` count is 0
in this Mirror version/IL form; generation is visible via the `Cmd*`/`Rpc*` methods.)

## 3. Platform services and flows

### Steam (`com.rlabrecque.steamworks.net` 505 types; `SteamManager.cs`, `SteamGog.cs`)

- Init: `SteamManager` calls `SteamAPI.RestartAppIfNecessary`, `SteamAPI.Init()`,
  `SteamClient.SetWarningMessageHook`, `SteamAPI.RunCallbacks()`; `SteamManager.Initialized`
  gates `SteamGog` methods (`SteamManager.cs:30-121`).
- DLC: `SteamApps.BIsDlcInstalled(AppId_t 1285810)` in `SteamGog.DlcInstalled`.
- Lobby/matchmaking: `SteamMatchmaking.CreateLobby`, `SetLobbyData`/`GetLobbyData`,
  `RequestLobbyList`/`RequestLobbyData`, `LeaveLobby`; `LobbyCreated_t`,
  `LobbyMatchList_t`, `LobbyEnter_t`, `LobbyDataUpdate_t` callbacks; `GameLobbyJoinRequested_t`.
- Identity/social: `SteamFriends.GetPersonaName`, `InviteUserToGame`,
  `ActivateGameOverlayToWebPage` (`steam://url/CommunityFilePage/`).
- Stats/achievements: `SteamUserStats.SetAchievement`, `ClearAchievement`, `StoreStats`,
  `RequestUserStatsAndAchievements`.
- Language: `SteamApps.GetCurrentGameLanguage`.
- Publishing: `SteamUGC.CreateItem`, `StartItemUpdate`, `SubmitItemUpdate`,
  `GetNumSubscribedItems`, `GetSubscribedItems`, `GetItemInstallInfo` (Workshop copy flow in
  `05-characterpack-custom-content.md`).
- Cloud: no `SteamRemoteStorage` calls in game code; `CloudData/steam_autocloud.vdf` is present in
  the sample, so cloud sync is attributed to Steam Auto-Cloud (inferred).
- Steam endpoints referenced in code/data: store pages for app 512900, DLC 1285810, sequel
  2165810, Steam Community discussions/announcements/workshop, the
  `sharedfiles/workshoplegalagreement` page
  (`http://steamcommunity.com/sharedfiles/workshoplegalagreement`), and
  `steam://url/CommunityFilePage/` (`analysis/network-urls.json`).

### GOG Galaxy (`GalaxyCSharp` 417 types; `GalaxyManager.cs`, `SteamGog.cs`)

- `GalaxyManager` initializes `GalaxyInstance.Init(new InitParams(clientID, clientSecret))` and
  signs in via `GalaxyInstance.User().SignInGalaxy()` for GOG, or uses Steam encrypted app ticket
  when not GOG (`GalaxyManager.cs:158-160`, `296-345`). Credentials are hardcoded in the client;
  values are not reproduced here.
- Listeners: authentication, lobby created/list/entered/data events, user stats/achievements
  retrieval.
- `SteamGog` GOG branches: `Apps().IsDlcInstalled(1138017190uL)`, lobby create/data/join/invite
  overlays, `Friends().GetPersonaName`, and storage sync
  `GalaxyInstance.Storage().FileWrite(name, bytes, length)` in `CloudSave`.
- GOG is only active when `usingGalaxy && usingGog`; `GalaxyManager` is spawned when
  `usingGalaxy` is set (`GameController.cs:1195-1197`).

### Epic Online Services (EOS) (`Epic.OnlineServices.*` embedded + `EOSLobby*.cs`)

- Generated EOS bindings cover Auth, Connect, Lobby, P2P, Ecom, Sessions, Stats, etc.;
  `EosApiKey` is a ScriptableObject with key/config fields, and `GameResources`/prefab data
  supplies it.
- `EOSLobby` (`EOSLobby.cs:102-352+`) wraps `CreateLobby`, `FindLobbies`, `JoinLobby`,
  `JoinLobbyByID`, `LeaveLobby`, attribute updates, kick/ban (`ProductUserId`), member/attribute
  callbacks. `EOSLobbyExtra`/`EOSLobbyHUD` add game UI helpers.
- `NetworkManagerUWP` integrates EOS lobby (`eosLobby`, `JoinMatchEos`,
  `usingEosMatchmaking`, account command-line handling at `GameController.cs:2130`).
- Transport: `EpicTransport` namespace types are referenced from `GameController`/`MenuGUI`.

### Xbox/UWP/GDK and PlayStation

- `usingUWP`, `usingGDK`, `uwpFunctions`, `gdkFunctions`, `consoleFunctions` branches exist in
  save/settings/DLC/network code. UWP/GDK save slots use `playerSlot_<N>` names; DLC on GDK uses
  `gdkFunctions.CheckForDLC()`.
- `Microsoft.Xbox.Services.ConnectedStorage.GameSaveHelper` is a dangling MonoScript reference
  (not in indexed assemblies); `XboxFunctions`/GDK classes are in `Assembly-CSharp`.
- PlayStation: `SonyPS4SavedGames` assembly (11 types) and `StartScreen_PS4.cs`/`PS4Functions`
  stubs.

### Twitch chat

- `TwitchChatter` assembly contains an IRC client: `TwitchChatServerConnection` connects to
  `irc.chat.twitch.tv` port `6667` with anonymous user `justinfan888111333`
  (`TwitchChatServerConnection.cs:21-28`), plus `TwitchChatStream` TCP socket and emote cache.
- Game-side: `TwitchChatClient` singleton (`TwitchChatClient.cs`), `TwitchFunctions`
  voting/chat integration (`TwitchFunctions.cs`, enabled when `gc.twitchMode` or
  `sessionDataBig.twitchOn`), `TwitchChatPoll`, `TwitchChatRaffle`, `TwitchChatDebugLogger`.
  OAuth token instructions point to `https://twitchapps.com/tmi/`
  (`TwitchChatClient.cs:10`, `MenuGUI.cs:11213`).

### Community, feedback, newsletter, updates

- **Feedback form**: `FeedbackForm.cs:29` defines
  `http://mattdabrowski.net/MailScript.php`; `submitForm` sends a `WWW` request to
  `…?message=` with an MD5 signature (`const secretKey = "MahSecret"`, observed; not reproduced as
  a secret recommendation), platform name, name/email/text fields (`FeedbackForm.cs:70-160`).
- **MailChimp**: `MailChimpCore` implements old MailChimp API 1.3 XML (`http://<dc>.api.mailchimp.com/1.3/?output=xml&method=`), with newsletter UI `MailChimpUI`/`MailingList` and the
  TinyBuild subscribe link `https://tinybuild.us7.list-manage.com/subscribe?...` in `MenuGUI`.
- **Update check**: `MenuGUI.cs:1305-1306` fetches
  `http://streetsofrogue.com/currentBuild.html` and
  `http://streetsofrogue.com/currentBuildBeta.html` via `WWW`; results are cached in
  `SessionDataBig.checkedNewBuild` / `checkedNewBuildBeta`.
- **Official/community links** (from `analysis/network-urls.json`):
  - `http://streetsofrogue.com`, `…/sordownloads.html`, `…/sordownloadsbeta.html`,
    `streetsofrogue.gamepedia.com`, `https://streetsofrogue.tumblr.com/troubleshooting`
  - Steam app/community/workshop pages (10 URLs)
  - Discord `https://discord.gg/ucsAHt62eB` (game) and `https://discord.gg/ZbZ2sh4`
    (Crosstales library)
  - Google Forms `https://forms.gle/eRBC8CKx3MethMju6`, `…/unSATh1hRyEczkidA`
  - QQ survey `https://wj.qq.com/s2/12080711/e19a/`
  - `https://store.steampowered.com/app/2165810/Streets_of_Rogue_2/` (sequel link)

## 4. URL scan summary

`scripts/network_scan.py` scanned the 26 game DLLs (ASCII + UTF-16LE) and `src/raw/**/*.cs` for
URLs/controlled domains. Result: **176 unique URLs/endpoints** in `analysis/network-urls.json`.

| Category | Count | Notes |
|---|---:|---|
| `steam` | 10 | Store/community/workshop/discussions links + `steam://` page |
| `official` | 7 | `streetsofrogue.com`, Gamepedia, Tumblr |
| `discord` | 2 | game + Crosstales library invite |
| `twitch` | 3 | TMI OAuth pages + `irc.chat.twitch.tv` host |
| `mailchimp/forms` | 3 | `mattdabrowski.net/MailScript.php` (+ `?message=`), TinyBuild list-manage |
| `google-forms` | 2 | `forms.gle` survey links |
| `other` | 149 | Mostly third-party library docs/links: A* (arongranberg.com), Unity docs, Crosstales BWF, Newtonsoft, Microsoft, GitHub, plus UNet matchmaking hosts and QQ/other links |

## 5. Caveats

- LAN host/client on `127.0.0.1:7777` was validated at runtime (KcpTransport UDP 7777, 2 players,
  level load, disconnect); captured socket evidence is limited to filtered `ss` snapshots in
  `lan-ss.txt` (not a packet capture), and the runs do not test external network play or packet
  encryption/compression.
- The catalogue counts attributed methods from metadata/source; some Mirror weaver-generated
  helper methods and transport internals are not individually audited.
- Channel values were parsed from attribute text where present; most use Mirror defaults.
- EOS/Steam/GOG/Twitch flows are mapped from code paths; runtime validation blocked those native
  paths, so no live platform calls were executed.
