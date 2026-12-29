# Subsystem 05 — Platform and online services

All information is static from decompiled code, DLL strings, serialized prefabs, and extracted
data. No service was contacted.

## Steam

- `SteamManager` (Steamworks.NET initializer): `SteamAPI.RestartAppIfNecessary`, `SteamAPI.Init`,
  warning hook, `RunCallbacks`.
- `SteamGog` abstraction for Steam + GOG:
  - DLC `BIsDlcInstalled(AppId_t 1285810)` for Character Pack (GOG ID `1138017190` in Galaxy
    branch).
  - Lobby creation/data/list/join/leave callbacks (`SteamMatchmaking`, `LobbyCreated_t`,
    `LobbyMatchList_t`, `LobbyEnter_t`, `LobbyDataUpdate_t`, `GameLobbyJoinRequested_t`).
  - Friends: persona name, `InviteUserToGame`, overlay to Workshop item page.
  - Stats/achievements: `SteamUserStats.SetAchievement`/`ClearAchievement`/`StoreStats`,
    `RequestUserStatsAndAchievements`.
  - UGC: create/update items (`SteamUGC.CreateItem`, `StartItemUpdate`, `SubmitItemUpdate`,
    `SetItemContent`, `SetItemPreview`, `SetItemTags`), enumerate subscribed items and copy
    Workshop content to local custom-content folders (`CopyWorkshopItems`).
  - Language: `SteamApps.GetCurrentGameLanguage`.
  - Cloud: no explicit `SteamRemoteStorage`; local `CloudData/steam_autocloud.vdf` suggests
    Steam Auto-Cloud (inferred).

## GOG Galaxy

- `GalaxyManager` initializes Galaxy SDK with hardcoded client credentials
  (`GalaxyManager.cs:158-160`; values not reproduced), signs in via `SignInGalaxy` for GOG or
  Steam encrypted app ticket otherwise, and registers auth/lobby/stats listeners.
- `SteamGog` GOG branches add `GalaxyInstance.Apps().IsDlcInstalled`, lobby list/create/join/data,
  overlay invites, persona name, and cloud save via `GalaxyInstance.Storage().FileWrite`
  (`CloudSave` only runs when `usingGalaxy && usingGog`).

## Epic Online Services / console platforms

- Embedded `Epic.OnlineServices.*` bindings + `EOSLobby`/`EOSLobbyExtra`/`EOSLobbyHUD`;
  `EosApiKey` ScriptableObject (1 instance in `data/tables/EosApiKey.json`).
- UWP/GDK/Xbox branches for saves (`playerSlot_N`), DLC check (`gdkFunctions.CheckForDLC`),
  storage callbacks and console functions; `Microsoft.Xbox.Services.ConnectedStorage.GameSaveHelper`
  MonoScript is dangling (type absent from indexed assemblies).
- PlayStation: `SonyPS4SavedGames` assembly + `StartScreen_PS4.cs`/`PS4Functions` stubs.

## Twitch chat

- `TwitchChatter` IRC client connects to `irc.chat.twitch.tv:6667` with anonymous user
  `justinfan888111333` (`TwitchChatServerConnection.cs:21-28`), TCP stream
  (`TwitchChatStream`), emote cache, tokenizer.
- Game integration `TwitchChatClient` singleton, `TwitchFunctions` (votes/chat events),
  `TwitchChatPoll`, `TwitchChatRaffle`, `TwitchChatDebugLogger`, gated by `gc.twitchMode` or
  `sessionDataBig.twitchOn`. OAuth token link points to `https://twitchapps.com/tmi/`.

## Community, feedback, and updates

- Feedback: `FeedbackForm` HTTP `WWW` to `http://mattdabrowski.net/MailScript.php?message=…`
  with MD5 signature (`FeedbackForm.cs:29`, `70-160`; hardcoded `secretKey` observed but not
  reproduced here as a credential).
- Newsletter: `MailChimpCore` old XML API (`http://<dc>.api.mailchimp.com/1.3/`),
  `MailingList`/`MailChimpUI`, TinyBuild MailChimp signup link.
- Update check: `MenuGUI.cs:1305-1306` fetches `http://streetsofrogue.com/currentBuild.html`
  and `currentBuildBeta.html` via `WWW`.
- 176 URLs catalogued in `analysis/network-urls.json`; breakdown and key endpoints in
  `analysis/06-network-platform.md`.
