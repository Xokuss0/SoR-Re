# Étape 5 — Idée 4 : « Laisser passer »

Un PNJ en mouvement qui a le joueur devant lui attend au lieu de continuer sa marche.
Interrupteur : `sor.ai.laisserpasser` (défaut 0), page IA du menu F1, ligne « 4. Laisser passer ».
Clé historique `sor.ai.yield` conservée : repli de lecture si la clé canonique est absente, écrite en miroir.

## Code (via `scripts/offline_rebuild/patches.json`, 126 patches, dont 2 pour l'étape 5)

| Patch | Fichier | Effet |
|---|---|---|
| `ai_laisserpasser_movement` | `Movement.cs` | `OfflineYieldBlockedFromPath()` → `OfflineAI.LaisserPasserBlocked(agent)` |
| `ai_laisserpasser_path_hold` | `PathfindingAI.cs` | en tête de `FixedUpdatePathfindingAI`, **avant** le retour anticipé `agent.pathing == 0 || isBlockedByDoor || pathNull || dontWalkGang` : si bloqué → `hasPath = false`, `walking = false` (PNJ non étourdi, non contrôlé), `return` (aucune force de marche) |

**Retrait du patch `ai_laisserpasser_no_push` (v4, 23 déc. 2026)** : ce patch insérait dans `AgentHitbox.TriggerStay` un retour
avant `KnockBackBump` quand `this.agent.movement.OfflineYieldBlocked()` était vrai. Il est retiré : la poussée vanilla n'existe
pas dans ce build (voir « Poussée vanilla » plus bas), donc ce patch n'avait aucun effet sur le joueur ; il ne coupait que
des bumps PNJ × PNJ quand un PNJ était bloqué par le joueur. le `TriggerStay` d'`AgentHitbox.cs` est revenu au code vanilla, sans le bloc de l'étape 5 (0 appel
`OfflineYieldBlocked()` ; les autres patchs d'`AgentHitbox.cs` des étapes antérieures restent en place), la méthode `Movement.OfflineYieldBlocked()` sans appelant est supprimée (`OfflineYieldBlockedFromPath()`
seule conservée), et `LaisserPasserBlocked(agent)` n'a plus de paramètre `fromPath` (trace sans champ `call=`).
L'étape 5 ne revendique rien sur la poussée et ne modifie pas la position du joueur.

`scripts/offline_rebuild/OfflineAI.cs` — détection **v3** (2e essai du correctif, 23 déc. 2026) :
- OFF / IA classique (`Feature`) / `gc.multiplayerMode` / `!gc.serverPlayer` → `false` (vanilla) ; sous `SOR_AI_TRACE=1` seulement, l'OFF calcule et trace `near`, sans jamais geler ;
- PNJ seulement (`agent.isPlayer == 0`), vivant, ni étourdi, ni en saut, ni `bouncy`, hors objectifs `Battle`/`Flee`/`FleeDanger` ;
- **évalué à chaque appel**, sans cache de décision : la fenêtre de marche devant le joueur ne dure qu'une image (les objectifs vanilla coupent le chemin à 0,96 u et laissent le PNJ finir sur sa vitesse) ; l'ancien cache de 0,1 s ratait cette fenêtre. Le dictionnaire `yieldNextCheck` ne sert plus qu'à limiter la trace (une ligne par `YieldCheckInterval` = 0,1 s et par changement d'état) ;
- `moving = agent.pathing == 1 || agent.pathfindingAI.hasPath || rb.velocity² > YieldMoveSpeedSqr` (`YieldMoveSpeedSqr = 0.04f`, soit vitesse > 0,2 u/s : le glissé après arrêt du chemin compte comme mouvement) ; un PNJ inactif (ni chemin ni vitesse) n'est **jamais** gelé et ne compte pas comme hold ;
- direction voulue : `finalDestPosition` si c'est un point réel (non nul, différent de la position), sinon `pathfindingAI.dir`, sinon `rb.velocity` (la course `goal=Follow` de niveau 7 laisse `finalDestPosition` à zéro : `Movement.PathStop()` l'efface et l'objectif `GoalPathToObject` s'arrête à 0,96 u) ;
- règle : `moving && (d ≤ 0,8 || (d ≤ 1,1 && dot ≥ 0,35))` — au contact (≤ 0,8 u) sans test de direction, au-delà seulement si le joueur est devant la direction de déplacement (cône ~70°) ;
- trace : `[OfflineLaisserPasser] hold|near t=… agent=… pos=… d=… dot=… dest=… moving=0|1 pathing=… has=… null=… goal=… fdp=… vel=…` sous `SOR_AI_TRACE=1` (une ligne par contrôle ; `hold` = gelé, `near` = à ≤ 1,6 u non gelé).

**Essai 1 (échec, 0 hold)** : contrôle appelé à chaque image mais avec l'ancienne règle `moving = pathing == 1 || hasPath` et direction = `finalDestPosition`/`dir` seulement, évaluée toutes les 0,1 s. Trace : la course se fait en `goal=Follow` (sous-objectif `GoalPathToObject`), `finalDestPosition` vaut (0,0), `dot=0` ; le sous-objectif se termine à 0,96 u (`pathing=0`, `has=0`, `null=1`) et le PNJ glisse jusqu'au contact. Aucun hold, échec du critère. Essai 1 non archivé (ses logs /tmp ont été supprimés) : ses chiffres ne sont pas repris dans les livrables. L'essai 2 ajoute la vérification à chaque appel, la direction par vitesse et `moving` par vitesse.

**Ancienne version v2 (remplacée)** : contrôle placé après le retour anticipé (jamais atteint pendant la marche), `moving` sans la vitesse, `finalDestPosition` seul → 87/94 lignes `hold` au contact, `moving=0`, `dot=0`, dont un faux positif `hold_walker_moving` (ligne à d=0,08 après le début du combat). Preuves : `proof/` (v2).

**Nettoyage v3 (23 déc. 2026, après la revue)** : `yieldBlockedCache` renommé `yieldPrevBlocked` (dernière décision
par PNJ pour la trace seulement) ; seuil de vitesse nommé `YieldMoveSpeedSqr` ; limiteurs communs `RatePending` /
`RatePassed` / `RateStamp` et `TryConsumeFor` ; `AmbianceMute` utilise `AmbianceStateName`. Sortie de trace inchangée
hors champ `call=` retiré en v4.

## Poussée vanilla : inexistante dans ce build (vérifié dans le code et à la mesure)

- `AgentHitbox.TriggerStay` (`src/raw/Assembly-CSharp/AgentHitbox.cs` l. 3686-3750) : `if (this.agent.isPlayer != 0 || ...) return;`
  → la hitbox du joueur ne bump jamais personne ; `if ((agent.isPlayer != 0 && !this.agent.oma.mindControlled) || ...) return;`
  → un PNJ qui touche le joueur retourne avant tout bump ; la ligne
  `if (!agent.tempDontMove && (agent.isPlayer == 0 || !this.agent.oma.mindControlled)) agent.movement.KnockBackBump(this.agent, 1.5f, this.agent);`
  est fausse pour le joueur (`agent.isPlayer != 0` ; `mindControlled` = capacité Hacker seulement). `KnockBackBump` (`Movement.cs` l. 1030) est le seul appel de bump.
- `Physics2DSettings.asset` : pas de collision Agents(20) × Agents(20) (row 20 = `0x40e083c8`, bits 3,6,7,8,9,15,21,22,23,30 → bit 20 = 0) → aucun contact physique joueur/PNJ ; les deux ont un `CircleCollider2D` solide r 0,24 sur la couche 20.
- Mesures OFF (rejeu v4, build final 126 patches) : `maxDispBeforeFight` = 0,0 u (corridor) et 0,039 u (passage) ; 0 hold ; near min corridor DrugDealer 0,22 / Guard 0,72 / Thief 0,86 ; passage Thief 0,07 u (chevauchement) sans déplacer le joueur. En ON : 0,0 u (corridor) et 0,034 u (passage). Seul déplacement mesuré : le knockback du premier coup de mêlée.
- Conséquence : **la poussée n'existe pas dans ce build vanilla** ; le patch `ai_laisserpasser_no_push` est retiré (v4). Le bénéfice mesurable de l'étape 5 = le PNJ en mouvement s'arrête devant le joueur (lignes `hold`, force de chemin coupée) au lieu de venir le chevaucher.

`scripts/offline_rebuild/OfflineOptions.cs` : clé dans `FeatureKeys`, repli lecture `sor.ai.yield`, miroir écriture, ligne 4 de la page IA.

## Harnais

`step5_harness.py` (headless gamescope 1280×800, HOME isolé, sauvegarde niveau 7) :

- `--session ui` : page IA (défaut 0, bascule, miroir, « Valeurs par défaut », IA classique, persistance).
- `--session legacy` : `sor.ai.yield=1` sans clé canonique → boot `laisserpasser=1`, bascule UI écrit les deux clés.
- `--session corridor --mode on|off [--offset X,Y] [--tag TAG] [--wait 24|26]` : le joueur entre dans le bâtiment sud, fait du bruit (coup de hache sur le mur nord) pour que le résident (DrugDealer) signale `Trespassing` à sa position, puis il reste sur place (`--offset 0,0`) ou à `X,Y` du point de bruit (`--offset -0.80,-0.30 --tag=-inpath` : 0,85 u devant le point de bruit, dans le passage fenêtre → bruit) ; le résident, le Thief et le Guard arrivent (objectif `Follow`). Position du joueur suivie par le blob de l'écran vert (caméra), ancrée sur le bruit `Trespassing` (±0,3 u) ; la distance réelle joueur-PNJ vient de la trace `d=`.
  Horloges : la trace `t=` est l'horloge du jeu (`Time.time`), la piste `track[i][0]` est en secondes depuis le début de la piste. Le harnais les aligne par le compteur de holds de chaque échantillon (`track[i][5]`) : `clockOffsetLower`/`clockOffsetUpper` encadrent le décalage, `tFirstBigStepGameLower` = borne basse de l'heure du 1er coup reçu (début du combat). Si le joueur n'est pas déplacé (`tFirstBigStep = null`), l'ordre « avant le combat » se vérifie dans le journal de jeu : toutes les lignes `hold` précèdent les lignes `SETRELHATE` (début des hostilités).
  Checks ON : `hold_walker_moving` = au moins 1 ligne `hold` avec `moving=1`, `d > 0,8 u` et `t < tFirstBigStepGameLower` (avant le combat) ; `player_not_pushed_before_fight` = déplacement du joueur < 0,45 u avant le 1er coup. OFF : `vanilla_no_hold`, `vanilla_player_static`, et pour `--offset` `vanilla_reaches_contact` (un PNJ arrive à ≤ 0,45 u du joueur).
- `--session probe --mode on|off --name NAME` : PerfProbe build mesure, 15 s, `SOR_BENCH_ALLOC=1`.

Note : les sha256 des harnais dans le JSON sont ceux de la version post-revue du 23 déc. (inchangés en v4 : `step5_harness.py` `ec3feb0e…`, `step6_harness.py` `9ad71758…`).

Reproduction (depuis la racine du dépôt) :

```bash
python3 scripts/stage_unity_project.py && python3 scripts/complete_unity_project.py
python3 scripts/unity_validate_and_build.py --skip-validation
python3 scripts/complete_unity_project.py --measurement && python3 scripts/unity_validate_and_build.py --skip-validation --build-profile measurement
python3 scripts/complete_unity_project.py   # remet la copie de travail en profil final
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

`proof-v4/` contient les preuves de la version v4 (88 fichiers : captures, logs de jeu, JSON de session, sorties du harnais,
logs de build, stage et sortie `complete`, `sessions.log`, `regression/` 28 fichiers) ; `proof-v3/` = preuves v3 (127 patches) ;
`proof/` = preuves v2. Les champs `log` des JSON de session gardent le chemin d'origine (`/tmp/step5/...`, supprimé après copie) :
le log de chaque session est la copie `proof-v4/<nom>.game.log`.
Détail chiffré : `reports/offline-rebuild-proof.json` → `aiLaisserPasserStep5` ; `OPTIM_LOG.md` → ÉTAPE 13.

## Résultats v4 — rejeu du 23 déc. 2026 (UTC) sur le build final 126 patches

Builds : final DLL `c012637e…` (8 638 976 o, arbre 347 389 172 o, `passed`, 126/126 patches) ; mesure DLL `1dc7906f…` (8 670 208 o, arbre 347 420 183 o, `passed`, 126/126). Copie de travail régénérée par `stage_unity_project.py` + `complete_unity_project.py` (export intact ; `complete` relancé : 0 fichier changé, 126/126 patchs). Sessions `ui`, `legacy`, `corridor*` : build final ; `probe` : build mesure.

| Session | Checks | Joueur avant le 1er coup | PNJ (trace `d=`) | Hold `moving=1` avant combat, d > 0,8 |
|---|---|---|---|---|
| `corridor --mode off` (vanilla) | 8/8 | 0,0 u | near min : DrugDealer 0,22 ; Guard 0,72 ; Thief 0,86 | 0 (0 hold) |
| `corridor --mode on` | 8/8 | 0,0 u | hold : 17 lignes, 2 PNJ (DrugDealer, Thief), d 0,50–1,09, dot ≥ 0,97 ; near min : Thief 0,48, DrugDealer 1,06, Guard 1,09 | **9 lignes** (2 PNJ), d 0,83–1,09, dot 1,00, t 25,25–29,05, vitesse 0,27–1,96 u/s |
| `corridor --mode off --offset -0.80,-0.30 --tag=-inpath` | 9/9 | 0,039 u | near min : Thief 0,07 ; DrugDealer 0,35 ; Guard 0,96 | 0 (0 hold) |
| `corridor --mode on --offset -0.80,-0.30 --tag=-inpath` | 8/8 | 0,034 u | hold : 21 lignes, 3 PNJ (DrugDealer, Guard, Thief), d 0,11–1,09, dot ≥ -0,96 (contact) ; near min : Thief 0,02, DrugDealer 0,43, Guard 1,05 | **11 lignes** (3 PNJ), d 0,81–1,09, dot ≥ 0,97, t 25,34–34,57, vitesse 0,22–3,65 u/s |
| `ui` | 10/10 | — | — | — |
| `legacy` | 4/4 | — | — | — |
| `probe off` / `probe on` (build mesure) | 0 exception | — | — | 598,4 / 586,7 FPS moy, 0 GC, 21,4 / 23,5 o/image (load ~9,7–12,6) |

Lecture : en ON, les PNJ qui arrivent sur le joueur sont tenus en mouvement à 0,81–1,09 u avant le contact (9 lignes corridor,
11 lignes passage, `dot` ≥ 0,97), puis tenus jusqu'au contact (d ≤ 0,8) tant que le combat n'a pas commencé. Ce sont des PNJ
en glisse (`pathing=0`, `finalDestPosition` déjà effacé par `PathStop`, direction = `rb.velocity`) : la tenue les ralentit puis
les arrête, mais la distance peut encore dériver pendant la glisse (corridor : Thief d=1,08 à t=25,253 → d=0,50 à t=34,153 ;
passage : DrugDealer 1,09 → 0,44, Guard 1,09 → 1,05, Thief 0,11 à t=34,820). En OFF (vanilla), aucun hold : les PNJ arrivent au
contact (Thief 0,07–0,86 u) sans déplacer le joueur. Après le début du combat, la règle ne s'applique plus (exclusion des
objectifs de combat).

Zéro faux positif : 0 ligne `hold` avec `moving=0` (0/17 corridor, 0/21 passage) ; les 20 lignes `hold` `moving=1` à d > 0,8
sont toutes avant le combat — corridor-on : toutes les lignes `hold` (257–462, t 25,25–34,15) précèdent les lignes `SETRELHATE`
(497–504), `tFirstBigStep` null car le joueur n'est pas déplacé avant sa mort ; passage : les 11 lignes walker sont à
t 25,34–34,57 < borne basse 36,92 et la dernière `hold` (ligne 476) précède `SETRELHATE` (494–500). L'ancien faux positif
(ligne `moving=0` comptée à cause du décalage d'horloges) est supprimé.

## Régression étapes 1, 2, 4, 6 sur le build final 126 patches

Sessions UI/legacy des harnais inchangés (`proof-v4/regression/`, détail `regression/regression.log`) :
étape 1 sessions 1/2/3 rc=0 (9/9, 3/3, 2/2) ; étape 2 `ui1` rc=2 (13/15 : 2 faux attendus connus du harnais,
`ssvsave_unchanged_since_seed=false` et `ssvsave_contains_sor_ai=false`, aucune clé `sor.ai` dans `.ssvsave`),
`ui2` + `legacy` rc=0 (1/1, 3/3) ; étape 4 `ui` 10/10, `legacy` 4/4 ; étape 6 `ui` 13/13, `legacy` 4/4 ; 0 Exception.
Limite : sessions fonctionnelles en jeu non rejouées sur 126 (faites sur 127 : voir `aiSteps1to4Replay`, `aiSalutationsStep6`).

## Limites v4

- **Poussée vanilla : inexistante** (ci-dessus). Aucune revendication de suppression de poussée ; l'étape 5 ne change pas la position du joueur.
- **Tenue pas un arrêt net** : le PNJ glisse encore avant de s'immobiliser (valeurs ci-dessus) ; contact ≤ 0,8 tenu tant que la vitesse > 0,2 u/s, y compris quand le PNJ s'éloigne (Thief d=0,11, dot=-0,96 en passage).
- **Fenêtre `pathing=1` très courte** : le sous-objectif vanilla coupe le chemin à 0,96 u ; les lignes walker sont en glisse (`pathing=0`, direction = vitesse).
- **Après le combat** : la règle s'arrête (objectifs `Battle`/`Flee`/`FleeDanger`) ; near min ON Thief 0,48 u corridor / 0,02 u passage ; OFF 0,86 / 0,07 u.
- **Joueur tué à chaque session corridor** (Melee corridor, BulletNormal passage) ; en OFF le joueur reste immobile avant le 1er coup (0,0 / 0,039 u). En corridor-on `tFirstBigStep` est null (suivi écran constant 636,260) : l'ordre avant combat est vérifié par le journal (`SETRELHATE`).
- **PerfProbe** : 1 essai de 15 s par mode sous charge système (load1 ~9,7–12,6) ; écart ON/OFF dans le bruit, pas une mesure propre.
- **Position joueur par blob écran** : dérive possible 0,2–0,35 u ; la distance réelle vient de la trace `d=`.
- **Régression** : UI/legacy seulement sur 126 (fonctionnel sur 127).
