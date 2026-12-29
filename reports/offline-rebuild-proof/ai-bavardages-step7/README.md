# Étape 7 — Idée 8 : bavardages entre voisins (`sor.ai.chatter`)

Interrupteur dans la page IA du menu F1 (défaut 0) : ligne 8 « Bavardages entre voisins ».

- Deux PNJ non joueurs **inactifs** à 3 u ou moins échangent une réplique `bavardage_ouverture` puis, 1,2 s plus tard,
  une réplique `bavardage_reponse` (bulle 3 s vanilla via `Agent.Say`).
- Jamais le joueur, jamais en combat, jamais en multijoueur, une seule bulle active par PNJ.
- Premier échange au moins 8 s après le chargement du niveau (`Time.timeSinceLevelLoad >= 8`), puis délai aléatoire
  8–18 s par paire avant chaque nouvel échange, cooldown de 30 s par PNJ, écart global de 6 s entre deux échanges.
- Texte dans `StreamingAssets/OfflineAI/repliques.txt` (`categorie|texte`), inchangé : 40 répliques / 16 catégories
  (sha256 `ca5dc9368c646e8d31a93c0ed5107736323e4092a8b2012fbb97db4905e769ff`), dont 3 `bavardage_ouverture` et
  3 `bavardage_reponse` ajoutées à l'étape 6. Fichier ou catégorie absent → aucune bulle, pas de crash.
- Aucun champ `.ssvsave` (préférence uniquement), aucun trafic réseau, code désactivé si `gc.multiplayerMode`.

## Code (via `scripts/offline_rebuild/patches.json`, 127 patches à la date du build)

| Patch | Fichier | Effet |
|---|---|---|
| `ai_chatter_tick` (nouveau, 127e) | `Agent.cs` | `OfflineAI.ChatterTick(this);` dans `Agent.AgentUpdate()`, juste après `OfflineAI.AmbianceTick(this);` |
| `ai_ambiance_tick` (étape 6) | `Agent.cs` | reçoit `"allow_partial_new": true` pour rester idempotent (sinon `complete_unity_project.py` échoue au 2e passage : `missing_anchor`). Texte du patch inchangé. |

`scripts/offline_rebuild/OfflineAI.cs` :
- `PrefChatter = "sor.ai.chatter"`, getter `Chatter` (faux si `sor.ai.classic=1`, si la clé stockée est 0, si
  `!gc.serverPlayer` ou `gc.multiplayerMode`) ; `Reload()` lit `sor.ai.chatter` ; ligne de boot
  `[OfflineAI] prefs ... chatter=0|1 ...`.
- Constantes : `ChatterPairRange = 3`, `ChatterMinDelay = 8`, `ChatterMaxDelay = 18`, `ChatterCooldown = 30`,
  `ChatterPollInterval = 0.25`, `ChatterReplyDelay = 1.2`, `ChatterGlobalGap = 6`.
- `ChatterTick(Agent caller)` : retour immédiat si `Chatter` est faux (OFF = vanilla : aucun scan, aucune bulle) ;
  un seul directeur : le premier appelant qui atteint l'échéance (`chatterNextScan`) fait un scan toutes les 0,25 s
  (aucune allocation par image : `chatterIdle` réutilisée, dictionnaires `chatterPairNext` / `chatterAgentNext`
  vidés au-delà de 512 entrées).
- `ChatterEligible` : PNJ seulement (`isPlayer == 0`, ni mort/fantôme, ni `objectAgent`, `brain.active`), pas
  endormi/étourdi/gelé/caché/assis, `!inCombat`, objectif ≠ `Battle`/`Flee`/`FleeDanger`, inactif (`pathing != 1`
  et pas de `pathfindingAI.hasPath`), `!ChatterBubbleBusy` (`talkText.isActive && textTimer > 0.05`).
- Paire : la première fois qu'une paire ≤ 3 u est vue, `next = chatterLevelStart + Random(8, 18)` (soit un délai de
  8–18 s après le chargement) et trace `pair`. À l'échéance : ouverture (`a.Say`), puis `chatterPendingReply`
  (réponse à +1,2 s). Après l'ouverture : `chatterAgentNext[a] = chatterAgentNext[b] = Time.time + 30`,
  `chatterPairNext[paire] = Time.time + Random(8, 18)`, `chatterNextExchange = Time.time + 6`.
- `ChatterDeliverReply` : réponse seulement si le répondant et l'ouvreur sont encore valides ; sinon trace `cancel`
  `reason=state` (répondant plus éligible/occupé) ou `reason=range` (plus à ≤ 3 u) ; la paire et le cooldown restent
  armés (pas de nouvel essai avant 8–18 s).
- `ChatterTick` : si le joueur est mort ou fantôme avec une réponse en attente, la réponse est annulée et l'état
  (`chatterPendingReply`, échéance, agent, partenaire, texte) est effacé ; trace `cancel … reason=dead` (l'ancien
  retour anticipé laissait la réponse bloquée). L'état est aussi effacé sans trace si l'option est coupée ou si le
  contrôleur de partie devient invalide (`!serverPlayer`, multijoueur).
- Trace (sous `SOR_AI_TRACE=1` seulement) : `[OfflineBavardage] pair t= a= b= d= next=`,
  `[OfflineBavardage] say t= sinceLoad= agent= partner= kind=ouverture|reponse cat=bavardage_* d= text=`,
  `[OfflineBavardage] cancel t= agent= reason=state|range|dead`.

## Builds (2 profils, 127/127 patches, 24 déc. 2026)

| Profil | Rapport | DLL Assembly-CSharp | Taille arbre |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed, 00:50:57Z) | `b318439cb1d503cea17d8849925e3381e8be22aafe24482278b888454d129f90` (8 643 072 o) | 347 392 756 o |
| mesure | `reports/unity-linux-build-measure.json` (passed, 00:56:06Z) | `9b8fc2d037b0b92070bf34b21445655c3bb9f0c390cc9f74da275364e1e8415c` (8 673 792 o) | 347 423 767 o |

`stage_unity_project.py` + `complete_unity_project.py` : 127/127 patches appliqués ; 2e passage de `complete` :
`already_applied` (idempotent). Retour au profil final fait après le build de mesure. Logs : `proof/build-final.log`,
`proof/build-measure.log`, `proof/complete-final.log`, `proof/complete-measure.log`, `proof/complete-back-final.log`.
Copies des rapports : `proof/unity-linux-build.json`, `proof/unity-linux-build-measure.json`.

## Outil de vérification

`step7_harness.py` (sha256 `1a2fb87ac1994443bbaabeaeb1041b16ce03a16fe9cf931895bbe74b241f41c4`,
headless gamescope 1280×800, HOME isolé, sauvegarde niveau 7, `SOR_BAVARDAGE_PROOF=<dir>`) réutilise
`step6_harness.py` (inchangé, sha256 `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`) :

- `--session chatter --mode on|off [--wait 82]` : entrée dans le bâtiment sud (`enter_building` de l'étape 6) puis
  attente sans déplacement ; capture à chaque nouvelle bulle.
- `--session ui` : page IA (défauts, IA classique Oui→Non, ligne 8 on/off/on, « Valeurs par défaut », final).
- `--session probe --mode on|off --name NAME` : PerfProbe build mesure, 15 s, `SOR_BENCH_ALLOC=1`.

Régression : sessions étape 6 rappelées avec `SOR_AMBIANCE_PROOF=proof/regression`.

## Résultats

### Bavardages ON (`chatter --mode on --wait 82`, prefs `classic=0 chatter=1`, run retenu `/tmp/step7/c6` → `proof/`)

13/13 checks, rc=0 (`proof/chatter-on.json`). Trace (`proof/chatter-on.game.log`) :

| t | Ligne |
|---|---|
| 20,479 | `pair a=Gangbanger#-328974 b=Gangbanger#-331862 d=0.10 next=16.63` |
| 20,735 | `say sinceLoad=20.74 … kind=ouverture cat=bavardage_ouverture d=0.22 text=Il parait que ca bouge dans le coin.` |
| 21,993 | `cancel agent=Gangbanger#-331862 reason=state` |
| 51,669 | `say sinceLoad=51.67 … kind=ouverture … d=0.38 text=Temps bizarre aujourd'hui, non ?` (`chatter-on-02-bubble.png`) |
| 52,923 | `say sinceLoad=52.92 … kind=reponse cat=bavardage_reponse d=0.68 text=J'ai rien vu, moi.` (`chatter-on-03-bubble.png`) |
| 99,915 | `pair a=Gangbanger#-330418 b=Gangbanger#-331862 d=0.34 next=15.13` |
| 100,167 | `say sinceLoad=100.17 … kind=ouverture … d=0.37 text=Il parait que ca bouge dans le coin.` (`chatter-on-04-bubble.png`) |
| 101,428 | `cancel agent=Gangbanger#-331862 reason=state` |

- 4 `say` = 3 ouvertures + 1 réponse, 0 réponse orpheline, catégories = `bavardage_ouverture` / `bavardage_reponse` seulement.
- Écarts entre échanges : 30,934 s et 48,498 s (≥ 6 s) ; même paire `#-328974+#-331862` : 30,934 s (≥ 30 s) ;
  premier échange à 20,74 s après le chargement (≥ 8 s) ; distances 0,10–0,68 u (≤ 3 u) ; 0 PNJ parle sous sa propre bulle.
- Joueur vivant, `.ssvsave` intact et sans clé `sor.ai`, 0 Exception.
- 3 captures `chatter-on-02/03/04-bubble.png` (joueur dans la salle sud) : **aucune bulle visible à l'écran** ; les deux
  `Gangbanger` sont hors champ, sous le bord sud. La bulle 3 s est prouvée par la trace `say` (appel `Agent.Say`), pas
  par l'image ; le check `bubble_screenshots` du harnais teste seulement `len(shots) >= 2`.
- Essai complémentaire `--south 4 --wait 62` (`proof/chatter-on-south4.*`, rc=0, 13/13) : même couple, échange complet
  — ouverture t=55,702 « Il parait que ca bouge dans le coin. » puis réponse t=56,955 « M'en parle pas. » (d=1,23) ;
  1er échange t=20,798 « Tu as vu ce qui se passe en ville ? » puis `cancel t=22.051 agent=Gangbanger#-331862
  reason=state` ; écart même paire 34,904 s ; captures `chatter-on-south4-02/03.png` : toujours **aucune bulle visible**
  (couple sous le bord sud). 1 essai, pas de fichier `.out` pour cet essai.
- Essais non retenus (`/tmp/step7/c1..c5`, supprimés) : avec `--south` (déplacement vers le sud) ou d'autres attentes,
  les réponses sont annulées (`reason=state`) ; le run retenu est `c6`.

### Bavardages OFF (`chatter --mode off`, prefs `classic=0 chatter=0`)

5/5 checks, rc=0 (`proof/chatter-off.json`) : boot `chatter=0`, **0 ligne** `[OfflineBavardage]`, `.ssvsave` intact,
0 Exception = vanilla.

### UI (`ui`)

11/11 checks, rc=0 (`proof/ui.json`) : aucune clé `sor.*` par défaut ; `sor.ai.chatter=1` après la ligne 8, `0`
après re-bascule, `1` à nouveau ; « Valeurs par défaut » → tout à 0 + `sor.ai.classic=1` ; final
`classic=0 chatter=1`. Captures `ui-01-ia-defaults.png`, `ui-02-chatter-on.png` (ligne 8 « Bavardages entre voisins » =
Oui), `ui-03-reset.png`, `ui-04-final.png`. Checks `texts_40_16` (texte inchangé).

### PerfProbe (build mesure, 15 s, `SOR_BENCH_ALLOC=1`)

| Mode | FPS moy | ms moy | p95 | p99 | alloc o/img | frames alloc | GC | pause GC | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|---|
| OFF (`probe7-off`) | 350,50 | 2,832 | 4,314 | 6,010 | 22,68 | 348 / 5 259 | 0 | 0 | true | 0 |
| ON (`probe7-on`) | 577,94 | 1,718 | 2,898 | 4,322 | 20,80 | 321 / 8 671 | 0 | 0 | true | 0 |

Charge système au moment des essais : 13,8→15,6 puis 15,6→15,3. L'écart est dominé par la charge (ON plus rapide que
OFF) ; 0 GC, 0 pause, aucune allocation par image attribuable au bavardage.

### Régression étape 6 (même build final, `proof/regression/`, 60 fichiers)

| Session | Résultat | Détail |
|---|---|---|
| `ui` | 13/13, rc=0 | page IA + Ambiance, `texts_40_16`, reset |
| `legacy` | 4/4, rc=0 | `sor.ai.greetings`/`ambient` → clés canoniques |
| `greet-on` | 12/12, rc=0 | 3 salutations, écarts 19,63 / 7,21 s |
| `greet-off` | 5/5, rc=0 | 0 ligne `[OfflineAmbiance]` |
| `ambiance-on` | 12/12, rc=0 | 9 répliques, écarts 4,02–4,19 s |
| `ambiance-off` | 5/5, rc=0 | 0 ligne |
| `fight-on` | 5/5, rc=0 | 5 lignes, 0 violation combat, joueur mort |
| `probe6-off` | rc=0 | 546,07 FPS, 25,53 o/img, 0 GC, 0 Exception |
| `probe6-on` | rc=0 | 427,73 FPS, 28,99 o/img, 0 GC, 0 Exception, load 12,5→17,2 |

0 Exception sur toutes les sessions.

## Limites

- **Un seul couple de PNJ inactifs ≤ 3 u observé** dans la sauvegarde de test (niveau 7) : deux `Gangbanger`
  (`#-328974`/`#-331862`, puis `#-330418`/`#-331862`), situés sous le bord sud de l'écran. Aucun autre type de PNJ
  n'a été vu bavarder.
- **Réponses annulées** (`cancel … reason=state`) : 2 sur 3 ouvertures. La trace ne distingue pas la cause exacte
  (bulle vanilla en cours, déplacement, combat…) ; `reason=range` n'a jamais été observé. Les raisons sont testées
  dans le code mais pas couvertes en jeu par une preuve dédiée.
- **Aucune bulle visible sur les captures** (`chatter-on-0x-bubble.png` et `chatter-on-south4-0x.png`) : le couple est
  hors champ, sous le bord sud. La bulle 3 s est prouvée par la trace `say` (appel `Agent.Say`), pas par l'image ;
  `bubble_screenshots` du harnais = `len(shots) >= 2`.
- **Délai 8–18 s par paire** : jamais observé comme écart effectif ; pour une même paire, le cooldown de 30 s par PNJ
  (appliqué aux deux membres) le remplace (écarts observés 30,934 s et 34,904 s). Le 8–18 s sert au 1er échange
  (`chatterLevelStart + Random(8,18)`) et aux nouvelles paires.
- **Silence en combat** du bavardage non testé en jeu : la session `fight-on` de régression tourne avec
  `chatter=0, salutations=1, ambiance=1`. Seule la lecture du code (`!inCombat`, objectif ≠ `Battle`/`Flee`/`FleeDanger`)
  le couvre. `reason=range` jamais observé ; la cause exacte des `cancel reason=state` (tous sur `Gangbanger#-331862`
  à ~1,2 s après l'ouverture) n'est pas tracée.
- **PerfProbe sous charge** (load ~14–15, autres processus) : un seul essai de 15 s par mode, chiffres indicatifs.
- **Concurrence de dépôt** : pendant cette passe, un autre agent a ajouté 4 patches « errands » (idée 5) dans
  `patches.json` (131 patches) et `OfflineAI.cs` (`ErrandsTick` et suivants), et a réécrit `reports/unity-repairs.json`.
  Le code bavardage est inchangé dans l'arbre courant, mais **les builds livrés et toutes les preuves ci-dessus
  portent sur le build 127 patches** (bavardage seul : DLL `b318439c…` finale, `9b8fc2d0…` mesure). L'arbre source
  actuel (131 patches) n'a pas été recompilé dans cette passe ; un rebuild est nécessaire pour livrer errands.
  `reports/offline-rebuild-proof.json` → `aiBavardagesStep7` décrit cet état.
- **Fichiers de preuve** : le champ `log` des JSON de session garde le chemin d'origine `/tmp/step7/...` (sandbox
  supprimé après copie) ; la copie est `proof/<nom>.game.log` (même sha256).
  `proof/sessions.log` vient de la passe de mise au point (c1–c5 ; `chatter-on rc=2` = essai abandonné) ; la ligne
  finale ajoutée note le run retenu `c6` (`rc=0`, 13/13). `proof/chatter-on.out` vient aussi de cette passe antérieure
  (sortie d'un essai abandonné) ; le run retenu `c6` est dans `proof/chatter-on.json` et `proof/chatter-on.game.log`
  (sha256 `6c64f12465c7d54f6bf0735c6c1263facb3ef50226b336364a49403709e9ca1e`).
- **JSON `buildProfiles`** de `reports/offline-rebuild-proof.json` : non mis à jour depuis l'étape 5 (reste 125/125),
  comme aux étapes 5 et 6 ; les builds de cette étape sont dans `aiBavardagesStep7.builds`.

## Preuves

`proof/` : 102 fichiers — 42 à la racine (`chatter-on.*`, `chatter-on-south4.*`, `chatter-off.*`, `ui-01…04.png`, `probe7-off.*`, `probe7-on.*`,
logs de build et de complétion, copies des rapports de build, `sessions.log`) et `regression/` (60 fichiers : `ui`,
`legacy`, `greet-on/off`, `ambiance-on/off`, `fight-on`, `probe6-off/on`, avec JSON, `.out`, logs, captures et
`probe6-*.result.json`). Détail chiffré : `reports/offline-rebuild-proof.json` → `aiBavardagesStep7` ;
`OPTIM_LOG.md` → ÉTAPE 16.
