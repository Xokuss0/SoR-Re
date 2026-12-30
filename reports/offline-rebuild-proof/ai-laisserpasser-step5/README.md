# Step 5 — Idea 4: "Let others pass"

A moving NPC that has the player in front of it waits instead of continuing to walk.
Switch: `sor.ai.laisserpasser` (default 0), AI page of the F1 menu, line "4. Laisser passer".
Historical key `sor.ai.yield` kept: read fallback if the canonical key is absent, written as a mirror.

## Code (via `scripts/offline_rebuild/patches.json`, 126 patches, 2 of them for step 5)

| Patch | File | Effect |
|---|---|---|
| `ai_laisserpasser_movement` | `Movement.cs` | `OfflineYieldBlockedFromPath()` → `OfflineAI.LaisserPasserBlocked(agent)` |
| `ai_laisserpasser_path_hold` | `PathfindingAI.cs` | at the top of `FixedUpdatePathfindingAI`, **before** the early return `agent.pathing == 0 || isBlockedByDoor || pathNull || dontWalkGang`: if blocked → `hasPath = false`, `walking = false` (NPC not dizzy, not controlled), `return` (no walking force) |

**Removal of patch `ai_laisserpasser_no_push` (v4, 2026-12-23)**: this patch inserted in `AgentHitbox.TriggerStay` a return
before `KnockBackBump` when `this.agent.movement.OfflineYieldBlocked()` was true. It is removed: the vanilla push does not exist
in this build (see "Vanilla push" below), so this patch had no effect on the player; it only cut NPC × NPC bumps when an NPC
was blocked by the player. The `TriggerStay` of `AgentHitbox.cs` is back to vanilla code, without the step 5 block (0 call
`OfflineYieldBlocked()`; the other `AgentHitbox.cs` patches from earlier steps stay in place), the callerless method
`Movement.OfflineYieldBlocked()` is removed (`OfflineYieldBlockedFromPath()` kept alone), and `LaisserPasserBlocked(agent)`
has no more `fromPath` parameter (trace without `call=` field).
Step 5 claims nothing about pushing and does not change the player position.

`scripts/offline_rebuild/OfflineAI.cs` — **v3** detection (2nd attempt of the fix, 2026-12-23):
- OFF / classic AI (`Feature`) / `gc.multiplayerMode` / `!gc.serverPlayer` → `false` (vanilla); under `SOR_AI_TRACE=1` only, OFF computes and logs `near`, without ever freezing;
- NPC only (`agent.isPlayer == 0`), alive, not dizzy, not jumping, not `bouncy`, outside goals `Battle`/`Flee`/`FleeDanger`;
- **evaluated on every call**, with no decision cache: the walking window in front of the player lasts only one frame (vanilla goals cut the path at 0.96 u and let the NPC finish on its velocity); the old 0.1 s cache missed this window. The `yieldNextCheck` dictionary now only limits the trace (one line per `YieldCheckInterval` = 0.1 s and per state change);
- `moving = agent.pathing == 1 || agent.pathfindingAI.hasPath || rb.velocity² > YieldMoveSpeedSqr` (`YieldMoveSpeedSqr = 0.04f`, i.e. speed > 0.2 u/s: the slide after stopping the path counts as movement); an idle NPC (no path, no speed) is **never** frozen and does not count as hold;
- desired direction: `finalDestPosition` if it is a real point (non-null, different from the position), otherwise `pathfindingAI.dir`, otherwise `rb.velocity` (the level 7 `goal=Follow` run leaves `finalDestPosition` at zero: `Movement.PathStop()` clears it and the `GoalPathToObject` goal stops at 0.96 u);
- rule: `moving && (d ≤ 0.8 || (d ≤ 1.1 && dot ≥ 0.35))` — at contact (≤ 0.8 u) without direction test, beyond that only if the player is in front of the movement direction (cone ~70°);
- trace: `[OfflineLaisserPasser] hold|near t=… agent=… pos=… d=… dot=… dest=… moving=0|1 pathing=… has=… null=… goal=… fdp=… vel=…` under `SOR_AI_TRACE=1` (one line per check; `hold` = frozen, `near` = at ≤ 1.6 u not frozen).

**Attempt 1 (failure, 0 hold)**: check called every frame but with the old rule `moving = pathing == 1 || hasPath` and direction = `finalDestPosition`/`dir` only, evaluated every 0.1 s. Trace: the run happens in `goal=Follow` (subgoal `GoalPathToObject`), `finalDestPosition` is (0,0), `dot=0`; the subgoal ends at 0.96 u (`pathing=0`, `has=0`, `null=1`) and the NPC slides to contact. No hold, criterion failed. Attempt 1 not archived (its /tmp logs were deleted): its figures are not included in the deliverables. Attempt 2 adds the check on every call, direction by velocity and `moving` by velocity.

**Old v2 version (replaced)**: check placed after the early return (never reached while walking), `moving` without velocity, `finalDestPosition` alone → 87/94 `hold` lines at contact, `moving=0`, `dot=0`, including a false positive `hold_walker_moving` (line at d=0.08 after the start of combat). Evidence: `proof/` (v2).

**v3 cleanup (2026-12-23, after review)**: `yieldBlockedCache` renamed `yieldPrevBlocked` (last decision
per NPC for the trace only); speed threshold named `YieldMoveSpeedSqr`; common limiters `RatePending` /
`RatePassed` / `RateStamp` and `TryConsumeFor`; `AmbianceMute` uses `AmbianceStateName`. Trace output unchanged
except field `call=` removed in v4.

## Vanilla push: nonexistent in this build (verified in the code and by measurement)

- `AgentHitbox.TriggerStay` (`src/raw/Assembly-CSharp/AgentHitbox.cs` l. 3686-3750): `if (this.agent.isPlayer != 0 || ...) return;`
  → the player's hitbox never bumps anyone; `if ((agent.isPlayer != 0 && !this.agent.oma.mindControlled) || ...) return;`
  → an NPC touching the player returns before any bump; the line
  `if (!agent.tempDontMove && (agent.isPlayer == 0 || !this.agent.oma.mindControlled)) agent.movement.KnockBackBump(this.agent, 1.5f, this.agent);`
  is false for the player (`agent.isPlayer != 0`; `mindControlled` = Hacker ability only). `KnockBackBump` (`Movement.cs` l. 1030) is the only bump call.
- `Physics2DSettings.asset`: no Agents(20) × Agents(20) collision (row 20 = `0x40e083c8`, bits 3,6,7,8,9,15,21,22,23,30 → bit 20 = 0) → no player/NPC physical contact; both have a solid `CircleCollider2D` r 0.24 on layer 20.
- OFF measurements (v4 replay, final build 126 patches): `maxDispBeforeFight` = 0.0 u (corridor) and 0.039 u (passage); 0 hold; near min corridor DrugDealer 0.22 / Guard 0.72 / Thief 0.86; passage Thief 0.07 u (overlap) without moving the player. In ON: 0.0 u (corridor) and 0.034 u (passage). Only measured movement: the knockback of the first melee hit.
- Consequence: **pushing does not exist in this vanilla build**; patch `ai_laisserpasser_no_push` is removed (v4). The measurable benefit of step 5 = the moving NPC stops in front of the player (`hold` lines, path force cut) instead of coming to overlap it.

`scripts/offline_rebuild/OfflineOptions.cs`: key in `FeatureKeys`, read fallback `sor.ai.yield`, write mirror, line 4 of the AI page.

## Harness

`step5_harness.py` (headless gamescope 1280×800, isolated HOME, level 7 save):

- `--session ui`: AI page (default 0, toggle, mirror, "Valeurs par défaut", classic AI, persistence).
- `--session legacy`: `sor.ai.yield=1` without canonical key → boot `laisserpasser=1`, UI toggle writes both keys.
- `--session corridor --mode on|off [--offset X,Y] [--tag TAG] [--wait 24|26]`: the player enters the south building, makes noise (axe hit on the north wall) so the resident (DrugDealer) reports `Trespassing` at its position, then stays in place (`--offset 0,0`) or at `X,Y` from the noise point (`--offset -0.80,-0.30 --tag=-inpath`: 0.85 u in front of the noise point, in the window → noise passage); the resident, the Thief and the Guard arrive (goal `Follow`). Player position tracked by the green screen blob (camera), anchored on the `Trespassing` noise (±0.3 u); the actual player-NPC distance comes from the `d=` trace.
  Clocks: the `t=` trace is the game clock (`Time.time`), the `track[i][0]` track is in seconds since the start of the track. The harness aligns them by the hold counter of each sample (`track[i][5]`): `clockOffsetLower`/`clockOffsetUpper` bound the offset, `tFirstBigStepGameLower` = lower bound of the time of the 1st hit received (start of combat). If the player is not moved (`tFirstBigStep = null`), the "before combat" order is verified in the game log: all `hold` lines precede the `SETRELHATE` lines (start of hostilities).
  ON checks: `hold_walker_moving` = at least 1 `hold` line with `moving=1`, `d > 0.8 u` and `t < tFirstBigStepGameLower` (before combat); `player_not_pushed_before_fight` = player displacement < 0.45 u before the 1st hit. OFF: `vanilla_no_hold`, `vanilla_player_static`, and for `--offset` `vanilla_reaches_contact` (an NPC gets to ≤ 0.45 u from the player).
- `--session probe --mode on|off --name NAME`: PerfProbe measurement build, 15 s, `SOR_BENCH_ALLOC=1`.

Note: the harness sha256 values in the JSON are those of the post-review version of 2026-12-23 (unchanged in v4: `step5_harness.py` `ec3feb0e…`, `step6_harness.py` `9ad71758…`).

Reproduction (from the repository root):

```bash
python3 scripts/stage_unity_project.py && python3 scripts/complete_unity_project.py
python3 scripts/unity_validate_and_build.py --skip-validation
python3 scripts/complete_unity_project.py --measurement && python3 scripts/unity_validate_and_build.py --skip-validation --build-profile measurement
python3 scripts/complete_unity_project.py   # put the working copy back to final profile
export SOR_YIELD_PROOF=/tmp/sor-yield-proof
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session ui
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session legacy
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session corridor --mode on  --wait 24
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session corridor --mode off --wait 24
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session corridor --mode on  --wait 26 --offset -0.80,-0.30 --tag=-inpath
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session corridor --mode off --wait 26 --offset -0.80,-0.30 --tag=-inpath
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session probe --mode off --name probe-off
python3 reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py --session probe --mode on  --name probe-on
```

`proof-v4/` contains the v4 evidence (88 files: screenshots, game logs, session JSON, harness outputs,
build logs, stage and `complete` output, `sessions.log`, `regression/` 28 files); `proof-v3/` = v3 evidence (127 patches);
`proof/` = v2 evidence. The `log` fields of the session JSON keep the original path (`/tmp/step5/...`, deleted after copy):
the log of each session is the copy `proof-v4/<name>.game.log`.
Figures and detail: `reports/offline-rebuild-proof.json` → `aiLaisserPasserStep5`; `OPTIM_LOG.md` → STEP 13.

## v4 results — replay of 2026-12-23 (UTC) on final build 126 patches

Builds: final DLL `c012637e…` (8,638,976 B, tree 347,389,172 B, `passed`, 126/126 patches); measurement DLL `1dc7906f…` (8,670,208 B, tree 347,420,183 B, `passed`, 126/126). Working copy regenerated by `stage_unity_project.py` + `complete_unity_project.py` (export intact; `complete` re-run: 0 file changed, 126/126 patches). Sessions `ui`, `legacy`, `corridor*`: final build; `probe`: measurement build.

| Session | Checks | Player before 1st hit | NPC (`d=` trace) | Hold `moving=1` before combat, d > 0.8 |
|---|---|---|---|---|
| `corridor --mode off` (vanilla) | 8/8 | 0.0 u | near min: DrugDealer 0.22; Guard 0.72; Thief 0.86 | 0 (0 hold) |
| `corridor --mode on` | 8/8 | 0.0 u | hold: 17 lines, 2 NPC (DrugDealer, Thief), d 0.50–1.09, dot ≥ 0.97; near min: Thief 0.48, DrugDealer 1.06, Guard 1.09 | **9 lines** (2 NPC), d 0.83–1.09, dot 1.00, t 25.25–29.05, speed 0.27–1.96 u/s |
| `corridor --mode off --offset -0.80,-0.30 --tag=-inpath` | 9/9 | 0.039 u | near min: Thief 0.07; DrugDealer 0.35; Guard 0.96 | 0 (0 hold) |
| `corridor --mode on --offset -0.80,-0.30 --tag=-inpath` | 8/8 | 0.034 u | hold: 21 lines, 3 NPC (DrugDealer, Guard, Thief), d 0.11–1.09, dot ≥ -0.96 (contact); near min: Thief 0.02, DrugDealer 0.43, Guard 1.05 | **11 lines** (3 NPC), d 0.81–1.09, dot ≥ 0.97, t 25.34–34.57, speed 0.22–3.65 u/s |
| `ui` | 10/10 | — | — | — |
| `legacy` | 4/4 | — | — | — |
| `probe off` / `probe on` (measurement build) | 0 exception | — | — | 598.4 / 586.7 avg FPS, 0 GC, 21.4 / 23.5 B/frame (load ~9.7–12.6) |

Reading: in ON, the NPC arriving at the player are held while moving at 0.81–1.09 u before contact (9 corridor lines,
11 passage lines, `dot` ≥ 0.97), then held until contact (d ≤ 0.8) as long as combat has not started. These are sliding NPC
(`pathing=0`, `finalDestPosition` already cleared by `PathStop`, direction = `rb.velocity`): the hold slows them then
stops them, but the distance can still drift during the slide (corridor: Thief d=1.08 at t=25.253 → d=0.50 at t=34.153;
passage: DrugDealer 1.09 → 0.44, Guard 1.09 → 1.05, Thief 0.11 at t=34.820). In OFF (vanilla), no hold: NPC arrive at
contact (Thief 0.07–0.86 u) without moving the player. After combat starts, the rule no longer applies (combat goals excluded).

Zero false positive: 0 `hold` line with `moving=0` (0/17 corridor, 0/21 passage); the 20 `hold` `moving=1` lines at d > 0.8
are all before combat — corridor-on: all `hold` lines (257–462, t 25.25–34.15) precede the `SETRELHATE` lines
(497–504), `tFirstBigStep` null because the player is not moved before its death; passage: the 11 walker lines are at
t 25.34–34.57 < lower bound 36.92 and the last `hold` (line 476) precedes `SETRELHATE` (494–500). The old false positive
(`moving=0` line counted because of the clock offset) is removed.

## Regression steps 1, 2, 4, 6 on final build 126 patches

UI/legacy sessions of the unchanged harnesses (`proof-v4/regression/`, detail `regression/regression.log`):
step 1 sessions 1/2/3 rc=0 (9/9, 3/3, 2/2); step 2 `ui1` rc=2 (13/15: 2 known expected false results of the harness,
`ssvsave_unchanged_since_seed=false` and `ssvsave_contains_sor_ai=false`, no `sor.ai` key in `.ssvsave`),
`ui2` + `legacy` rc=0 (1/1, 3/3); step 4 `ui` 10/10, `legacy` 4/4; step 6 `ui` 13/13, `legacy` 4/4; 0 Exception.
Limit: functional in-game sessions not replayed on 126 (done on 127: see `aiSteps1to4Replay`, `aiSalutationsStep6`).

## v4 limits

- **Vanilla push: nonexistent** (above). No claim of push removal; step 5 does not change the player position.
- **Hold is not a hard stop**: the NPC still slides before stopping (values above); contact ≤ 0.8 is held as long as speed > 0.2 u/s, including when the NPC moves away (Thief d=0.11, dot=-0.96 in passage).
- **Very short `pathing=1` window**: the vanilla subgoal cuts the path at 0.96 u; the walker lines are in the slide (`pathing=0`, direction = velocity).
- **After combat**: the rule stops (`Battle`/`Flee`/`FleeDanger` goals); near min ON Thief 0.48 u corridor / 0.02 u passage; OFF 0.86 / 0.07 u.
- **Player killed in every corridor session** (Melee corridor, BulletNormal passage); in OFF the player stays still before the 1st hit (0.0 / 0.039 u). In corridor-on `tFirstBigStep` is null (constant screen tracking 636,260): the before-combat order is verified by the log (`SETRELHATE`).
- **PerfProbe**: 1 attempt of 15 s per mode under system load (load1 ~9.7–12.6); ON/OFF gap within noise, not a clean measurement.
- **Player position by screen blob**: possible drift 0.2–0.35 u; the actual distance comes from the `d=` trace.
- **Regression**: UI/legacy only on 126 (functional on 127).
