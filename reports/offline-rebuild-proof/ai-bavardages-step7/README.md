# Step 7 — Idea 8: neighbour chatter (`sor.ai.chatter`)

Switch in the AI page of the F1 menu (default 0): line 8 « Bavardages entre voisins ».

- Two non-player NPC **idle** at 3 u or less exchange a `bavardage_ouverture` line then, 1.2 s later,
  a `bavardage_reponse` line (3 s vanilla bubble via `Agent.Say`).
- Never the player, never in combat, never in multiplayer, one active bubble per NPC.
- First exchange at least 8 s after level load (`Time.timeSinceLevelLoad >= 8`), then random delay
  8–18 s per pair before each new exchange, 30 s cooldown per NPC, global gap of 6 s between two exchanges.
- Text in `StreamingAssets/OfflineAI/repliques.txt` (`categorie|texte`), unchanged: 40 lines / 16 categories
  (sha256 `ca5dc9368c646e8d31a93c0ed5107736323e4092a8b2012fbb97db4905e769ff`), of which 3 `bavardage_ouverture` and
  3 `bavardage_reponse` added in step 6. Missing file or category → no bubble, no crash.
- No `.ssvsave` field (preference only), no network traffic, code disabled if `gc.multiplayerMode`.

## Code (via `scripts/offline_rebuild/patches.json`, 127 patches at the build date)

| Patch | File | Effect |
|---|---|---|
| `ai_chatter_tick` (new, 127th) | `Agent.cs` | `OfflineAI.ChatterTick(this);` in `Agent.AgentUpdate()`, just after `OfflineAI.AmbianceTick(this);` |
| `ai_ambiance_tick` (step 6) | `Agent.cs` | gets `"allow_partial_new": true` to stay idempotent (otherwise `complete_unity_project.py` fails on the 2nd pass: `missing_anchor`). Patch text unchanged. |

`scripts/offline_rebuild/OfflineAI.cs`:
- `PrefChatter = "sor.ai.chatter"`, getter `Chatter` (false if `sor.ai.classic=1`, if the stored key is 0, if
  `!gc.serverPlayer` or `gc.multiplayerMode`); `Reload()` reads `sor.ai.chatter`; boot line
  `[OfflineAI] prefs ... chatter=0|1 ...`.
- Constants: `ChatterPairRange = 3`, `ChatterMinDelay = 8`, `ChatterMaxDelay = 18`, `ChatterCooldown = 30`,
  `ChatterPollInterval = 0.25`, `ChatterReplyDelay = 1.2`, `ChatterGlobalGap = 6`.
- `ChatterTick(Agent caller)`: immediate return if `Chatter` is false (OFF = vanilla: no scan, no bubble);
  single director: the first caller that reaches the deadline (`chatterNextScan`) does a scan every 0.25 s
  (no allocation per frame: `chatterIdle` reused, `chatterPairNext` / `chatterAgentNext` dictionaries
  cleared beyond 512 entries).
- `ChatterEligible`: NPC only (`isPlayer == 0`, not dead/ghost, not `objectAgent`, `brain.active`), not
  asleep/dizzy/frozen/hidden/sitting, `!inCombat`, goal ≠ `Battle`/`Flee`/`FleeDanger`, idle (`pathing != 1`
  and no `pathfindingAI.hasPath`), `!ChatterBubbleBusy` (`talkText.isActive && textTimer > 0.05`).
- Pair: the first time a pair ≤ 3 u is seen, `next = chatterLevelStart + Random(8, 18)` (i.e. a delay of
  8–18 s after load) and logs `pair`. At the deadline: opening (`a.Say`), then `chatterPendingReply`
  (reply at +1.2 s). After the opening: `chatterAgentNext[a] = chatterAgentNext[b] = Time.time + 30`,
  `chatterPairNext[pair] = Time.time + Random(8, 18)`, `chatterNextExchange = Time.time + 6`.
- `ChatterDeliverReply`: reply only if the responder and the opener are still valid; otherwise logs `cancel`
  `reason=state` (responder no longer eligible/busy) or `reason=range` (no longer at ≤ 3 u); the pair and cooldown stay
  armed (no new attempt before 8–18 s).
- `ChatterTick`: if the player is dead or a ghost with a pending reply, the reply is cancelled and the state
  (`chatterPendingReply`, deadline, agent, partner, text) is cleared; logs `cancel … reason=dead` (the old
  early return left the reply stuck). The state is also cleared without a trace if the option is turned off or if the
  game controller becomes invalid (`!serverPlayer`, multiplayer).
- Trace (under `SOR_AI_TRACE=1` only): `[OfflineBavardage] pair t= a= b= d= next=`,
  `[OfflineBavardage] say t= sinceLoad= agent= partner= kind=ouverture|reponse cat=bavardage_* d= text=`,
  `[OfflineBavardage] cancel t= agent= reason=state|range|dead`.

## Builds (2 profiles, 127/127 patches, 2026-12-24)

| Profile | Report | Assembly-CSharp DLL | Tree size |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed, 00:50:57Z) | `b318439cb1d503cea17d8849925e3381e8be22aafe24482278b888454d129f90` (8,643,072 B) | 347,392,756 B |
| measurement | `reports/unity-linux-build-measure.json` (passed, 00:56:06Z) | `9b8fc2d037b0b92070bf34b21445655c3bb9f0c390cc9f74da275364e1e8415c` (8,673,792 B) | 347,423,767 B |

`stage_unity_project.py` + `complete_unity_project.py`: 127/127 patches applied; 2nd pass of `complete`:
`already_applied` (idempotent). Return to the final profile done after the measurement build. Logs: `proof/build-final.log`,
`proof/build-measure.log`, `proof/complete-final.log`, `proof/complete-measure.log`, `proof/complete-back-final.log`.
Report copies: `proof/unity-linux-build.json`, `proof/unity-linux-build-measure.json`.

## Verification tool

`step7_harness.py` (sha256 `1a2fb87ac1994443bbaabeaeb1041b16ce03a16fe9cf931895bbe74b241f41c4`,
headless gamescope 1280×800, isolated HOME, level 7 save, `SOR_BAVARDAGE_PROOF=<dir>`) reuses
`step6_harness.py` (unchanged, sha256 `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`):

- `--session chatter --mode on|off [--wait 82]`: entry into the south building (`enter_building` of step 6) then
  wait without moving; screenshot on each new bubble.
- `--session ui`: AI page (defaults, classic AI Yes→No, line 8 on/off/on, "Valeurs par défaut", final).
- `--session probe --mode on|off --name NAME`: PerfProbe measurement build, 15 s, `SOR_BENCH_ALLOC=1`.

Regression: step 6 sessions replayed with `SOR_AMBIANCE_PROOF=proof/regression`.

## Results

### Chatter ON (`chatter --mode on --wait 82`, prefs `classic=0 chatter=1`, retained run `/tmp/step7/c6` → `proof/`)

13/13 checks, rc=0 (`proof/chatter-on.json`). Trace (`proof/chatter-on.game.log`):

| t | Line |
|---|---|
| 20.479 | `pair a=Gangbanger#-328974 b=Gangbanger#-331862 d=0.10 next=16.63` |
| 20.735 | `say sinceLoad=20.74 … kind=ouverture cat=bavardage_ouverture d=0.22 text=Il parait que ca bouge dans le coin.` |
| 21.993 | `cancel agent=Gangbanger#-331862 reason=state` |
| 51.669 | `say sinceLoad=51.67 … kind=ouverture … d=0.38 text=Temps bizarre aujourd'hui, non ?` (`chatter-on-02-bubble.png`) |
| 52.923 | `say sinceLoad=52.92 … kind=reponse cat=bavardage_reponse d=0.68 text=J'ai rien vu, moi.` (`chatter-on-03-bubble.png`) |
| 99.915 | `pair a=Gangbanger#-330418 b=Gangbanger#-331862 d=0.34 next=15.13` |
| 100.167 | `say sinceLoad=100.17 … kind=ouverture … d=0.37 text=Il parait que ca bouge dans le coin.` (`chatter-on-04-bubble.png`) |
| 101.428 | `cancel agent=Gangbanger#-331862 reason=state` |

- 4 `say` = 3 openings + 1 reply, 0 orphan reply, categories = `bavardage_ouverture` / `bavardage_reponse` only.
- Gaps between exchanges: 30.934 s and 48.498 s (≥ 6 s); same pair `#-328974+#-331862`: 30.934 s (≥ 30 s);
  first exchange at 20.74 s after load (≥ 8 s); distances 0.10–0.68 u (≤ 3 u); 0 NPC speaks under its own bubble.
- Player alive, `.ssvsave` intact and without `sor.ai` key, 0 Exception.
- 3 screenshots `chatter-on-02/03/04-bubble.png` (player in the south room): **no bubble visible on screen**; the two
  `Gangbanger` are off-screen, below the south edge. The 3 s bubble is proven by the `say` trace (`Agent.Say` call), not
  by the image; the harness `bubble_screenshots` check only tests `len(shots) >= 2`.
- Extra attempt `--south 4 --wait 62` (`proof/chatter-on-south4.*`, rc=0, 13/13): same pair, complete exchange
  — opening t=55.702 « Il parait que ca bouge dans le coin. » then reply t=56.955 « M'en parle pas. » (d=1.23);
  1st exchange t=20.798 « Tu as vu ce qui se passe en ville ? » then `cancel t=22.051 agent=Gangbanger#-331862
  reason=state`; same-pair gap 34.904 s; screenshots `chatter-on-south4-02/03.png`: still **no bubble visible**
  (pair below the south edge). 1 attempt, no `.out` file for this attempt.
- Discarded attempts (`/tmp/step7/c1..c5`, deleted): with `--south` (movement south) or other waits,
  replies are cancelled (`reason=state`); the retained run is `c6`.

### Chatter OFF (`chatter --mode off`, prefs `classic=0 chatter=0`)

5/5 checks, rc=0 (`proof/chatter-off.json`): boot `chatter=0`, **0** `[OfflineBavardage]` line, `.ssvsave` intact,
0 Exception = vanilla.

### UI (`ui`)

11/11 checks, rc=0 (`proof/ui.json`): no `sor.*` key by default; `sor.ai.chatter=1` after line 8, `0`
after toggling back, `1` again; "Valeurs par défaut" → all 0 + `sor.ai.classic=1`; final
`classic=0 chatter=1`. Screenshots `ui-01-ia-defaults.png`, `ui-02-chatter-on.png` (line 8 « Bavardages entre voisins » =
Yes), `ui-03-reset.png`, `ui-04-final.png`. Checks `texts_40_16` (text unchanged).

### PerfProbe (measurement build, 15 s, `SOR_BENCH_ALLOC=1`)

| Mode | Avg FPS | Avg ms | p95 | p99 | B alloc/frame | alloc frames | GC | GC pause | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|---|
| OFF (`probe7-off`) | 350.50 | 2.832 | 4.314 | 6.010 | 22.68 | 348 / 5,259 | 0 | 0 | true | 0 |
| ON (`probe7-on`) | 577.94 | 1.718 | 2.898 | 4.322 | 20.80 | 321 / 8,671 | 0 | 0 | true | 0 |

System load at test time: 13.8→15.6 then 15.6→15.3. The gap is dominated by load (ON faster than
OFF); 0 GC, 0 pause, no per-frame allocation attributable to chatter.

### Step 6 regression (same final build, `proof/regression/`, 60 files)

| Session | Result | Detail |
|---|---|---|
| `ui` | 13/13, rc=0 | AI + Ambiance page, `texts_40_16`, reset |
| `legacy` | 4/4, rc=0 | `sor.ai.greetings`/`ambient` → canonical keys |
| `greet-on` | 12/12, rc=0 | 3 greetings, gaps 19.63 / 7.21 s |
| `greet-off` | 5/5, rc=0 | 0 `[OfflineAmbiance]` line |
| `ambiance-on` | 12/12, rc=0 | 9 lines, gaps 4.02–4.19 s |
| `ambiance-off` | 5/5, rc=0 | 0 line |
| `fight-on` | 5/5, rc=0 | 5 lines, 0 combat violation, player dead |
| `probe6-off` | rc=0 | 546.07 FPS, 25.53 B/frame, 0 GC, 0 Exception |
| `probe6-on` | rc=0 | 427.73 FPS, 28.99 B/frame, 0 GC, 0 Exception, load 12.5→17.2 |

0 Exception in all sessions.

## Limits

- **Only one pair of idle NPC ≤ 3 u observed** in the test save (level 7): two `Gangbanger`
  (`#-328974`/`#-331862`, then `#-330418`/`#-331862`), located below the south edge of the screen. No other NPC type
  was seen chatting.
- **Cancelled replies** (`cancel … reason=state`): 2 out of 3 openings. The trace does not distinguish the exact cause
  (vanilla bubble in progress, movement, combat…) ; `reason=range` was never observed. The reasons are tested
  in the code but not covered in game by dedicated evidence.
- **No bubble visible on the screenshots** (`chatter-on-0x-bubble.png` and `chatter-on-south4-0x.png`): the pair is
  off-screen, below the south edge. The 3 s bubble is proven by the `say` trace (`Agent.Say` call), not by the image;
  harness `bubble_screenshots` = `len(shots) >= 2`.
- **8–18 s delay per pair**: never observed as an actual gap; for the same pair, the 30 s cooldown per NPC
  (applied to both members) replaces it (observed gaps 30.934 s and 34.904 s). The 8–18 s is used for the 1st exchange
  (`chatterLevelStart + Random(8,18)`) and for new pairs.
- **Silence in combat** for chatter not tested in game: the regression `fight-on` session runs with
  `chatter=0, salutations=1, ambiance=1`. Only the code reading (`!inCombat`, goal ≠ `Battle`/`Flee`/`FleeDanger`)
  covers it. `reason=range` never observed; the exact cause of `cancel reason=state` (all on `Gangbanger#-331862`
  at ~1.2 s after the opening) is not traced.
- **PerfProbe under load** (load ~14–15, other processes): a single 15 s attempt per mode, indicative figures.
- **Repository concurrency**: during this pass, another agent added 4 "errands" patches (idea 5) in
  `patches.json` (131 patches) and `OfflineAI.cs` (`ErrandsTick` and following), and rewrote `reports/unity-repairs.json`.
  The chatter code is unchanged in the current tree, but **the shipped builds and all the evidence above
  relate to the 127-patch build** (chatter only: final DLL `b318439c…`, measurement `9b8fc2d0…`). The current
  source tree (131 patches) was not rebuilt in this pass; a rebuild is needed to ship errands.
  `reports/offline-rebuild-proof.json` → `aiBavardagesStep7` describes this state.
- **Evidence files**: the `log` field of the session JSON keeps the original path `/tmp/step7/...` (sandbox
  deleted after copy); the copy is `proof/<name>.game.log` (same sha256).
  `proof/sessions.log` comes from the tuning pass (c1–c5; `chatter-on rc=2` = discarded attempt); the added
  final line notes the retained run `c6` (`rc=0`, 13/13). `proof/chatter-on.out` also comes from that earlier pass
  (output of a discarded attempt); the retained run `c6` is in `proof/chatter-on.json` and `proof/chatter-on.game.log`
  (sha256 `6c64f12465c7d54f6bf0735c6c1263facb3ef50226b336364a49403709e9ca1e`).
- **`buildProfiles` JSON** of `reports/offline-rebuild-proof.json`: not updated since step 5 (stays 125/125),
  as in steps 5 and 6; the builds of this step are in `aiBavardagesStep7.builds`.

## Evidence

`proof/`: 102 files — 42 at the root (`chatter-on.*`, `chatter-on-south4.*`, `chatter-off.*`, `ui-01…04.png`, `probe7-off.*`, `probe7-on.*`,
build and completion logs, copies of the build reports, `sessions.log`) and `regression/` (60 files: `ui`,
`legacy`, `greet-on/off`, `ambiance-on/off`, `fight-on`, `probe6-off/on`, with JSON, `.out`, logs, screenshots and
`probe6-*.result.json`). Figures and detail: `reports/offline-rebuild-proof.json` → `aiBavardagesStep7`;
`OPTIM_LOG.md` → STEP 16.
