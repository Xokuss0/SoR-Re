# Step 6 — Ideas 7 + 9: greetings based on social link + context ambient lines

Two switches in the AI page of the F1 menu (default 0):

- `sor.ai.salutations` (line 7 "Salutations selon le lien social"): an NPC greets the player when approaching (≤ 2.5 u);
  the category depends on `relationships.GetRelCode(player)`: `salutation_amicale` (Friendly/Loyal/Aligned), `salutation_neutre`
  (Neutral/Submissive), `salutation_hostile` (Hostile/Annoyed).
- `sor.ai.ambiance` (line 9 "Répliques d'ambiance contextuelles"): a nearby NPC (≤ 9 u) says a context line:
  recent event (loud noise ≤ 12 s, ≤ 10 u) → `metier_<agentName>` → `lieu_interieur`/ `lieu_exterieur` → `ambiance_calme`.

Historical keys kept: `sor.ai.greetings` (read fallback of `sor.ai.salutations`) and `sor.ai.ambient`
(read fallback of `sor.ai.ambiance`), written as mirrors. Text in `StreamingAssets/OfflineAI/repliques.txt`
(`categorie|texte`): 40 lines / 16 categories; missing category or file → no line, no crash
(tested in game on 2026-12-23: see "Missing-file test").

## Code (via `scripts/offline_rebuild/patches.json`, 127 patches)

| Patch | File | Effect |
|---|---|---|
| `ai_ambiance_tick` | `Agent.cs` | `OfflineAI.AmbianceTick(this);` at the top of `Agent.AgentUpdate()` (called for each agent by `Updater.UpdateAgents`) |
| `ai_ambiance_noise` | `SpawnerMain.cs` | `OfflineAI.AmbianceNoteNoise(noisePos, noiseVolume);` at the top of `SpawnNoise(...)` (7 arguments): remembers the last loud noise (volume ≥ 1) for `evenement_bruit` |

`scripts/offline_rebuild/OfflineAI.cs`:
- `PrefSalutations = "sor.ai.salutations"`, `PrefAmbiance = "sor.ai.ambiance"`, `Salutations`, `Ambiance` (`Feature` getters:
  false if `sor.ai.classic=1`, if the stored switch is 0, if `!gc.serverPlayer` or `gc.multiplayerMode`); `Reload()` reads the
  canonical key otherwise the old one; log line `[OfflineAI] prefs ... salutations=0|1 ambiance=0|1`.
- `AmbianceTick(Agent agent)`: immediate return if both switches are 0 (vanilla: no bubble, no test);
  the only code running in OFF: `AmbianceNoteNoise` (`SpawnNoise` hook) writes 2 statics (`ambianceEventTime`,
  `ambianceEventPos`) on each loud noise, with no consumer and no observable effect;
  NPC only (`isPlayer == 0`, not `objectAgent`, not dead/ghost, `brain.active`); one poll per NPC every 0.25 s
  (`Dictionary<int,float>`, no allocation per frame); **one bubble per NPC** (`agent.talkText.isActive &&
  talkText.textTimer > 0.05` → the 3 s vanilla bubble is not overwritten); **never in combat** (`agent.inCombat` or goal
  `Battle`/`Flee`/`FleeDanger`) nor out of context (asleep, dizzy, frozen, hidden, sitting); greeting: range 2.5 u, rearmed
  when the player goes back beyond 4 u, cooldown 30 s per NPC; ambient: random delay 8–18 s per NPC, range 9 u;
  global gap of 4 s between two bubbles (`TryReserveAmbientLine`, shared with the other texts); emission by
  `agent.Say(text)` (3 s vanilla bubble) and `PickLine(category)` (texts hot-reloaded by the menu).
- Code cleanup (2026-12-23, after review): common rate limiters `RatePending` / `RatePassed` /
  `TryConsumeFor` (used by the poll, the greeting cooldown, the ambient delay, the `mute` trace); readable trace state
  `AmbianceStateName(agent)` (the old nested ternary of `AmbianceMute`); trace output unchanged
  (code re-read; no trace diff archived before/after).
  Final + measurement rebuild and 18 sessions replayed (figures below).
- Trace (under `SOR_AI_TRACE=1` only): `[OfflineAmbiance] say t=… agent=Nom#id kind=salutation|ambiance cat=… rel=… d=… text=…`
  and `[OfflineAmbiance] mute t=… agent=Nom#id reason=combat|state goal=… inCombat=0|1 state=…` (NPC killed by the
  silence rule, at most one line per 2 s; seen in game: `reason=state state=inCombat inCombat=1 goal=Battle` and `reason=state state=hidden`).
- No `.ssvsave` field (prefs only); no network traffic (no P2P change); code disabled if `multiplayerMode`.

`scripts/offline_rebuild/OfflineOptions.cs`: keys in `FeatureKeys` (so reset to 0 by "IA classique" and "Valeurs par
défaut"), read fallbacks and write mirrors, lines 7 and 9 of the AI and Ambiance pages on the canonical keys.

`scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt`: +16 lines / +8 categories (`lieu_interieur`, `lieu_exterieur`,
`evenement_bruit`, `metier_cop`, `metier_guard`, `metier_thief`, `metier_drugdealer`, `metier_slumdweller`) → 40 lines, 16 categories
(plain ASCII). The `texts_40_16` checks of the step 4 and step 5 harnesses expect this log line.

## Verification tool

`step6_harness.py` (headless gamescope 1280×800, isolated HOME, level 7 save, `SOR_AMBIANCE_PROOF=<dir>`):

- `--session ui`: AI page (default 0/0, classic AI Yes→No, line 7 on/off/on, line 9 on/off/on, mirrors
  `sor.ai.greetings`/`sor.ai.ambient`, "Valeurs par défaut", final classic=0 + salutations=1 + ambiance=1).
- `--session legacy`: `sor.ai.greetings=1` + `sor.ai.ambient=1` without canonical keys → boot `salutations=1 ambiance=1`,
  UI toggle writes both keys.
- `--session greet --mode on|off [--wait 30]`: entry into the south building, wait (resident), then an axe hit on
  the wall (noise `Trespassing`) to bring residents and Guard; screenshot on each new bubble.
- `--session ambiance --mode on|off [--wait 32]`: player in the south room, NPC in range (Thief, DrugDealer, Guard, Bartender);
  screenshot on each ambient bubble.
- `--session fight --mode on`: entry, approach (greetings/ambient allowed), then axe hits around the player
  until death; verifies that no NPC in combat speaks (trace `mute reason=state state=inCombat inCombat=1 goal=Battle` then silence).
  The `reason=combat` branch (goal `Battle`/`Flee` with `inCombat=0`) was not observed: in game `inCombat=1` is
  already set when the NPC is sampled.
- `--session probe --mode on|off --name NAME`: PerfProbe measurement build, 15 s, `SOR_BENCH_ALLOC=1`.
- `--session friendly`: level 7 start (elevator room, without entering the building), prefs `classic=0` + `salutations=1`
  + `ambiance=1`; key `2` = FriendPhone (2 Hacker clones `Aligned`) → 2 `salutation_amicale`; then axe hits on the
  elevator object (loud noise ≥ 1, nobody hit) → 1 `evenement_bruit`; screenshot of each bubble.

## Results — replay of 2026-12-23 after cleanup (final build `5c21e895…` 8,639,488 B, measurement `a1593ca3…` 8,670,720 B, 127/127 patches)

System load during the tests: load average ~8–12 (16 cores; `cs2`, `steamwebhelper`, `opera` active — load
external to the bench). The PerfProbe FPS are therefore indicative.

| Session | Checks | Observation |
|---|---|---|
| `ui` | 13/13 | default `classic=1 salutations=0 ambiance=0`, no `sor.*` key; line 7 → `sor.ai.salutations=1` + `sor.ai.greetings=1`; line 9 → `sor.ai.ambiance=1` + `sor.ai.ambient=1`; "Valeurs par défaut" → all 0 + classic=1; final classic=0, salutations=1, ambiance=1; 0 Exception |
| `legacy` | 4/4 | boot with `greetings=1` + `ambient=1` alone → `salutations=1 ambiance=1`; UI toggle → the 2 canonical keys + mirrors at 0 then 1 |
| `greet --mode on` | 12/12 | 3 greetings: DrugDealer `Neutral` d=2.01 → `salutation_neutre` « Bonne journee. » (t=19.694); Thief `Annoyed` d=1.01 → `salutation_hostile` « T'as rien a faire ici. » (t=44.300); Guard `Annoyed` d=1.09 → `salutation_hostile` « T'as rien a faire ici. » (t=48.423); category = link for each line; no ambient line (switch 7 alone); gaps 24.61 s and 4.12 s (≥ 4 s); only 1 line per NPC; 2 bubble screenshots; `.ssvsave` intact, 0 Exception |
| `greet --mode off` | 5/5 | 0 `[OfflineAmbiance]` line; `.ssvsave` intact, 0 Exception |
| `ambiance --mode on` | 12/12 | 9 ambient lines: `metier_thief` ×3, `lieu_exterieur` ×2, `metier_guard` ×2, `metier_drugdealer` ×2 (t 20.15–53.01); d 2.34–8.72 u (≤ 9); no `salutation_*` (switch 9 alone); global gaps 4.04–4.20 s; minimum gap per NPC 12.3 / 16.3 / 16.3 / 20.6 s (≥ 8 s); 8 bubble screenshots; `.ssvsave` intact, 0 Exception |
| `ambiance --mode off` | 5/5 | 0 line; `.ssvsave` intact, 0 Exception |
| `fight --mode on` | 5/5 | 5 lines: 4 before combat (greeting DrugDealer `Neutral` d=2.01 « Bonjour. » t=19.513; `metier_thief` Thief t=23.567; `lieu_exterieur` Bartender t=27.657; `metier_guard` Guard t=31.711) then **1 `evenement_bruit` line** (DrugDealer d=5.11 « Quelqu'un a entendu ca ? » t=35.819, after the axe hit noise t=33.818); 1st `mute reason=state state=inCombat inCombat=1 goal=Battle` at t=34.611 (Thief), then DrugDealer (36.824) and Guard (40.238); **0 violation** (no line from an NPC after its own combat mute; the `evenement_bruit` line from DrugDealer is at 35.819, before its 1st mute at 36.824); 28 `mute` lines in total: 8 `state=inCombat` (3 NPC) and 20 `state=hidden` (Cannibals); player dead (14 hits), `.ssvsave` without `sor.ai`, 0 Exception |
| `probe off` / `probe on` | 0 Exception | 793.7 / 774.4 avg FPS (load 9.3–9.9 → 8.5–9.9), p95 1.53 / 1.61 ms, 0 GC collection, 16.30 / 13.11 B allocated per frame, 0 exception; ON = salutations=1 + ambiance=1 |
| `friendly` (extra, no rebuild) | 13/13 | 4 lines: 2 `salutation_amicale` from the `Aligned` Hacker clones (« Content de te voir. » t=15.5 d=0.57; « Ca fait plaisir. » t=23.527 d=1.17), 1 `lieu_exterieur` (clone, t=19.513), 1 `evenement_bruit` (clone, t=27.543 d=1.17, « Quelqu'un a entendu ca ? », after 1 axe hit on the elevator); gaps 4.01 s; 4 bubble screenshots; 0 combat, player alive, `.ssvsave` intact, 0 Exception |

PerfProbe before (same measurement build, let-pass off / on): 801.5 / 780.0 FPS, 0 GC, 14.7 / 16.0 B/frame.
Step 6 ON/OFF gap: −2.4% FPS (793.7 → 774.4) and −3.2 B/frame (16.30 → 13.11), within the load noise
(load ~8–12). The per-frame code allocates nothing (getters + `Dictionary.TryGetValue`); allocations come from the bubbles
created during the test (`Say` → vanilla text object). No GC collection in both modes. For reference, the previous
replay (build `712b1a1b…`, load ~15) gave 379.4 / 341.9 FPS.

### Friendly-greeting + evenement_bruit test (2026-12-23, final build `5c21e895…`, session `friendly`, no rebuild)

Extra evidence to close the two step 6 limits (`step6_harness.py --session friendly --wait 34`):

- prefs: `classic=0 salutations=1 ambiance=1`; level 7 start (elevator room, no entry into the building, so no trespass);
- **friendly greeting**: key `2` = FriendPhone from the object bar (slot 2) → 2 Hacker clones of the player, `Aligned` (`HireUnofficially`);
  they greet in turn: `salutation_amicale` `rel=Aligned` « Content de te voir. » (Hacker#-335388, d=0.57, t=15.5)
  and « Ca fait plaisir. » (Hacker#-336832, d=1.17, t=23.527); screenshots `friendly-on-01-bubble.png` and `friendly-on-03-bubble.png`;
- **evenement_bruit**: 1 axe hit on the elevator object (loud noise, volume ≥ 1, at the impact point; the `Aligned` clones
  are not hit by allied melee) then line from clone Hacker#-336832 `cat=evenement_bruit` `rel=Aligned`
  d=1.17 « Quelqu'un a entendu ca ? » (t=27.543); screenshot `friendly-on-04-bubble.png`; gaps of the 4 lines 4.013 / 4.014 / 4.016 s;
- 13/13 checks (`friendly_greeting_logged`, `noise_line_logged`, `bubble_screenshots`, `category_matches_rel`, `no_combat`,
  `global_gap_ge_4s`, `same_npc_spacing`, `salutation_in_range`, `ambiance_in_range`, `ssvsave_intact`, `ssvsave_no_sor_ai`, `zero_exceptions`, `boot_both_on`);
  **0 combat** (4 `mute` = Cannibals `hidden`), player alive, `.ssvsave` intact, 0 Exception; 0 rebuild (final DLL `5c21e895…`);
- `step6_harness.py`: addition of the `friendly` session and of `collect(..., seen=None)` (optional counter, behaviour unchanged for the
  other sessions) → sha256 `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`. Evidence: `proof/friendly-on.*` (10 files: JSON, logs, 7 screenshots).

### Missing-file test (2026-12-23, final build `5c21e895…`, `greet --mode on --wait 30`)

`repliques.txt` removed from the final build (`StreamingAssets/OfflineAI/`), session `greet --mode on` replayed, file restored
(sha256 `ca5dc936…` verified):

- boot log: `[OfflineAI] prefs ... salutations=1 ...` then `[OfflineAI] textes: fichier absent
  (StreamingAssets/OfflineAI/repliques.txt): aucun texte`;
- **0 `say` line** over the whole session (no bubble), 30 `mute` lines (the ambient logic runs without text);
- **0 Exception**, `.ssvsave` intact, no `sor.ai` key; `entered` = unlockSeen/unlockDone true and 18 `Trespassing` reactions
  (`trespassReact`, t=37.99…): the player did enter the south room;
- the harness exits 2 because 2 checks expect a greeting (`salutation_logged`, `bubble_screenshots` false): this is the
  expected result without the text file; the 10 other checks are true.

Evidence: `proof/missing-texts/` (`greet-on.game.log` sha256 `bcc6af16…`, `greet-on.json`, `greet-on.gamescope.log`, `harness.out`).
The `log` field of `greet-on.json` keeps the original path `/tmp/amb8-missing/greet-on.game.log` (deleted after copy):
the log of this session is the copy `proof/missing-texts/greet-on.game.log` (same sha256).
Likewise, the `log` field of the other session JSON keeps the original path (`/tmp/amb8/...`, or `/tmp/amb9/...` for `friendly-on`):
the copy is `proof/<name>.game.log`.

## Limits

- **Friendly greeting**: observed in game via the `Aligned` clones of the FriendPhone (rel=Aligned, session `friendly`); the
  `Friendly` and `Loyal` branches (same `SalutationCategory`) are not distinguished in game: no test save has a native
  `Friendly`/`Loyal` NPC toward the player. `salutation_neutre` and `salutation_hostile` are proven in game.
- **Categories not observed in session**: `metier_cop`, `metier_slumdweller` (no Cop/SlumDweller in range in the south
  room); `lieu_interieur` (the south room residents have a priority `metier_*` category);
  `ambiance_calme`/`ambiance_ville`/`ambiance_alerte` (fallback). `evenement_bruit` is observed during the 2026-12-23 replay
  (session `fight`, DrugDealer t=35.819, noise t=33.818, screenshot `fight-on-swing-04.png`) and in the `friendly` session
  (clone Hacker#-336832, t=27.543, screenshot `friendly-on-04-bubble.png`).
- "One active bubble per NPC" rests on the test `talkText.isActive && textTimer > 0.05` (3 s vanilla bubble) and on
  the global gap of 4 s; no case of two simultaneous bubbles was observed (measured gaps ≥ 4.0 s).
- NPC beyond 9 u do not speak (range); "silence out of context" proven by the `mute reason=state` lines (Cannibals
  `hidden`) and the absence of lines out of range.
- **Steps 1 to 4 replayed on 2026-12-23 on final build 127 patches** (no rebuild): step 1 (options/classic AI:
  4 sessions, 17/17 checks), step 2 (curiosity: `ui1` 13/15, 2 known expected false results: `ssvsave_unchanged_since_seed`
  = known autosave, `ssvsave_contains_sor_ai` = raw presence check, false = no `sor.ai` key; `ui2`, `legacy`,
  `noise-oos` on 13/13 and off 10/10), step 4 (witness + gang alert: `ui` 10/10, `legacy` 4/4, `crime` on/off 5/5,
  `gang` on 10/10, off 7/7), 0 Exception; "errands" (`sor.ai.errands`, line 5 "Petites envies des civils") =
  switch only, no in-game behaviour in this build. Evidence: `ai-options-step1/proof-replay-127/`,
  `ai-curiosite-step2/proof-replay-127/`, `ai-temoignage-step4/proof-replay-127/`; detail
  `reports/offline-rebuild-proof.json` → `aiSteps1to4Replay`; `OPTIM_LOG.md` → STEP 15.
- Branch `mute reason=combat` (goal `Battle`/`Flee` without `inCombat`) not observed: in game the NPC are already
  `inCombat=1`; silence in combat is proven by 8 `reason=state state=inCombat` lines (0 violation: no line from an
  NPC after its own combat mute).
- PerfProbe: one 15 s attempt per mode, under external load; indicative figures, not a clean measurement.
- Review note (2026-12-23): the harness sha256 values in the JSON are those of the post-review version (`gap_checks` docstring
  aligned on the actual checks). `step6_harness.py` later received the `friendly` session + `collect(..., seen=None)` → sha256
  `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`: the replay evidence (except `friendly-on.*`) was produced with the previous version `1559dd62…`, the
  `friendly-on.*` evidence with the current version, on the same final build `5c21e895…`.
- The chatter dialogue (idea 8, switch 8) remains unimplemented (step 7).

Evidence: `proof/` (83 files: game logs, session JSON, screenshots, build logs and reports, including `missing-texts/` and
`friendly-on.*`).
Figures and detail: `reports/offline-rebuild-proof.json` → `aiSalutationsStep6`; `OPTIM_LOG.md` → STEP 14.
