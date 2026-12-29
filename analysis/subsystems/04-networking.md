# Subsystem 04 — Networking

## Mirror integration

- `NetworkManagerUWP : Mirror.NetworkManager` (1,000+ line class) with helper
  `NetworkManagerB`; three prefabs: `NetworkManagerUWP` (default transport),
  `NetworkManagerKCP` (kcp2k, port 7777), `NetworkManagerKCPSim` (KCP + simulator).
- `GameController.InstantiateNetworkManager()` chooses the prefab from `useKCPTransport` and
  `useKCPTransportSim`. `NetworkManagerUWP.SetPort` sets `KcpTransport.Port`.
- Manager prefab defaults observed in `NetworkManagerUWP.prefab`: `sendRate: 30`,
  `offlineScene`/`onlineScene` `MainGame`, `maxConnections: 4`, snapshot buffer settings; its
  transport fields include `Channels`, `timeout: 25`, `maxFragments: 55`,
  `ignoreCachedMessagesAtStartUpInSeconds: 2`, `relayControl: 1`. KCP prefab: `port: 7777`,
  `NoDelay: 1`, `Timeout: 10000`.
- `MenuGUI` LAN screen defaults host/client ports to `7777`; `usingEosMatchmaking` is enabled
  when not using KCP/KCP-sim and not console.

## Replication catalogue

`scripts/network_scan.py` → `analysis/network-catalog.json`:

- 82 `NetworkBehaviour` types overall (10 in `Assembly-CSharp`); 176 `[SyncVar]` fields
  (140 in `Assembly-CSharp`); 659 attributed RPC/callback methods (464 in `Assembly-CSharp`):
  266 `Command`, 246 `ClientRpc`, 19 `TargetRpc`, 87 `ServerCallback`, 41 `ClientCallback`
  (+8 `Server`/`Client` only).
- 652 methods use Mirror default reliable channel; 7 specify explicit channel values (`1`: 5,
  `0`: 2). Full attribute text, parameters, return types, source file/line and declaration in
  each catalogue record.
- `ObjectMult` (base `ObjectMultPlayfield : Mirror.NetworkBehaviour`) is the main gameplay state
  object: 425 RPC/callback methods, 1,569 methods, 31 SyncVars. Family members:
  `ObjectMultAgent`, `ObjectMultExtra`, `ObjectMultExtraVars`, `ObjectMultFire`,
  `ObjectMultGas`, `ObjectMultGeneric`, `ObjectMultHole`, `ObjectMultItem`, `ObjectMultObject`,
  `ObjectMultPlayfield`, `ObjectMultReliableFragmented`, `ObjectMultUnreliable`.
- SyncVar leaders: `ObjectMult` 31, `ObjectMultObject` 31, `ObjectMultItem` 19,
  `QuestMarker` 12, `ObjectMultFire`/`Gas` 10 each, `ObjectMultGeneric`/`Hole` 7 each,
  `NetworkLerpRigidbodyCustom` 4, `QuestMarkerSmall` 4, `QuestMarkerText` 3.
- 28 `NetworkMessage` structs exist, all from Mirror/Mirror.Examples/Mirror.Components/
  Mirror.Authenticators; `Assembly-CSharp` defines none.

Representative RPCs: `ObjectMult.CmdProvideWalkingToServer`, `CmdProvideRotationToServer`,
`CmdProvideInfluenceAngleToServer`, `CmdAttackMeleeObject`, `CmdNPCAttackMeleeObject`,
`RpcAttackMeleeObject`, `CmdAttackMeleePos` (source lines 1350–1400+). IL verification confirms
generated `CmdAttackMeleeObject`/`RpcAttackMeleeObject` methods and Mirror attribute references.

## Matchmaking/lobby layer

- Steam/GOG lobby data includes a `"port"` key; Steam uses `SteamMatchmaking` and friend invites;
  GOG uses `GalaxyInstance.Matchmaking()` and overlay invites.
- EOS: `EOSLobby` wraps Lobbies create/find/join/leave/attribute updates; `NetworkManagerUWP`
  has `JoinMatchEos`, `eosLobby`, EOS `usingEosMatchmaking` path.
- Legacy Unity UNet matchmaking hosts appear in `MenuGUI`.

## Runtime confirmation and gaps

Isolated LAN host/client validation on `127.0.0.1:7777` (BepInEx plugin, windowed host/client)
confirmed `kcp2k.KcpTransport` on UDP 7777, a local plus a remote `127.0.0.1` connection, 2 players,
`loadComplete=true` on both sides, `SavedGameHost.dat`/`SavedGameClient.dat` writes, and client
disconnect on `StopHost` (`analysis/09-runtime-validation.md`, `reports/runtime-validation.json`).
Still untested: packet-level traffic capture, external network play, traffic/encryption analysis,
Steam/Galaxy/EOS lobby/relay behavior; 7 explicit-channel methods captured from source; generated
Mirror helper internals are not individually catalogued.
