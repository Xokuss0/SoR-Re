# Étape 7 — Idée 5 : petites envies des civils (`sor.ai.errands`)

> Document **généré** depuis `reports/offline-rebuild-proof.json` (clé `aiErrandsStep7`) par `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`. Ne pas modifier à la main : modifier le JSON puis relancer le générateur ; `--check` vérifie SHA256, MD5, compteurs et mentions périmées.

## Résumé

- **Interrupteur** : `sor.ai.errands`, ligne 5 (page IA), défaut 0, miroir désactivé, inchangé depuis l'étape 1.
- **Preuves en jeu** : 10 sessions errands (240/240 checks) + 8 sessions de régression (67/67 checks) ; **39 courses terminées**, dont **38 avec trace `home`** ; la course de `errands-off-on-return` se termine par `GoalIdle` après coupure (sans trace `home`). **0 `return_timeout`, 0 `return_cut`, 0 `abort`** sur les runs retenus.
- **Preuves (fichiers)** : **216 fichiers** dans `proof/` = 163 à la racine + 53 dans `regression/` ; manifeste : 215 fichiers hachés (SHA256 + MD5 + taille) + `sessions.log` généré et comparé par régénération.
- **Builds** : final `2a75337b…` (39 err / 2842 warn, 2026-12-28T09:29:53Z) ; mesure `bac06eac…` (39 err / 2874 warn, 2026-12-28T09:34:44Z) ; cam `9261fbc3…` (39 err / 2842 warn, 2026-12-28T09:39:05Z, source `OfflineCam.cs` `f0940042…`).
- **Code** : `OfflineAI.cs` sha256 `8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc` (logique errands extraite) ; `OfflineErrands.cs` sha256 `ee237376624b1cb3dc155b4ac27e9ffa1e18cd9d6db4ddc24346f8f3b9662c83` (module extrait, etat encapsule, `CancelForDisabled()`) ; `patches.json` sha256 `735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a` (132 patches, 5 patches errands adaptés vers `OfflineErrands`) ; harnais `errands_harness.py` sha256 `29176e5ee16caddd34884c0d33306ea7353881117a21a9e8797c8fcbab1efe7a`.

## Périmètre

Etape 7 = idee 5 : petites envies des civils (sor.ai.errands, page IA ligne 5, defaut 0). Un civil inactif en goal Idle (sans employeur,
hors combat/fuite/quetes, immobile, isPlayer == 0) part rarement faire une course vanilla (UseToilet, UseATM, GetDrink, GetSupplies,
GetDrugs) vers une cible reelle a 2,5-10 u, la fait comme le vanilla (GoalDoJob + GoalBodyguardedDesire), puis rentre a son point d'idle et
reprend son idle. UseATM accepte ATMMachine et les vrais distributeurs (PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
CapsuleMachine, LoadoutMachine, AugmentationBooth). Une seule course a la fois, delai 18-45 s par civil, cooldown 70-160 s par civil, ecart
global 18-35 s, abandon propre si cible invalide ou etat change, 25 s max ; retour maison garanti (agentActive garde jusqu'au retour : goal
Idle + pathing == 0 + dHome <= 0,6 u, ou 25 s max ; trace home / return_timeout). Passe du 27 dec. 2026 : le retour est coupe a l'instant si
l'etat du civil change (nouveau job, combat/fuite/arrestation, quete, employeur/prisonnier, objectAgent/disparu) : agentActive relache,
trace return_cut reason=state|combat|quest|job, sans attendre les 25 s ; seul OfflineAI.cs change (patches.json reste a 132). Passe du 27
dec. 2026 (fusion TryStart) : les boucles objets et vendeurs dupliquees de ErrandTryStart sont fusionnees en une seule boucle (meme
selection, aucune allocation) ; seul OfflineAI.cs change (patches.json reste a 132). Passe du 27 dec. 2026 (preuve des distributeurs) :
sessions niveau 10 (graines 5008, 5048, 5031) observant UseATM sur CapsuleMachine, LoadoutMachine et AugmentationBooth (PawnShopMachine deja
observe). Passe du 27 dec. 2026 (GetSupplies, sans rebuild) : session niveau 10 graine 13572474 observant GetSupplies sur Shopkeeper
(Shopkeeper#-154970) avec UseATM sur SlotMachine et GetDrink (3 courses terminees, 24/24 checks) ; builds, OfflineAI.cs et patches.json
inchanges. Passe du 27 dec. 2026 (branche !on) : retrait de la ligne agentActive = false du cas !on de ErrandsTick ; quand sor.ai.errands
passe a OFF pendant un retour, la reference errandReturnAgent est relachee (errandReturnLogged remis a false) sans toucher agentActive ni
tracer : le cerveau reste actif et GoalIdle termine le retour vers startingPosition puis remet agentActive = false quand pathing == 0 ; seul
OfflineAI.cs change (patches.json reste a 132), 3 builds, sessions, regression, preuves, docs et JSON refaits. Passe du 28 dec. 2026 (preuve
en jeu de la branche !on, remplacee par la passe extraction du meme jour) : coupure de sor.ai.errands en jeu via F1 page IA ligne 5 pendant
un retour actif (harness --cut-on-return) ; la session errands-off-on-return de la passe extraction rejoue cette preuve avec le module
OfflineErrands.cs (CancelForDisabled). Passe du 28 dec. 2026 (extraction du module) : la logique errands quitte OfflineAI.cs pour
scripts/offline_rebuild/OfflineErrands.cs (classe statique, etat encapsule dans une instance privee State, API publique Tick(caller,
enabled), IsActive(agent), Finished(agent) et CancelForDisabled(), unique methode d annulation du cas !on) ; OfflineAI.cs garde le drapeau
sor.ai.errands (PrefErrands/Errands/Reload) ; les 5 patches de l etape 7 appellent OfflineErrands (OfflineErrands.Tick(this,
OfflineAI.Errands), OfflineErrands.IsActive(agent), OfflineErrands.Finished(agent)) et patches.json reste a 132 ; complete_unity_project.py
ajoute OfflineErrands.cs aux fichiers des profils et a leurs .meta ; les 3 builds (final, mesure, cam), le retour final, 10 sessions errands
(39 courses terminees), 2 probes, 8 regressions et toutes les preuves sont refaits.

## Interrupteur et comportement OFF / branche `!on`

OFF (0), sor.ai.classic=1, !gc.serverPlayer ou gc.multiplayerMode : OfflineErrands.Tick(caller, OfflineAI.Errands) retourne apres la lecture
du drapeau ; si le drapeau est faux, il appelle l'unique methode d'annulation CancelForDisabled() : si une course est active, Abort(Active,
"disabled") la termine et declenche le retour (trace abort reason=disabled seulement si SOR_AI_TRACE=1) puis la reference de retour est
relachee (Returning = null, ReturnLogged = false) sans toucher agentActive et sans tracer le retour ; dans la preuve en jeu (coupure pendant
le retour, aucune course active), 0 ligne [OfflineErrands] apres la coupure ; GoalIdle prend le relais (goal Idle, brain=1, pathing=1), le
trajet vers startingPosition se termine seul et l'etat final est goal Idle, pathing=0, agentActive=0, brain=0 (BrainUpdate vanilla passe
agentActive a 0 avec le goal Idle ; la sonde montre brain=1 pendant la marche). Prouve en jeu le 28 dec. 2026 (errandsOffOnReturn, session
errands-off-on-return) : coupure F1 ligne 5 a t=49,207 (retour actif, dHome 3,29 u, agentActive=1, brain=1, errands=1), 0 ligne
[OfflineErrands] apres, arrivee dHome 0,08 u a t=54,032, stable 28,78 s, 36/36 checks. Getter OfflineAI.Errands faux si classic=1, cle a 0
ou gc.multiplayerMode ; gc.serverPlayer est verifie dans OfflineErrands.Tick.

## Code, patches et règles

- `scripts/offline_rebuild/OfflineErrands.cs` — sha256 `ee237376624b1cb3dc155b4ac27e9ffa1e18cd9d6db4ddc24346f8f3b9662c83` (module extrait : classe statique, état privé encapsulé dans `State`, API `Tick(caller, enabled)`, `IsActive(agent)`, `Finished(agent)`, `CancelForDisabled()`).
- `scripts/offline_rebuild/OfflineAI.cs` — sha256 `8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc` (logique errands retirée ; garde `PrefErrands`, `Errands`, `Reload`).
- `scripts/offline_rebuild/patches.json` — sha256 `735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a`, 132 patches (5 patches errands adaptés vers `OfflineErrands`) ; 5 patches pour l'étape 7 : `ai_errands_tick`, `ai_errands_bodyguarded_employer`, `ai_errands_reach_object`, `ai_errands_reach_vendor`, `ai_errands_finish`.

- **`ai_errands_tick`** : Agent.cs : OfflineErrands.Tick(this, OfflineAI.Errands); dans Agent.AgentUpdate(), apres le bloc isPlayer > 0,
  avant if (gc.multiplayerMode)
- **`ai_errands_bodyguarded_employer`** : GoalBodyguardedDesire.cs : relCode2 = relStatus.Neutral; puis si (agent.employer != null ||
  !OfflineErrands.IsActive(agent)) lecture vanilla agent.employer.relationships.GetRelCode(agent.assignedAgent) ; seul un agent en course
  sans employeur recoit Neutral (pas de NRE) ; un agent hors course garde le comportement vanilla a l identique (y compris NRE si employeur
  nul)
- **`ai_errands_reach_object`** : GoalDetails.cs : branches UseToilet et UseATM (2 occurrences) : pour un agent en course
  (OfflineErrands.IsActive(agent)), distance sur agent.tr.position (position fraiche), seuil 1.5 ; sinon vanilla (curPosition, 0.92)
- **`ai_errands_reach_vendor`** : GoalDetails.cs (132e patch) : branches GetSupplies, GetDrugs, GetDrink (3 occurrences) : pour un agent en
  course (OfflineErrands.IsActive(agent)), distance sur agent.tr.position, seuils vanilla 1.28/1.28/1.92 ; sinon vanilla (curPosition)
- **`ai_errands_finish`** : GoalDetails.cs : dans BodyguardedDesireReal, si OfflineErrands.IsActive(agent) ->
  OfflineErrands.Finished(agent); agent.bodyguardedDisobey = 0; agent.bodyguardedReward = 0; goalTimer2 = 0f; gotDesire = false; return;
  (pas de passage en job Follow ; isOperating et goalTimer deja remis par le chemin vanilla au-dessus)
- **Portée / IA lente** : IA lente hors champ proche du joueur (> 13 u en x ou > 10 u en y) : slowAIWait = 10, UpdateAIOffsetGroups toutes
  les 0,1 s, curPosition rafraichie ~1 fois par seconde (jusqu'a ~3 u de retard en marchant). Au build 131 patches, 1 essai intermediaire a
  montre 1 abort reason=no_use sur le DAB (premier BodyguardedDesireReal apres le chemin voyait le civil loin sur curPosition) ; tr.position
  supprime ce cas. Extraction : memes conditions via OfflineErrands.IsActive(agent) et OfflineErrands.Finished(agent), agents hors course
  inchanges (patches.json 132).

### Règles

- **Éligibilité (eligibility)** : isPlayer == 0, ni maire/enforcer/firefighter, ni mort/fantome/objectAgent/disparu/hologramme ; brain !=
  null (sans exiger brain.active) ; !hasEmployer, employer == null, prisoner == 0 ; !inCombat, !inFleeCombat, !hasGettingArrestedByAgent,
  !QuestInvolvementFull() ; !sleeping/dizzy/frozen/agentActive/oma.hidden/sittingDir != 0 ;
  !inhuman/zombified/beast/mechEmpty/mechFilled/investigation/slaveOwners ; jobCode == None et jobBigCode == None ; mostRecentGoalCode ==
  Idle ou (None et defaultGoalCode == Idle) ; pathing == 0 ; assignedAgent == null et assignedObject == null ; !pathfindingAI.hasPath ;
  vitesse rb <= YieldMoveSpeedSqr
- **Cibles (targets)** : objets Toilet (UseToilet) ou cibles UseATM : ATMMachine et distributeurs PawnShopMachine, AmmoDispenser,
  CloneMachine, SlotMachine, CapsuleMachine, LoadoutMachine, AugmentationBooth (liste OfflineErrands.UseAtmObjects, ObjectNameAllowed)
  fonctionnels ; vendeurs Bartender (GetDrink), Shopkeeper (GetSupplies), DrugDealer (GetDrugs) vivants, non hostiles/annoyed dans les deux
  sens, pas DeportationCenter ; distance 2,5-10 u ; meme zone de lockdown ; objet interieur protege par proprietaire hostile -> refuse
- **Directeur (director)** : un seul directeur : seul l appel du joueur local (caller.isPlayer != 0) agit (Updater.Update n appelle
  Agent.AgentUpdate() que si le cerveau est actif, donc un civil endormi n est jamais ticke en solo) ; suit la course (reference
  State.Active) puis le retour (reference State.Returning), sinon scan de gc.agentList toutes les 0,5 s ; dictionnaire State.Next
  (GetInstanceID -> echeance) vide au-dela de 512 entrees ; aucune allocation par image
- **Temporisation (timing)** : 1er delai = Random(18,45) s ; cooldown par civil = Random(70,160) s ; ecart global = Random(18,35) s ; duree
  max 25 s (+10 s apres usage = timeout_used) ; retour : ReturnTimeout 25 s, ReturnIdleLogDistSq 6.25 (2,5 u), ReturnHomeDistSq 0.36 (0,6 u)
- **Retour et coupe (return)** : BeginReturn(agent) + ReturnTick : agentActive garde jusqu a goal Idle + pathing == 0 + dHome <= 0,6 u (ou
  25 s) ; trace idle a <= 2,5 u ; au relachement trace home (rentre) ou return_timeout, agentActive = false si goal Idle, puis relache.
  Coupe immediate si l etat change (ReturnCutReason) : agentActive = false, trace return_cut (job= puis reason=), Returning = null, sans
  attendre le timeout. Cas !on de Tick : CancelForDisabled() est l unique point d annulation (si une course est active : Abort(Active,
  disabled), trace abort reason=disabled seulement si SOR_AI_TRACE=1 ; puis Returning relache et ReturnLogged = false, sans toucher
  agentActive ni tracer le retour ; dans la preuve en jeu, coupure pendant le retour : 0 ligne [OfflineErrands] apres la coupure ; GoalIdle
  prend le relais : brain=1, goal Idle, pathing=1 ; BrainUpdate vanilla passe agentActive a 0 avec le goal Idle ; fin pathing=0,
  agentActive=0, brain=0 ; prouve en jeu : errandsOffOnReturn). Ordre des tests dans ReturnTick : mort/fantome/!activeInHierarchy ; cut
  (state : objectAgent, disappeared, hasEmployer, employer != null, prisoner != 0, hasGettingArrestedByAgent ; combat : inCombat ||
  inFleeCombat ; quest : QuestInvolvementFull() ; job : jobCode != None || jobBigCode != None || job non vide) ; idle ; home/timeout.
- **Abandons (aborts)** : state, combat, quest, preempted, not_started, target_lost, target_hostile, timeout, timeout_used, disabled, dead ;
  no_use si Finished sans usage
- **Trace (trace)** : SOR_AI_TRACE=1 : [OfflineErrands] start|move|use|done|idle|home|return_timeout|return_cut|abort|skip t= sinceLoad=
  agent= job= target= pos= targetPos= d= count= starts= uses= aborts= [reason=] ; home porte dHome= et pathing= ; skip : reason=no_target
  bestJob= bestDist= ; return_cut : t= sinceLoad= agent= pos= home= dHome= pathing= count= job= reason= (job avant reason)
- **Retour joueur (feedback)** : Aucun message ni bulle propre, aucun changement d'humeur ou de relation : seule la replique vanilla de la
  course s'affiche (ex. « Ahhhhhhh, much better! » aux toilettes, capture 04-use de errands-on-follow).

## Builds et profils

| Profil | Rapport | Date UTC | DLL SHA256 | DLL (o) | Arbre (o) | Err | Warn | Statut |
|---|---|---|---|---:|---:|---:|---:|---|
| final | `reports/unity-linux-build.json` | 2026-12-28T09:29:53Z | `2a75337b9de8d14f8cdd5697dfd3eccf6ac50b0573833337842fb95a95b70ef1` | 8 651 776 | 347 401 628 | 39 | 2842 | passed |
| measurement | `reports/unity-linux-build-measure.json` | 2026-12-28T09:34:44Z | `bac06eacba9f0424a2fa4ffe716a7ce7afb60dcf447b3dad7f706ad61400327f` | 8 683 008 | 347 433 127 | 39 | 2874 | passed |
| cam | `reports/unity-linux-build-cam.json` | 2026-12-28T09:39:05Z | `9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc` | 8 654 336 | 347 404 454 | 39 | 2842 | passed |

- **Cam précédent (passe précédente)** : 2026-12-28T00:02:43Z ; DLL `b5fc823934ecc1a4882effeb7f7573f48a8c0f1a7f2620c1335e00c961414598` (8
  654 336 o, arbre 347 404 310 o, 2842 avertissements) ; source `OfflineCam.cs`
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`. Le profil cam n'est pas livré ; la DLL cam actuelle est reconstruite
  le 28 déc. 2026 avec `OfflineErrands.cs` et sert à `errands-on-follow` et `errands-off-on-return`.
- **Source cam actuelle** : `scripts/offline_rebuild/cam/OfflineCam.cs (sha256
  f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd) injecte par complete_unity_project.py --cam uniquement ; jamais dans les
  profils final ni mesure`.
- **Commande cam** : `python3 scripts/complete_unity_project.py --cam && python3 scripts/unity_validate_and_build.py --skip-validation
  --build-profile cam` ; lancement vérifié : rapport `reports/unity-linux-launch-cam.json` (passed, 2026-12-28T09:40:20Z) ; log
  `logs/unity-linux-launch-cam.log` sha256 `70c308aa38e069895bfbd93495573aaf4764fdb726fb2ce394ef7da20ca3aa5a` (21 458 o, 471 lignes) ; copie
  dans `proof/unity-linux-launch-cam.json` identique.
- **Note cam** : profil non livre : la camera de rendu suit un civil (SOR_CAM_AGENT + SOR_CAM_HOME), inactif sans SOR_CAM_AGENT ; sonde d
  etat optionnelle SOR_CAM_STATE=1 ([OfflineCam] state ... goal/pathing/agentActive/brain/job/dHome/errands, toutes les 0,2 s), inactive
  sans la variable ; aucun changement de gameplay (patches.json reste 132) ; reconstruit le 28 dec. 2026 avec OfflineErrands.cs (source
  extraite de OfflineAI.cs) ; final 2a75337b… et mesure bac06eac… reconstruits dans la meme passe (source OfflineAI.cs 8fb691a7… +
  OfflineErrands.cs ee237376…).
- **Profil cam / complétion** : profil cam : 10/10 fichiers (9 fichiers final dont OfflineErrands.cs +
  scripts/offline_rebuild/cam/OfflineCam.cs + .meta), 132/132 patches ; --cam avant le build (proof/complete-cam.log, applied 10/10) ; copie
  proof/unity-repairs-cam.json (generated_at_utc 2026-12-28T09:37:02Z, profil cam, 10/10, stale_measurement_files_removed = OfflinePerf.cs +
  .meta) et copie racine reports/unity-repairs-cam.json identique ; build cam 28 dec. 2026 (proof/build-cam.log, 39 erreurs / 2842
  avertissements, lancement verifie proof/unity-linux-launch-cam.json 2026-12-28T09:40:20Z) ; retour au profil final : applied 9/9,
  stale_profile_files_removed = OfflineCam.cs + .meta (proof/complete-back-final-cam.log, proof/unity-repairs-back-final-cam.json,
  2026-12-28T09:41:23Z) ; relances : already_applied 9/9 changed_this_run=False (proof/complete-final-after-cam.log,
  proof/complete-idempotent.log).
- **Complétion des profils** : passe du 28 dec. 2026 (extraction OfflineErrands) : source OfflineAI.cs 8fb691a7… + OfflineErrands.cs
  ee237376…, 132/132 patches ; profil final 9/9 (proof/complete-final.log, applied, changed_this_run=True ; relances already_applied 9/9
  changed_this_run=False) ; profil mesure 10/10 (proof/complete-measure.log, applied : 9 fichiers + OfflinePerf.cs, wrappers
  measurement/Updater.cs) ; profil cam 10/10 (proof/complete-cam.log, applied, stale_measurement_files_removed = OfflinePerf.cs + .meta ;
  generated_at_utc 2026-12-28T09:37:02Z) ; retour au profil final apres le build cam : applied 9/9, stale_profile_files_removed =
  OfflineCam.cs + .meta (proof/complete-back-final-cam.log, generated_at_utc 2026-12-28T09:41:23Z) ; relances sur le profil final :
  already_applied 9/9 patches=132/132 changed_this_run=False (proof/complete-final-after-cam.log, proof/complete-idempotent.log) ; ordre des
  profils : final -> mesure -> cam -> final ; builds final 2a75337b… (2026-12-28T09:29:53Z), mesure bac06eac… (2026-12-28T09:34:44Z), cam
  9261fbc3… (2026-12-28T09:39:05Z) ; copies proof/unity-repairs-cam.json et proof/unity-repairs-back-final-cam.json de cette passe
  (generated_at_utc 2026-12-28T09:37:02Z et 2026-12-28T09:41:23Z) ; build cam lance et verifie (proof/unity-linux-launch-cam.json
  2026-12-28T09:40:20Z).
- **Copies vérifiées** : `proof/unity-repairs-cam.json` et `reports/unity-repairs-cam.json` identiques (2026-12-28T09:37:02Z, 10 fichiers /
  132 patches) ; `proof/unity-repairs-back-final-cam.json` (2026-12-28T09:41:23Z, 9 fichiers / 132 patches) confirme le retour au profil
  final et le retrait de `OfflineCam.cs` + `.meta`.

## Preuves en jeu

### `errands-on` — 5 courses (niveau 2 patché, 150 s, build final)

Session de référence de l'étape 7 : 5 courses sur le niveau 2 patché (triple `curLevel` 6→1), build final ; 12 captures `proof/errands-on-01-start.png` à `proof/errands-on-12-idle.png`.

- **Bilan** : rc=0 ; checks **24/24** ; **5 courses terminées** ; niveau 2 ; graine — ; 150 s ; build `final`.
- **Compteurs** : `starts=5 uses=5 done=5 aborts=0 idle=5 home=5 return_timeout=0 return_cut=0 skip=1 move=9 lastCount=4`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-205618` | `GetDrugs` | `DrugDealer#-192600` | 26,067 | 6,40 | 28,265 | 0,92 | 30,337 | 32,125 | 32,736 / 0,21 u / pathing 0 | 5,590 |
| 2 | `Thief#-165170` | `UseATM` | `ATMMachine#-348600` | 57,275 | 4,88 | 58,584 | 0,40 | 60,667 | 61,615 | 62,138 / 0,09 u / pathing 0 | 4,495 |
| 3 | `Hobo#-167166` | `UseATM` | `ATMMachine#-348600` | 82,668 | 9,96 | 85,599 | 0,40 | 87,697 | 90,011 | 90,631 / 0,16 u / pathing 0 | 9,560 |
| 4 | `Hobo#-186746` | `UseATM` | `AmmoDispenser#-348678` | 116,172 | 7,51 | 118,959 | 0,50 | 120,989 | 123,508 | 124,160 / 0,08 u / pathing 0 | 7,308 |
| 5 | `Hobo#-205618` | `GetDrugs` | `DrugDealer#-192600` | 151,216 | 6,48 | 153,358 | 0,90 | 155,448 | 157,259 | 157,867 / 0,21 u / pathing 0 | 5,699 |

- **Écarts** : 31,208 s / 25,393 s / 33,504 s / 35,044 s.
- **Cooldown par civil** : `Hobo#-205618` 125,149 s.
- **useChecks** : 5/5 useD <= 1,45 (0,40-0,92) ; 5/5 moved >= 0,20 (4,495-9,560) ; 5/5 done > use + 1,5 s.
- **Branches observées** : `UseATM_ATMMachine`, `UseATM_AmmoDispenser`, `GetDrugs_DrugDealer`.
- **Skips** :
  - `skip t=151,216, agent=GangbangerB#-198482 reason=no_target bestJob=GetDrugs bestDist=1,28`
- **Captures** : 12 fichiers, 3 md5 : 1 unique, a8c19188… ×8, 8ca319ec… ×3.
- **screenshotsNote** : 12 captures errands-on-01..12-{start,use,done,idle}.png, 3 md5 distincts (12 fichiers, 3 md5 : 1 unique, a8c19188…
  ×8, 8ca319ec… ×3) ; le joueur reste au point de depart, aucune course n'est visible
- **playerNote** : le joueur reste au point de depart (56,96, 15,44) : clavier Rewired mort en headless ; preuve du trajet par la trace et
  les compteurs, pas par l image
- **Log** : `proof/errands-on.game.log` sha256 `e5ce11967e36cfcd55fd2b8c9821e65ef1f42b0fea9f6fc93dde8c39a3a16206` ; JSON de session et
  `.out` identiques (vérifié).

### `errands-off` — session OFF (niveau 2 patché, 45 s, build final)

Option `sor.ai.errands=0` : aucune ligne `[OfflineErrands]`, aucune course, comportement vanilla.

- **Bilan** : rc=0 ; checks **8/8** ; **0 course terminée** ; niveau 2 ; graine — ; 45 s ; build `final`.
- **Compteurs** : `starts=0 uses=0 done=0 aborts=0 idle=0 home=0 return_timeout=0 return_cut=0 skip=0 move=0 lastCount=0`.
- **Boot** : `errands=0` ; 0 ligne `[OfflineErrands]` ; 0 course.

- **Captures** : 0.
- **note** : 0 ligne [OfflineErrands], 0 course, aucun retour en cours a couper dans cette session OFF ; la branche !on est exercee en jeu
  par errandsOffOnReturn (session errands-off-on-return) ; vanilla
- **Log** : `proof/errands-off.game.log` sha256 `2a5ff3d9b28519c1c944920846c20512749e98f1d1d0ffcd0e95bce5cf0731ef` ; JSON de session et
  `.out` identiques (vérifié).

### Branches rares et distributeurs — 6 sessions ON (niveau 10, thème 3 Downtown)

branches rares et distributeurs : 6 sessions ON niveau 10 theme 3 Downtown, build final 132 patches ; contenu de la passe du 28 dec. 2026
(courses terminees) : supplies (graine 13572468, 270 s) : UseATM SlotMachine, GetDrink Bartender, GetSupplies Shopkeeper#-164366 | drink
(graine 123456789, 270 s) : UseToilet Toilet, UseATM CloneMachine, GetDrink Bartender | capsule (graine 5008, 270 s) : UseATM
CapsuleMachine, UseToilet Toilet | loadout (graine 5048, 70 s) : UseATM LoadoutMachine | augmentation (graine 5031, 70 s) : UseATM
AugmentationBooth | shopkeeper (graine 13572474, 100 s) : UseToilet Toilet, UseATM PawnShopMachine, GetDrink Bartender. La branche
GetSupplies_Shopkeeper est exercee dans la session supplies (GetSupplies -> Shopkeeper#-164366) ; la session shopkeeper couvre Toilet,
PawnShopMachine (UseATM) et GetDrink (Bartender). Les essais ecartes des passes precedentes sont conserves dans failedAttempts.

- **Build** : final 132 patches, DLL 2a75337b…, 2026-12-28 ; prefs classic=0 errands=1.
- **Mécanisme** : triple curLevel 6->9 (offset 6527) ; theme force par LoadLevel.SetLevelTheme (niveaux 1/4/7/10/13 ; plage 10-12 =
  Downtown) ; graine randomSeedNum a l offset 5875 (stocke S-1) ; hardware patch du harnais uniquement (aucun patch de code).
- **Couverture `errandsOn` + branches** : 34 courses terminées — UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1.
- **Commande des branches** : `SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session
  run --mode on --level 10 --seed S --wait W --name NAME (gabarit ; W=270 pour supplies/drink/capsule, 70 pour loadout/augmentation, 100
  pour shopkeeper avec --max-shots 40 ; exemple shopkeeper : --seed 13572474 --wait 100 --max-shots 40 --name
  errands-on-branches-shopkeeper)`.
- **Ligne 5 de la page IA** : ligne 5 de la page IA exercee en jeu le 28 dec. 2026 (session errands-off-on-return) : F1 -> onglet IA, ligne
  5 « Petites envies des civils » Oui -> Non (1 clic pendant un retour actif), log [OfflineOptions] sor.ai.errands=0, prefs sor.ai.errands=0
  ; captures errands-off-on-return-01-ia-on.png / -02-ia-off.png ; option, libelle et miroir inchanges depuis l'etape 1 (preuve s1-toggles :
  Oui -> sor.ai.errands=1).
- **Distributeurs (`VendingMachine`)** : supported=`true` ; OfflineErrands.cs : tableau prive UseAtmObjects (classe State) verifie par
  ObjectNameAllowed (UseATM) ; SlotMachine ne pose pas ObjectReal.vendingMachine (flag vanilla utilise par Quests.cs l.8458) donc le flag n
  est pas utilise ; ObjectJob/UseATM dans OfflineErrands.
- **Distributeurs — fait 1** : aucun prefab VendingMachine ni classe ; GameResources.objectPrefabDic sans cle VendingMachine.
- **Distributeurs — fait 2** : BasicObject.cs l.415 : component.objectName = objectRealName (nom resolu).
- **Distributeurs — fait 3** : GameResources.objectPrefabDic : cles ATMMachine, PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth (prefabs du jeu).
- **Distributeurs — fait 4** : ReadChunks.cs l.102 (branche SpawnerObject) : spawnerBasic4.spawnerName = child.name (GameObject enfant nomme
  VendingMachine, tagge Spawner, avec SpawnerObject, ex. Bar_010.prefab) ; BasicSpawn.cs l.305 : type = spawnerName.
- **Distributeurs — fait 5** : BasicSpawn.cs l.406 : rnd.RandomSelect(type, "Basic") ; RandomObjects.cs l.17-23 : "VendingMachine" ->
  PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine, CapsuleMachine, LoadoutMachine.
- **Distributeurs — fait 6** : LoadLevel.cs l.3821+ Loading Vending Machines : PawnShopMachine, AmmoDispenser, CloneMachine, CapsuleMachine,
  ATMMachine, AugmentationBooth, LoadoutMachine (seed randomSeedNum + curLevelEndless + 12, 1 par chunk, >= 2 u du joueur).
- **Distributeurs — fait 7** : ObjectReal.vendingMachine = true pose par ATMMachine, PawnShopMachine, AmmoDispenser, CloneMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth ; PAS par SlotMachine (flag vanilla utilise par Quests.cs l.8458) : liste explicite par
  objectName, SlotMachine incluse.
- **Distributeurs — fait 8** : Agent.cs l.12176 (text2) et l.12284 (text4) : UseATM vanilla ne cherche que ATMMachine ; le desire vanilla
  GoalBodyguardedDesire/GoalDetails.BodyguardedDesireReal ne relit pas objectName (distance seule) : aucune autre modification necessaire.
- **Distributeurs — observé en jeu** : cette passe (sessions ON : errands-on, branches, errands-on-follow, preuve !on) : ATMMachine x2,
  PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine x5, CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1 ; soit
  22 courses UseATM terminees ; les 8 cibles de la liste blanche sont observees ; detail par branche : UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1.
- **Distributeurs — harnais** : JOB_TARGETS['UseATM'] du harnais = ATMMachine + les 7 distributeurs (VENDING_MACHINES) ; branches : 12
  booleens (8 UseATM_<nom> + 4 autres) ; VendingMachine absent.

#### `errands-on-branches-supplies` — niveau 10, thème 3 Downtown, graine 13572468, 270 s, build final

- **Bilan** : rc=0 ; checks **24/24** ; **8 courses terminées** ; niveau 10 ; graine 13572468 ; 270 s ; build `final`.
- **Compteurs** : `starts=8 uses=8 done=8 aborts=0 idle=8 home=8 return_timeout=0 return_cut=0 skip=3 move=6 lastCount=7`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `GangbangerB#-187892` | `UseATM` | `SlotMachine#-195136` | 37,553 | 2,55 | 38,309 | 0,47 | 40,399 | 40,713 | 41,338 / 0,10 u / pathing 0 | 2,083 |
| 2 | `OfficeDrone#-193116` | `GetDrink` | `Bartender#-179600` | 64,864 | 6,40 | 67,163 | 0,79 | 69,233 | 71,017 | 71,630 / 0,17 u / pathing 0 | 6,249 |
| 3 | `GangbangerB#-199444` | `UseATM` | `SlotMachine#-149426` | 85,647 | 3,28 | 86,692 | 0,47 | 88,776 | 89,039 | 89,612 / 0,29 u / pathing 0 | 2,820 |
| 4 | `GangbangerB#-187892` | `UseATM` | `SlotMachine#-195136` | 145,193 | 2,70 | 146,041 | 0,48 | 148,137 | 148,347 | 148,976 / 0,11 u / pathing 0 | 2,221 |
| 5 | `GangbangerB#-199444` | `UseATM` | `SlotMachine#-149426` | 187,031 | 3,33 | 188,034 | 0,41 | 190,115 | 190,394 | 191,057 / 0,06 u / pathing 0 | 2,922 |
| 6 | `OfficeDrone#-193116` | `GetDrink` | `Bartender#-179600` | 218,100 | 6,48 | 220,467 | 0,88 | 222,543 | 224,313 | 224,940 / 0,13 u / pathing 0 | 6,338 |
| 7 | `GangbangerB#-187892` | `UseATM` | `SlotMachine#-195136` | 244,967 | 2,69 | 245,902 | 0,48 | 247,979 | 248,194 | 248,816 / 0,12 u / pathing 0 | 2,214 |
| 8 | `GangbangerB#-199444` | `GetSupplies` | `Shopkeeper#-164366` | 278,358 | 2,63 | 279,247 | 0,66 | 281,330 | 281,540 | 282,265 / 0,16 u / pathing 0 | 2,181 |

- **Écarts** : 27,311 s / 20,783 s / 59,546 s / 41,838 s / 31,069 s / 26,867 s / 33,391 s.
- **Cooldown par civil** : `GangbangerB#-187892` 107,640 / 99,774 s ; `OfficeDrone#-193116` 153,236 s ; `GangbangerB#-199444` 101,384 /
  91,327 s.
- **useChecks** : 8/8 useD <= 1,45 (0,41-0,88) ; 8/8 moved >= 0,20 (2,083-6,338) ; 8/8 done > use + 1,5 s.
- **Branches observées** : `UseATM_SlotMachine`, `GetDrink_Bartender`, `GetSupplies_Shopkeeper`.
- **Skips** :
  - `skip t=32,044, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52`
  - `skip t=144,192, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52`
  - `skip t=271,850, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52`
- **Captures** : 12 fichiers, 12 md5 : 12 uniques.
- **Log** : `proof/errands-on-branches-supplies.game.log` sha256 `a8b1a33d39b683820ea5af66a1c9dc891de1dd729d6fe3e787fa30c4c8263a89` ; JSON
  de session et `.out` identiques (vérifié).

#### Focus `GetSupplies` sur `Shopkeeper` — session `errands-on-branches-supplies`

- **Course observée** : `GangbangerB#-199444 GetSupplies -> Shopkeeper#-164366` — start 278,358 s (d 2,63 u) ; use 279,247 s (d 0,66 u) ;
  done 281,330 s ; idle 281,540 s (dHome 2,25 u) ; home 282,265 s (dHome 0,16 u, pathing 0) ; avance 2,181 u.
- **Bilan** : `GetSupplies_Shopkeeper=true` ; checks 24/24 ; rc=0 ; joueur vivant, `.ssvsave` intact et sans clé `sor.ai`, 0 Exception ; 12
  captures ; log `proof/errands-on-branches-supplies.game.log` sha256 `a8b1a33d39b683820ea5af66a1c9dc891de1dd729d6fe3e787fa30c4c8263a89`.

#### `errands-on-branches-drink` — niveau 10, thème 3 Downtown, graine 123456789, 270 s, build final

- **Bilan** : rc=0 ; checks **24/24** ; **7 courses terminées** ; niveau 10 ; graine 123456789 ; 270 s ; build `final`.
- **Compteurs** : `starts=7 uses=7 done=7 aborts=0 idle=7 home=7 return_timeout=0 return_cut=0 skip=2 move=12 lastCount=6`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-154506` | `UseToilet` | `Toilet#-168938` | 36,237 | 2,69 | 37,352 | 0,44 | 39,368 | 39,706 | 40,530 / 0,07 u / pathing 0 | 2,874 |
| 2 | `OfficeDrone#-188254` | `UseATM` | `CloneMachine#-176480` | 55,061 | 6,67 | 57,318 | 0,54 | 59,414 | 61,257 | 61,851 / 0,28 u / pathing 0 | 7,067 |
| 3 | `GangbangerB#-191804` | `GetDrink` | `Bartender#-176978` | 74,870 | 6,04 | 76,940 | 1,17 | 79,038 | 80,205 | 80,950 / 0,17 u / pathing 0 | 6,023 |
| 4 | `GangbangerB#-191804` | `GetDrink` | `Bartender#-176978` | 163,112 | 6,09 | 165,177 | 1,17 | 167,177 | 168,454 | 169,187 / 0,20 u / pathing 0 | 6,085 |
| 5 | `Hobo#-154506` | `UseToilet` | `Toilet#-188172` | 185,212 | 2,57 | 186,342 | 0,43 | 188,442 | 188,966 | 189,911 / 0,19 u / pathing 0 | 2,186 |
| 6 | `OfficeDrone#-188254` | `UseATM` | `CloneMachine#-176480` | 203,438 | 6,57 | 205,660 | 0,50 | 207,752 | 209,714 | 210,394 / 0,09 u / pathing 0 | 6,937 |
| 7 | `GangbangerB#-191804` | `GetDrink` | `Bartender#-176978` | 256,455 | 6,08 | 258,465 | 1,26 | 260,548 | 261,811 | 262,429 / 0,10 u / pathing 0 | 5,987 |

- **Écarts** : 18,824 s / 19,809 s / 88,242 s / 22,100 s / 18,226 s / 53,017 s.
- **Cooldown par civil** : `Hobo#-154506` 148,975 s ; `OfficeDrone#-188254` 148,377 s ; `GangbangerB#-191804` 88,242 / 93,343 s.
- **useChecks** : 7/7 useD <= 1,45 (0,43-1,26) ; 7/7 moved >= 0,20 (2,186-7,067) ; 7/7 done > use + 1,5 s.
- **Branches observées** : `UseToilet_Toilet`, `UseATM_CloneMachine`, `GetDrink_Bartender`.
- **Skips** :
  - `skip t=98,491, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84`
  - `skip t=225,916, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84`
- **Captures** : 12 fichiers, 8 md5 : 7 uniques, 1ba67633… ×5.
- **Log** : `proof/errands-on-branches-drink.game.log` sha256 `3f5f182d815f06160f6cfc13e6b9cee7296e7126db64780603d40028dfaa3fc6` ; JSON de
  session et `.out` identiques (vérifié).

#### `errands-on-branches-capsule` — niveau 10, thème 3 Downtown, graine 5008, 270 s, build final

- **Bilan** : rc=0 ; checks **24/24** ; **9 courses terminées** ; niveau 10 ; graine 5008 ; 270 s ; build `final`.
- **Compteurs** : `starts=9 uses=9 done=9 aborts=0 idle=9 home=9 return_timeout=0 return_cut=0 skip=2 move=11 lastCount=8`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `GangbangerB#-204192` | `UseATM` | `CapsuleMachine#-192628` | 30,175 | 4,61 | 31,453 | 0,46 | 33,450 | 34,465 | 35,045 / 0,24 u / pathing 0 | 4,403 |
| 2 | `Doctor#-160204` | `UseATM` | `CapsuleMachine#-192628` | 59,586 | 2,82 | 60,510 | 0,54 | 62,606 | 62,950 | 63,551 / 0,26 u / pathing 0 | 2,585 |
| 3 | `OfficeDrone#-177546` | `UseToilet` | `Toilet#-145626` | 89,594 | 7,12 | 91,766 | 0,40 | 93,854 | 95,605 | 96,173 / 0,26 u / pathing 0 | 6,740 |
| 4 | `Hobo#-214828` | `UseATM` | `CapsuleMachine#-192628` | 117,200 | 7,13 | 119,217 | 0,49 | 121,307 | 122,578 | 123,187 / 0,15 u / pathing 0 | 6,653 |
| 5 | `GangbangerB#-204192` | `UseATM` | `CapsuleMachine#-192628` | 150,731 | 4,76 | 152,193 | 0,44 | 154,280 | 155,044 | 155,641 / 0,19 u / pathing 0 | 4,441 |
| 6 | `OfficeDrone#-177546` | `UseToilet` | `Toilet#-145626` | 173,171 | 7,22 | 175,284 | 0,41 | 177,366 | 179,106 | 179,664 / 0,30 u / pathing 0 | 6,847 |
| 7 | `Doctor#-160204` | `UseATM` | `CapsuleMachine#-192628` | 198,190 | 2,87 | 199,057 | 0,58 | 201,149 | 201,434 | 202,092 / 0,15 u / pathing 0 | 2,567 |
| 8 | `Hobo#-214828` | `UseATM` | `CapsuleMachine#-192628` | 232,638 | 7,21 | 234,721 | 0,50 | 236,808 | 238,080 | 238,693 / 0,15 u / pathing 0 | 6,771 |
| 9 | `GangbangerB#-204192` | `UseATM` | `CapsuleMachine#-192628` | 258,220 | 4,77 | 259,583 | 0,45 | 261,666 | 262,436 | 263,025 / 0,22 u / pathing 0 | 4,484 |

- **Écarts** : 29,411 s / 30,008 s / 27,606 s / 33,531 s / 22,440 s / 25,019 s / 34,448 s / 25,582 s.
- **Cooldown par civil** : `GangbangerB#-204192` 120,556 / 107,489 s ; `Doctor#-160204` 138,604 s ; `OfficeDrone#-177546` 83,577 s ;
  `Hobo#-214828` 115,438 s.
- **useChecks** : 9/9 useD <= 1,45 (0,40-0,58) ; 9/9 moved >= 0,20 (2,567-6,847) ; 9/9 done > use + 1,5 s.
- **Branches observées** : `UseToilet_Toilet`, `UseATM_CapsuleMachine`.
- **Skips** :
  - `skip t=117,200, agent=GangbangerB#-187262 reason=no_target bestJob=UseToilet bestDist=10,09`
  - `skip t=252,209, agent=UpperCruster#-224310 reason=no_target bestJob=UseATM bestDist=11,98`
- **Captures** : 12 fichiers, 12 md5 : 12 uniques.
- **Log** : `proof/errands-on-branches-capsule.game.log` sha256 `578832bd07a5a5a61fada1c026f7a212df18b869b47bd5d00aa293c9b512e94c` ; JSON de
  session et `.out` identiques (vérifié).

#### `errands-on-branches-loadout` — niveau 10, thème 3 Downtown, graine 5048, 70 s, build final

- **Bilan** : rc=0 ; checks **24/24** ; **1 course terminée** ; niveau 10 ; graine 5048 ; 70 s ; build `final`.
- **Compteurs** : `starts=1 uses=1 done=1 aborts=0 idle=1 home=1 return_timeout=0 return_cut=0 skip=0 move=4 lastCount=0`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Doctor#-192668` | `UseATM` | `LoadoutMachine#-350334` | 42,347 | 2,84 | 47,022 | 0,50 | 49,044 | 53,194 | 53,788 / 0,16 u / pathing 0 | 3,237 |

- **Écarts** : aucun (une seule course).
- **useChecks** : 1/1 useD <= 1,45 (0,50-0,50) ; 1/1 moved >= 0,20 (3,237-3,237) ; 1/1 done > use + 1,5 s.
- **Branches observées** : `UseATM_LoadoutMachine`.
- **Skips** : aucun.
- **Captures** : 4 fichiers, 2 md5 : 1 unique, 1823bde6… ×3.
- **Log** : `proof/errands-on-branches-loadout.game.log` sha256 `9c3b593cd0615f54603a6cebd8294e6cdbfb35a05a44e07adeface5ba15a8165` ; JSON de
  session et `.out` identiques (vérifié).

#### `errands-on-branches-augmentation` — niveau 10, thème 3 Downtown, graine 5031, 70 s, build final

- **Bilan** : rc=0 ; checks **24/24** ; **1 course terminée** ; niveau 10 ; graine 5031 ; 70 s ; build `final`.
- **Compteurs** : `starts=1 uses=1 done=1 aborts=0 idle=1 home=1 return_timeout=0 return_cut=0 skip=0 move=6 lastCount=0`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-170366` | `UseATM` | `AugmentationBooth#-324278` | 46,340 | 3,86 | 52,883 | 0,36 | 54,960 | 57,412 | 61,629 / 0,23 u / pathing 0 | 3,813 |

- **Écarts** : aucun (une seule course).
- **useChecks** : 1/1 useD <= 1,45 (0,36-0,36) ; 1/1 moved >= 0,20 (3,813-3,813) ; 1/1 done > use + 1,5 s.
- **Branches observées** : `UseATM_AugmentationBooth`.
- **Skips** : aucun.
- **Captures** : 4 fichiers, 4 md5 : 4 uniques.
- **Log** : `proof/errands-on-branches-augmentation.game.log` sha256 `799500a6b1bc2cb5dd8194b073decc053d03e795d006b8fecc892f961f51fb02` ;
  JSON de session et `.out` identiques (vérifié).

#### `errands-on-branches-shopkeeper` — niveau 10, thème 3 Downtown, graine 13572474, 100 s, build final

- **Bilan** : rc=0 ; checks **24/24** ; **3 courses terminées** ; niveau 10 ; graine 13572474 ; 100 s ; build `final`.
- **Compteurs** : `starts=3 uses=3 done=3 aborts=0 idle=3 home=3 return_timeout=0 return_cut=0 skip=1 move=5 lastCount=2`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `GangbangerB#-168384` | `UseToilet` | `Toilet#-161908` | 30,524 | 6,27 | 32,594 | 0,46 | 34,678 | 35,932 | 36,575 / 0,21 u / pathing 0 | 5,916 |
| 2 | `GangbangerB#-179240` | `UseATM` | `PawnShopMachine#-207310` | 61,107 | 3,13 | 62,139 | 0,61 | 64,227 | 64,473 | 65,065 / 0,29 u / pathing 0 | 2,764 |
| 3 | `Scientist#-190444` | `GetDrink` | `Bartender#-186976` | 89,099 | 5,16 | 91,506 | 0,85 | 93,584 | 95,422 | 96,093 / 0,13 u / pathing 0 | 5,591 |

- **Écarts** : 30,583 s / 27,992 s.
- **useChecks** : 3/3 useD <= 1,45 (0,46-0,85) ; 3/3 moved >= 0,20 (2,764-5,916) ; 3/3 done > use + 1,5 s.
- **Branches observées** : `UseToilet_Toilet`, `UseATM_PawnShopMachine`, `GetDrink_Bartender`.
- **Skips** :
  - `skip t=61,107, agent=Scientist#-151024 reason=no_target bestJob=GetDrink bestDist=17,92`
- **Captures** : 12 fichiers, 6 md5 : 4 uniques, f93b15a9… ×6, 735c8378… ×2.
- **Log** : `proof/errands-on-branches-shopkeeper.game.log` sha256 `8a98a414d8f9340de949e661d97abb0cd1432d5659d5aedacfd1c471450494d7` ; JSON
  de session et `.out` identiques (vérifié).

### Preuve visuelle `errands-on-follow` — caméra sur le civil Hobo (profil cam, niveau 10)

preuve visuelle : la camera suit le premier civil (Hobo) ; courses : Hobo#-154512 UseToilet -> Toilet#-169348 ; OfficeDrone#-188260
UseToilet -> Toilet#-188178 ; GangbangerB#-192352 UseATM -> AmmoDispenser#-189840 ; Hobo#-154512 UseToilet -> Toilet#-188178

- **Commande** : `SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session run --mode on
  --level 10 --seed 123456789 --wait 170 --name errands-on-follow --build cam --cam-agent Hobo --cam-home 15.36,26.88 --kinds
  start,move,use,done,idle,home --max-shots 40 --pre-shot 8`.
- **Build de la session** : cam 132 patches + OfflineCam.cs (linux-build-cam, DLL
  9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc, 2026-12-28, profil non livre) ; prefs classic=0 errands=1.
- **Profil cam** : source `scripts/offline_rebuild/cam/OfflineCam.cs` sha256
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd` (inchangée depuis la passe précédente : sha256
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`) ; DLL cam courante `9261fbc3…`.

#### Bilan de `errands-on-follow`

- **Bilan** : rc=0 ; checks **28/28** ; **4 courses terminées** ; niveau 10 ; graine 123456789 ; 170 s ; build `cam`.
- **Compteurs** : `starts=4 uses=4 done=4 aborts=0 idle=4 home=4 return_timeout=0 return_cut=0 skip=1 move=4 lastCount=3`.

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Hobo#-154512` | `UseToilet` | `Toilet#-169348` | 36,347 | 2,69 | 37,488 | 0,51 | 39,572 | 39,802 | 40,670 / 0,04 u / pathing 0 | 2,631 |
| 2 | `OfficeDrone#-188260` | `UseToilet` | `Toilet#-188178` | 66,229 | 2,69 | 67,317 | 0,44 | 69,359 | 69,701 | 70,458 / 0,25 u / pathing 0 | 2,895 |
| 3 | `GangbangerB#-192352` | `UseATM` | `AmmoDispenser#-189840` | 98,021 | 5,04 | 99,440 | 0,59 | 101,464 | 102,441 | 103,097 / 0,02 u / pathing 0 | 4,625 |
| 4 | `Hobo#-154512` | `UseToilet` | `Toilet#-188178` | 148,695 | 2,57 | 149,820 | 0,41 | 151,880 | 151,988 | 152,962 / 0,24 u / pathing 0 | 2,193 |

- **Écarts** : 29,882 s / 31,792 s / 50,674 s.
- **Cooldown par civil** : `Hobo#-154512` 112,348 s.
- **useChecks** : 4/4 useD <= 1,45 (0,41-0,59) ; 4/4 moved >= 0,20 (2,193-4,625) ; 4/4 done > use + 1,5 s.
- **Branches observées** : `UseToilet_Toilet`, `UseATM_AmmoDispenser`.
- **Skips** :
  - `skip t=121,133, agent=Hobo#-211996 reason=no_target bestJob=UseToilet bestDist=0,84`
- **Captures** : 25 fichiers, 20 md5 : 19 uniques, 6d7e03fa… ×6.
- **note** : copies proof/errands-on-follow.* (JSON, game.log, gamescope.log, out) et 25 captures errands-on-follow-01-... a 25-... ; 20 md5
  distincts : 6d7e03fa... x6 19 uniques ; champ log des JSON de session = /tmp/errands17/proof/errands-on-follow.game.log (sandbox supprime
  apres copie ; follow reussi au 1er essai)
- **Log** : `proof/errands-on-follow.game.log` sha256 `a30bfe48aeb605ed407992facf03120e4bca14b0fb32b9b677bcd99fcfefcd92` ; JSON de session
  et `.out` identiques (vérifié).


| Plage de captures | Description |
|---|---|
| `01-post` | avant : civil suivi a son poste, 8 s apres le chargement |
| `02-start..07-home` | course de Hobo#-154512 : UseToilet sur Toilet#-169348 (d depart 2,69) ; captures start..home ; home : retour au poste (dHome 0,04, pathing 0) |
| `08-start..13-home` | course de OfficeDrone#-188260 : UseToilet sur Toilet#-188178 (d depart 2,69) ; captures start..home ; home : retour au poste (dHome 0,25, pathing 0) |
| `14-start..19-home` | course de GangbangerB#-192352 : UseATM sur AmmoDispenser#-189840 (d depart 5,04) ; captures start..home ; home : retour au poste (dHome 0,02, pathing 0) |
| `20-start..25-home` | course de Hobo#-154512 : UseToilet sur Toilet#-188178 (d depart 2,57) ; captures start..home ; home : retour au poste (dHome 0,24, pathing 0) |

- **Captures** : 25 fichiers `proof/errands-on-follow-01-post.png` à `proof/errands-on-follow-25-home.png` ; 25 fichiers, 20 md5 : 19
  uniques, 6d7e03fa… ×6.
- **Mécanisme cam** : [RuntimeInitializeOnLoadMethod(AfterSceneLoad)] : si SOR_CAM_AGENT non vide, GameObject + composant ; LateUpdate :
  gc.cameraScript.containerTr.position = (civil.x, civil.y, cameraZPos) ; civil = agent de gc.agentList avec agentName == SOR_CAM_AGENT, non
  joueur, non mort, a <= 1,5 u de SOR_CAM_HOME (si fourni) ; aucune ecriture de jeu, aucune allocation par image, tout sous try/catch (1 log
  d erreur) ; inactif sans SOR_CAM_AGENT.
- **Faits caméra** : camera de rendu = enfant de containerTr (Cinematics.cs l.670) ; InFastAIBounds lit la position du joueur
  (BrainUpdate.cs l.1201) : le civil suivi reste en IA lente comme dans les runs normaux ; aucun deplacement du joueur.
- **Logs cam attendus** : `[OfflineCam] boot agent=Hobo home=15.36,26.88` ; `[OfflineCam] follow agent=Hobo#-154512 pos=15.36,26.88`.

### Preuve en jeu de la branche `!on` — `errands-off-on-return` (28 déc. 2026)

preuve de la branche !on : coupure de sor.ai.errands pendant un retour actif ; CancelForDisabled() abandonne la course et relache le retour
sans toucher agentActive ; GoalIdle termine le trajet seul

```bash
SOR_ERRANDS_PROOF=<dir> python3 reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py --session run --mode on --level 10 --seed 5048 --wait 70 --name errands-off-on-return --build cam --cam-agent Doctor --cam-home 68.48,76.8 --cut-on-return
```

- **Build** : cam 132 patches + OfflineCam.cs sonde SOR_CAM_STATE (linux-build-cam, DLL
  9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc, profil non livre) ; final 132 patches DLL 2a75337b… et mesure DLL
  bac06eac… refaits dans la meme passe ; prefs boot classic=0 errands=1.
- **Bilan** : rc=0 ; checks **36/36** ; profil cam avec sonde `SOR_CAM_STATE=1` (non livrée) ; civil suivi `Doctor#-192020` ;
  `[OfflineOptions] sor.ai.errands=0` (occurrence : 1) ; prefs après coupure : `sor.ai.classic=0`, `sor.ai.errands=0`.
- **Log** : `proof/errands-off-on-return.game.log` sha256 `9cb5740af72a90dfca59b6dad7039f1fe3e36d4b98c8ef724d5ba23caeb95c32` ; `.out` sha256
  `ea800dc1cb3db437658a3e635e49abdee443db9a48950fd729e2ad5ca1dd9594` ; `.gamescope.log` sha256
  `f871aecd18a35d345efa8aec13b12eafc862bb9b4acb21b4fbfaceca408305ba`.
- **rc** : 0 (`outHasRcLine=true` : le `.out` porte la ligne `rc=0` et son JSON est identique à celui de la session) ; les 36/36 checks du
  JSON de session sont tous vrais.

| Étape | t (s) | goal | pathing | agentActive | brain | errands | dHome (u) | pos |
|---|---:|---|---:|---:|---:|---:|---:|---|
| `done` | 48,882 | — | — | — | — | — | — | — |
| État avant bascule | 49,006 | `DoJob` | 0 | 1 | 1 | 1 | 3,29 | 68.22,73.52 |
| Clic F1 ligne 5 Oui → Non | — | — | — | — | — | 1 → 0 | — | ligne `[OfflineOptions] sor.ai.errands=0` |
| Premier état après bascule | 49,207 | `DoJob` | 0 | 1 | 1 | 0 | 3,29 | 68.22,73.52 |
| `GoalIdle` marche | 49,408 | `Idle` | 1 | 0 | 1 | 0 | 3,29 | 68.10,73.54 |
| `GoalIdle` terminal | 54,032 | `Idle` | 0 | 0 | 0 | 0 | 0,08 | 68.55,76.79 |
| Dernier état | 82,816 | `Idle` | 0 | 0 | 0 | 0 | 0,08 | 68.55,76.79 |

| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| 1 | `Doctor#-192020` | `UseATM` | `LoadoutMachine#-350340` | 42,213 | 2,84 | 46,835 | 0,50 | 48,882 | — | — (GoalIdle) | 3,245 |

- **Trace** : 7 lignes `[OfflineErrands]` avant la coupure (1 `done`, 4 `move`, 1 `start`, 1 `use`) ; **0 ligne après la coupure** ; kinds
  après : `[]` ; `idle` avant bascule=False, `home`=False, `return_timeout`=False, `return_cut`=False.
- **Retour `GoalIdle`** : marche dès t=49,408 (`pathing=1`, `brain=1`, `agentActive=0`, dHome 3,29 u) ; terminal t=54,032 (dHome 0,08 u,
  `goal=Idle`, `pathing=0`, `agentActive=0`, `brain=0`) ; stable **28,78 s** (168 états après bascule) jusqu'à t=82,816.
- **Épisode** : `UseATM` sur `LoadoutMachine#-350340` — start 42,213 d 2,84 u ; use 46,835 d 0,50 u ; done 48,882 d 0,51 u ; dDrop 2,34 u ;
  avance 3,245 u ; civil `Doctor#-192020`.
- **Checks `offcut` (tous vrais, inclus dans les 36/36)** : `offcut_toggle_logged`, `offcut_pref_off`, `offcut_after_done`,
  `offcut_during_active_return`, `offcut_no_trace_after`, `offcut_goal_idle_walks`, `offcut_goal_idle_pathing_0_agent_inactive`,
  `offcut_stable_at_home`, `offcut_agent_alive`.

| Capture | Type | Octets | SHA256 | MD5 |
|---|---|---:|---|---|
| `proof/errands-off-on-return-01-ia-on.png` | `ia-on` | 904 681 | `6fec4138bb3faa5ca12321aca9e9d56785cb4910f3313eb3caf78a1f6e1da4f5` | `43c757db08a5ee4d33fa570204c9f77b` |
| `proof/errands-off-on-return-02-ia-off.png` | `ia-off` | 816 942 | `7f6fa902e3cde940f5eb1e82552ddf8e868843e8c3f10863a1111440e6b8dcb0` | `be849ae08f5a0b3714b9802b27d4ed1e` |
| `proof/errands-off-on-return-03-return.png` | `return` | 797 094 | `49dd0958bc5395a960e24cd55ce9bbbe53129e72f9f4233a422ca31a7593bb56` | `003f2934352ddebb180abd2b952f7bb0` |
| `proof/errands-off-on-return-04-home.png` | `home` | 880 261 | `ef77dae6883f36abf73b82b9c99cd0664cf7a25d869e054cf1fe11a04db8fcbc` | `4994d9b07515b6b9feaf9d6b33e0d68e` |

- **Essai écarté** : passe precedente (avant extraction OfflineErrands) — preuve branche !on (28 dec. 2026, meme graine 5048) : premier
  essai 33/36 checks, rc=2 — le controle offcut_goal_idle_walks exigeait agentActive=1 pendant la marche GoalIdle, alors que le vanilla
  BrainUpdate le passe a 0 avec le goal Idle ; controle corrige (goal=Idle && pathing=1 && brain=1) et session rejouee a l identique.
- **Note** : copies proof/errands-off-on-return.* (JSON, game.log, gamescope.log, out) et 4 captures ; session errands-off-on-return du 28
  dec. 2026 (build cam, OfflineCam.cs sha256 f0940042...) ; Doctor#-192020 UseATM -> LoadoutMachine#-350340 : done a t=48,882 (retour actif,
  dHome 3,29 u, agentActive=1, brain=1, errands=1) ; bascule F1 ligne 5 a t=49,207 (sor.ai.errands=0) ; 0 ligne [OfflineErrands] apres la
  bascule (7 lignes avant : start/move/use/done) ; premier etat apres : goal=DoJob pathing=0 agentActive=1 brain=1 errands=0 ; GoalIdle
  marche puis se termine : dHome 0,08 u a t=54,032, pathing=0, agentActive=0, brain=0 ; etat stable 28,78 s (168 etats apres bascule, prefs
  sor.ai.errands=0) ; 36/36 checks, rc=0

## PerfProbe et régression

### PerfProbe — build mesure, 15 s par mode

| Métrique | OFF (`probe7-errands-off`) | ON (`probe7-errands-on`) |
|---|---:|---:|
| FPS moyens | 586.798 | 556.937 |
| FPS 1 % bas | 243.495 | 239.496 |
| Images | 8804 | 8355 |
| ms/image moyen | 1.693 | 1.784 |
| ms/image p50 | 1.587 | 1.666 |
| ms/image p95 | 2.468 | 2.685 |
| ms/image p99 | 3.182 | 3.497 |
| ms/image pire | 16.156 | 6.53 |
| Alloc GC/image (o) | 23.855 | 23.484 |
| Images avec alloc GC | 331 | 324 |
| Alloc GC max/image (o) | 41104 | 32640 |
| Pauses GC | 0 | 0 |
| Scène stable | true | true |
| Exceptions | 0 | 0 |
| Lignes [OfflineErrands] | 0 | 0 |
| Realtime prêt `readyRealtime` (s) | 12.404 | 12.346 |
| Titre → prêt `titleExitToReadyMs` (ms) | 2696.701 | 2672.260 |
| PV joueur `playerHP` (début/fin) | [74, 74] | [74, 74] |
| Niveau `level` (début/fin) | [7, 7] | [7, 7] |
| Collectes GC (gen0/gen1/gen2) | 0/0/0 | 0/0/0 |
| Chargement start → end (moy. 1/5/15 min) | [13,61, 11,84, 10,73] → [12,69, 11,79, 10,75] | [12,69, 11,79, 10,75] → [11,02, 11,45, 10,67] |
| Log sha256 | `2809dacf07e7c9b7927f7dd6a51e372a175a8b6d17c306a05ea0230c511997f8` | `db9f71aedb85faebb5ad05d2dd24ca3c6937a09df854cb6aa55f2c293030f50b` |

- **Écart ON/OFF** : **-5,09 %** (586.798 → 556.937 FPS) ; 0 GC et 0 pause dans les deux modes.
- **Note PerfProbe** : un seul essai de 15 s par mode, build mesure ; ecart ON/OFF -5.09 % (586.798 -> 556.937 FPS) ; 0 GC et 0 pause dans
  les deux modes ; loadAtStart OFF [13,61, 11,84, 10,73] / ON [12,69, 11,79, 10,75], loadAtEnd OFF [12,69, 11,79, 10,75] / ON [11,02, 11,45,
  10,67] (moyennes 1, 5, 15 min) ; chiffres indicatifs.

### Régression étapes 5 et 6 — build final 132 patches

| Groupe | Session | Checks | rc | Log sha256 |
|---|---|---:|---:|---|
| step6 | `ui` | 13/13 | 0 | `9516ee9338ec1687444c46f49f7b15afed9db5fc09cec775aa97ed344bf98c81` |
| step6 | `legacy` | 4/4 | 0 | `4cfdd0fb7b0f32264cec4b9b62672bb3f4dc278172b4e0001c94682b3a06a2b7` |
| step6 | `greet-on` | 12/12 | 0 | `d2246a29c34444fe757b3503143d41c74ac670ffba80d60e4e344932e66c54e0` |
| step6 | `greet-off` | 5/5 | 0 | `ede4302e4db624eefe501dd921587ffe312303d4ecf0075b7a80716005118b0e` |
| step6 | `ambiance-on` | 12/12 | 0 | `34012c0a8472654dddf38489ce5c4ba5a28af89284b467e694e126c53b50c408` |
| step6 | `ambiance-off` | 5/5 | 0 | `291b216fa6af94ee178edfe74ea4f66be201f75643d8140ce296f4bb4ee2262a` |
| step5 | `corridor-on` | 8/8 | 0 | `e583c97059e7debcf9c0729f6534078a06643f2e3df16f110b9d79402af9ae93` |
| step5 | `corridor-off` | 8/8 | 0 | `22bd2998bb786bb5ce2c93781e115ff0de5022ac85d3d38a1d153749afda8fd7` |

- **Build** : final 132 patches (meme DLL 2a75337b… que errands-on/off/branches) ; exceptions : 0.
- **Note** : regressions rejouees le 28 dec. 2026 en sequentiel sur le build final 132 patches (OfflineErrands inclus) : step6
  ui/legacy/greet/ambiance et step5 corridor ; 0 exception ; etat joueur : ui=n/a, legacy=n/a, greet-on=vivant, greet-off=vivant,
  ambiance-on=vivant, ambiance-off=vivant, corridor-on=tue, corridor-off=tue ; les sessions ui et legacy ne portent pas de champ joueur ;
  preuves proof/regression/*.

## Couverture et compteurs

| Branche | Courses terminées |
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
| **Total** | **39** (dont 38 avec trace `home`) |

- **Détail couverture** : Couverture des courses en jeu (courses terminees) : UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2,
  UseATM_ATMMachine 2, UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine
  7, UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1 = 34 courses ; plus errands-on-follow (profil cam) : UseToilet x3,
  UseATM_AmmoDispenser x1 = 4 courses ; total 38 courses (dont 38 avec trace home) ; plus errands-off-on-return (preuve !on) = 39 courses
  terminees, dont 38 avec trace home. Les metiers exerces en jeu cette passe sont : GetDrink, GetDrugs, GetSupplies, UseATM, UseToilet ; la
  branche GetSupplies_Shopkeeper est exercee en jeu (GangbangerB#-199444 -> Shopkeeper#-164366) ; les 8 distributeurs/cibles UseATM de la
  liste blanche sont observes en jeu dans les sessions ON (ATMMachine x2, PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine
  x5, CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1) ; total 22 courses UseATM terminees ; helpers d atteinte exerces :
  ai_errands_reach_object (UseToilet, UseATM) et ai_errands_reach_vendor (GetDrink, GetSupplies, GetDrugs) ; ai_errands_finish exerce.

| Session | Niveau | Build | Checks | Courses | Retours `home` | Captures | Log sha256 |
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

- **Totaux** : 10 sessions errands (240/240 checks), 8 sessions de régression (67/67 checks), 97 captures de sessions + 21 captures de
  régression = 118 PNG ; 0 `return_timeout`, 0 `return_cut`, 0 `abort`.

## Harnais et générateur

- **Harnais** : `reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py` sha256 `29176e5ee16caddd34884c0d33306ea7353881117a21a9e8797c8fcbab1efe7a`.
- **level** : 2
- **savePatch** : triple curLevel 6->1 (offset 6527)
- **minStartDistance** : 2.5
- **returnCheck** : returned_home_before_sleep : home apres idle, dHome <= 0,75, pathing == 0, sans return_timeout ; OU return_cut valide
  (returnCutT non nul et raison dans RETURN_CUT_REASONS) sans return_timeout
- **options** : --session run|probe --mode on|off --name --level --seed --theme [--build final|cam --cam-agent --cam-home --kinds
  --max-shots --pre-shot] [--cut-on-return]
- **branchesKey** : branches
- **levelBranch** : niveau 10 (triple curLevel 6->9, offset 6527), theme 3 Downtown force par LoadLevel.SetLevelTheme, graines 13572468,
  13572474, 123456789, 5008, 5048 et 5031 (randomSeedNum, offset 5875 = S-1)
- **themeNote** : --theme T = SaveGameData.levelTheme (offset 6540) ; sur les niveaux 1/4/7/10/13 le theme de la plage est force et un theme
  egal passe au suivant (LoadLevel.cs l.2249-2257) ; non utilise dans les preuves retenues (niveau 10 -> theme 3 Downtown par le code)
- **camBuild** : --build cam -> runtime/unity-project/linux-build-cam (profil cam) ; variables SOR_CAM_AGENT / SOR_CAM_HOME ; capture post
  apres --pre-shot S (kind post) ; --kinds types de captures (defaut start,use,done,idle), --max-shots plafond (defaut 12)
- **camChecks** : cam_boot ([OfflineCam] boot), cam_follow ([OfflineCam] follow), cam_errors_0 (aucune ligne [OfflineCam] error),
  screenshot_post (capture post presente) ; screenshots_start_use_done n exige que les types listes dans kinds
- **camOptionNote** : la preuve visuelle utilise --wait 170 (au lieu de 150) et --kinds start,move,use,done,idle,home --max-shots 40
  --pre-shot 8 ; 25 captures dans cette passe (4 courses terminees)
- **branchesKeys** : 12 booleens : UseToilet_Toilet, UseATM_ATMMachine, UseATM_PawnShopMachine, UseATM_AmmoDispenser, UseATM_CloneMachine,
  UseATM_SlotMachine, UseATM_CapsuleMachine, UseATM_LoadoutMachine, UseATM_AugmentationBooth, GetDrink_Bartender, GetSupplies_Shopkeeper,
  GetDrugs_DrugDealer
- **useAtmTargets** : JOB_TARGETS[UseATM] = ATMMachine + VENDING_MACHINES (PawnShopMachine, AmmoDispenser, CloneMachine, SlotMachine,
  CapsuleMachine, LoadoutMachine, AugmentationBooth) ; VendingMachine retire
- **returnCutReasons** : ["state", "combat", "quest", "job"]
- **returnCutCheck** : counts.returnCuts, res.returnCuts (agent, t, reason, job, dHome, pathing), episodes/homeReturns.returnCutT et
  returnCutReason ; returned_to_idle accepte un return_cut valide a la place de idle ; returned_home_before_sleep accepte un cut valide
  (sans return_timeout) a la place de home ; tests synthetiques du 27 dec. 2026 (analyse seule) : home normal accepte, cut
  combat/job/state/quest accepte, raison inconnue refusee, return_timeout refuse, cut + return_timeout refuse, fields() lit la ligne
  return_cut
- **offcutCheck** : --cut-on-return (exige --mode on --build cam --cam-agent NAME) : F1 -> onglet IA -> ligne 5 « Petites envies des civils
  » maintenue Oui, clic des le 'done' du civil suivi (retour actif), verif prefs+log, suites 70 s ; checks offcut_toggle_logged,
  offcut_pref_off, offcut_after_done, offcut_during_active_return, offcut_no_trace_after, offcut_goal_idle_walks,
  offcut_goal_idle_pathing_0_agent_inactive, offcut_stable_at_home, offcut_agent_alive ; returned_to_idle et returned_home_before_sleep
  acceptent un offcut valide a la place de idle/home ; captures ia-on/ia-off/return/home
- **camStateProbe** : SOR_CAM_STATE=1 : [OfflineCam] state t= sinceLoad= agent= pos= home= dHome= goal= pathing= agentActive= brain= job=
  jobCode= errands= inCombat= dead= toutes les 0,2 s (profil cam seulement, non livre)
- **offcutNote** : collecte dans l'ordre du journal : [OfflineErrands] done avant [OfflineOptions] sor.ai.errands=0 ; etat avant clic
  (agentActive=1, dHome > 0,6 u ou pathing != 0), 0 ligne [OfflineErrands] apres le clic ; etats [OfflineCam] apres : goal Idle + brain=1 +
  pathing=1 puis goal Idle + pathing=0 + agentActive=0 + brain=0 + dHome <= 0,75 u stable >= 2 s ; aucun home/return_timeout/return_cut

- **Générateur** : `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` ; source `reports/offline-rebuild-proof.json` (clé
  `aiErrandsStep7`).
- **Écriture** : `python3 reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` ; **vérification** : `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --check` ; **manifeste** : `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --refresh-manifest`.
- **Sorties** : `reports/offline-rebuild-proof/ai-errands-step7/README.md` ; `OPTIM_LOG.md (section Etape 17)` ;
  `reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log`.
- **Contrôles du générateur** :
  - manifeste proof/ : presence, SHA256, MD5 et taille des 215 fichiers haches (216 fichiers avec sessions.log) ; sessions.log genere
    compare par regeneration
  - sources et builds : SHA256/taille de OfflineAI.cs, OfflineErrands.cs, patches.json, errands_harness.py, OfflineCam.cs, DLL
    final/mesure/cam, rapports de build et lancement, rapports unity-repairs
  - sessions : logs re-analyses (evenements, episodes, ecarts, skips, compteurs, checks, captures, .out identique au JSON)
  - preuve branche !on : CancelForDisabled, etats avant/apres coupure, 0 trace [OfflineErrands] apres, retour GoalIdle (pathing=0,
    agentActive=0, brain=0), dwell stable
  - probes et regression : valeurs, hashes de logs, checks ; agregats 39 courses, 38 avec trace home, 0 return_timeout, 0 return_cut, 0
    abort
  - documents : references proof/ existantes, marqueur de generation, absence de mentions perimees (anciens totaux, ancien hash de harnais,
    ligne 5 declaree non rejouee, dette de generateur non resolue)
  - coherence prose/faits : les 8 cibles UseATM de la liste blanche sont couvertes par errands-on + branches + follow + preuve !on et citees
    dans coverageNote et vendingMachine.observed ; errandsOnBranches.scope cite les metiers et cibles reels des sessions de branches ; essai
    ecarte !on etiquete passe precedente
  - agregats derives (generate_proof_aggregates.py) : scope, command, coverage, coverageNote, vendingMachine.observed, sessions de branches,
    resumes errands-on/follow/preuve !on/off, totaux, prose des limites (limits[0,1,2,3,5,7,8,9,14]), controles docsGenerator.checks
    (manifeste et agregats) et md5 captures recalcules depuis les JSON de session ; reproduction du JSON et des 3 documents (README.md,
    OPTIM_LOG.md Etape 17, proof/sessions.log) verifiee par --check ; generate_docs.py --check execute aussi ce controle

## Limites et essais écartés

- Campagne de la passe extraction OfflineErrands (28 dec. 2026) : 10 sessions errands (errands-on 24/24, errands-off 8/8,
  errands-on-branches-supplies 24/24, errands-on-branches-drink 24/24, errands-on-branches-capsule 24/24, errands-on-branches-loadout 24/24,
  errands-on-branches-augmentation 24/24, errands-on-branches-shopkeeper 24/24, errands-on-follow 28/28, errands-off-on-return 36/36), 2
  probes, 8 regressions, 3 builds (final, mesure, cam) et retour final ; sessions headless lancees une par une (plusieurs gamescope headless
  en parallele font echouer le boot : RuntimeError main menu marker missing, session rejetee) ; les preuves des passes precedentes sont
  remplacees par celles de cette passe (meme harnais, memes seeds quand ils restent stables ; un essai drink rejoue apres joueur tue par
  Melee).
- Captures des sessions ON : errands-on : 12 captures, 3 md5 distincts : 1 unique (01), a8c19188... x8 (05, 06, 07, 08, 09, 10, 11, 12),
  8ca319ec... x3 (02, 03, 04) ; supplies : 12 captures, 12 md5 distincts : 12 uniques (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12) ;
  drink : 12 captures, 8 md5 distincts : 7 uniques (01, 03, 04, 06, 07, 10, 11), 1ba67633... x5 (02, 05, 08, 09, 12) ; capsule : 12
  captures, 12 md5 distincts : 12 uniques (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12) ; loadout : 4 captures, 2 md5 distincts : 1
  unique (01), 1823bde6... x3 (02, 03, 04) ; augmentation : 4 captures, 4 md5 distincts : 4 uniques (01, 02, 03, 04) ; shopkeeper : 12
  captures, 6 md5 distincts : 4 uniques (01, 04, 06, 12), f93b15a9... x6 (05, 07, 08, 09, 10, 11), 735c8378... x2 (02, 03) ; total 68
  captures hors follow et preuve !on ; la preuve du trajet reste la trace et les compteurs ; la preuve visuelle par camera sur le civil est
  errands-on-follow.
- Totaux des runs finaux de la passe extraction OfflineErrands : 38 courses terminees hors preuve branche !on (errandsOn + branches = 34,
  follow = 4) + 1 course de la preuve !on = 39 courses terminees, dont 38 avec trace home ; 0 return_timeout, 0 return_cut, 0 abort.
- les 38 courses terminees hors preuve !on (38 courses) sont rentrees normalement (trace home, pathing 0, dHome <= 0,75 u) ; les helpers
  ai_errands_reach_object / ai_errands_reach_vendor / ai_errands_finish et les coupes ReturnCutReason vivent dans OfflineErrands.cs ; agents
  hors course inchanges par les patches (IsActive faux -> chemin vanilla).
- Preuve !on en jeu (errands-off-on-return, 28 dec. 2026) : 1 clic F1 ligne 5 Oui -> Non a t=49,207 pendant un retour actif (dHome 3,29 u,
  agentActive=1, brain=1, errands=1, done t=48,882) ; CancelForDisabled() dans OfflineErrands.cs (course abandonnee disabled, retour
  relache, ReturnLogged = false, sans toucher agentActive ni tracer) ; 0 ligne [OfflineErrands] apres la coupure ; GoalIdle marche
  (pathing=1, brain=1, agentActive=0) puis terminal a dHome 0,08 u (pathing=0, agentActive=0, brain=0) ; etat stable 28,78 s (168 etats
  apres bascule) ; 36/36 checks, rc=0 (out .out avec ligne rc=0).
- Couverture des branches en jeu (courses terminees) : UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1 = 34 courses ; plus errands-on-follow (profil cam) : UseToilet x3,
  UseATM_AmmoDispenser x1 = 4 courses ; total 38 courses (dont 38 avec trace home) ; plus errands-off-on-return = 39 courses terminees, dont
  38 avec trace home. Les metiers exerces en jeu cette passe sont : GetDrink, GetDrugs, GetSupplies, UseATM, UseToilet ; la branche
  GetSupplies_Shopkeeper est exercee en jeu (GangbangerB#-199444 -> Shopkeeper#-164366) ; les 8 distributeurs/cibles UseATM de la liste
  blanche sont observes en jeu dans les sessions ON (ATMMachine x2, PawnShopMachine x1, AmmoDispenser x2, CloneMachine x2, SlotMachine x5,
  CapsuleMachine x7, LoadoutMachine x2, AugmentationBooth x1) ; total 22 courses UseATM terminees ; helpers d atteinte exerces :
  ai_errands_reach_object (UseToilet, UseATM) et ai_errands_reach_vendor (GetDrink, GetSupplies, GetDrugs) ; ai_errands_finish exerce.
- Extension UseATM : la liste blanche est le tableau prive UseAtmObjects de State, verifiee par ObjectNameAllowed ; SlotMachine ne pose pas
  ObjectReal.vendingMachine (flag vanilla utilise par Quests.cs l.8458) donc le flag n est pas utilise ; GoalBodyguardedDesire /
  GoalDetails.BodyguardedDesireReal (le desir vanilla) ne verifie pas le nom de la cible : aucun patch supplementaire, patches.json reste a
  132 ; les distributeurs sont choisis comme cible la plus proche a 2,5-10 u (meme regle que ATMMachine).
- Skips observes (tous no_target) : errands-on : skip t=151,216, agent=GangbangerB#-198482 reason=no_target bestJob=GetDrugs bestDist=1,28 |
  supplies : skip t=32,044, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52 ; skip t=144,192, agent=Doctor#-191628
  reason=no_target bestJob=UseToilet bestDist=21,52 ; skip t=271,850, agent=Doctor#-191628 reason=no_target bestJob=UseToilet bestDist=21,52
  | drink : skip t=98,491, agent=Hobo#-211710 reason=no_target bestJob=UseToilet bestDist=0,84 ; skip t=225,916, agent=Hobo#-211710
  reason=no_target bestJob=UseToilet bestDist=0,84 | capsule : skip t=117,200, agent=GangbangerB#-187262 reason=no_target bestJob=UseToilet
  bestDist=10,09 ; skip t=252,209, agent=UpperCruster#-224310 reason=no_target bestJob=UseATM bestDist=11,98 | shopkeeper : skip t=61,107,
  agent=Scientist#-151024 reason=no_target bestJob=GetDrink bestDist=17,92 | errands-on-follow : skip t=121,133, agent=Hobo#-211996
  reason=no_target bestJob=UseToilet bestDist=0,84 = 10 skips ; confirment le plancher de 2,5 u et le plafond de 10 u.
- Follow : toutes les courses observees sont terminees (completedEpisodes = 4, 4 avec trace home) ; captures 01-post a 25-home.
- Captures des sessions de branches : supplies : 12 captures, 12 md5 distincts : 12 uniques (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12)
  ; drink : 12 captures, 8 md5 distincts : 7 uniques (01, 03, 04, 06, 07, 10, 11), 1ba67633... x5 (02, 05, 08, 09, 12) ; capsule : 12
  captures, 12 md5 distincts : 12 uniques (01, 02, 03, 04, 05, 06, 07, 08, 09, 10, 11, 12) ; loadout : 4 captures, 2 md5 distincts : 1
  unique (01), 1823bde6... x3 (02, 03, 04) ; augmentation : 4 captures, 4 md5 distincts : 4 uniques (01, 02, 03, 04) ; shopkeeper : 12
  captures, 6 md5 distincts : 4 uniques (01, 04, 06, 12), f93b15a9... x6 (05, 07, 08, 09, 10, 11), 735c8378... x2 (02, 03) ; la preuve du
  trajet reste la trace et les compteurs ; la preuve visuelle par camera sur le civil est errands-on-follow.
- Preuve visuelle (errands-on-follow) : la camera de rendu suit le civil (profil cam, OfflineCam.cs, build linux-build-cam non livre), le
  joueur reste au point de depart du niveau 10 hors champ ; le jeu n est pas modifie autrement (patches.json 132) ; le build cam est
  reconstruit dans la passe extraction OfflineErrands (OfflineErrands.cs, DLL 9261fbc3…). 25 captures, 20 md5 distincts : 6d7e03fa... x6 ;
  logs [OfflineCam] boot agent=Hobo home=15.36,26.88 et [OfflineCam] follow agent=Hobo#-154512 pos=15.36,26.88 ; 0 erreur [OfflineCam].
- Profil cam : la preuve porte sur un build dedie (132 patches + OfflineCam.cs) ; il ne remplace pas les builds final/mesure ; capture post
  = 8 s apres le chargement (kind post, hors kinds) ; les captures montrent le Hobo a son poste pendant les courses des autres civils ;
  build cam reconstruit et lance (proof/unity-linux-launch-cam.json 2026-12-28T09:40:20Z).
- Ligne 5 de la page IA : exercee en jeu le 28 dec. 2026 par la preuve branche !on (session errands-off-on-return : F1 -> onglet IA -> ligne
  5 « Petites envies des civils » Oui -> Non pendant un retour actif, 1 clic ; captures errands-off-on-return-01-ia-on.png et
  errands-off-on-return-02-ia-off.png) ; option, libelle et miroir inchanges depuis l'etape 1 (preuve s1-toggles : passage a Oui ->
  sor.ai.errands=1) ; la session ui de regression etape 6 couvre la page IA (lignes 7 et 9, reset, IA classique).
- PerfProbe : un seul essai de 15 s par mode, sur le build mesure ; chiffres indicatifs. OFF 586,798 FPS, ON 556,937 FPS, ecart ON/OFF -5,09
  %, 0 GC et 0 pause dans les deux modes ; loadAtStart OFF [13,61, 11,84, 10,73] / ON [12,69, 11,79, 10,75], loadAtEnd OFF [12,69, 11,79,
  10,75] / ON [11,02, 11,45, 10,67] (moyennes 1, 5, 15 min). Les FPS absolus dependent de la charge de la machine ; l ecart relatif seul est
  indicatif.
- Champ log des JSON de session et des .out = chemin d origine (/tmp/errands17/proof/... pour toutes les sessions de cette passe ; sandbox
  supprime apres copie) ; copies dans proof/<nom>.game.log (meme sha256) ; sessions de branches nommees errands-on-branches-supplies /
  -drink / -capsule / -loadout / -augmentation / -shopkeeper ; suivies : errands-on, errands-off, errands-on-follow, errands-off-on-return ;
  essai ecarte de cette passe : errands-on-branches-drink graine 123456789 270 s (7 courses terminees, joueur tue par Melee, player_alive et
  ssvsave_intact faux, rc=2), rejoue ; essais ecartes historiques des passes precedentes conserves dans failedAttempts de
  errandsOffOnReturn.
- Relecture (passes precedentes, conservees) : ai_errands_bodyguarded_employer ne s ecarte du vanilla que pour un agent en course ;
  ai_errands_reach_object, ai_errands_reach_vendor et ai_errands_finish ne changent rien pour un agent hors course ; ai_errands_tick
  retourne immediatement si caller.isPlayer == 0. Etat des errands simplifie (18 champs, references d objets au lieu d ids,
  ErrandUpdate(agent), ErrandBeginReturn(agent), ErrandAbort unifie). Passe return_cut : ErrandReturnCutReason et bloc de coupe dans
  ErrandReturnTick. Passe fusion TryStart : une seule boucle (objets, vendeurs) sans allocation. Passe branche !on : CancelForDisabled()
  relache le retour sans toucher agentActive. Passe extraction OfflineErrands (28 dec. 2026) : logique errands sortie dans OfflineErrands.cs
  (classe statique, State prive encapsule, API Tick/IsActive/Finished/CancelForDisabled) ; OfflineAI.cs garde PrefErrands/Errands/Reload ; 5
  patches errands adaptes vers OfflineErrands ; complete_unity_project.py ajoute OfflineErrands.cs aux fichiers des profils et .meta ;
  comportement identique (harnais inchange, memes seeds).
- buildProfiles de reports/offline-rebuild-proof.json non mis a jour depuis l etape 5 (reste 125/125), comme aux etapes 5 et 6 ; builds de
  cette etape dans aiErrandsStep7.builds.
- Compteur d avertissements Unity : 2842 (final, 28 dec.), 2874 (mesure, 28 dec.), 2842 (cam, 28 dec.) ; cam precedent 2842 (28 dec., passe
  precedente) ; le compteur n est pas reproductible d une compilation a l autre (memes sources, avertissements variables selon l ordre de
  compilation).
- rc de errands-off-on-return : le .out de la session porte la ligne rc=0 (comme les autres .out) et son JSON est identique a
  errands-off-on-return.json ; les 36 checks du JSON de session sont tous vrais (36/36).

### Essais écartés (détail)

- passe precedente — errands-on-branches-capsule seed 5013 (270 s, build final) : 8 courses terminees dont UseATM sur CapsuleMachine x3,
  mais joueur tue par un echange de tirs Mafia/Clone vers t=118 s (SetupDeath BulletNormal(Clone)) -> checks ssvsave_intact et player_alive
  faux, rc=2 ; remplacee par la graine 5008.
- passe precedente — errands-on-branches-loadout seed 5009 (270 s, build final) : UseATM sur LoadoutMachine (1 course terminee, 2e lancee),
  mais joueur tue par un echange de tirs Mafia/Clone vers t=91 s (SetupDeath BulletNormal(Clone)) -> session interrompue apres constat (pas
  de JSON final, checks ssvsave_intact et player_alive faux) ; remplacee par la graine 5048.
- passe precedente — errands-on-branches-loadout seed 5048 (270 s, build final) : 2 courses UseATM LoadoutMachine terminees mais joueur tue
  vers t=135 s (SetupDeath BulletNormal(Clone), autosave au deces) -> rc=2 ; rejouee a 110 s (1 course LoadoutMachine, 4 captures) mais
  joueur tue vers t=92 s -> rc=2.
- passe precedente — errands-on-branches-augmentation seed 5031 (270 s, build final) : 3 courses terminees (UseATM AugmentationBooth x2,
  GetDrink) mais joueur tue vers t=200 s (SetupDeath BulletShotgun(Clone), autosave au deces) -> rc=2 ; rejouee a 160 s (1 course Toilet,
  joueur tue vers t=63 s, rc=2).
- passe precedente — errands-on-branches-augmentation seed 5031 (70 s, build final) : 1 course Toilet, 24/24 checks, rc=0, joueur vivant et
  .ssvsave intact mais mauvaise branche (UseATM AugmentationBooth non observee) ; ecartee.
- passe branche !on (27 dec. 2026) — errands-on-branches-capsule seed 5008 (270 s, build final) : 9 courses terminees (UseATM sur
  CapsuleMachine x7, UseToilet x2), mais joueur tue par Melee (SetupDeath Playerr - Melee) vers t=103 s -> 22/24 checks (ssvsave_intact et
  player_alive faux), 0 Exception, rc=2 ; rejouee a l identique (meme graine, meme duree).
- passe GetSupplies (27 dec. 2026, sans rebuild) — essais ecartes : graine 13572468 270 s (joueur tue par Clone, 22/24 checks, rc=2, sans
  GetSupplies) ; graine 13572468 140 s (GetSupplies observe : GangbangerB#-199276 -> Shopkeeper#-163946, start 80,834 ; joueur tue par
  Clone, 22/24 checks, rc=2) ; graine 13572468 105 s x3, graine 13572470 100 s et graine 13572475 100 s x2 (24/24 checks, rc=0 mais sans
  GetSupplies : CapsuleMachine et GetDrink seuls ou avec SlotMachine). Toutes les tentatives ecartees sont non conservees (sandbox
  /tmp/errands15 supprime) et detaillees dans limits[0].
- essai ecarte de la passe extraction (28 dec. 2026) : errands-on-branches-drink graine 123456789 270 s, 7 courses terminees mais joueur tue
  par Melee (checks player_alive et ssvsave_intact faux, rc=2), rejoue ; sandbox supprime, conserve dans l historique de la passe
- passe precedente (avant extraction OfflineErrands) — preuve branche !on (28 dec. 2026, meme graine 5048) : premier essai 33/36 checks,
  rc=2 — le controle offcut_goal_idle_walks exigeait agentActive=1 pendant la marche GoalIdle, alors que le vanilla BrainUpdate le passe a 0
  avec le goal Idle ; controle corrige (goal=Idle && pathing=1 && brain=1) et session rejouee a l identique.

## Audit et fichiers modifiés

Audit unique (freebuff_auditor) de la passe extraction OfflineErrands du 28 dec. 2026 : module scripts/offline_rebuild/OfflineErrands.cs
(classe statique, State prive encapsule, API Tick/IsActive/Finished/CancelForDisabled, CancelForDisabled unique chemin !on sans toucher
agentActive ; preuve en jeu : 0 ligne [OfflineErrands] apres coupure, GoalIdle termine), OfflineAI.cs reduit a PrefErrands/Errands/Reload, 5
patches errands vers OfflineErrands, complete_unity_project.py avec OfflineErrands.cs + .meta ; builds final 2a75337b / mesure bac06eac /
cam 9261fbc3, lancement cam 09:40:20Z, repairs cam 10 fichiers puis retour final 9 fichiers verifies ; preuves recomptees independamment :
216 fichiers, 215 hashes, 10 sessions 240/240 checks, 39 courses dont 38 avec trace home, 0 return_timeout/return_cut/abort, 2 probes 3/3, 8
regressions 67/67 rc=0 ; generate_docs.py --check rc=0 et idempotent (3 documents regeneres sans ecart). Scores initiaux : SPEC 8/10, DESIGN
7/10, CORRECTNESS 6/10, QUALITY 7/10. Ecarts factuels signales et corriges apres audit : couverture UseATM limitee aux branches dans la
prose (desormais 8/8 cibles sur errands-on + branches + follow + preuve !on), resume de la session shopkeeper herite de la passe precedente
(desormais derive des 6 sessions reelles), essai ecarte !on etiquete passe precedente, graine 13572474 ajoutee a levelBranch, formulation du
chemin actif de CancelForDisabled precisee (trace abort seulement si SOR_AI_TRACE=1), placeholder d'audit remplace, __pycache__ supprime,
controles semantiques ajoutes au generateur. Suggestion de decoupage interne supplementaire de State non appliquee (pas de changement de
comportement ni de rebuild dans cette passe).

- scripts/offline_rebuild/OfflineErrands.cs (nouveau : module errands, classe statique, etat encapsule dans State, API Tick(caller,
  enabled), IsActive(agent), Finished(agent), CancelForDisabled())
- scripts/offline_rebuild/OfflineAI.cs (logique errands retiree ; sha256 8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc ;
  garde PrefErrands, Errands, Reload)
- scripts/offline_rebuild/patches.json (5 patches errands adaptes vers OfflineErrands, 132 patches ; sha256
  735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a)
- scripts/complete_unity_project.py (OfflineErrands.cs ajoute aux fichiers offline du projet et a la liste .meta ; profils final/mesure/cam)
- reports/unity-linux-build.json, reports/unity-linux-build-measure.json, reports/unity-linux-build-cam.json,
  reports/unity-linux-launch-cam.json, reports/unity-repairs-cam.json, reports/unity-repairs.json (rapports de la passe 28 dec. 2026)
- reports/offline-rebuild-proof.json : cle aiErrandsStep7 mise a jour (sourceSha256 avec OfflineErrands.cs,
  builds/launch/repairs/completeUnityProject de la passe, 10 sessions, 2 probes, 8 regressions, limites, docsGenerator)
- reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py (adapte a OfflineErrands.cs, aux nouveaux builds et aux compteurs de la
  passe ; verification dynamique des totaux et des captures ; controle des agregats derives via generate_proof_aggregates.py)
- reports/offline-rebuild-proof/ai-errands-step7/generate_proof_aggregates.py (nouveau : derive les agregats et tableaux de preuve depuis
  les JSON de session — resumes, scope, command, coverage, coverageNote, vendingMachine.observed, sessions, limites, totaux, md5, manifeste
  ; --check verifie le JSON et les 3 documents ; --write met a jour les champs derives, regenere les documents et restaure le JSON si
  generate_docs echoue ; --tables affiche les tableaux Markdown)
- reports/offline-rebuild-proof/ai-errands-step7/proof/ (10 sessions errands, 2 probes, 8 regressions, rapports de build et de lancement,
  logs de complete ; sessions.log regenere)
- reports/offline-rebuild-proof/ai-errands-step7/README.md (regenere par generate_docs.py)
- OPTIM_LOG.md (section Etape 17 regeneree par generate_docs.py ; sections anterieures preservees)
- reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log (regenere par generate_docs.py)

## Manifeste, preuves et vérification

- **Dossier de preuves** : `reports/offline-rebuild-proof/ai-errands-step7/proof/` — **216 fichiers** (163 à la racine + 53 dans
  `regression/`) ; 62 134 568 octets pour les 215 fichiers hachés (hors `sessions.log` généré).
- **Manifeste** : `sha256 + md5 + bytes` pour **215 fichiers** ; `sessions.log` est le seul fichier généré non haché. sessions.log est
  reconstruit par generate_docs.py ; il n'est pas hache dans le manifeste (auto-reference) et son contenu est verifie par regeneration
  (--check).
- **Répartition par extension** : `.json` 28, `.log` 50, `.out` 20, `.png` 118.
- **Fichiers de preuve principaux** : `proof/errands-on.json`, `proof/errands-off.json`, `proof/errands-on-branches-shopkeeper.json`,
  `proof/errands-on-follow.json`, `proof/errands-off-on-return.json`, `proof/regression/ui.json`, `proof/sessions.log` ; chaque session a
  son `.json`, son `.game.log`, son `.gamescope.log` et son `.out` (`.out` identique au `.json` de session pour les 10 sessions errands).
- **Vérification complète** : `--check` ré-analyse les logs, recalcule SHA256/MD5/tailles, vérifie les sources (dont `OfflineErrands.cs`),
  les DLL, les rapports de build et de lancement, le log de lancement, les 10 sessions errands, les 2 probes, les 8 sessions de régression
  et leurs `.out`, les agrégats (39 courses, 38 retours `home`, 0 `return_timeout`/`return_cut`/`abort`), les compteurs en prose et
  références de fichiers, et l'absence de mentions périmées. Le générateur n'écrit aucun document si une vérification échoue.
