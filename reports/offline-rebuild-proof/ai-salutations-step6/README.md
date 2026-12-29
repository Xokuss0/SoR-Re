# Étape 6 — Idées 7 + 9 : salutations selon le lien social + répliques d'ambiance contextuelles

Deux interrupteurs dans la page IA du menu F1 (défaut 0) :

- `sor.ai.salutations` (ligne 7 « Salutations selon le lien social ») : un PNJ salue le joueur quand il s'approche (≤ 2,5 u) ;
  la catégorie dépend de `relationships.GetRelCode(joueur)` : `salutation_amicale` (Friendly/Loyal/Aligned), `salutation_neutre`
  (Neutral/Submissive), `salutation_hostile` (Hostile/Annoyed).
- `sor.ai.ambiance` (ligne 9 « Répliques d'ambiance contextuelles ») : un PNJ proche (≤ 9 u) dit une réplique de contexte :
  événement récent (bruit fort ≤ 12 s, ≤ 10 u) → `metier_<agentName>` → `lieu_interieur`/ `lieu_exterieur` → `ambiance_calme`.

Clés historiques conservées : `sor.ai.greetings` (repli de lecture de `sor.ai.salutations`) et `sor.ai.ambient`
(repli de lecture de `sor.ai.ambiance`), écrites en miroir. Texte dans `StreamingAssets/OfflineAI/repliques.txt`
(`categorie|texte`) : 40 répliques / 16 catégories ; catégorie ou fichier absent → aucune réplique, pas de crash
(testé en jeu le 23 déc. : voir « Test fichier absent »).

## Code (via `scripts/offline_rebuild/patches.json`, 127 patches)

| Patch | Fichier | Effet |
|---|---|---|
| `ai_ambiance_tick` | `Agent.cs` | `OfflineAI.AmbianceTick(this);` en tête de `Agent.AgentUpdate()` (appelé pour chaque agent par `Updater.UpdateAgents`) |
| `ai_ambiance_noise` | `SpawnerMain.cs` | `OfflineAI.AmbianceNoteNoise(noisePos, noiseVolume);` en tête de `SpawnNoise(...)` (7 arguments) : mémorise le dernier bruit fort (volume ≥ 1) pour `evenement_bruit` |

`scripts/offline_rebuild/OfflineAI.cs` :
- `PrefSalutations = "sor.ai.salutations"`, `PrefAmbiance = "sor.ai.ambiance"`, `Salutations`, `Ambiance` (getters `Feature` :
  faux si `sor.ai.classic=1`, si l'interrupteur stocké est 0, si `!gc.serverPlayer` ou `gc.multiplayerMode`) ; `Reload()` lit la
  clé canonique sinon l'ancienne ; ligne de log `[OfflineAI] prefs ... salutations=0|1 ambiance=0|1`.
- `AmbianceTick(Agent agent)` : retour immédiat si les deux interrupteurs sont 0 (vanilla : aucune bulle, aucun test) ;
  seul code qui tourne en OFF : `AmbianceNoteNoise` (hook `SpawnNoise`) écrit 2 statiques (`ambianceEventTime`,
  `ambianceEventPos`) à chaque bruit fort, sans consommateur ni effet observable ;
  PNJ seulement (`isPlayer == 0`, ni `objectAgent`, ni mort/fantôme, `brain.active`) ; un sondage par PNJ toutes les 0,25 s
  (`Dictionary<int,float>`, aucune allocation par image) ; **une seule bulle par PNJ** (`agent.talkText.isActive &&
  talkText.textTimer > 0.05` → on n'écrase pas la bulle vanilla de 3 s) ; **jamais en combat** (`agent.inCombat` ou objectif
  `Battle`/`Flee`/`FleeDanger`) ni hors contexte (endormi, étourdi, gelé, caché, assis) ; salutation : portée 2,5 u, réarmée
  quand le joueur repasse à plus de 4 u, cooldown 30 s par PNJ ; ambiance : délai aléatoire 8–18 s par PNJ, portée 9 u ;
  écart global de 4 s entre deux bulles (`TryReserveAmbientLine`, partagé avec les autres textes) ; émission par
  `agent.Say(texte)` (bulle 3 s vanilla) et `PickLine(categorie)` (textes rechargés à chaud par le menu).
- Nettoyage du code (23 déc. 2026, après la revue) : limiteurs de fréquence communs `RatePending` / `RatePassed` /
  `TryConsumeFor` (utilisés par le sondage, le cooldown de salutation, le délai d'ambiance, la trace `mute`) ; état de
  trace lisible `AmbianceStateName(agent)` (l'ancien ternaire imbriqué de `AmbianceMute`) ; sortie de trace inchangée
  (relecture du code ; pas de diff de trace archivé avant/après).
  Rebuild final + mesure et 18 sessions rejouées (chiffres ci-dessous).
- Trace (sous `SOR_AI_TRACE=1` seulement) : `[OfflineAmbiance] say t=… agent=Nom#id kind=salutation|ambiance cat=… rel=… d=… text=…`
  et `[OfflineAmbiance] mute t=… agent=Nom#id reason=combat|state goal=… inCombat=0|1 state=…` (PNJ tue par la règle
  silence, au plus une ligne par 2 s ; vu en jeu : `reason=state state=inCombat inCombat=1 goal=Battle` et `reason=state state=hidden`).
- Aucun champ `.ssvsave` (prefs uniquement) ; aucun trafic réseau (aucun changement P2P) ; code désactivé si `multiplayerMode`.

`scripts/offline_rebuild/OfflineOptions.cs` : clés dans `FeatureKeys` (donc remises à 0 par « IA classique » et « Valeurs par
défaut »), replis de lecture et miroirs d'écriture, lignes 7 et 9 des pages IA et Ambiance sur les clés canoniques.

`scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt` : +16 lignes / +8 catégories (lieu_interieur, lieu_exterieur,
evenement_bruit, metier_cop, metier_guard, metier_thief, metier_drugdealer, metier_slumdweller) → 40 répliques, 16 catégories
(ASCII simple). Les checks `texts_40_16` des harnais étape 4 et étape 5 attendent cette ligne de log.

## Outil de vérification

`step6_harness.py` (headless gamescope 1280×800, HOME isolé, sauvegarde niveau 7, `SOR_AMBIANCE_PROOF=<dir>`) :

- `--session ui` : page IA (défaut 0/0, IA classique Oui→Non, ligne 7 on/off/on, ligne 9 on/off/on, miroirs
  `sor.ai.greetings`/`sor.ai.ambient`, « Valeurs par défaut », final classic=0 + salutations=1 + ambiance=1).
- `--session legacy` : `sor.ai.greetings=1` + `sor.ai.ambient=1` sans clés canoniques → boot `salutations=1 ambiance=1`,
  bascule UI écrit les deux clés.
- `--session greet --mode on|off [--wait 30]` : entrée dans le bâtiment sud, attente (résident), puis un coup de hache sur
  le mur (bruit `Trespassing`) pour faire venir résidents et Guard ; capture d'écran à chaque nouvelle bulle.
- `--session ambiance --mode on|off [--wait 32]` : joueur dans la salle sud, PNJ à portée (Thief, DrugDealer, Guard, Bartender) ;
  capture d'écran à chaque bulle d'ambiance.
- `--session fight --mode on` : entrée, approche (salutations/ambiance autorisées), puis coups de hache autour du joueur
  jusqu'à la mort ; vérifie qu'aucun PNJ en combat ne parle (trace `mute reason=state state=inCombat inCombat=1 goal=Battle` puis silence).
  La branche `reason=combat` (objectif `Battle`/`Flee` avec `inCombat=0`) n'a pas été observée : en jeu `inCombat=1` est
  déjà positionné quand le PNJ est échantillonné.
- `--session probe --mode on|off --name NAME` : PerfProbe build mesure, 15 s, `SOR_BENCH_ALLOC=1`.
- `--session friendly` : départ du niveau 7 (salle de l'ascenseur, sans entrer dans le bâtiment), prefs `classic=0` + `salutations=1`
  + `ambiance=1` ; touche `2` = FriendPhone (2 clones Hacker `Aligned`) → 2 `salutation_amicale` ; puis coups de hache sur l'objet
  ascenseur (bruit fort ≥ 1, personne touché) → 1 `evenement_bruit` ; capture de chaque bulle.

## Résultats — rejeu du 23 déc. 2026 après nettoyage (build final `5c21e895…` 8 639 488 o, mesure `a1593ca3…` 8 670 720 o, 127/127 patches)

Charge système pendant les essais : load average ~8–12 (16 cœurs ; `cs2`, `steamwebhelper`, `opera` actifs — charge
extérieure au banc). Les FPS PerfProbe sont donc indicatifs.

| Session | Checks | Observation |
|---|---|---|
| `ui` | 13/13 | défaut `classic=1 salutations=0 ambiance=0`, aucune clé `sor.*` ; ligne 7 → `sor.ai.salutations=1` + `sor.ai.greetings=1` ; ligne 9 → `sor.ai.ambiance=1` + `sor.ai.ambient=1` ; « Valeurs par défaut » → tout 0 + classic=1 ; final classic=0, salutations=1, ambiance=1 ; 0 Exception |
| `legacy` | 4/4 | boot avec `greetings=1` + `ambient=1` seuls → `salutations=1 ambiance=1` ; bascule UI → les 2 clés canoniques + miroirs à 0 puis 1 |
| `greet --mode on` | 12/12 | 3 salutations : DrugDealer `Neutral` d=2,01 → `salutation_neutre` « Bonne journee. » (t=19,694) ; Thief `Annoyed` d=1,01 → `salutation_hostile` « T'as rien a faire ici. » (t=44,300) ; Guard `Annoyed` d=1,09 → `salutation_hostile` « T'as rien a faire ici. » (t=48,423) ; catégorie = lien pour chaque ligne ; aucune ligne d'ambiance (interrupteur 7 seul) ; écarts 24,61 s et 4,12 s (≥ 4 s) ; 1 seule ligne par PNJ ; 2 captures de bulle ; `.ssvsave` intact, 0 Exception |
| `greet --mode off` | 5/5 | 0 ligne `[OfflineAmbiance]` ; `.ssvsave` intact, 0 Exception |
| `ambiance --mode on` | 12/12 | 9 répliques d'ambiance : `metier_thief` ×3, `lieu_exterieur` ×2, `metier_guard` ×2, `metier_drugdealer` ×2 (t 20,15–53,01) ; d 2,34–8,72 u (≤ 9) ; aucun `salutation_*` (interrupteur 9 seul) ; écarts globaux 4,04–4,20 s ; écart minimal par PNJ 12,3 / 16,3 / 16,3 / 20,6 s (≥ 8 s) ; 8 captures de bulle ; `.ssvsave` intact, 0 Exception |
| `ambiance --mode off` | 5/5 | 0 ligne ; `.ssvsave` intact, 0 Exception |
| `fight --mode on` | 5/5 | 5 lignes : 4 avant le combat (salutation DrugDealer `Neutral` d=2,01 « Bonjour. » t=19,513 ; `metier_thief` Thief t=23,567 ; `lieu_exterieur` Bartender t=27,657 ; `metier_guard` Guard t=31,711) puis **1 ligne `evenement_bruit`** (DrugDealer d=5,11 « Quelqu'un a entendu ca ? » t=35,819, après le bruit du coup de hache t=33,818) ; 1er `mute reason=state state=inCombat inCombat=1 goal=Battle` à t=34,611 (Thief), puis DrugDealer (36,824) et Guard (40,238) ; **0 violation** (aucune ligne d'un PNJ après son propre mute combat ; la ligne `evenement_bruit` de DrugDealer est à 35,819, avant son 1er mute à 36,824) ; 28 lignes `mute` au total : 8 `state=inCombat` (3 PNJ) et 20 `state=hidden` (Cannibales) ; joueur mort (14 coups), `.ssvsave` sans `sor.ai`, 0 Exception |
| `probe off` / `probe on` | 0 Exception | 793,7 / 774,4 FPS moy (load 9,3–9,9 → 8,5–9,9), p95 1,53 / 1,61 ms, 0 collecte GC, 16,30 / 13,11 o alloués par image, 0 exception ; ON = salutations=1 + ambiance=1 |
| `friendly` (complément, sans rebuild) | 13/13 | 4 lignes : 2 `salutation_amicale` des clones Hacker `Aligned` (« Content de te voir. » t=15,5 d=0,57 ; « Ca fait plaisir. » t=23,527 d=1,17), 1 `lieu_exterieur` (clone, t=19,513), 1 `evenement_bruit` (clone, t=27,543 d=1,17, « Quelqu'un a entendu ca ? », après 1 coup de hache sur l'ascenseur) ; écarts 4,01 s ; 4 captures de bulle ; 0 combat, joueur vivant, `.ssvsave` intact, 0 Exception |

PerfProbe avant (même build mesure, laisser passer off / on) : 801,5 / 780,0 FPS, 0 GC, 14,7 / 16,0 o/image.
Écart ON/OFF de l'étape 6 : −2,4 % FPS (793,7 → 774,4) et −3,2 o/image (16,30 → 13,11), dans le bruit de la charge
(load ~8–12). Le code par image n'alloue pas (getters + `Dictionary.TryGetValue`) ; les allocations viennent des bulles
créées pendant l'essai (`Say` → objet texte vanilla). Aucune collecte GC dans les deux modes. Pour mémoire, le rejeu
précédent (build `712b1a1b…`, load ~15) donnait 379,4 / 341,9 FPS.

### Test salutation amicale + evenement_bruit (23 déc. 2026, build final `5c21e895…`, session `friendly`, sans rebuild)

Preuve complémentaire pour fermer les deux limites de l'étape 6 (`step6_harness.py --session friendly --wait 34`) :

- préfs : `classic=0 salutations=1 ambiance=1` ; départ du niveau 7 (salle de l'ascenseur, pas d'entrée dans le bâtiment, donc pas de trespass) ;
- **salutation amicale** : touche `2` = FriendPhone de la barre d'objets (slot 2) → 2 clones Hacker du joueur, `Aligned` (`HireUnofficially`) ;
  ils saluent chacun de leur tour : `salutation_amicale` `rel=Aligned` « Content de te voir. » (Hacker#-335388, d=0,57, t=15,5)
  et « Ca fait plaisir. » (Hacker#-336832, d=1,17, t=23,527) ; captures `friendly-on-01-bubble.png` et `friendly-on-03-bubble.png` ;
- **evenement_bruit** : 1 coup de hache sur l'objet ascenseur (bruit fort, volume ≥ 1, au point d'impact ; les clones `Aligned`
  ne sont pas touchés par le corps à corps allié) puis réplique du clone Hacker#-336832 `cat=evenement_bruit` `rel=Aligned`
  d=1,17 « Quelqu'un a entendu ca ? » (t=27,543) ; capture `friendly-on-04-bubble.png` ; écarts des 4 lignes 4,013 / 4,014 / 4,016 s ;
- 13/13 checks (`friendly_greeting_logged`, `noise_line_logged`, `bubble_screenshots`, `category_matches_rel`, `no_combat`,
  `global_gap_ge_4s`, `same_npc_spacing`, `salutation_in_range`, `ambiance_in_range`, `ssvsave_intact`, `ssvsave_no_sor_ai`, `zero_exceptions`, `boot_both_on`) ;
  **0 combat** (4 `mute` = Cannibales `hidden`), joueur vivant, `.ssvsave` intact, 0 Exception ; 0 rebuild (DLL finale `5c21e895…`) ;
- `step6_harness.py` : ajout de la session `friendly` et de `collect(..., seen=None)` (compteur optionnel, comportement inchangé pour les
  autres sessions) → sha256 `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`. Preuves : `proof/friendly-on.*` (10 fichiers : JSON, logs, 7 captures).

### Test fichier absent (23 déc. 2026, build final `5c21e895…`, `greet --mode on --wait 30`)

`repliques.txt` retiré du build final (`StreamingAssets/OfflineAI/`), session `greet --mode on` rejouée, fichier restauré
(sha256 `ca5dc936…` vérifié) :

- log de boot : `[OfflineAI] prefs ... salutations=1 ...` puis `[OfflineAI] textes: fichier absent
  (StreamingAssets/OfflineAI/repliques.txt): aucun texte` ;
- **0 ligne `say`** sur toute la session (aucune bulle), 30 lignes `mute` (la logique d'ambiance tourne sans texte) ;
- **0 Exception**, `.ssvsave` intact, aucune clé `sor.ai` ; `entered` = unlockSeen/unlockDone vrais et 18 réactions `Trespassing`
  (`trespassReact`, t=37,99…) : le joueur est bien entré dans la salle sud ;
- le harnais sort 2 parce que 2 checks attendent une salutation (`salutation_logged`, `bubble_screenshots` faux) : c'est le
  résultat attendu sans fichier de textes ; les 10 autres checks sont vrais.

Preuves : `proof/missing-texts/` (`greet-on.game.log` sha256 `bcc6af16…`, `greet-on.json`, `greet-on.gamescope.log`, `harness.out`).
Le champ `log` de `greet-on.json` garde le chemin d'origine `/tmp/amb8-missing/greet-on.game.log` (supprimé après copie) :
le log de cette session est la copie `proof/missing-texts/greet-on.game.log` (même sha256).
De même, le champ `log` des autres JSON de session garde le chemin d'origine (`/tmp/amb8/...`, ou `/tmp/amb9/...` pour `friendly-on`) :
la copie est `proof/<nom>.game.log`.

## Limites

- **Salutation amicale** : observée en jeu via les clones `Aligned` du FriendPhone (rel=Aligned, session `friendly`) ; les branches
  `Friendly` et `Loyal` (même `SalutationCategory`) ne sont pas distinguées en jeu : aucune sauvegarde de test n'a de PNJ
  `Friendly`/`Loyal` natif envers le joueur. `salutation_neutre` et `salutation_hostile` sont prouvées en jeu.
- **Catégories non observées en session** : `metier_cop`, `metier_slumdweller` (aucun Cop/SlumDweller à portée dans la salle
  sud) ; `lieu_interieur` (les résidents de la salle sud ont une catégorie `metier_*` prioritaire) ;
  `ambiance_calme`/`ambiance_ville`/`ambiance_alerte` (repli). `evenement_bruit` est observé pendant le rejeu du 23 déc.
  (session `fight`, DrugDealer t=35,819, bruit t=33,818, capture `fight-on-swing-04.png`) et dans la session `friendly`
  (clone Hacker#-336832, t=27,543, capture `friendly-on-04-bubble.png`).
- « Une seule bulle active par PNJ » repose sur le test `talkText.isActive && textTimer > 0.05` (bulle vanilla 3 s) et sur
  l'écart global de 4 s ; aucun cas de deux bulles simultanées n'a été observé (écarts mesurés ≥ 4,0 s).
- Les PNJ à plus de 9 u ne parlent pas (portée) ; « silence hors contexte » prouvé par les `mute reason=state` (Cannibales
  `hidden`) et l'absence de lignes hors portée.
- **Étapes 1 à 4 rejouées le 23 déc. 2026 sur le build final 127 patches** (aucun rebuild) : étape 1 (options/IA
  classique : 4 sessions, 17/17 checks), étape 2 (curiosité : `ui1` 13/15, 2 faux attendus : `ssvsave_unchanged_since_seed`
  = autosave connu, `ssvsave_contains_sor_ai` = check brut de présence, false = aucune clé `sor.ai` ; `ui2`, `legacy`,
  `noise-oos` on 13/13 et off 10/10), étape 4 (témoignage + alerte de gang : `ui` 10/10, `legacy` 4/4, `crime` on/off 5/5,
  `gang` on 10/10, off 7/7), 0 Exception ; « quêtes » (`sor.ai.errands`, ligne 5 « Petites envies des civils ») =
  interrupteur seul, aucun comportement en jeu dans ce build. Preuves : `ai-options-step1/proof-replay-127/`,
  `ai-curiosite-step2/proof-replay-127/`, `ai-temoignage-step4/proof-replay-127/` ; détail
  `reports/offline-rebuild-proof.json` → `aiSteps1to4Replay` ; `OPTIM_LOG.md` → ÉTAPE 15.
- Branche `mute reason=combat` (objectif `Battle`/`Flee` sans `inCombat`) non observée : en jeu les PNJ sont déjà
  `inCombat=1` ; le silence en combat est prouvé par 8 lignes `reason=state state=inCombat` (0 violation : aucune ligne d'un
  PNJ après son propre mute combat).
- PerfProbe : un seul essai de 15 s par mode, sous charge extérieure ; chiffres indicatifs, pas une mesure propre.
- Note revue (23 déc.) : les sha256 des harnais dans le JSON sont ceux de la version post-revue (docstring de `gap_checks`
alignée sur les checks réels). `step6_harness.py` a reçu ensuite la session `friendly` + `collect(..., seen=None)` → sha256
  `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17` : les preuves du rejeu (hors `friendly-on.*`) ont été produites avec la version précédente `1559dd62…`, la preuve
  `friendly-on.*` avec la version courante, sur le même build final `5c21e895…`.
- Le dialogue de bavardage (idée 8, interrupteur 8) reste non implémenté (étape 7).

Preuves : `proof/` (83 fichiers : logs de jeu, JSON de session, captures, logs de build et rapports, dont `missing-texts/` et
`friendly-on.*`).
Détail chiffré : `reports/offline-rebuild-proof.json` → `aiSalutationsStep6` ; `OPTIM_LOG.md` → ÉTAPE 14.
