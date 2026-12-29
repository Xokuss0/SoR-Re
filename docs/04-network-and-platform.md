# Network and Platform

This document records what the shipped game uses for networking and platform services, and what the
offline rebuild does with them. Full catalogue: `analysis/06-network-platform.md`,
`analysis/network-catalog.json`, `analysis/network-urls.json`.

## Network catalogue (Mirror / RakNet)

The decompiled assemblies were scanned for network surface:

| Metric | Value |
|---|---|
| NetworkBehaviours | 82 (10 in `Assembly-CSharp`) |
| RPC methods | 659 (464 in `Assembly-CSharp`) |
| SyncVars | 176 |
| RPC directions | 266 client→server, 246 server→all, 19 server→one, rest server-side callbacks |

Evidence: `analysis/network-catalog.json` (rpc_methods, callbacks, syncvars, network_behaviours,
top classes by RPC count).

## External URLs

- **176 URLs** catalogued in `analysis/network-urls.json`, grouped by category (Steam, update checks,
  analytics, community content, developer endpoints).
- The offline rebuild disables the outbound paths: Steam, GOG and EOS service calls are short-circuited,
  so the player never contacts online services.

## What stays online-capable

- LAN P2P multiplayer is kept: the transport (kcp2k) works on loopback/LAN without Steam.
- Runtime proof: a host + client session was driven through the BepInEx harness
  (`reports/runtime-validation.json`, LAN host/client run) — see
  [`05-runtime-validation.md`](05-runtime-validation.md).

## Platform services

- Steamworks.NET is present in the assemblies; offline builds route its calls to safe no-op paths.
- The platform subsystem deep dive is `analysis/subsystems/05-platform-services.md`.
- macOS and iOS platform targets were produced during the porting phase and are now retired —
  see [`08-multiplatform-ports.md`](08-multiplatform-ports.md).

## References

- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — where the offline patches live.
- [`05-runtime-validation.md`](05-runtime-validation.md) — LAN proof.
- [`../analysis/06-network-platform.md`](../analysis/06-network-platform.md)
- [`../analysis/network-catalog.json`](../analysis/network-catalog.json),
  [`../analysis/network-urls.json`](../analysis/network-urls.json)
- [`../analysis/subsystems/04-networking.md`](../analysis/subsystems/04-networking.md),
  [`../analysis/subsystems/05-platform-services.md`](../analysis/subsystems/05-platform-services.md)
