# Step 7 — Idea 5: small civilian errands (`sor.ai.errands`)

> **Generated** document from `reports/offline-rebuild-proof.json` (key `aiErrandsStep7`) by `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`. Do not edit by hand: edit the JSON then rerun the generator; `--check` verifies SHA256, MD5, counters and stale mentions.

## Summary

- **Switch**: `sor.ai.errands`, row 5 (AI page), default 0, mirror disabled, unchanged since step 1.
- **In-game proofs**: 10 errands sessions (240/240 checks) + 8 regression sessions (67/67 checks); **39 completed errands**, of which **38 with a `home` trace**; the errand in `errands-off-on-return` ends with `GoalIdle` after a cut (no `home` trace). **0 `return_timeout`, 0 `return_cut`, 0 `abort`** on the retained runs.
- **Proofs (files)**: **216 files** in `proof/` = 163 at the root + 53 in `regression/`; manifest: 215 hashed files (SHA256 + MD5 + size) + `sessions.log` generated and compared by regeneration.
- **Builds**: final `2a75337b…` (39 err / 2842 warn, 2026-12-28T09:29:53Z); measurement `bac06eac…` (39 err / 2874 warn, 2026-12-28T09:34:44Z); cam `9261fbc3…` (39 err / 2842 warn, 2026-12-28T09:39:05Z, `OfflineCam.cs` source `f0940042…`).
- **Code**: `OfflineAI.cs` sha256 `8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc` (errands logic extracted); `OfflineErrands.cs` sha256 `ee237376624b1cb3dc155b4ac27e9ffa1e18cd9d6db4ddc24346f8f3b9662c83` (extracted module, encapsulated state, `CancelForDisabled()`); `patches.json` sha256 `735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a` (132 patches, 5 errands patches adapted to `OfflineErrands`); harness `errands_harness.py` sha256 `29176e5ee16caddd34884c0d33306ea7353881117a21a9e8797c8fcbab1efe7a`.

## Scope

Step 7 = idea 5: small civilian errands (sor.ai.errands, AI page row 5, default 0). An idle civilian in goal Idle (no employer,
outside combat/flee/quests, stationary, isPlayer == 0) rarely goes on a vanilla errand (UseToilet, UseATM, GetDrink, GetSupplies,
GetDrugs) to a real target at 2.5-10 u, does it like vanilla (GoalDoJob + GoalBodyguardedDesire), then returns to its idle point and
resumes its idle. UseATM accepts ATMMachine and the real vending machines (PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
CapsuleMachine, LoadoutMachine, AugmentationBooth). One errand at a time, delay 18-45 s per civilian, cooldown 70-160 s per civilian, global gap
18-35 s, clean abort if target invalid or state changes, 25 s max; guaranteed return home (agentActive kept until the return: goal
Idle + pathing == 0 + dHome <= 0.6 u, or 25 s max; trace home / return_timeout). 27 Dec 2026 pass: the return is cut immediately if
the civilian state changes (new job, combat/flee/arrest, quest, employer/prisoner, objectAgent/disappeared): agentActive released,
trace return_cut reason=state|combat|quest|job, without waiting 25 s; only OfflineAI.cs changes (patches.json stays at 132). 27
Dec 2026 pass (TryStart merge): the duplicated object and vendor loops of ErrandTryStart are merged into one loop (same
selection, no allocation); only OfflineAI.cs changes (patches.json stays at 132). 27 Dec 2026 pass (vending machine proof):
level 10 sessions (seeds 5008, 5048, 5031) observing UseATM on CapsuleMachine, LoadoutMachine and AugmentationBooth (PawnShopMachine already
observed). 27 Dec 2026 pass (GetSupplies, no rebuild): level 10 session seed 13572474 observing GetSupplies on Shopkeeper
(Shopkeeper#-154970) with UseATM on SlotMachine and GetDrink (3 completed errands, 24/24 checks); builds, OfflineAI.cs and patches.json
unchanged. 27 Dec 2026 pass (!on branch): removal of the agentActive = false line from the !on case of ErrandsTick; when sor.ai.errands
switches to OFF during a return, the errandReturnAgent reference is released (errandReturnLogged reset to false) without touching agentActive or
tracing: the brain stays active and GoalIdle completes the return to startingPosition then sets agentActive = false when pathing == 0; only
OfflineAI.cs changes (patches.json stays at 132), 3 builds, sessions, regression, proofs, docs and JSON redone. 28 Dec 2026 pass (in-game
proof of the !on branch, replaced by the extraction pass of the same day): switching sor.ai.errands in game via F1 AI page row 5 during
an active return (harness --cut-on-return); the errands-off-on-return session of the extraction pass replays this proof with the module
OfflineErrands.cs (CancelForDisabled). 28 Dec 2026 pass (module extraction): errands logic leaves OfflineAI.cs for
scripts/offline_rebuild/OfflineErrands.cs (static class, state encapsulated in a private State instance, public API Tick(caller,
enabled), IsActive(agent), Finished(agent) and CancelForDisabled(), the single cancellation method for the !on case); OfflineAI.cs keeps the
sor.ai.errands flag (PrefErrands/Errands/Reload); the 5 patches of step 7 call OfflineErrands (OfflineErrands.Tick(this,
OfflineAI.Errands), OfflineErrands.IsActive(agent), OfflineErrands.Finished(agent)) and patches.json stays at 132; complete_unity_project.py
adds OfflineErrands.cs to the profile files and their .meta; the 3 builds (final, measurement, cam), the final return, 10 errands sessions
(39 completed errands), 2 probes, 8 regressions and all proofs are redone.

## Switch and OFF behavior / `!on` branch

OFF (0), sor.ai.classic=1, !gc.serverPlayer or gc.multiplayerMode: OfflineErrands.Tick(caller, OfflineAI.Errands) returns after reading
the flag; if the flag is false, it calls the single cancellation method CancelForDisabled(): if an errand is active, Abort(Active,
"disabled") ends it and triggers the return (trace abort reason=disabled only if SOR_AI_TRACE=1) then the return reference is
released (Returning = null, ReturnLogged = false) without touching agentActive and without tracing the return; in the in-game proof (cut during
the return, no active errand), 0 [OfflineErrands] line after the cut; GoalIdle takes over (goal Idle, brain=1, pathing=1), the
path to startingPosition completes on its own and the final state is goal Idle, pathing=0, agentActive=0, brain=0 (vanilla BrainUpdate sets
agentActive to 0 with goal Idle; the probe shows brain=1 while walking). Proven in game on 28 Dec 2026 (errandsOffOnReturn, session
errands-off-on-return): F1 row 5 cut at t=49.207 (active return, dHome 3.29 u, agentActive=1, brain=1, errands=1), 0
[OfflineErrands] line after, arrival dHome 0.08 u at t=54.032, stable 28.78 s, 36/36 checks. OfflineAI.Errands getter is false if classic=1, key at 0
or gc.multiplayerMode; gc.serverPlayer is checked in OfflineErrands.Tick.

## Code, patches and rules

- `scripts/offline_rebuild/OfflineErrands.cs` — sha256 `ee237376624b1cb3dc155b4ac27e9ffa1e18cd9d6db4ddc24346f8f3b9662c83` (extracted module: static class, private state encapsulated in `State`, API `Tick(caller, enabled)`, `IsActive(agent)`, `Finished(agent)`, `CancelForDisabled()`).
- `scripts/offline_rebuild/OfflineAI.cs` — sha256 `8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc` (errands logic removed; keeps `PrefErrands`, `Errands`, `Reload`).
- `scripts/offline_rebuild/patches.json` — sha256 `735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a`, 132 patches (5 errands patches adapted to `OfflineErrands`); 5 patches for step 7: `ai_errands_tick`, `ai_errands_bodyguarded_employer`, `ai_errands_reach_object`, `ai_errands_reach_vendor`, `ai_errands_finish`.

- **`ai_errands_tick`**: Agent.cs: OfflineErrands.Tick(this, OfflineAI.Errands); in Agent.AgentUpdate(), after the isPlayer > 0 block,
  before if (gc.multiplayerMode)
- **`ai_errands_bodyguarded_employer`**: GoalBodyguardedDesire.cs: relCode2 = relStatus.Neutral; then if (agent.employer != null ||
  !OfflineErrands.IsActive(agent)) vanilla read agent.employer.relationships.GetRelCode(agent.assignedAgent); only an agent on an errand
  without an employer gets Neutral (no NRE); an agent not on an errand keeps vanilla behavior unchanged (including NRE if employer is
  null)
- **`ai_errands_reach_object`**: GoalDetails.cs: UseToilet and UseATM branches (2 occurrences): for an agent on an errand
  (OfflineErrands.IsActive(agent)), distance on agent.tr.position (fresh position), threshold 1.5; otherwise vanilla (curPosition, 0.92)
- **`ai_errands_reach_vendor`**: GoalDetails.cs (132nd patch): GetSupplies, GetDrugs, GetDrink branches (3 occurrences): for an agent on
  an errand (OfflineErrands.IsActive(agent)), distance on agent.tr.position, vanilla thresholds 1.28/1.28/1.92; otherwise vanilla (curPosition)
- **`ai_errands_finish`**: GoalDetails.cs: in BodyguardedDesireReal, if OfflineErrands.IsActive(agent) ->
  OfflineErrands.Finished(agent); agent.bodyguardedDisobey = 0; agent.bodyguardedReward = 0; goalTimer2 = 0f; gotDesire = false; return;
  (no transition to job Follow; isOperating and goalTimer already reset by the vanilla path above)
- **Range / slow AI**: slow AI outside the player's close view (> 13 u in x or > 10 u in y): slowAIWait = 10, UpdateAIOffsetGroups every
  0.1 s, curPosition refreshed ~1 time per second (up to ~3 u lag while walking). On build 131 patches, 1 intermediate test
  showed 1 abort reason=no_use on the DAB (first BodyguardedDesireReal after the path saw the civilian far away on curPosition); tr.position
  removes this case. Extraction: same conditions via OfflineErrands.IsActive(agent) and OfflineErrands.Finished(agent), agents not on an errand
  unchanged (patches.json 132).

### Rules

- **Eligibility**: isPlayer == 0, not mayor/enforcer/firefighter, not dead/ghost/objectAgent/disappeared/hologram; brain !=
  null (without requiring brain.active); !hasEmployer, employer == null, prisoner == 0; !inCombat, !inFleeCombat, !hasGettingArrestedByAgent,
  !QuestInvolvementFull(); !sleeping/dizzy/frozen/agentActive/oma.hidden/sittingDir != 0;
  !inhuman/zombified/beast/mechEmpty/mechFilled/investigation/slaveOwners; jobCode == None and jobBigCode == None; mostRecentGoalCode ==
  Idle or (None and defaultGoalCode == Idle); pathing == 0; assignedAgent == null and assignedObject == null; !pathfindingAI.hasPath;
  rb speed <= YieldMoveSpeedSqr
- **Targets**: Toilet objects (UseToilet) or UseATM targets: ATMMachine and vending machines PawnShopMachine, AmmoDispenser,
  CloneMachine, SlotMachine, CapsuleMachine, LoadoutMachine, AugmentationBooth (list OfflineErrands.UseAtmObjects, ObjectNameAllowed)
  functional; vendors Bartender (GetDrink), Shopkeeper (GetSupplies), DrugDealer (GetDrugs) alive, not hostile/annoyed in both
  directions, not DeportationCenter; distance 2.5-10 u; same lockdown zone; indoor object protected by hostile owner -> refused
- **Director**: a single director: only the local player call (caller.isPlayer != 0) acts (Updater.Update calls
  Agent.AgentUpdate() only if the brain is active, so a sleeping civilian is never ticked in solo); follows the errand (reference
  State.Active) then the return (reference State.Returning), otherwise scans gc.agentList every 0.5 s; dictionary State.Next
  (GetInstanceID -> deadline) cleared above 512 entries; no allocation per frame
- **Timing**: 1st delay = Random(18,45) s; cooldown per civilian = Random(70,160) s; global gap = Random(18,35) s; max duration
  25 s (+10 s after use = timeout_used); return: ReturnTimeout 25 s, ReturnIdleLogDistSq 6.25 (2.5 u), ReturnHomeDistSq 0.36 (0.6 u)
- **Return and cut**: BeginReturn(agent) + ReturnTick: agentActive kept until goal Idle + pathing == 0 + dHome <= 0.6 u (or
  25 s); idle trace at <= 2.5 u; on release trace home (returned) or return_timeout, agentActive = false if goal Idle, then release.
  Immediate cut if the state changes (ReturnCutReason): agentActive = false, trace return_cut (job= then reason=), Returning = null, without
  waiting for the timeout. !on case of Tick: CancelForDisabled() is the single cancellation point (if an errand is active: Abort(Active,
  disabled), trace abort reason=disabled only if SOR_AI_TRACE=1; then Returning released and ReturnLogged = false, without touching
  agentActive or tracing the return; in the in-game proof, cut during the return: 0 [OfflineErrands] line after the cut; GoalIdle
  takes over: brain=1, goal Idle, pathing=1; vanilla BrainUpdate sets agentActive to 0 with goal Idle; end pathing=0,
  agentActive=0, brain=0; proven in game: errandsOffOnReturn). Test order in ReturnTick: dead/ghost/!activeInHierarchy; cut
  (state: objectAgent, disappeared, hasEmployer, employer != null, prisoner != 0, hasGettingArrestedByAgent; combat: inCombat ||
  inFleeCombat; quest: QuestInvolvementFull(); job: jobCode != None || jobBigCode != None || job non-empty); idle; home/timeout.
- **Aborts**: state, combat, quest, preempted, not_started, target_lost, target_hostile, timeout, timeout_used, disabled, dead;
  no_use if Finished without use
- **Trace**: SOR_AI_TRACE=1: [OfflineErrands] start|move|use|done|idle|home|return_timeout|return_cut|abort|skip t= sinceLoad=
  agent= job= target= pos= targetPos= d= count= starts= uses= aborts= [reason=]; home carries dHome= and pathing=; skip: reason=no_target
  bestJob= bestDist=; return_cut: t= sinceLoad= agent= pos= home= dHome= pathing= count= job= reason= (job before reason)
- **Player feedback**: No message or own bubble, no mood or relationship change: only the vanilla errand line is
  displayed (e.g. "Ahhhhhhh, much better!" at the toilet, capture 04-use of errands-on-follow).

## Builds and profiles

| Profile | Report | UTC date | DLL SHA256 | DLL (bytes) | Tree (bytes) | Err | Warn | Status |
|---|---|---|---|---|---:|---:|---:|---:|---|
| final | `reports/unity-linux-build.json` | 2026-12-28T09:29:53Z | `2a75337b9de8d14f8cdd5697dfd3eccf6ac50b0573833337842fb95a95b70ef1` | 8 651 776 | 347 401 628 | 39 | 2842 | passed |
| measurement | `reports/unity-linux-build-measure.json` | 2026-12-28T09:34:44Z | `bac06eacba9f0424a2fa4ffe716a7ce7afb60dcf447b3dad7f706ad61400327f` | 8 683 008 | 347 433 127 | 39 | 2874 | passed |
| cam | `reports/unity-linux-build-cam.json` | 2026-12-28T09:39:05Z | `9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc` | 8 654 336 | 347 404 454 | 39 | 2842 | passed |

- **Previous cam (previous pass)**: 2026-12-28T00:02:43Z; DLL `b5fc823934ecc1a4882effeb7f7573f48a8c0f1a7f2620c1335e00c961414598` (8
  654 336 bytes, tree 347 404 310 bytes, 2842 warnings); `OfflineCam.cs` source
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`. The cam profile is not shipped; the current cam DLL is rebuilt
  on 28 Dec 2026 with `OfflineErrands.cs` and is used by `errands-on-follow` and `errands-off-on-return`.
- **Current cam source**: `scripts/offline_rebuild/cam/OfflineCam.cs (sha256
  f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd) injected by complete_unity_project.py --cam only; never in the
  final or measurement profiles`.
- **Cam command**: `python3 scripts/complete_unity_project.py --cam && python3 scripts/unity_validate_and_build.py --skip-validation
  --build-profile cam`; verified launch: report `reports/unity-linux-launch-cam.json` (passed, 2026-12-28T09:40:20Z); log
  `logs/unity-linux-launch-cam.log` sha256 `70c308aa38e069895bfbd93495573aaf4764fdb726fb2ce394ef7da20ca3aa5a` (21 458 bytes, 471 lines); copy
  in `proof/unity-linux-launch-cam.json` identical.
- **Cam note**: profile not shipped: the render camera follows a civilian (SOR_CAM_AGENT + SOR_CAM_HOME), inactive without SOR_CAM_AGENT; optional
  state probe SOR_CAM_STATE=1 ([OfflineCam] state ... goal/pathing/agentActive/brain/job/dHome/errands, every 0.2 s), inactive
  without the variable; no gameplay change (patches.json stays at 132); rebuilt on 28 Dec 2026 with OfflineErrands.cs (source
  extracted from OfflineAI.cs); final 2a75337b… and measurement bac06eac… rebuilt in the same pass (source OfflineAI.cs 8fb691a7… +
  OfflineErrands.cs ee237376…).
- **Cam profile / completion**: cam profile: 10/10 files (9 final files including OfflineErrands.cs +
  scripts/offline_rebuild/cam/OfflineCam.cs + .meta), 132/132 patches; --cam before the build (proof/complete-cam.log, applied 10/10); copy
  proof/unity-repairs-cam.json (generated_at_utc 2026-12-28T09:37:02Z, cam profile, 10/10, stale_measurement_files_removed = OfflinePerf.cs +
  .meta) and root copy reports/unity-repairs-cam.json identical; cam build 28 Dec 2026 (proof/build-cam.log, 39 errors / 2842
  warnings, verified launch proof/unity-linux-launch-cam.json 2026-12-28T09:40:20Z); back to final profile: applied 9/9,
  stale_profile_files_removed = OfflineCam.cs + .meta (proof/complete-back-final-cam.log, proof/unity-repairs-back-final-cam.json,
  2026-12-28T09:41:23Z); reruns: already_applied 9/9 changed_this_run=False (proof/complete-final-after-cam.log,
  proof/complete-idempotent.log).
- **Profile completion**: 28 Dec 2026 pass (OfflineErrands extraction): source OfflineAI.cs 8fb691a7… + OfflineErrands.cs
  ee237376…, 132/132 patches; final profile 9/9 (proof/complete-final.log, applied, changed_this_run=True; reruns already_applied 9/9
  changed_this_run=False); measurement profile 10/10 (proof/complete-measure.log, applied: 9 files + OfflinePerf.cs, wrappers
  measurement/Updater.cs); cam profile 10/10 (proof/complete-cam.log, applied, stale_measurement_files_removed = OfflinePerf.cs + .meta;
  generated_at_utc 2026-12-28T09:37:02Z); back to final profile after the cam build: applied 9/9, stale_profile_files_removed =
  OfflineCam.cs + .meta (proof/complete-back-final-cam.log, generated_at_utc 2026-12-28T09:41:23Z); reruns on the final profile:
  already_applied 9/9 patches=132/132 changed_this_run=False (proof/complete-final-after-cam.log, proof/complete-idempotent.log); profile
  order: final -> measurement -> cam -> final; final builds 2a75337b… (2026-12-28T09:29:53Z), measurement bac06eac… (2026-12-28T09:34:44Z), cam
  9261fbc3… (2026-12-28T09:39:05Z); copies proof/unity-repairs-cam.json and proof/unity-repairs-back-final-cam.json of this pass
  (generated_at_utc 2026-12-28T09:37:02Z and 2026-12-28T09:41:23Z); cam build launched and verified (proof/unity-linux-launch-cam.json
  2026-12-28T09:40:20Z).
- **Verified copies**: `proof/unity-repairs-cam.json` and `reports/unity-repairs-cam.json` identical (2026-12-28T09:37:02Z, 10 files /
  132 patches); `proof/unity-repairs-back-final-cam.json` (2026-12-28T09:41:23Z, 9 files / 132 patches) confirms the return to the final
  profile and the removal of `OfflineCam.cs` + `.meta`.

## In-game proofs

### `errands-on` — 5 errands (patched level 2, 150 s, final build)

Reference session of step 7: 5 errands on patched level 2 (triple `curLevel` 6→1), final build; 12 captures `proof/errands-on-01-start.png` to `proof/errands-on-12-idle.png`.

- **Summary**: rc=0; checks **24/24**; **5 completed errands**; level 2; seed —; 150 s; build `final`.
- **Counters**: `starts=5 uses=5 done=5 aborts=0 idle=5 home=5 return_timeout=0 return_cut=0 skip=1 move=9 lastCount=4`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-205618` | `GetDrugs` | `DrugDealer#-192600` | 26.067 | 6.40 | 28.265 | 0.92 | 30.337 | 32.125 | 32.736 / 0.21 u / pathing 0 | 5.590 |
| 2 | `Thief#-165170` | `UseATM` | `ATMMachine#-348600` | 57.275 | 4.88 | 58.584 | 0.40 | 60.667 | 61.615 | 62.138 / 0.09 u / pathing 0 | 4.495 |
| 3 | `Hobo#-167166` | `UseATM` | `ATMMachine#-348600` | 82.668 | 9.96 | 85.599 | 0.40 | 87.697 | 90.011 | 90.631 / 0.16 u / pathing 0 | 9.560 |
| 4 | `Hobo#-186746` | `UseATM` | `AmmoDispenser#-348678` | 116.172 | 7.51 | 118.959 | 0.50 | 120.989 | 123.508 | 124.160 / 0.08 u / pathing 0 | 7.308 |
| 5 | `Hobo#-205618` | `GetDrugs` | `DrugDealer#-192600` | 151.216 | 6.48 | 153.358 | 0.90 | 155.448 | 157.259 | 157.867 / 0.21 u / pathing 0 | 5.699 |

- **Gaps**: 31.208 s / 25.393 s / 33.504 s / 35.044 s.
- **Cooldown per civilian**: `Hobo#-205618` 125.149 s.
- **useChecks**: 5/5 useD <= 1.45 (0.40-0.92); 5/5 moved >= 0.20 (4.495-9.560); 5/5 done > use + 1.5 s.
- **Observed branches**: `UseATM_ATMMachine`, `UseATM_AmmoDispenser`, `GetDrugs_DrugDealer`.
- **Skips**:
  - `skip t=151,216, agent=GangbangerB#-198482 reason=no_target bestJob=GetDrugs bestDist=1,28`
- **Captures**: 12 files, 3 md5: 1 unique, a8c19188… ×8, 8ca319ec… ×3.
- **screenshotsNote**: 12 captures errands-on-01..12-{start,use,done,idle}.png, 3 distinct md5 (12 files, 3 md5: 1 unique, a8c19188…
  ×8, 8ca319ec… ×3); the player stays at the starting point, no errand is visible
- **playerNote**: the player stays at the starting point (56.96, 15.44): Rewired keyboard dead in headless; the path is proven by the trace and
  counters, not by the image
- **Log**: `proof/errands-on.game.log` sha256 `e5ce11967e36cfcd55fd2b8c9821e65ef1f42b0fea9f6fc93dde8c39a3a16206`; session JSON and
  `.out` identical (verified).

### `errands-off` — OFF session (patched level 2, 45 s, final build)

Option `sor.ai.errands=0`: no `[OfflineErrands]` line, no errand, vanilla behavior.

- **Summary**: rc=0; checks **8/8**; **0 completed errand**; level 2; seed —; 45 s; build `final`.
- **Counters**: `starts=0 uses=0 done=0 aborts=0 idle=0 home=0 return_timeout=0 return_cut=0 skip=0 move=0 lastCount=0`.
- **Boot**: `errands=0`; 0 `[OfflineErrands]` line; 0 errand.

- **Captures**: 0.
- **note**: 0 [OfflineErrands] line, 0 errand, no return in progress to cut in this OFF session; the !on branch is exercised in game
  by errandsOffOnReturn (session errands-off-on-return); vanilla
- **Log**: `proof/errands-off.game.log` sha256 `2a5ff3d9b28519c1c944920846c20512749e98f1d1d0ffcd0e95bce5cf0731ef`; session JSON and
  `.out` identical (verified).

### Rare branches and vending machines — 6 ON sessions (level 10, theme 3 Downtown)

rare branches and vending machines: 6 ON sessions level 10 theme 3 Downtown, final build 132 patches; content of the 28 Dec 2026 pass
(completed errands): supplies (seed 13572468, 270 s): UseATM SlotMachine, GetDrink Bartender, GetSupplies Shopkeeper#-164366 | drink
(seed 123456789, 270 s): UseToilet Toilet, UseATM CloneMachine, GetDrink Bartender | capsule (seed 5008, 270 s): UseATM
CapsuleMachine, UseToilet Toilet | loadout (seed 5048, 70 s): UseATM LoadoutMachine | augmentation (seed 5031, 70 s): UseATM
AugmentationBooth | shopkeeper (seed 13572474, 100 s): UseToilet Toilet, UseATM PawnShopMachine, GetDrink Bartender. The branch
GetSupplies_Shopkeeper is exercised in the supplies session (GetSupplies -> Shopkeeper#-164366); the shopkeeper session covers Toilet,
PawnShopMachine (UseATM) and GetDrink (Bartender). Discarded tries from previous passes are kept in failedAttempts.

- **Build**: final 132 patches, DLL 2a75337b…, 2026-12-28; prefs classic=0 errands=1.
- **Mechanism**: triple curLevel 6->9 (offset 6527); theme forced by LoadLevel.SetLevelTheme (levels 1/4/7/10/13; range 10-12 =
  Downtown); seed randomSeedNum at offset 5875 (stored S-1); harness hardware patch only (no code patch).
- **`errandsOn` + branches coverage**: 34 completed errands — UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1.
- **Branches command**: `SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session
  run --mode on --level 10 --seed S --wait W --name NAME (template; W=270 for supplies/drink/capsule, 70 for loadout/augmentation, 100
  for shopkeeper with --max-shots 40; shopkeeper example: --seed 13572474 --wait 100 --max-shots 40 --name
  errands-on-branches-shopkeeper)`.
- **AI page row 5**: AI page row 5 exercised in game on 28 Dec 2026 (session errands-off-on-return): F1 -> AI tab, row
  5 "Small civilian errands" Yes -> No (1 click during an active return), log [OfflineOptions] sor.ai.errands=0, prefs sor.ai.errands=0
  ; captures errands-off-on-return-01-ia-on.png / -02-ia-off.png; option, label and mirror unchanged since step 1 (proof s1-toggles:
  Yes -> sor.ai.errands=1).
- **Vending machines (`VendingMachine`)**: supported=`true`; OfflineErrands.cs: private array UseAtmObjects (class State) checked by
  ObjectNameAllowed (UseATM); SlotMachine does not set ObjectReal.vendingMachine (vanilla flag used by Quests.cs l.8458) so the flag is
  not used; ObjectJob/UseATM in OfflineErrands.
- **Vending machines — fact 1**: no VendingMachine prefab or class; GameResources.objectPrefabDic without a VendingMachine key.
- **Vending machines — fact 2**: BasicObject.cs l.415: component.objectName = objectRealName (resolved name).
- **Vending machines — fact 3**: GameResources.objectPrefabDic: keys ATMMachine, PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth (game prefabs).
- **Vending machines — fact 4**: ReadChunks.cs l.102 (SpawnerObject branch): spawnerBasic4.spawnerName = child.name (child GameObject named
  VendingMachine, tagged Spawner, with SpawnerObject, e.g. Bar_010.prefab); BasicSpawn.cs l.305: type = spawnerName.
- **Vending machines — fact 5**: BasicSpawn.cs l.406: rnd.RandomSelect(type, "Basic"); RandomObjects.cs l.17-23: "VendingMachine" ->
  PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine, CapsuleMachine, LoadoutMachine.
- **Vending machines — fact 6**: LoadLevel.cs l.3821+ Loading Vending Machines: PawnShopMachine, AmmoDispenser, CloneMachine, CapsuleMachine,
  ATMMachine, AugmentationBooth, LoadoutMachine (seed randomSeedNum + curLevelEndless + 12, 1 per chunk, >= 2 u from the player).
- **Vending machines — fact 7**: ObjectReal.vendingMachine = true set by ATMMachine, PawnShopMachine, AmmoDispenser, CloneMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth; NOT by SlotMachine (vanilla flag used by Quests.cs l.8458): explicit list by
  objectName, SlotMachine included.
- **Vending machines — fact 8**: Agent.cs l.12176 (text2) and l.12284 (text4): vanilla UseATM only looks for ATMMachine; the vanilla desire
  GoalBodyguardedDesire/GoalDetails.BodyguardedDesireReal does not re-read objectName (distance only): no other modification needed.
- **Vending machines — observed in game**: this pass (ON sessions: errands-on, branches, errands-on-follow, !on proof): ATMMachine x2,
  PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine x5, CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1; that is
  22 completed UseATM errands; all 8 targets of the whitelist are observed; detail per branch: UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1.
- **Vending machines — harness**: JOB_TARGETS['UseATM'] of the harness = ATMMachine + the 7 vending machines (VENDING_MACHINES); branches: 12
  booleans (8 UseATM_<name> + 4 others); VendingMachine absent.

#### `errands-on-branches-supplies` — level 10, theme 3 Downtown, seed 13572468, 270 s, final build

- **Summary**: rc=0; checks **24/24**; **8 completed errands**; level 10; seed 13572468; 270 s; build `final`.
- **Counters**: `starts=8 uses=8 done=8 aborts=0 idle=8 home=8 return_timeout=0 return_cut=0 skip=3 move=6 lastCount=7`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `GangbangerB#-187892` | `UseATM` | `SlotMachine#-195136` | 37.553 | 2.55 | 38.309 | 0.47 | 40.399 | 40.713 | 41.338 / 0.10 u / pathing 0 | 2.083 |
| 2 | `OfficeDrone#-193116` | `GetDrink` | `Bartender#-179600` | 64.864 | 6.40 | 67.163 | 0.79 | 69.233 | 71.017 | 71.630 / 0.17 u / pathing 0 | 6.249 |
| 3 | `GangbangerB#-199444` | `UseATM` | `SlotMachine#-149426` | 85.647 | 3.28 | 86.692 | 0.47 | 88.776 | 89.039 | 89.612 / 0.29 u / pathing 0 | 2.820 |
| 4 | `GangbangerB#-187892` | `UseATM` | `SlotMachine#-195136` | 145.193 | 2.70 | 146.041 | 0.48 | 148.137 | 148.347 | 148.976 / 0.11 u / pathing 0 | 2.221 |
| 5 | `GangbangerB#-199444` | `UseATM` | `SlotMachine#-149426` | 187.031 | 3.33 | 188.034 | 0.41 | 190.115 | 190.394 | 191.057 / 0.06 u / pathing 0 | 2.922 |
| 6 | `OfficeDrone#-193116` | `GetDrink` | `Bartender#-179600` | 218.100 | 6.48 | 220.467 | 0.88 | 222.543 | 224.313 | 224.940 / 0.13 u / pathing 0 | 6.338 |
| 7 | `GangbangerB#-187892` | `UseATM` | `SlotMachine#-195136` | 244.967 | 2.69 | 245.902 | 0.48 | 247.979 | 248.194 | 248.816 / 0.12 u / pathing 0 | 2.214 |
| 8 | `GangbangerB#-199444` | `GetSupplies` | `Shopkeeper#-164366` | 278.358 | 2.63 | 279.247 | 0.66 | 281.330 | 281.540 | 282.265 / 0.16 u / pathing 0 | 2.181 |

- **Gaps**: 27.311 s / 20.783 s / 59.546 s / 41.838 s / 31.069 s / 26.867 s / 33.391 s.
- **Cooldown per civilian**: `GangbangerB#-187892` 107.640 / 99.774 s; `OfficeDrone#-193116` 153.236 s; `GangbangerB#-199444` 101.384 /
  91.327 s.
- **useChecks**: 8/8 useD <= 1.45 (0.41-0.88); 8/8 moved >= 0.20 (2.083-6.338); 8/8 done > use + 1.5 s.
- **Observed branches**: `UseATM_SlotMachine`, `GetDrink_Bartender`, `GetSupplies_Shopkeeper`.
- **Skips**:
  - `skip t=32,044, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52`
  - `skip t=144,192, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52`
  - `skip t=271,850, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52`
- **Captures**: 12 files, 12 md5: 12 unique.
- **Log**: `proof/errands-on-branches-supplies.game.log` sha256 `a8b1a33d39b683820ea5af66a1c9dc891de1dd729d6fe3e787fa30c4c8263a89`; session
  JSON and `.out` identical (verified).

#### Focus `GetSupplies` on `Shopkeeper` — session `errands-on-branches-supplies`

- **Observed errand**: `GangbangerB#-199444 GetSupplies -> Shopkeeper#-164366` — start 278.358 s (d 2.63 u); use 279.247 s (d 0.66 u);
  done 281.330 s; idle 281.540 s (dHome 2.25 u); home 282.265 s (dHome 0.16 u, pathing 0); moved 2.181 u.
- **Summary**: `GetSupplies_Shopkeeper=true`; checks 24/24; rc=0; player alive, `.ssvsave` intact and without a `sor.ai` key, 0 Exception; 12
  captures; log `proof/errands-on-branches-supplies.game.log` sha256 `a8b1a33d39b683820ea5af66a1c9dc891de1dd729d6fe3e787fa30c4c8263a89`.

#### `errands-on-branches-drink` — level 10, theme 3 Downtown, seed 123456789, 270 s, final build

- **Summary**: rc=0; checks **24/24**; **7 completed errands**; level 10; seed 123456789; 270 s; build `final`.
- **Counters**: `starts=7 uses=7 done=7 aborts=0 idle=7 home=7 return_timeout=0 return_cut=0 skip=2 move=12 lastCount=6`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-154506` | `UseToilet` | `Toilet#-168938` | 36.237 | 2.69 | 37.352 | 0.44 | 39.368 | 39.706 | 40.530 / 0.07 u / pathing 0 | 2.874 |
| 2 | `OfficeDrone#-188254` | `UseATM` | `CloneMachine#-176480` | 55.061 | 6.67 | 57.318 | 0.54 | 59.414 | 61.257 | 61.851 / 0.28 u / pathing 0 | 7.067 |
| 3 | `GangbangerB#-191804` | `GetDrink` | `Bartender#-176978` | 74.870 | 6.04 | 76.940 | 1.17 | 79.038 | 80.205 | 80.950 / 0.17 u / pathing 0 | 6.023 |
| 4 | `GangbangerB#-191804` | `GetDrink` | `Bartender#-176978` | 163.112 | 6.09 | 165.177 | 1.17 | 167.177 | 168.454 | 169.187 / 0.20 u / pathing 0 | 6.085 |
| 5 | `Hobo#-154506` | `UseToilet` | `Toilet#-188172` | 185.212 | 2.57 | 186.342 | 0.43 | 188.442 | 188.966 | 189.911 / 0.19 u / pathing 0 | 2.186 |
| 6 | `OfficeDrone#-188254` | `UseATM` | `CloneMachine#-176480` | 203.438 | 6.57 | 205.660 | 0.50 | 207.752 | 209.714 | 210.394 / 0.09 u / pathing 0 | 6.937 |
| 7 | `GangbangerB#-191804` | `GetDrink` | `Bartender#-176978` | 256.455 | 6.08 | 258.465 | 1.26 | 260.548 | 261.811 | 262.429 / 0.10 u / pathing 0 | 5.987 |

- **Gaps**: 18.824 s / 19.809 s / 88.242 s / 22.100 s / 18.226 s / 53.017 s.
- **Cooldown per civilian**: `Hobo#-154506` 148.975 s; `OfficeDrone#-188254` 148.377 s; `GangbangerB#-191804` 88.242 / 93.343 s.
- **useChecks**: 7/7 useD <= 1.45 (0.43-1.26); 7/7 moved >= 0.20 (2.186-7.067); 7/7 done > use + 1.5 s.
- **Observed branches**: `UseToilet_Toilet`, `UseATM_CloneMachine`, `GetDrink_Bartender`.
- **Skips**:
  - `skip t=98,491, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84`
  - `skip t=225,916, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84`
- **Captures**: 12 files, 8 md5: 7 unique, 1ba67633… ×5.
- **Log**: `proof/errands-on-branches-drink.game.log` sha256 `3f5f182d815f06160f6cfc13e6b9cee7296e7126db64780603d40028dfaa3fc6`; session
  JSON and `.out` identical (verified).

#### `errands-on-branches-capsule` — level 10, theme 3 Downtown, seed 5008, 270 s, final build

- **Summary**: rc=0; checks **24/24**; **9 completed errands**; level 10; seed 5008; 270 s; build `final`.
- **Counters**: `starts=9 uses=9 done=9 aborts=0 idle=9 home=9 return_timeout=0 return_cut=0 skip=2 move=11 lastCount=8`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `GangbangerB#-204192` | `UseATM` | `CapsuleMachine#-192628` | 30.175 | 4.61 | 31.453 | 0.46 | 33.450 | 34.465 | 35.045 / 0.24 u / pathing 0 | 4.403 |
| 2 | `Doctor#-160204` | `UseATM` | `CapsuleMachine#-192628` | 59.586 | 2.82 | 60.510 | 0.54 | 62.606 | 62.950 | 63.551 / 0.26 u / pathing 0 | 2.585 |
| 3 | `OfficeDrone#-177546` | `UseToilet` | `Toilet#-145626` | 89.594 | 7.12 | 91.766 | 0.40 | 93.854 | 95.605 | 96.173 / 0.26 u / pathing 0 | 6.740 |
| 4 | `Hobo#-214828` | `UseATM` | `CapsuleMachine#-192628` | 117.200 | 7.13 | 119.217 | 0.49 | 121.307 | 122.578 | 123.187 / 0.15 u / pathing 0 | 6.653 |
| 5 | `GangbangerB#-204192` | `UseATM` | `CapsuleMachine#-192628` | 150.731 | 4.76 | 152.193 | 0.44 | 154.280 | 155.044 | 155.641 / 0.19 u / pathing 0 | 4.441 |
| 6 | `OfficeDrone#-177546` | `UseToilet` | `Toilet#-145626` | 173.171 | 7.22 | 175.284 | 0.41 | 177.366 | 179.106 | 179.664 / 0.30 u / pathing 0 | 6.847 |
| 7 | `Doctor#-160204` | `UseATM` | `CapsuleMachine#-192628` | 198.190 | 2.87 | 199.057 | 0.58 | 201.149 | 201.434 | 202.092 / 0.15 u / pathing 0 | 2.567 |
| 8 | `Hobo#-214828` | `UseATM` | `CapsuleMachine#-192628` | 232.638 | 7.21 | 234.721 | 0.50 | 236.808 | 238.080 | 238.693 / 0.15 u / pathing 0 | 6.771 |
| 9 | `GangbangerB#-204192` | `UseATM` | `CapsuleMachine#-192628` | 258.220 | 4.77 | 259.583 | 0.45 | 261.666 | 262.436 | 263.025 / 0.22 u / pathing 0 | 4.484 |

- **Gaps**: 29.411 s / 30.008 s / 27.606 s / 33.531 s / 22.440 s / 25.019 s / 34.448 s / 25.582 s.
- **Cooldown per civilian**: `GangbangerB#-204192` 120.556 / 107.489 s; `Doctor#-160204` 138.604 s; `OfficeDrone#-177546` 83.577 s;
  `Hobo#-214828` 115.438 s.
- **useChecks**: 9/9 useD <= 1.45 (0.40-0.58); 9/9 moved >= 0.20 (2.567-6.847); 9/9 done > use + 1.5 s.
- **Observed branches**: `UseToilet_Toilet`, `UseATM_CapsuleMachine`.
- **Skips**:
  - `skip t=117,200, agent=GangbangerB#-187262 reason=no_target bestJob=UseToilet bestDist=10,09`
  - `skip t=252,209, agent=UpperCruster#-224310 reason=no_target bestJob=UseATM bestDist=11,98`
- **Captures**: 12 files, 12 md5: 12 unique.
- **Log**: `proof/errands-on-branches-capsule.game.log` sha256 `578832bd07a5a5a61fada1c026f7a212df18b869b47bd5d00aa293c9b512e94c`; session
  JSON and `.out` identical (verified).

#### `errands-on-branches-loadout` — level 10, theme 3 Downtown, seed 5048, 70 s, final build

- **Summary**: rc=0; checks **24/24**; **1 completed errand**; level 10; seed 5048; 70 s; build `final`.
- **Counters**: `starts=1 uses=1 done=1 aborts=0 idle=1 home=1 return_timeout=0 return_cut=0 skip=0 move=4 lastCount=0`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Doctor#-192668` | `UseATM` | `LoadoutMachine#-350334` | 42.347 | 2.84 | 47.022 | 0.50 | 49.044 | 53.194 | 53.788 / 0.16 u / pathing 0 | 3.237 |

- **Gaps**: none (single errand).
- **useChecks**: 1/1 useD <= 1.45 (0.50-0.50); 1/1 moved >= 0.20 (3.237-3.237); 1/1 done > use + 1.5 s.
- **Observed branches**: `UseATM_LoadoutMachine`.
- **Skips**: none.
- **Captures**: 4 files, 2 md5: 1 unique, 1823bde6… ×3.
- **Log**: `proof/errands-on-branches-loadout.game.log` sha256 `9c3b593cd0615f54603a6cebd8294e6cdbfb35a05a44e07adeface5ba15a8165`; session
  JSON and `.out` identical (verified).

#### `errands-on-branches-augmentation` — level 10, theme 3 Downtown, seed 5031, 70 s, final build

- **Summary**: rc=0; checks **24/24**; **1 completed errand**; level 10; seed 5031; 70 s; build `final`.
- **Counters**: `starts=1 uses=1 done=1 aborts=0 idle=1 home=1 return_timeout=0 return_cut=0 skip=0 move=6 lastCount=0`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-170366` | `UseATM` | `AugmentationBooth#-324278` | 46.340 | 3.86 | 52.883 | 0.36 | 54.960 | 57.412 | 61.629 / 0.23 u / pathing 0 | 3.813 |

- **Gaps**: none (single errand).
- **useChecks**: 1/1 useD <= 1.45 (0.36-0.36); 1/1 moved >= 0.20 (3.813-3.813); 1/1 done > use + 1.5 s.
- **Observed branches**: `UseATM_AugmentationBooth`.
- **Skips**: none.
- **Captures**: 4 files, 4 md5: 4 unique.
- **Log**: `proof/errands-on-branches-augmentation.game.log` sha256 `799500a6b1bc2cb5dd8194b073decc053d03e795d006b8fecc892f961f51fb02`;
  session JSON and `.out` identical (verified).

#### `errands-on-branches-shopkeeper` — level 10, theme 3 Downtown, seed 13572474, 100 s, final build

- **Summary**: rc=0; checks **24/24**; **3 completed errands**; level 10; seed 13572474; 100 s; build `final`.
- **Counters**: `starts=3 uses=3 done=3 aborts=0 idle=3 home=3 return_timeout=0 return_cut=0 skip=1 move=5 lastCount=2`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `GangbangerB#-168384` | `UseToilet` | `Toilet#-161908` | 30.524 | 6.27 | 32.594 | 0.46 | 34.678 | 35.932 | 36.575 / 0.21 u / pathing 0 | 5.916 |
| 2 | `GangbangerB#-179240` | `UseATM` | `PawnShopMachine#-207310` | 61.107 | 3.13 | 62.139 | 0.61 | 64.227 | 64.473 | 65.065 / 0.29 u / pathing 0 | 2.764 |
| 3 | `Scientist#-190444` | `GetDrink` | `Bartender#-186976` | 89.099 | 5.16 | 91.506 | 0.85 | 93.584 | 95.422 | 96.093 / 0.13 u / pathing 0 | 5.591 |

- **Gaps**: 30.583 s / 27.992 s.
- **useChecks**: 3/3 useD <= 1.45 (0.46-0.85); 3/3 moved >= 0.20 (2.764-5.916); 3/3 done > use + 1.5 s.
- **Observed branches**: `UseToilet_Toilet`, `UseATM_PawnShopMachine`, `GetDrink_Bartender`.
- **Skips**:
  - `skip t=61,107, agent=Scientist#-151024 reason=no_target bestJob=GetDrink bestDist=17,92`
- **Captures**: 12 files, 6 md5: 4 unique, f93b15a9… ×6, 735c8378… ×2.
- **Log**: `proof/errands-on-branches-shopkeeper.game.log` sha256 `8a98a414d8f9340de949e661d97abb0cd1432d5659d5aedacfd1c471450494d7`; session
  JSON and `.out` identical (verified).

### Visual proof `errands-on-follow` — camera follows the Hobo civilian (cam profile, level 10)

visual proof: the camera follows the first civilian (Hobo); errands: Hobo#-154512 UseToilet -> Toilet#-169348; OfficeDrone#-188260
UseToilet -> Toilet#-188178; GangbangerB#-192352 UseATM -> AmmoDispenser#-189840; Hobo#-154512 UseToilet -> Toilet#-188178

- **Command**: `SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session run --mode on
  --level 10 --seed 123456789 --wait 170 --name errands-on-follow --build cam --cam-agent Hobo --cam-home 15.36,26.88 --kinds
  start,move,use,done,idle,home --max-shots 40 --pre-shot 8`.
- **Session build**: cam 132 patches + OfflineCam.cs (linux-build-cam, DLL
  9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc, 2026-12-28, profile not shipped); prefs classic=0 errands=1.
- **Cam profile**: source `scripts/offline_rebuild/cam/OfflineCam.cs` sha256
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd` (unchanged since the previous pass: sha256
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`); current cam DLL `9261fbc3…`.

#### Summary of `errands-on-follow`

- **Summary**: rc=0; checks **28/28**; **4 completed errands**; level 10; seed 123456789; 170 s; build `cam`.
- **Counters**: `starts=4 uses=4 done=4 aborts=0 idle=4 home=4 return_timeout=0 return_cut=0 skip=1 move=4 lastCount=3`.

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-154512` | `UseToilet` | `Toilet#-169348` | 36.347 | 2.69 | 37.488 | 0.51 | 39.572 | 39.802 | 40.670 / 0.04 u / pathing 0 | 2.631 |
| 2 | `OfficeDrone#-188260` | `UseToilet` | `Toilet#-188178` | 66.229 | 2.69 | 67.317 | 0.44 | 69.359 | 69.701 | 70.458 / 0.25 u / pathing 0 | 2.895 |
| 3 | `GangbangerB#-192352` | `UseATM` | `AmmoDispenser#-189840` | 98.021 | 5.04 | 99.440 | 0.59 | 101.464 | 102.441 | 103.097 / 0.02 u / pathing 0 | 4.625 |
| 4 | `Hobo#-154512` | `UseToilet` | `Toilet#-188178` | 148.695 | 2.57 | 149.820 | 0.41 | 151.880 | 151.988 | 152.962 / 0.24 u / pathing 0 | 2.193 |

- **Gaps**: 29.882 s / 31.792 s / 50.674 s.
- **Cooldown per civilian**: `Hobo#-154512` 112.348 s.
- **useChecks**: 4/4 useD <= 1.45 (0.41-0.59); 4/4 moved >= 0.20 (2.193-4.625); 4/4 done > use + 1.5 s.
- **Observed branches**: `UseToilet_Toilet`, `UseATM_AmmoDispenser`.
- **Skips**:
  - `skip t=121,133, agent=Hobo#-211996 reason=no_target bestJob=UseToilet bestDist=0,84`
- **Captures**: 25 files, 20 md5: 19 unique, 6d7e03fa… ×6.
- **note**: copies proof/errands-on-follow.* (JSON, game.log, gamescope.log, out) and 25 captures errands-on-follow-01-... to 25-...; 20 distinct md5
  : 6d7e03fa... x6 19 unique; session JSON log field = /tmp/errands17/proof/errands-on-follow.game.log (sandbox removed
  after copy; follow succeeded on the first try)
- **Log**: `proof/errands-on-follow.game.log` sha256 `a30bfe48aeb605ed407992facf03120e4bca14b0fb32b9b677bcd99fcfefcd92`; session JSON
  and `.out` identical (verified).


| Capture range | Description |
|---|---|
| `01-post` | before: followed civilian at its post, 8 s after loading |
| `02-start..07-home` | Hobo#-154512 errand: UseToilet on Toilet#-169348 (start d 2.69); captures start..home; home: return to post (dHome 0.04, pathing 0) |
| `08-start..13-home` | OfficeDrone#-188260 errand: UseToilet on Toilet#-188178 (start d 2.69); captures start..home; home: return to post (dHome 0.25, pathing 0) |
| `14-start..19-home` | GangbangerB#-192352 errand: UseATM on AmmoDispenser#-189840 (start d 5.04); captures start..home; home: return to post (dHome 0.02, pathing 0) |
| `20-start..25-home` | Hobo#-154512 errand: UseToilet on Toilet#-188178 (start d 2.57); captures start..home; home: return to post (dHome 0.24, pathing 0) |

- **Captures**: 25 files `proof/errands-on-follow-01-post.png` to `proof/errands-on-follow-25-home.png`; 25 files, 20 md5: 19
  unique, 6d7e03fa… ×6.
- **Cam mechanism**: [RuntimeInitializeOnLoadMethod(AfterSceneLoad)]: if SOR_CAM_AGENT is non-empty, GameObject + component; LateUpdate:
  gc.cameraScript.containerTr.position = (civil.x, civil.y, cameraZPos); civil = agent of gc.agentList with agentName == SOR_CAM_AGENT, non-
  player, not dead, at <= 1.5 u from SOR_CAM_HOME (if provided); no game write, no allocation per frame, all under try/catch (1 error
  log); inactive without SOR_CAM_AGENT.
- **Camera facts**: render camera = child of containerTr (Cinematics.cs l.670); InFastAIBounds reads the player position
  (BrainUpdate.cs l.1201): the followed civilian stays in slow AI as in normal runs; no player movement.
- **Expected cam logs**: `[OfflineCam] boot agent=Hobo home=15.36,26.88`; `[OfflineCam] follow agent=Hobo#-154512 pos=15.36,26.88`.

### In-game proof of the `!on` branch — `errands-off-on-return` (28 Dec 2026)

proof of the !on branch: switching sor.ai.errands during an active return; CancelForDisabled() abandons the errand and releases the return
without touching agentActive; GoalIdle completes the path on its own

```bash
SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session run --mode on --level 10 --seed 5048 --wait 70 --name errands-off-on-return --build cam --cam-agent Doctor --cam-home 68.48,76.8 --cut-on-return
```

- **Build**: cam 132 patches + OfflineCam.cs SOR_CAM_STATE probe (linux-build-cam, DLL
  9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc, profile not shipped); final 132 patches DLL 2a75337b… and measurement DLL
  bac06eac… redone in the same pass; boot prefs classic=0 errands=1.
- **Summary**: rc=0; checks **36/36**; cam profile with `SOR_CAM_STATE=1` probe (not shipped); followed civilian `Doctor#-192020`;
  `[OfflineOptions] sor.ai.errands=0` (occurrence: 1); prefs after the cut: `sor.ai.classic=0`, `sor.ai.errands=0`.
- **Log**: `proof/errands-off-on-return.game.log` sha256 `9cb5740af72a90dfca59b6dad7039f1fe3e36d4b98c8ef724d5ba23caeb95c32`; `.out` sha256
  `ea800dc1cb3db437658a3e635e49abdee443db9a48950fd729e2ad5ca1dd9594`; `.gamescope.log` sha256
  `f871aecd18a35d345efa8aec13b12eafc862bb9b4acb21b4fbfaceca408305ba`.
- **rc**: 0 (`outHasRcLine=true`: the `.out` carries the `rc=0` line and its JSON is identical to that of the session); all 36/36 checks of the
  session JSON are true.

| Step | t (s) | goal | pathing | agentActive | brain | errands | dHome (u) | pos |
|---|---:|---|---:|---:|---:|---:|---:|---|
| `done` | 48.882 | — | — | — | — | — | — | — |
| State before toggle | 49.006 | `DoJob` | 0 | 1 | 1 | 1 | 3.29 | 68.22,73.52 |
| F1 row 5 click Yes → No | — | — | — | — | — | 1 → 0 | — | line `[OfflineOptions] sor.ai.errands=0` |
| First state after toggle | 49.207 | `DoJob` | 0 | 1 | 1 | 0 | 3.29 | 68.22,73.52 |
| `GoalIdle` walks | 49.408 | `Idle` | 1 | 0 | 1 | 0 | 3.29 | 68.10,73.54 |
| `GoalIdle` terminal | 54.032 | `Idle` | 0 | 0 | 0 | 0 | 0.08 | 68.55,76.79 |
| Last state | 82.816 | `Idle` | 0 | 0 | 0 | 0 | 0.08 | 68.55,76.79 |

| # | Civilian | Errand | Target | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | moved (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Doctor#-192020` | `UseATM` | `LoadoutMachine#-350340` | 42.213 | 2.84 | 46.835 | 0.50 | 48.882 | — | — (GoalIdle) | 3.245 |

- **Trace**: 7 `[OfflineErrands]` lines before the cut (1 `done`, 4 `move`, 1 `start`, 1 `use`); **0 line after the cut**; kinds
  after: `[]`; `idle` before toggle=False, `home`=False, `return_timeout`=False, `return_cut`=False.
- **`GoalIdle` return**: walks as early as t=49.408 (`pathing=1`, `brain=1`, `agentActive=0`, dHome 3.29 u); terminal t=54.032 (dHome 0.08 u,
  `goal=Idle`, `pathing=0`, `agentActive=0`, `brain=0`); stable **28.78 s** (168 states after toggle) until t=82.816.
- **Episode**: `UseATM` on `LoadoutMachine#-350340` — start 42.213 d 2.84 u; use 46.835 d 0.50 u; done 48.882 d 0.51 u; dDrop 2.34 u;
  moved 3.245 u; civilian `Doctor#-192020`.
- **`offcut` checks (all true, included in the 36/36)**: `offcut_toggle_logged`, `offcut_pref_off`, `offcut_after_done`,
  `offcut_during_active_return`, `offcut_no_trace_after`, `offcut_goal_idle_walks`, `offcut_goal_idle_pathing_0_agent_inactive`,
  `offcut_stable_at_home`, `offcut_agent_alive`.

| Capture | Type | Bytes | SHA256 | MD5 |
|---|---|---:|---|---|
| `proof/errands-off-on-return-01-ia-on.png` | `ia-on` | 904 681 | `6fec4138bb3faa5ca12321aca9e9d56785cb4910f3313eb3caf78a1f6e1da4f5` | `43c757db08a5ee4d33fa570204c9f77b` |
| `proof/errands-off-on-return-02-ia-off.png` | `ia-off` | 816 942 | `7f6fa902e3cde940f5eb1e82552ddf8e868843e8c3f10863a1111440e6b8dcb0` | `be849ae08f5a0b3714b9802b27d4ed1e` |
| `proof/errands-off-on-return-03-return.png` | `return` | 797 094 | `49dd0958bc5395a960e24cd55ce9bbbe53129e72f9f4233a422ca31a7593bb56` | `003f2934352ddebb180abd2b952f7bb0` |
| `proof/errands-off-on-return-04-home.png` | `home` | 880 261 | `ef77dae6883f36abf73b82b9c99cd0664cf7a25d869e054cf1fe11a04db8fcbc` | `4994d9b07515b6b9feaf9d6b33e0d68e` |

- **Discarded try**: previous pass (before OfflineErrands extraction) — !on branch proof (28 Dec 2026, same seed 5048): first
  try 33/36 checks, rc=2 — the offcut_goal_idle_walks check required agentActive=1 while walking GoalIdle, while vanilla
  BrainUpdate sets it to 0 with goal Idle; check fixed (goal=Idle && pathing=1 && brain=1) and session replayed identically.
- **Note**: copies proof/errands-off-on-return.* (JSON, game.log, gamescope.log, out) and 4 captures; session errands-off-on-return of 28
  Dec 2026 (cam build, OfflineCam.cs sha256 f0940042...); Doctor#-192020 UseATM -> LoadoutMachine#-350340: done at t=48.882 (active return,
  dHome 3.29 u, agentActive=1, brain=1, errands=1); F1 row 5 toggle at t=49.207 (sor.ai.errands=0); 0 [OfflineErrands] line after the
  toggle (7 lines before: start/move/use/done); first state after: goal=DoJob pathing=0 agentActive=1 brain=1 errands=0; GoalIdle
  walks then completes: dHome 0.08 u at t=54.032, pathing=0, agentActive=0, brain=0; state stable 28.78 s (168 states after toggle, prefs
  sor.ai.errands=0); 36/36 checks, rc=0

## PerfProbe and regression

### PerfProbe — measurement build, 15 s per mode

| Metric | OFF (`probe7-errands-off`) | ON (`probe7-errands-on`) |
|---|---:|---:|
| Average FPS | 586.798 | 556.937 |
| 1% low FPS | 243.495 | 239.496 |
| Frames | 8804 | 8355 |
| avg ms/frame | 1.693 | 1.784 |
| ms/frame p50 | 1.587 | 1.666 |
| ms/frame p95 | 2.468 | 2.685 |
| ms/frame p99 | 3.182 | 3.497 |
| ms/frame worst | 16.156 | 6.53 |
| GC alloc/frame (bytes) | 23.855 | 23.484 |
| Frames with GC alloc | 331 | 324 |
| Max GC alloc/frame (bytes) | 41104 | 32640 |
| GC pauses | 0 | 0 |
| Scene stable | true | true |
| Exceptions | 0 | 0 |
| [OfflineErrands] lines | 0 | 0 |
| Realtime ready `readyRealtime` (s) | 12.404 | 12.346 |
| Title → ready `titleExitToReadyMs` (ms) | 2696.701 | 2672.260 |
| Player HP `playerHP` (start/end) | [74, 74] | [74, 74] |
| Level `level` (start/end) | [7, 7] | [7, 7] |
| GC collections (gen0/gen1/gen2) | 0/0/0 | 0/0/0 |
| Load start → end (avg 1/5/15 min) | [13.61, 11.84, 10.73] → [12.69, 11.79, 10.75] | [12.69, 11.79, 10.75] → [11.02, 11.45, 10.67] |
| Log sha256 | `2809dacf07e7c9b7927f7dd6a51e372a175a8b6d17c306a05ea0230c511997f8` | `db9f71aedb85faebb5ad05d2dd24ca3c6937a09df854cb6aa55f2c293030f50b` |

- **ON/OFF delta**: **-5.09 %** (586.798 → 556.937 FPS); 0 GC and 0 pause in both modes.
- **PerfProbe note**: single 15 s try per mode, measurement build; ON/OFF delta -5.09 % (586.798 -> 556.937 FPS); 0 GC and 0 pause in
  both modes; loadAtStart OFF [13.61, 11.84, 10.73] / ON [12.69, 11.79, 10.75], loadAtEnd OFF [12.69, 11.79, 10.75] / ON [11.02, 11.45,
  10.67] (averages 1, 5, 15 min); indicative numbers.

### Regression steps 5 and 6 — final build 132 patches

| Group | Session | Checks | rc | Log sha256 |
|---|---|---:|---:|---|
| step6 | `ui` | 13/13 | 0 | `9516ee9338ec1687444c46f49f7b15afed9db5fc09cec775aa97ed344bf98c81` |
| step6 | `legacy` | 4/4 | 0 | `4cfdd0fb7b0f32264cec4b9b62672bb3f4dc278172b4e0001c94682b3a06a2b7` |
| step6 | `greet-on` | 12/12 | 0 | `d2246a29c34444fe757b3503143d41c74ac670ffba80d60e4e344932e66c54e0` |
| step6 | `greet-off` | 5/5 | 0 | `ede4302e4db624eefe501dd921587ffe312303d4ecf0075b7a80716005118b0e` |
| step6 | `ambiance-on` | 12/12 | 0 | `34012c0a8472654dddf38489ce5c4ba5a28af89284b467e694e126c53b50c408` |
| step6 | `ambiance-off` | 5/5 | 0 | `291b216fa6af94ee178edfe74ea4f66be201f75643d8140ce296f4bb4ee2262a` |
| step5 | `corridor-on` | 8/8 | 0 | `e583c97059e7debcf9c0729f6534078a06643f2e3df16f110b9d79402af9ae93` |
| step5 | `corridor-off` | 8/8 | 0 | `22bd2998bb786bb5ce2c93781e115ff0de5022ac85d3d38a1d153749afda8fd7` |

- **Build**: final 132 patches (same DLL 2a75337b… as errands-on/off/branches); exceptions: 0.
- **Note**: regressions replayed on 28 Dec 2026 sequentially on the final 132 patches build (OfflineErrands included): step6
  ui/legacy/greet/ambiance and step5 corridor; 0 exception; player state: ui=n/a, legacy=n/a, greet-on=alive, greet-off=alive,
  ambiance-on=alive, ambiance-off=alive, corridor-on=killed, corridor-off=killed; the ui and legacy sessions carry no player field;
  proofs proof/regression/*.

## Coverage and counters

| Branch | Completed errands |
|---|---:|
| `UseToilet` | 8 |
| `GetDrink` | 6 |
| `GetSupplies` | 1 |
| `GetDrugs` | 2 |
| `UseATM_ATMMachine` | 2 |
| `UseATM_PawnShopMachine` | 1 |
| `UseATM_AmmoDispenser` | 2 |
| `UseATM_CloneMachine` | 2 |
| `UseATM_SlotMachine` | 5 |
| `UseATM_CapsuleMachine` | 7 |
| `UseATM_LoadoutMachine` | 2 |
| `UseATM_AugmentationBooth` | 1 |
| **Total** | **39** (of which 38 with a `home` trace) |

- **Coverage detail**: in-game errand coverage (completed errands): UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2,
  UseATM_ATMMachine 2, UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine
  7, UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1 = 34 errands; plus errands-on-follow (cam profile): UseToilet x3,
  UseATM_AmmoDispenser x1 = 4 errands; total 38 errands (of which 38 with a home trace); plus errands-off-on-return (!on proof) = 39 completed
  errands, of which 38 with a home trace. Jobs exercised in game this pass: GetDrink, GetDrugs, GetSupplies, UseATM, UseToilet; the
  GetSupplies_Shopkeeper branch is exercised in game (GangbangerB#-199444 -> Shopkeeper#-164366); all 8 vending machines/UseATM targets of the
  whitelist are observed in game in the ON sessions (ATMMachine x2, PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine
  x5, CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1); total 22 completed UseATM errands; reach helpers exercised:
  ai_errands_reach_object (UseToilet, UseATM) and ai_errands_reach_vendor (GetDrink, GetSupplies, GetDrugs); ai_errands_finish exercised.

| Session | Level | Build | Checks | Errands | `home` returns | Captures | Log sha256 |
|---|---:|---|---:|---:|---:|---:|---|
| `errands-on` | 2 | final | 24/24 | 5 | 5 | 12 | `e5ce11967e36cfcd55fd2b8c9821e65ef1f42b0fea9f6fc93dde8c39a3a16206` |
| `errands-off` | 2 | final | 8/8 | 0 | 0 | 0 | `2a5ff3d9b28519c1c944920846c20512749e98f1d1d0ffcd0e95bce5cf0731ef` |
| `errands-on-branches-supplies` | 10 | final | 24/24 | 8 | 8 | 12 | `a8b1a33d39b683820ea5af66a1c9dc891de1dd729d6fe3e787fa30c4c8263a89` |
| `errands-on-branches-drink` | 10 | final | 24/24 | 7 | 7 | 12 | `3f5f182d815f06160f6cfc13e6b9cee7296e7126db64780603d40028dfaa3fc6` |
| `errands-on-branches-capsule` | 10 | final | 24/24 | 9 | 9 | 12 | `578832bd07a5a5a61fada1c026f7a212df18b869b47bd5d00aa293c9b512e94c` |
| `errands-on-branches-loadout` | 10 | final | 24/24 | 1 | 1 | 4 | `9c3b593cd0615f54603a6cebd8294e6cdbfb35a05a44e07adeface5ba15a8165` |
| `errands-on-branches-augmentation` | 10 | final | 24/24 | 1 | 1 | 4 | `799500a6b1bc2cb5dd8194b073decc053d03e795d006b8fecc892f961f51fb02` |
| `errands-on-branches-shopkeeper` | 10 | final | 24/24 | 3 | 3 | 12 | `8a98a414d8f9340de949e661d97abb0cd1432d5659d5aedacfd1c471450494d7` |
| `errands-on-follow` | 10 | cam | 28/28 | 4 | 4 | 25 | `a30bfe48aeb605ed407992facf03120e4bca14b0fb32b9b677bcd99fcfefcd92` |
| `errands-off-on-return` | 10 | cam | 36/36 | 1 | 0 | 4 | `9cb5740af72a90dfca59b6dad7039f1fe3e36d4b98c8ef724d5ba23caeb95c32` |

- **Totals**: 10 errands sessions (240/240 checks), 8 regression sessions (67/67 checks), 97 session captures + 21 regression captures =
  118 PNG; 0 `return_timeout`, 0 `return_cut`, 0 `abort`.

## Harness and generator

- **Harness**: `reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py` sha256 `29176e5ee16caddd34884c0d33306ea7353881117a21a9e8797c8fcbab1efe7a`.
- **level**: 2
- **savePatch**: triple curLevel 6->1 (offset 6527)
- **minStartDistance**: 2.5
- **returnCheck**: returned_home_before_sleep: home after idle, dHome <= 0.75, pathing == 0, without return_timeout; OR valid return_cut
  (returnCutT non-zero and reason in RETURN_CUT_REASONS) without return_timeout
- **options**: --session run|probe --mode on|off --name --level --seed --theme [--build final|cam --cam-agent --cam-home --kinds
  --max-shots --pre-shot] [--cut-on-return]
- **branchesKey**: branches
- **levelBranch**: level 10 (triple curLevel 6->9, offset 6527), theme 3 Downtown forced by LoadLevel.SetLevelTheme, seeds 13572468,
  13572474, 123456789, 5008, 5048 and 5031 (randomSeedNum, offset 5875 = S-1)
- **themeNote**: --theme T = SaveGameData.levelTheme (offset 6540); on levels 1/4/7/10/13 the range theme is forced and an equal theme
  passes to the next one (LoadLevel.cs l.2249-2257); not used in the retained proofs (level 10 -> theme 3 Downtown by the code)
- **camBuild**: --build cam -> runtime/unity-project/linux-build-cam (cam profile); SOR_CAM_AGENT / SOR_CAM_HOME variables; post capture
  after --pre-shot S (kind post); --kinds capture types (default start,use,done,idle), --max-shots cap (default 12)
- **camChecks**: cam_boot ([OfflineCam] boot), cam_follow ([OfflineCam] follow), cam_errors_0 (no [OfflineCam] error line),
  screenshot_post (post capture present); screenshots_start_use_done only requires the types listed in kinds
- **camOptionNote**: the visual proof uses --wait 170 (instead of 150) and --kinds start,move,use,done,idle,home --max-shots 40
  --pre-shot 8; 25 captures in this pass (4 completed errands)
- **branchesKeys**: 12 booleans: UseToilet_Toilet, UseATM_ATMMachine, UseATM_PawnShopMachine, UseATM_AmmoDispenser, UseATM_CloneMachine,
  UseATM_SlotMachine, UseATM_CapsuleMachine, UseATM_LoadoutMachine, UseATM_AugmentationBooth, GetDrink_Bartender, GetSupplies_Shopkeeper,
  GetDrugs_DrugDealer
- **useAtmTargets**: JOB_TARGETS[UseATM] = ATMMachine + VENDING_MACHINES (PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth); VendingMachine removed
- **returnCutReasons**: ["state", "combat", "quest", "job"]
- **returnCutCheck**: counts.returnCuts, res.returnCuts (agent, t, reason, job, dHome, pathing), episodes/homeReturns.returnCutT and
  returnCutReason; returned_to_idle accepts a valid return_cut instead of idle; returned_home_before_sleep accepts a valid cut
  (without return_timeout) instead of home; synthetic tests of 27 Dec 2026 (analysis only): normal home accepted, cut
  combat/job/state/quest accepted, unknown reason refused, return_timeout refused, cut + return_timeout refused, fields() reads the
  return_cut line
- **offcutCheck**: --cut-on-return (requires --mode on --build cam --cam-agent NAME): F1 -> AI tab -> row 5 "Small civilian errands
  " kept Yes, click as soon as the followed civilian is 'done' (active return), prefs+log check, 70 s continuation; checks offcut_toggle_logged,
  offcut_pref_off, offcut_after_done, offcut_during_active_return, offcut_no_trace_after, offcut_goal_idle_walks,
  offcut_goal_idle_pathing_0_agent_inactive, offcut_stable_at_home, offcut_agent_alive; returned_to_idle and returned_home_before_sleep
  accept a valid offcut instead of idle/home; captures ia-on/ia-off/return/home
- **camStateProbe**: SOR_CAM_STATE=1: [OfflineCam] state t= sinceLoad= agent= pos= home= dHome= goal= pathing= agentActive= brain= job=
  jobCode= errands= inCombat= dead= every 0.2 s (cam profile only, not shipped)
- **offcutNote**: collected in journal order: [OfflineErrands] done before [OfflineOptions] sor.ai.errands=0; state before click
  (agentActive=1, dHome > 0.6 u or pathing != 0), 0 [OfflineErrands] line after the click; [OfflineCam] states after: goal Idle + brain=1 +
  pathing=1 then goal Idle + pathing=0 + agentActive=0 + brain=0 + dHome <= 0.75 u stable >= 2 s; no home/return_timeout/return_cut

- **Generator**: `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`; source `reports/offline-rebuild-proof.json` (key
  `aiErrandsStep7`).
- **Write**: `python3 reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`; **verify**: `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --check`; **manifest**: `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --refresh-manifest`.
- **Outputs**: `reports/offline-rebuild-proof/ai-errands-step7/README.md`; `OPTIM_LOG.md (Step 17 section)`; `reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log`.
- **Generator checks**:
  - proof/ manifest: presence, SHA256, MD5 and size of the 215 hashed files (216 files with sessions.log); sessions.log generated and
    compared by regeneration
  - sources and builds: SHA256/size of OfflineAI.cs, OfflineErrands.cs, patches.json, errands_harness.py, OfflineCam.cs, DLL
    final/measurement/cam, build and launch reports, unity-repairs reports
  - sessions: logs re-analyzed (events, episodes, gaps, skips, counters, checks, captures, .out identical to JSON)
  - !on branch proof: CancelForDisabled, states before/after cut, 0 [OfflineErrands] trace after, GoalIdle return (pathing=0,
    agentActive=0, brain=0), stable dwell
  - probes and regression: values, log hashes, checks; aggregates 39 errands, 38 with home trace, 0 return_timeout, 0 return_cut, 0
    abort
  - documents: existing proof/ references, generation marker, absence of stale mentions (old totals, old harness hash,
    row 5 declared not replayed, unresolved generator debt)
  - prose/facts consistency: the 8 UseATM targets of the whitelist are covered by errands-on + branches + follow + !on proof and cited
    in coverageNote and vendingMachine.observed; errandsOnBranches.scope cites the real jobs and targets of the branch sessions; discarded
    try !on labeled previous pass
  - derived aggregates (generate_proof_aggregates.py): scope, command, coverage, coverageNote, vendingMachine.observed, branch sessions,
    errands-on/follow/!on proof/off summaries, totals, limits prose (limits[0,1,2,3,5,7,8,9,14]), docsGenerator.checks checks
    (manifest and aggregates) and capture md5 recomputed from session JSON; reproduction of the JSON and the 3 documents (README.md,
    OPTIM_LOG.md Step 17, proof/sessions.log) verified by --check; generate_docs.py --check also runs this check

## Limits and discarded tries

- OfflineErrands extraction pass campaign (28 Dec 2026): 10 errands sessions (errands-on 24/24, errands-off 8/8,
  errands-on-branches-supplies 24/24, errands-on-branches-drink 24/24, errands-on-branches-capsule 24/24, errands-on-branches-loadout 24/24,
  errands-on-branches-augmentation 24/24, errands-on-branches-shopkeeper 24/24, errands-on-follow 28/28, errands-off-on-return 36/36), 2
  probes, 8 regressions, 3 builds (final, measurement, cam) and final return; headless sessions launched one at a time (several headless gamescope
  instances in parallel make the boot fail: RuntimeError main menu marker missing, session rejected); proofs of previous passes are
  replaced by those of this pass (same harness, same seeds when they stay stable; one drink try replayed after player killed by
  Melee).
- ON session captures: errands-on: 12 captures, 3 distinct md5: 1 unique (01), a8c19188... x8 (05, 06, 07, 08, 09, 10, 11, 12),
  8ca319ec... x3 (02, 03, 04); supplies: 12 captures, 12 distinct md5: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12);
  drink: 12 captures, 8 distinct md5: 7 unique (01, 03, 04, 06, 07, 10, 11), 1ba67633... x5 (02, 05, 08, 09, 12); capsule: 12
  captures, 12 distinct md5: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12); loadout: 4 captures, 2 distinct md5: 1
  unique (01), 1823bde6... x3 (02, 03, 04); augmentation: 4 captures, 4 distinct md5: 4 unique (01, 02, 03, 04); shopkeeper: 12
  captures, 6 distinct md5: 4 unique (01, 04, 06, 12), f93b15a9... x6 (05, 07, 08, 09, 10, 11), 735c8378... x2 (02, 03); total 68
  captures excluding follow and !on proof; the path proof remains the trace and counters; the visual proof by camera on the civilian is
  errands-on-follow.
- Totals of the final runs of the OfflineErrands extraction pass: 38 completed errands excluding the !on branch proof (errandsOn + branches = 34,
  follow = 4) + 1 errand of the !on proof = 39 completed errands, of which 38 with a home trace; 0 return_timeout, 0 return_cut, 0 abort.
- the 38 completed errands excluding the !on proof (38 errands) returned normally (home trace, pathing 0, dHome <= 0.75 u); helpers
  ai_errands_reach_object / ai_errands_reach_vendor / ai_errands_finish and ReturnCutReason cuts live in OfflineErrands.cs; agents
  not on an errand unchanged by the patches (IsActive false -> vanilla path).
- !on proof in game (errands-off-on-return, 28 Dec 2026): 1 F1 row 5 click Yes -> No at t=49.207 during an active return (dHome 3.29 u,
  agentActive=1, brain=1, errands=1, done t=48.882); CancelForDisabled() in OfflineErrands.cs (errand abandoned disabled, return
  released, ReturnLogged = false, without touching agentActive or tracing); 0 [OfflineErrands] line after the cut; GoalIdle walks
  (pathing=1, brain=1, agentActive=0) then terminal at dHome 0.08 u (pathing=0, agentActive=0, brain=0); state stable 28.78 s (168 states
  after toggle); 36/36 checks, rc=0 (.out with rc=0 line).
- In-game branch coverage (completed errands): UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1 = 34 errands; plus errands-on-follow (cam profile): UseToilet x3,
  UseATM_AmmoDispenser x1 = 4 errands; total 38 errands (of which 38 with home trace); plus errands-off-on-return = 39 completed errands, of which
  38 with home trace. Jobs exercised in game this pass: GetDrink, GetDrugs, GetSupplies, UseATM, UseToilet; the branch
  GetSupplies_Shopkeeper is exercised in game (GangbangerB#-199444 -> Shopkeeper#-164366); the 8 vending machines/UseATM targets of the
  whitelist are observed in game in ON sessions (ATMMachine x2, PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine x5,
  CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1); total 22 completed UseATM errands; reach helpers exercised:
  ai_errands_reach_object (UseToilet, UseATM) and ai_errands_reach_vendor (GetDrink, GetSupplies, GetDrugs); ai_errands_finish exercised.
- UseATM extension: the whitelist is the private array UseAtmObjects of State, checked by ObjectNameAllowed; SlotMachine does not set
  ObjectReal.vendingMachine (vanilla flag used by Quests.cs l.8458) so the flag is not used; GoalBodyguardedDesire /
  GoalDetails.BodyguardedDesireReal (the vanilla desire) does not check the target name: no additional patch, patches.json stays at
  132; vending machines are chosen as the nearest target at 2.5-10 u (same rule as ATMMachine).
- Observed skips (all no_target): errands-on: skip t=151,216, agent=GangbangerB#-198482 reason=no_target bestJob=GetDrugs bestDist=1,28 |
  supplies: skip t=32,044, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52; skip t=144,192, agent=Doctor#-191628
  reason=no_target bestJob=UseToilet bestDist=21,52; skip t=271,850, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52
  | drink: skip t=98,491, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84; skip t=225,916, agent=Hobo#-211710
  reason=no_target bestJob=UseToilet bestDist=0,84 | capsule: skip t=117,200, agent=GangbangerB#-187262 reason=no_target bestJob=UseToilet
  bestDist=10,09; skip t=252,209, agent=UpperCruster#-224310 reason=no_target bestJob=UseATM bestDist=11,98 | shopkeeper: skip t=61,107,
  agent=Scientist#-151024 reason=no_target bestJob=GetDrink bestDist=17,92 | errands-on-follow: skip t=121,133, agent=Hobo#-211996
  reason=no_target bestJob=UseToilet bestDist=0,84 = 10 skips; they confirm the 2.5 u floor and the 10 u ceiling.
- Follow: all observed errands are completed (completedEpisodes = 4, 4 with home trace); captures 01-post to 25-home.
- Branch session captures: supplies: 12 captures, 12 distinct md5: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12)
  ; drink: 12 captures, 8 distinct md5: 7 unique (01, 03, 04, 06, 07, 10, 11), 1ba67633... x5 (02, 05, 08, 09, 12); capsule: 12
  captures, 12 distinct md5: 12 unique (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12); loadout: 4 captures, 2 distinct md5: 1
  unique (01), 1823bde6... x3 (02, 03, 04); augmentation: 4 captures, 4 distinct md5: 4 unique (01, 02, 03, 04); shopkeeper: 12
  captures, 6 distinct md5: 4 unique (01, 04, 06, 12), f93b15a9... x6 (05, 07, 08, 09, 10, 11), 735c8378... x2 (02, 03); the path proof remains
  the trace and counters; the visual proof by camera on the civilian is errands-on-follow.
- Visual proof (errands-on-follow): the render camera follows the civilian (cam profile, OfflineCam.cs, unshipped linux-build-cam build), the
  player stays at the level 10 starting point out of frame; the game is not modified otherwise (patches.json 132); the cam build is
  rebuilt in the OfflineErrands extraction pass (OfflineErrands.cs, DLL 9261fbc3…). 25 captures, 20 distinct md5: 6d7e03fa... x6;
  logs [OfflineCam] boot agent=Hobo home=15.36,26.88 and [OfflineCam] follow agent=Hobo#-154512 pos=15.36,26.88; 0 [OfflineCam] error.
- Cam profile: the proof uses a dedicated build (132 patches + OfflineCam.cs); it does not replace the final/measurement builds; post capture
  = 8 s after loading (kind post, outside kinds); the captures show the Hobo at its post during the other civilians' errands;
  cam build rebuilt and launched (proof/unity-linux-launch-cam.json 2026-12-28T09:40:20Z).
- AI page row 5: exercised in game on 28 Dec 2026 by the !on branch proof (session errands-off-on-return: F1 -> AI tab -> row
  5 "Small civilian errands" Yes -> No during an active return, 1 click; captures errands-off-on-return-01-ia-on.png and
  errands-off-on-return-02-ia-off.png); option, label and mirror unchanged since step 1 (proof s1-toggles: switch to Yes ->
  sor.ai.errands=1); the step 6 ui regression session covers the AI page (rows 7 and 9, reset, classic AI).
- PerfProbe: single 15 s try per mode, on the measurement build; indicative numbers. OFF 586.798 FPS, ON 556.937 FPS, ON/OFF delta -5.09
  %, 0 GC and 0 pause in both modes; loadAtStart OFF [13.61, 11.84, 10.73] / ON [12.69, 11.79, 10.75], loadAtEnd OFF [12.69, 11.79,
  10.75] / ON [11.02, 11.45, 10.67] (averages 1, 5, 15 min). Absolute FPS depend on machine load; only the relative delta is
  indicative.
- Log field of session JSON and .out = original path (/tmp/errands17/proof/... for all sessions of this pass; sandbox
  removed after copy); copies in proof/<name>.game.log (same sha256); branch sessions named errands-on-branches-supplies /
  -drink / -capsule / -loadout / -augmentation / -shopkeeper; followed: errands-on, errands-off, errands-on-follow, errands-off-on-return;
  discarded try of this pass: errands-on-branches-drink seed 123456789 270 s (7 completed errands, player killed by Melee, player_alive and
  ssvsave_intact false, rc=2), replayed; historical discarded tries from previous passes kept in failedAttempts of
  errandsOffOnReturn.
- Review (previous passes, kept): ai_errands_bodyguarded_employer only deviates from vanilla for an agent on an errand;
  ai_errands_reach_object, ai_errands_reach_vendor and ai_errands_finish change nothing for an agent not on an errand; ai_errands_tick
  returns immediately if caller.isPlayer == 0. Errands state simplified (18 fields, object references instead of ids,
  ErrandUpdate(agent), ErrandBeginReturn(agent), unified ErrandAbort). return_cut pass: ErrandReturnCutReason and cut block in
  ErrandReturnTick. TryStart merge pass: single loop (objects, vendors) without allocation. !on branch pass: CancelForDisabled()
  releases the return without touching agentActive. OfflineErrands extraction pass (28 Dec 2026): errands logic moved to OfflineErrands.cs
  (static class, encapsulated private State, API Tick/IsActive/Finished/CancelForDisabled); OfflineAI.cs keeps PrefErrands/Errands/Reload; 5
  errands patches adapted to OfflineErrands; complete_unity_project.py adds OfflineErrands.cs to profile files and .meta;
  identical behavior (unchanged harness, same seeds).
- buildProfiles of reports/offline-rebuild-proof.json not updated since step 5 (stays 125/125), as in steps 5 and 6; builds of
  this step in aiErrandsStep7.builds.
- Unity warning counter: 2842 (final, 28 Dec), 2874 (measurement, 28 Dec), 2842 (cam, 28 Dec); previous cam 2842 (28 Dec, previous
  pass); the counter is not reproducible from one compile to the next (same sources, warnings vary with compilation order).
- rc of errands-off-on-return: the session .out carries the rc=0 line (like the other .out files) and its JSON is identical to
  errands-off-on-return.json; the 36 checks of the session JSON are all true (36/36).

### Discarded tries (detail)

- previous pass — errands-on-branches-capsule seed 5013 (270 s, final build): 8 completed errands including UseATM on CapsuleMachine x3,
  but player killed by a Mafia/Clone firefight around t=118 s (SetupDeath BulletNormal(Clone)) -> checks ssvsave_intact and player_alive
  false, rc=2; replaced by seed 5008.
- previous pass — errands-on-branches-loadout seed 5009 (270 s, final build): UseATM on LoadoutMachine (1 completed errand, 2nd started),
  but player killed by a Mafia/Clone firefight around t=91 s (SetupDeath BulletNormal(Clone)) -> session interrupted after observation (no
  final JSON, checks ssvsave_intact and player_alive false); replaced by seed 5048.
- previous pass — errands-on-branches-loadout seed 5048 (270 s, final build): 2 UseATM LoadoutMachine errands completed but player killed
  around t=135 s (SetupDeath BulletNormal(Clone), autosave on death) -> rc=2; replayed for 110 s (1 LoadoutMachine errand, 4 captures) but
  player killed around t=92 s -> rc=2.
- previous pass — errands-on-branches-augmentation seed 5031 (270 s, final build): 3 completed errands (UseATM AugmentationBooth x2,
  GetDrink) but player killed around t=200 s (SetupDeath BulletShotgun(Clone), autosave on death) -> rc=2; replayed for 160 s (1 Toilet errand,
  player killed around t=63 s, rc=2).
- previous pass — errands-on-branches-augmentation seed 5031 (70 s, final build): 1 Toilet errand, 24/24 checks, rc=0, player alive and
  .ssvsave intact but wrong branch (UseATM AugmentationBooth not observed); discarded.
- !on branch pass (27 Dec 2026) — errands-on-branches-capsule seed 5008 (270 s, final build): 9 completed errands (UseATM on
  CapsuleMachine x7, UseToilet x2), but player killed by Melee (SetupDeath Playerr - Melee) around t=103 s -> 22/24 checks (ssvsave_intact and
  player_alive false), 0 Exception, rc=2; replayed identically (same seed, same duration).
- GetSupplies pass (27 Dec 2026, no rebuild) — discarded tries: seed 13572468 270 s (player killed by Clone, 22/24 checks, rc=2, without
  GetSupplies); seed 13572468 140 s (GetSupplies observed: GangbangerB#-199276 -> Shopkeeper#-163946, start 80.834; player killed by
  Clone, 22/24 checks, rc=2); seed 13572468 105 s x3, seed 13572470 100 s and seed 13572475 100 s x2 (24/24 checks, rc=0 but without
  GetSupplies: CapsuleMachine and GetDrink only or with SlotMachine). All discarded attempts are not kept (sandbox
  /tmp/errands15 removed) and detailed in limits[0].
- discarded try of the extraction pass (28 Dec 2026): errands-on-branches-drink seed 123456789 270 s, 7 completed errands but player killed
  by Melee (checks player_alive and ssvsave_intact false, rc=2), replayed; sandbox removed, kept in the pass history
- previous pass (before OfflineErrands extraction) — !on branch proof (28 Dec 2026, same seed 5048): first try 33/36 checks,
  rc=2 — the offcut_goal_idle_walks check required agentActive=1 while walking GoalIdle, while vanilla BrainUpdate sets it to 0
  with goal Idle; check fixed (goal=Idle && pathing=1 && brain=1) and session replayed identically.

## Audit and modified files

Single audit (freebuff_auditor) of the OfflineErrands extraction pass of 28 Dec 2026: module scripts/offline_rebuild/OfflineErrands.cs
(static class, encapsulated private State, API Tick/IsActive/Finished/CancelForDisabled, CancelForDisabled single !on path without touching
agentActive; proof in game: 0 [OfflineErrands] line after cut, GoalIdle completes), OfflineAI.cs reduced to PrefErrands/Errands/Reload, 5
errands patches to OfflineErrands, complete_unity_project.py with OfflineErrands.cs + .meta; builds final 2a75337b / measurement bac06eac /
cam 9261fbc3, cam launch 09:40:20Z, repairs cam 10 files then return final 9 files verified; proofs recounted independently:
216 files, 215 hashes, 10 sessions 240/240 checks, 39 errands of which 38 with home trace, 0 return_timeout/return_cut/abort, 2 probes 3/3, 8
regressions 67/67 rc=0; generate_docs.py --check rc=0 and idempotent (3 documents regenerated without difference). Initial scores: SPEC 8/10, DESIGN
7/10, CORRECTNESS 6/10, QUALITY 7/10. Factual gaps reported and fixed after audit: UseATM coverage limited to branches in the
prose (now 8/8 targets on errands-on + branches + follow + !on proof), shopkeeper session summary inherited from the previous pass
(now derived from the 6 real sessions), discarded !on try labeled previous pass, seed 13572474 added to levelBranch, wording of the
active path of CancelForDisabled clarified (trace abort only if SOR_AI_TRACE=1), audit placeholder replaced, __pycache__ removed,
semantic checks added to the generator. Suggestion for further internal splitting of State not applied (no behavior change nor
rebuild in this pass).

- scripts/offline_rebuild/OfflineErrands.cs (new: errands module, static class, state encapsulated in State, API Tick(caller,
  enabled), IsActive(agent), Finished(agent), CancelForDisabled())
- scripts/offline_rebuild/OfflineAI.cs (errands logic removed; sha256 8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc;
  keeps PrefErrands, Errands, Reload)
- scripts/offline_rebuild/patches.json (5 errands patches adapted to OfflineErrands, 132 patches; sha256
  735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a)
- scripts/complete_unity_project.py (OfflineErrands.cs added to the offline project files and to the .meta list; final/measurement/cam profiles)
- reports/unity-linux-build.json, reports/unity-linux-build-measure.json, reports/unity-linux-build-cam.json,
  reports/unity-linux-launch-cam.json, reports/unity-repairs-cam.json, reports/unity-repairs.json (reports of the 28 Dec 2026 pass)
- reports/offline-rebuild-proof.json: aiErrandsStep7 key updated (sourceSha256 with OfflineErrands.cs,
  builds/launch/repairs/completeUnityProject of the pass, 10 sessions, 2 probes, 8 regressions, limits, docsGenerator)
- reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py (adapted to OfflineErrands.cs, the new builds and the pass counters
  ; dynamic verification of totals and captures; check of derived aggregates via generate_proof_aggregates.py)
- reports/offline-rebuild-proof/ai-errands-step7/generate_proof_aggregates.py (new: derives the proof aggregates and tables from
  the session JSON — summaries, scope, command, coverage, coverageNote, vendingMachine.observed, sessions, limits, totals, md5, manifest
  ; --check verifies the JSON and the 3 documents; --write updates the derived fields, regenerates the documents and restores the JSON if
  generate_docs fails; --tables prints the Markdown tables)
- reports/offline-rebuild-proof/ai-errands-step7/proof/ (10 errands sessions, 2 probes, 8 regressions, build and launch reports,
  complete logs; sessions.log regenerated)
- reports/offline-rebuild-proof/ai-errands-step7/README.md (regenerated by generate_docs.py)
- OPTIM_LOG.md (Step 17 section regenerated by generate_docs.py; earlier sections preserved)
- reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log (regenerated by generate_docs.py)

## Manifest, proofs and verification

- **Proof folder**: `reports/offline-rebuild-proof/ai-errands-step7/proof/` — **216 files** (163 at the root + 53 in
  `regression/`); 62 134 568 bytes for the 215 hashed files (excluding the generated `sessions.log`).
- **Manifest**: `sha256 + md5 + bytes` for **215 files**; `sessions.log` is the only generated file not hashed. sessions.log is
  rebuilt by generate_docs.py; it is not hashed in the manifest (self-reference) and its content is verified by regeneration
  (--check).
- **Breakdown by extension**: `.json` 28, `.log` 50, `.out` 20, `.png` 118.
- **Main proof files**: `proof/errands-on.json`, `proof/errands-off.json`, `proof/errands-on-branches-shopkeeper.json`,
  `proof/errands-on-follow.json`, `proof/errands-off-on-return.json`, `proof/regression/ui.json`, `proof/sessions.log`; each session has
  its `.json`, its `.game.log`, its `.gamescope.log` and its `.out` (`.out` identical to the session `.json` for the 10 errands sessions).
- **Full verification**: `--check` re-analyzes the logs, recomputes SHA256/MD5/sizes, verifies the sources (including `OfflineErrands.cs`),
  the DLLs, build and launch reports, the launch log, the 10 errands sessions, the 2 probes, the 8 regression sessions
  and their `.out`, the aggregates (39 errands, 38 `home` returns, 0 `return_timeout`/`return_cut`/`abort`), the prose counters and
  file references, and the absence of stale mentions. The generator writes no document if a verification fails.
