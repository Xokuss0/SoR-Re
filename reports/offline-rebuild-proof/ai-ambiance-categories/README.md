# Idea 9 — ambiance context categories (`ambiance_calme`, `ambiance_ville`, `ambiance_alerte`)

Status: **code paths added, 2 of the 3 categories observed in game, `ambiance_alerte` still open.**

Before 30 Dec 2026, `AmbianceCategory` had no path to `ambiance_ville`, `ambiance_alerte` or
`ambiance_calme`: the order was event > `metier_<name>` > `lieu_interieur` > `lieu_exterieur` >
fallback `ambiance_calme`, so `lieu_exterieur` (always present in `repliques.txt`) hid `ambiance_calme`
and the other two were never returned.

## New rule (`scripts/offline_rebuild/OfflineAISalutations.cs`, constants in `OfflineAI.cs`)

Priority, first match wins:

1. `evenement_bruit` — loud noise (volume >= 1) seen <= 12 s ago, <= 10 u.
2. `ambiance_alerte` — **danger**: the speaker is `Hostile` or `Annoyed` toward the player, OR another
   non-player NPC at <= `AmbianceContextRange` (7 u) is `inCombat` or has goal `Battle`/`Flee`/`FleeDanger`.
3. `metier_<agentName>` — when `repliques.txt` has it (unchanged).
4. `lieu_interieur` — indoors (unchanged).
5. Outdoors only:
   - `ambiance_ville` — at least `AmbianceCityMinNeighbors` (4) other NPCs within 7 u;
   - `ambiance_calme` — at most `AmbianceCalmMaxNeighbors` (1) other NPC within 7 u;
   - `lieu_exterieur` — 2 or 3 neighbours;
   - `ambiance_calme` — fallback.
6. Indoors, `lieu_interieur` missing from the file → `ambiance_calme`.

Other NPCs = `gc.agentList` entries, not the player, not the speaker, not dead/ghost/objectAgent.
Missing category in `repliques.txt` → the rule falls through, no crash.

Trace (only `SOR_AI_TRACE=1`): the `[OfflineAmbiance] say` line of an ambiance line now ends with
`ctx=<in|out>/n<neighbours>[/danger]` before `text=` (e.g. `ctx=out/n4 text=Cette ville devient folle.`).
No change to salutation lines, no `.ssvsave` field, no network traffic.

## Build (30 Dec. 2026, 164/164 patches, final profile)

`python3 scripts/complete_unity_project.py` then `python3 scripts/unity_validate_and_build.py --skip-validation --build-profile final`:
`[build] status=passed`, `[launch] status=passed`, size 164,610,831 B, report `generated_at_utc`
2026-12-30T20:52:09Z; `Assembly-CSharp.dll` sha256 `814bb61ba2e293ec00d5cea6967bb005e20d109b2fda50e2a595c1bdf3ee0f53`.

## Evidence on the final build (`proof/`)

| Session | Result | Lines (trace) |
|---|---|---|
| `friendly-on` (step 6 harness, `--wait 40`) | all checks true | Hacker clone `ambiance_calme` `ctx=out/n1` « Encore une journee tranquille. » t=23.458; second clone `evenement_bruit` `ctx=out/n1` t=27.473 |
| `ambiance-on` (step 6 harness, `--mode on --wait 50`) | all checks true | 10 + ambiance lines; **`ambiance_ville`** `Gangbanger#-328988` `ctx=out/n4` « Cette ville devient folle. » t=57.934 and `Bartender#-278320` `ctx=out/n4` « Trop de bruit pour moi. » t=66.046; `ambiance_calme` `Bartender` `ctx=out/n1` t=28.900 and t=41.706; `metier_*` lines unchanged |
| `context-on` (new `ambiance_context_harness.py --session trespass --mode on --wait 95`) | checks on ambiance rules true; `no_player_death` false | **danger flag reached**: `evenement_bruit` with `ctx=in/n2/danger` from `DrugDealer` t=54.846 « C'etait quoi ce bruit ? » (a neighbour was in combat after the barrel was destroyed); the noise window (12 s) still won, then the player died (NPCs turned `Battle`, or explosion) |

`ambiance_calme` is also observed for `Bartender` and `ambiance_ville` for `Gangbanger`/`Bartender`,
so the two rules are live in game.

## Limits

- **`ambiance_alerte` never emitted**: the danger case was reached (`ctx=.../danger`) but always within
  12 s of a loud noise (`evenement_bruit` has priority) and the player died before the window ended.
  A quiet danger (e.g. a speaker `Annoyed` after a trespass without combat) is still needed to observe it.
  Attempt 2 (31 Dec. 2026, `ambiance_context_harness.py --session alert --wait 75`, proof
  `proof/context-alert.json`, 12 bubble screenshots, log `proof/context-alert.game.log`, checks true,
  player alive, 0 exception): enter the south building, walk inside, make **no** noise. Result: 15
  ambiance lines, all `rel=Neutral`, no `/danger` in `ctx` — the residents (DrugDealer indoor
  `ctx=in/n2`, Thief/Guard `ctx=in/n1`, Bartender `ctx=out/n1`) never turn `Annoyed` when the player
  simply walks in; the earlier `danger` flag came from the barrel hits (combat/explosion), not from
  trespassing. `ambiance_alerte` therefore still needs a quiet danger source (e.g. an `Annoyed` NPC
  with no combat, or a non-combat NPC next to an NPC in combat without recent noise).
- `ambiance_ville` needs 4 other NPCs within 7 u: seen once in the level 7 south room when the
  `Gangbanger` group came near (`n4`); most of the time the room gives `n0`–`n2` (`lieu_exterieur`).
- `metier_cop`, `metier_slumdweller`, `lieu_interieur` are still not observed (no Cop / SlumDweller in
  range in the test save; indoor rooms have a `metier_*` speaker).
- The build was made 3 times (first rule, refined rule, context trace); the binary above is the third.
- `ambiance_context_harness.py` reuses `step6_harness.py` helpers (unchanged). Blob-based axe swing and
  inventory axe pick did not make noise in these runs; the retained scenario walks into the room and
  clicks a barrel.

### Extra idle sessions (31 Dec. 2026, same day) — still no `metier_cop` / `metier_slumdweller`

- `--session level10 --level 9 --wait 70` (`proof/context-level9.*`): exit 2, log `LEVEL NUM: 9 - 9`,
  7 lines: `lieu_interieur` (Worker `ctx=in/n0` t=18.496, t=31.766, t=45.937, t=57.609), `metier_guard`
  (Guard `ctx=in/n0` t=23.416, t=40.884), `evenement_bruit` (Robot `ctx=out/n1/danger` rel=Hostile
  t=63.188); player died after turning Hostile; 0 exception. No `Loading Cops` line in this level.
- `--session level10 --level 2 --wait 70` (`proof/context-level2.*`): exit 2 (`ambiance_logged` false),
  0 line, player alive, 0 exception: no NPC within 9 u of the spawn point.

Conclusion: waiting at a spawn point does not produce a Cop or a SlumDweller within 9 u of the
player. Next idea: use a save where a Cop / SlumDweller is already next to the player (save edit or a
hand-played game), or walk the player to a police officer / slum dweller.
