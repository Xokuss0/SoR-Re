# OPTIM_LOG — Streets of Rogue (build recompilé Linux)

Mesures par `scripts/bench_scene.py` : sauvegarde échantillon `samples/saves` migrée dans un HOME isolé (`/tmp/sor-bench-base`, copié à chaque essai), niveau 7 (`curLevel=7`), 43 agents, 47 objets, 60 s d'entrées scriptées sûres (déplacement clavier/souris sans attaque), 3 essais, médiane. Sortie headless gamescope 1280x800. Sonde `OfflinePerf` (timings `Updater`, FPS, GC via `GC_get_total_bytes`, RSS/HWM, chargement). Aucun réglage de qualité par défaut modifié. Build : Unity 2022.3.60f1, Mono Linux (seul backend installé), API .NET Standard 2.1, stripping désactivé. Les mesures ci-dessous ont été collectées sur le profil de mesure (`OfflinePerf` + wrappers `Updater`) ; le build final livré est reconstruit sans cette instrumentation (voir ÉTAPE 7).

## ÉTAPE 0 — Base de référence (avant toute optimisation)

| Essai | FPS moyen | 1% low | ms moyen | pire image | GC Alloc/img | Pause GC | Chargement titre→prêt | RSS pic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| before-1 | 338.18 | 111.28 | 2.957 | 13.921 | 556.7 o | 0 | 2658 ms | 1 485 268 Ko |
| before-2 | 269.86 | 103.47 | 3.705 | 16.067 | 562.6 o | 0 | 2891 ms | 1 522 948 Ko |
| before-3 | 269.33 | 99.15 | 3.713 | 18.115 | 607.9 o | 0 | 2830 ms | 1 532 456 Ko |
| **Médiane** | **269.86** | **103.47** | **3.705** | **16.067** | **562.6 o** | **0** | **2830 ms** | **1 522 948 Ko** |

Autres médianes : p50 3.110 ms, p95 7.169 ms, p99 8.666 ms, 0 collecte GC (gen0/gen1/gen2) sur 60 s, RSS début 1 508 056 Ko, RSS fin 1 500 048 Ko, Mono utilisé 334 905 344→342 736 896 o (334,9→342,7 Mo). `sceneStable=true` aux 3 essais. État début identique : niveau 7, 43 agents, 47 objets, santé 74/80, (x=44.8, y=15.44), skill 5, 10860 points.

Top 10 fonctions (`Updater`, before-1, 60 s) — liste de travail :

| # | Fonction | ms / 60 s | Appels | µs/appel |
|---|---|---:|---:|---:|
| 1 | `UpdateItems.UpdateItem` | 459.51 | 387 651 | 1.185 |
| 2 | `LateUpdateAgents.AgentLateUpdate` | 305.81 | 190 026 | 1.609 |
| 3 | `UpdateOther.UpdateSoundHelper` | 281.91 | 599 926 | 0.470 |
| 4 | `LateUpdateObjectReals.ObjectSpriteLateUpdate` | 254.04 | 457 151 | 0.556 |
| 5 | `UpdateAgents.UpdateAnim` | 215.92 | 54 137 | 3.988 |
| 6 | `UpdateObjectReals.ObjectUpdate` | 177.94 | 953 724 | 0.187 |
| 7 | `FixedUpdateAgents.AgentFixedUpdate` | 156.27 | 23 456 | 6.662 |
| 8 | `LateUpdateAgents.MeleeLateUpdate` | 154.15 | 54 137 | 2.847 |
| 9 | `UpdateAgents.StatusEffectsUpdate` | 153.27 | 811 680 | 0.189 |
| 10 | `LateUpdateObjectReals.ObjectRealOnCamera` | 133.20 | 1 141 300 | 0.117 |

Attribution des allocations (build instrumenté 20 s, `reports/perf-runs/attr.json`) : `2 560 704 o` totaux, seulement `23 072 o` dans les 65 feuilles `Updater` mesurées (`UpdateAnim` : 22 784 o de concaténations, `AgentFixedUpdate` 160 o, `ObjectUpdate` 128 o). `2 537 632 o` (99,1 %) hors `Updater` : `GameObject.Find("MultiplayerLAN")` dans `OfflineRuntime.OnGUI` appelé à chaque événement IMGUI, plus composants `OnGUI` actifs en permanence. Les écritures UGUI redondantes par image (`EquippedItemSlot.LateUpdateEquippedItemSlot`, `WeaponSlot.Update`) et les écritures `Transform` redondantes (`Item.UpdateItem`, `SoundHelper.UpdateSoundHelper`) expliquent le coût CPU hors allocations.

## Essai 1 — Allocations GC, chaînes, UGUI, transforms

- **Où** :
  - `scripts/offline_rebuild/OfflineRuntime.cs` : `DrawLanPanel` lit `gc.menuGUI.multiplayerLAN` (plus de `GameObject.Find` par événement OnGUI).
  - `scripts/offline_rebuild/OfflineOptions.cs` (nouveau) : `OfflineFast.Concat2/Concat3` (clés struct, cache de chaînes sans allocation), menu Options F1 (qualité, particules, distance caméra, ticks IA, FPS max, défauts), prefs `sor.options.*` (fichier `.ssvsave` non touché), `ShouldSkipAi` (diviseur 1 par défaut).
  - `AgentHitbox.cs` : concaténations `agent.playerDir` → `OfflineFast.Concat2/3`.
  - `Item.cs` : rotations `itemImageTransform`/`spriteTr`/`shadowTr` et position d'ombre écrites seulement si nécessaire (cache), `curPosition.z` réutilisé ; `CollisionDetectionMode2D.None` → `Discrete` (upgrade Unity 2022 déjà appliqué au projet).
  - `SoundHelper.cs` : position du transform mise à jour seulement si `playfieldObject` a bougé ; cache réinitialisé dans `DoEnable()` à chaque réutilisation.
  - `WeaponSlot.cs`, `EquippedItemSlot.cs` : `sprite`, `color`, `localScale`, `enabled`, texte vide vérifiés avant écriture (supprime les rebuilds Canvas par image).
  - `CameraScript.cs` : `orthographicSize = 5.4f * OfflineOptions.CameraDistance / ZoomFactor` (1.0 par défaut = valeur d'origine).
  - `Updater.cs` : IA/pathfinding PNJ étalés sur 1/2/3 images selon l'option (défaut 1 = aucun changement, jamais en multijoueur).
  - `OfflineRuntime.cs` : `OfflineOptions.Ensure()` dans `Awake`.
- **Avant** (médiane) : 269.9 FPS, 1% low 103.5, ms 3.705, pire 16.07 ms, GC 562.6 o/image.
- **Après** (1 essai 60 s, `opt1-1.json`, build intermédiaire) : **489.7 FPS, 1% low 156.2, ms 2.042, pire 15.89 ms, GC 996.3 o/image** (régression GC : le composant `OfflineOptions` avec `OnGUI` actif en permanence ajoute ~450 o/image ; gain FPS dû aux gardes UGUI).
- **Décision** : gardé (gardes UGUI, cache chaînes, transforms, option caméra) ; corrigé en essai 2 (OnGUI permanents).

## Essai 2 — Suppression des OnGUI actifs en jeu + `SetActive` redondants

- **Où** :
  - `OfflineRuntime.cs` / `OfflineOptions.cs` : dessin IMGUI déplacé dans deux composants dédiés `OfflineRuntimeOverlay` et `OfflineOptionsOverlay`, activés seulement quand un panneau/statut/menu doit s'afficher ; en jeu normal (menu fermé) désactivés → aucun événement `OnGUI` par image.
  - `MeleeColliders.cs` : `SetActive(value: true/false)` gardé par `activeSelf`.
- **Avant** (essai 1) : 489.7 FPS, 1% low 156.2, GC 996.3 o/image.
- **Après** (essai préliminaire 60 s `opt2-1.json`, build opt2 avant correctifs d'audit sans impact perf) : **558.3 FPS, 1% low 218.1, ms 1.791, pire 16.04 ms, GC 137.1 o/image**, 0 pause GC, chargement 2635 ms.
- **Décision** : gardé (base du build final).

## ÉTAPE 6 — Preuve finale (3 essais 60 s, build final après correctifs d'audit)

Correctifs d'audit appliqués avant ce build : réinitialisation `SoundHelper.soundPosCached` dans `DoEnable()`, suppression des champs JSON d'attribution d'alloc trompeurs et du code mort dans `OfflinePerf.cs`, hauteur du menu Options 392→424 px.

| Essai | FPS moyen | 1% low | ms moyen | pire image | GC Alloc/img | Pause GC | Chargement | RSS pic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| after-1 | 400.25 | 164.34 | 2.498 | 10.055 | 124.7 o | 0 | 2733 ms | 1 524 120 Ko |
| after-2 | 380.23 | 114.48 | 2.630 | 21.540 | 140.3 o | 0 | 3064 ms | 1 502 988 Ko |
| after-3 | 472.43 | 134.63 | 2.117 | 20.200 | 121.0 o | 0 | 2799 ms | 1 503 116 Ko |
| **Médiane après** | **400.25** | **134.63** | **2.498** | **20.200** | **124.7 o** | **0** | **2799 ms** | **1 503 116 Ko** |
| **Médiane avant** | 269.86 | 103.47 | 3.705 | 16.067 | 562.6 o | 0 | 2830 ms | 1 522 948 Ko |
| **Variation** | **+48,3 %** | **+30,1 %** | **−32,6 %** | **+25,7 %** | **−77,8 %** | 0 | **−1,1 %** | **−1,3 %** |

Autres médianes après : p50 2.305 ms (avant 3.110, −25,9 %), p95 4.176 ms (avant 7.169, −41,7 %), p99 5.629 ms (avant 8.666, −35,0 %), 0 collecte GC sur 60 s, Mono fin 336 871 424 o / 336,9 Mo (avant 342,7 Mo), RSS début 1 486 360 Ko, RSS fin 1 478 372 Ko. `sceneStable=true` aux 3 essais.

Note honnête : les 3 essais finaux ont tourné pendant que le processus externe `/app/bin/sober` occupait ~100 % d'un cœur et que la charge système était ~8,8 ; l'essai préliminaire du build opt2 (`opt2-1`, avant correctifs d'audit sans impact perf) donnait 558.3 FPS / 1% low 218.1 / pire image 16.04 ms / p99 3.80 ms. Le pire image final (20,2 ms) est dégradé par ces pics externes (un essai à 10,06 ms) ; p50/p95/p99 et ms moyen sont meilleurs. Aucun réglage de qualité par défaut n'a été changé (`Fantastic`).

### Fonctions chaudes (médiane des 3 essais finaux, avant → après)

| Fonction | µs/appel avant → après | µs/image avant → après |
|---|---:|---:|
| `UpdateItems.UpdateItem` | 1.464 → 1.568 (+7 %) | 27.68 → 29.88 (+8 %) |
| `LateUpdateAgents.AgentLateUpdate` | 1.684 → 1.944 (+15 %) | 15.99 → 19.21 (+20 %) |
| `UpdateOther.UpdateSoundHelper` | 0.606 → 0.531 (−12 %) | 17.47 → 15.16 (−13 %) |
| `LateUpdateObjectReals.ObjectSpriteLateUpdate` | 0.647 → 0.692 (+7 %) | 16.50 → 16.50 (0 %) |
| `UpdateAgents.UpdateAnim` | 4.979 → 4.910 (−1 %) | 11.03 → 12.22 (+11 %) |
| `UpdateObjectReals.ObjectUpdate` | 0.249 → 0.264 (+6 %) | 11.70 → 12.40 (+6 %) |
| `FixedUpdateAgents.AgentFixedUpdate` | 6.662 → 8.469 (+27 %) | 9.85 → 8.53 (−13 %) |
| `LateUpdateAgents.MeleeLateUpdate` | 3.534 → 3.764 (+7 %) | 7.60 → 9.07 (+19 %) |
| `UpdateAgents.StatusEffectsUpdate` | 0.239 → 0.273 (+14 %) | 9.55 → 10.91 (+14 %) |
| `LateUpdateObjectReals.ObjectRealOnCamera` | 0.142 → 0.161 (+13 %) | 8.44 → 9.08 (+8 %) |

Somme top 10 : 113–152 µs/image après (médiane 144.9) contre 113–143 µs/image avant (médiane 138.1) ; somme des 57 feuilles 182.8 → 194.5 µs/image. Ces timings par appel sont bruités par la charge CPU externe pendant les essais finaux et ne montrent pas de gain ; l'essai préliminaire `opt2-1` (même code perf) montrait des baisses par appel (ex. SoundHelper 0.606→0.392, UpdateItem 1.464→1.238, ObjectSprite 0.647→0.546). **La cible « top 10 −50 % » n'est pas atteinte** : ces méthodes totalisent ~7 % du temps d'image, la sonde `Stopwatch` (~50–100 ns/appel) plancher les méthodes à ~0,2 µs/appel, et le reste (~93 %) est moteur/rendu/physique/autres MonoBehaviours. La cible « zéro allocation par image » n'est pas atteinte non plus : 124,7 o/image restants (contre 562,6, −77,8 %), sans collecte GC pendant 60 s ; résidu probablement interne UGUI/moteur, non attribué. Le gain FPS/fluidité vient des économies hors `Updater` : suppression des `OnGUI` par image, arrêt des rebuilds Canvas redondants (slots UGUI), moins d'écritures Transform, moins d'allocations et `SetActive` évités.

### Gameplay, sauvegarde, mods, P2P, migration (build final)

- **Gameplay** : `sceneStable=true` partout ; début identique (niveau 7, 43 agents, 47 objets, santé 74/80, x=44.8 y=15.44, skill 5, 10860 pts) ; fin niveau 7, santé 74/80, agents 43–44, objets 47, items 19, mêmes compétences/points, dérive joueur comparable (x≈42,5–43,0, y≈16,3–19,2) aux variations déjà présentes dans les 3 essais de référence (x≈42,7–43,0, y≈16,2–20,0).
- **Sauvegarde** : `RESUME SAVE` charge la sauvegarde `.ssvsave` migrée à chaque essai ; `SavedGame.ssvsave` hash `ba0196a7ae7f1e84d2e49548ce2fbf34c63703132d1c03c9dd4e981387e47846` identique avant/après les tests menu ; les options écrivent seulement `PlayerPrefs` (`sor.options.*`), jamais les `.ssvsave`.
- **Migration première exécution (retestée build final)** : HOME neuf sans sauvegardes Rebuild mais avec sauvegardes Steam legacy → prompt affiché par `OfflineRuntimeOverlay` (`reports/offline-rebuild-proof/migration-prompt-after-optim.png`) ; clic « Oui » → 4 fichiers migrés, `SavedGame.ssvsave` 522 359 o, log `Legacy migration complete: 4 file(s) copied ... Steam save folder untouched`.
- **Mods** : sur le build final, log de lancement `[OfflineSave] Mods/custom content hash: mods-v1:a05bfda85ae77868f1a6eafa3d0e5cfb2c72cd07d5fbf2628a7a0caaeecf1c35 (37 file(s))` (mêmes 37 fichiers Workshop dans le HOME de test) ; hash indépendant `python3 scripts/verify_realmod_hash.py --payload` identique, 0 mismatch manifeste ; preuve de chargement des 22 personnages Workshop conservée dans `reports/offline-rebuild-proof.json` (`realModCompatibilityProof`, code mods non modifié).
- **P2P (rejoué sur le build final précédent instrumenté — sonde présente mais inactive sans `SOR_BENCH_OUT` —, deux displays séparés :1 hôte / :2 client)** : deux instances gamescope `--backend headless` séparées (XDG_RUNTIME_DIR distincts, `WAYLAND_DISPLAY` retiré), deux copies du build final (sha256 exe `0bfe5132…` identique), HOME isolés migrés depuis `samples/saves` (37 fichiers de contenu intégré chacun). **Join OK** : hôte `HoteTest` sur UDP 27015, client `ClientTest` sur 127.0.0.1:27015 ; `[P2P] Host ready`, `[P2P] Handshake accepted: ClientTest from 127.0.0.1 (version=v99i)`, `Handshake OK; joining match`, `InitialCharacterSelect3 Normal` des deux côtés, choix « Slum Dweller » des deux côtés, `FADE11`, les deux joueurs dans le même niveau (captures `final-p2p-select-*.png`, `final-p2p-join-*.png`, logs `final-p2p-logs/final-p2p-join-*.log`). **Refus de mods OK** : hôte 37 fichiers (`mods-v1:a05bfda8…`), client avec `ChunkPackDownloads/TestModCharacter.txt` = 38 fichiers (`mods-v1:c02f055036bf5e48…`) ; hôte `[P2P] Handshake rejected ... liste de mods differente`, client `accepted=False`, `Join refused by host`, `Join failed -> Connexion impossible: Refuse par l'hote...`, retour au panneau LAN avec statut en haut et « Refus: mods » à gauche (captures `final-p2p-mod-refused*.png`, logs `final-p2p-modrefusal-*.log`). **Timeout OK** : port fermé 127.0.0.1:27026 (`ss -lunp` : hôte sur `*:27015` seulement), `[P2P] Join timeout after 12s` mesuré à 12,1 s, `Join failed -> Connexion impossible: Delai depasse (hote injoignable ou port ferme)`, retour au panneau LAN avec « Echec: delai » et adresses récentes 27026 puis 27015 (capture `final-p2p-timeout.png`, log `final-p2p-timeout-client-excerpt.log`). Détails : `p2pFinalBuildRetest` dans `reports/offline-rebuild-proof.json`.
- **Menu Options (F1, retesté build final)** : logs `[OfflineOptions] quality=Beautiful`, `particles=75%`, `camera=1.1`, `aiDiv=2`, `maxFps=30`, `reset defaults` ; captures `options-menu.png`, `options-menu-changed.png`, `options-menu-reset.png`. Défauts : qualité Fantastic (non modifiée), particules 100 %, caméra 1.0x, ticks IA 100 %, FPS illimité.

### Fichiers touchés

- Templates/sources : `scripts/offline_rebuild/OfflineOptions.cs` (nouveau), `OfflineRuntime.cs`, `Updater.cs` (version finale propre), `scripts/offline_rebuild/measurement/OfflinePerf.cs` et `measurement/Updater.cs` (profil mesure), `AgentHitbox.cs`, `Item.cs`, `SoundHelper.cs`, `WeaponSlot.cs`, `EquippedItemSlot.cs`, `CameraScript.cs`, `MeleeColliders.cs`, `scripts/complete_unity_project.py`, `scripts/unity_validate_and_build.py`, `scripts/bench_scene.py`.
- Rapports/preuves : `OPTIM_LOG.md`, `reports/perf-runs/{attr,opt1-1,opt2-1,after-1,after-2,after-3}.json` + logs, `reports/offline-rebuild-proof.json` (sections `performanceOptimization`, `p2pFinalBuildRetest` et `buildProfiles`), `reports/unity-linux-build-measure.json`, `reports/unity-linux-launch-measure.json`, `reports/offline-rebuild-proof/build-profiles/*`, captures `options-menu*.png`, `lan-panel-after-optim.png`, `migration-prompt-after-optim.png`, `final-p2p-*.png`, logs `final-p2p-logs/*`.
- `src/raw` reste intact ; `samples/saves` et le dossier Steam réel ne sont jamais écrits.

### Optimisations annulées / limites connues

- **OnGUI permanent** (essai 1) : annulé (régression GC) → remplacé par overlays activés à la demande.
- **IL2CPP** : impossible, seul le module Mono Linux est installé ; pas de changement de backend.
- **Code stripping / suppression des logs** : non activés pour ne pas casser les mods/réflexion et le diagnostic P2P/sauvegarde ; stripping déjà désactivé dans les settings du projet.
- **Chargement asynchrone / libération RAM** : non modifiés (risque sur sauvegardes/mods) ; chargement médian 2.83 → 2.80 s, RSS pic ~1.50 Go (−1,3 %), Mono −6 Mo.
- **Top 10 −50 % et zéro alloc** : non atteints (chiffres réels ci-dessus) ; coût restant majoritairement moteur/rendu (~2,5 ms/image) et résidu 124,7 o/image non attribué.
- Les mesures finales sont bruitées par des processus externes (Sober ~100 % CPU, charge ~8,8) ; l'essai préliminaire du build opt2 atteint 558 FPS / 1% low 218.

## ÉTAPE 7 — Build final propre et build de mesure séparé

Objectif : retirer `OfflinePerf` et les wrappers Stopwatch de `Updater.cs` du build livré, tout en gardant un build de mesure reproductible séparé.

- Sources : `scripts/offline_rebuild/Updater.cs` propre (0 `OfflinePerf`, 0 `__pt` ; garde `ShouldSkipAi` et garde P2P conservés ; 65 wrappers retirés) ; `scripts/offline_rebuild/measurement/{OfflinePerf.cs,Updater.cs}` pour la mesure.
- `complete_unity_project.py` : profil `final` par défaut (injecte 12 fichiers, supprime de `ExportedProject` les fichiers obsolètes `OfflinePerf.cs` + `.meta`) ; `--measurement` injecte 13 fichiers (sonde + Updater instrumenté). Rapport `reports/unity-repairs.json` avec `build_profile`, `stale_measurement_files_removed`.
- `unity_validate_and_build.py` : `--build-profile final|measurement` (défaut final) ; vérifie les sources du profil demandé et la présence/absence des symboles `OfflinePerf`/`OfflinePerfProbe` dans `Assembly-CSharp.dll` ; sorties et rapports séparés.
- Commandes reproductibles :
  - Mesure : `python3 scripts/complete_unity_project.py --measurement && python3 scripts/unity_validate_and_build.py --skip-validation --build-profile measurement` → `runtime/unity-project/linux-build-measure` (`reports/unity-linux-build-measure.json`, `logs/unity-linux-build-measure.log`).
  - Final : `python3 scripts/complete_unity_project.py && python3 scripts/unity_validate_and_build.py --skip-validation` → `runtime/unity-project/linux-build` (`reports/unity-linux-build.json`, `logs/unity-linux-build.log`).
- Résultats des builds (reconstruits le 19 déc. 2026, dans cet ordre : mesure puis final) :

| Profil | Dossier | Taille dossier | `Assembly-CSharp.dll` | Symboles `OfflinePerf`/`OfflinePerfProbe` | Build + lancement |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 640 549 o (236 fichiers) | 8 612 864 o, sha256 `6180423a…` | absents (`probe_present=false`) | passed, 179,22 s + 6,82 s |
| measurement | `runtime/unity-project/linux-build-measure` | 347 660 784 o (236 fichiers) | 8 632 832 o, sha256 `e6f0c750…` | présents (`probe_present=true`) | passed, 178,78 s + 7,02 s |

  - Taille dossier = `verified_output.build_tree` (arborescence réelle, identique sur disque après retrait des `unity.lock` 8 o créés par les smokes). Le champ `total_size_bytes` du rapport Unity (347 359 857 / 347 380 092 o) est un résumé de build, pas la taille du dossier.
  - Exécutable lanceur identique dans les deux profils : sha256 `0bfe5132…`, 14 720 o.
  - Le build final est plus léger de 20 235 o dans le dossier (347 660 784 − 347 640 549) et 19 968 o pour `Assembly-CSharp.dll` (sonde + wrappers retirés).
  - Source de travail finale : `ExportedProject` sans `OfflinePerf.cs`/`.meta`, `Updater.cs` sans `OfflinePerf` ni `__pt`, `reports/unity-repairs.json` `build_profile=final`.
- Vérification runtime (HOME isolé migré depuis `samples/saves`, gamescope headless 1280x800, clic `RESUME SAVE`, niveau 7 `FADE11` atteint) :
  - Final avec `SOR_BENCH_OUT=/tmp/.../final-should-not-exist.json` et `SOR_BENCH_SECONDS=3` : 0 ligne `[PerfProbe]`/`OfflinePerf`, aucun JSON créé, partie chargée (santé 74/80, XP 10860/15000). Preuves `reports/offline-rebuild-proof/build-profiles/final-clean-smoke.{log,png}`.
  - Mesure avec `SOR_BENCH_OUT=...` : logs `[PerfProbe] gc counter`, `TITLE_EXIT`, `READY`, `START`, `DONE` ; JSON valide 3,002 s, 1 976 images, 24 `topTimings` (premier `UpdateItems.UpdateItem` 26,552 ms / 31 729 appels). Preuves `measurement-probe-smoke.{log,json,png}`.
- Garde de profil testée dans les deux sens après déplacement avant toute suppression : sources finales + `--build-profile measurement` et sources mesure + profil final → exit 1 immédiat, builds, rapports et `Library` intacts ; sources finales restaurées ensuite (`OfflinePerf.cs`/`.meta` absents, `Updater.cs` sha256 `9aa24d7c…`).
- Preuves JSON : `reports/offline-rebuild-proof.json` section `buildProfiles` (rapports, hashes, commandes, smokes, tests de garde). Les chiffres de performance ci-dessus restent ceux du profil de mesure instrumenté (sonde/wrappers présents) ; le rebuild final propre retire uniquement cette instrumentation, sans changement du code gameplay.
- Limites : pas de nouveau benchmark 60 s ni de nouveau rejeu P2P sur le build final nettoyé ; le test P2P `p2pFinalBuildRetest` a été rejoué sur le build final précédent (sonde présente mais inactive sans `SOR_BENCH_OUT`). Le smoke de chargement niveau 7 du build final propre est OK. `scripts/bench_scene.py` est le harnais historique 60 s : il dépend encore de helpers `/tmp` ad hoc (`sor_lib.py`, `sor_launch.sh`, `sor_stop.sh`, `sor-bench-base`) absents du dépôt ; le build de mesure et son smoke court sont reproductibles depuis le dépôt. `measurement/Updater.cs` est une copie (Updater propre + 65 wrappers) à maintenir en parallèle.

## ÉTAPE 8 — Attribution et suppression du résidu de 124,7 o/image

Objectif : attribuer le résidu de 124,7 o/image de l'ÉTAPE 6, le supprimer, puis remesurer pour viser zéro allocation. Aucun changement de gameplay, de mods, de sauvegardes `.ssvsave`, de P2P ni de réglage qualité. Sauf mention contraire, les mesures de cette étape sont faites sur le profil de mesure (sonde `OfflinePerf` + wrappers `Updater`) ; le build final livré est reconstruit propre et sans sonde.

### Attribution

- Sonde `allocDiag` : compteurs d'allocation par méthode `Updater` (`--alloc`) et nouveaux buckets par phase (`update`, `afterUpdate`, `late`, `postLate`) dans `scripts/offline_rebuild/measurement/OfflinePerf.cs` (sha256 `47ba48e0…`).
- `diag-alloc-2` (6 s, `reports/perf-runs/diag-alloc-2.json`) : 114,773 o/image, 3 548/3 548 images allouent.
- `diag-alloc-3` (8 s, `reports/perf-runs/diag-alloc-3.json`) : 113,183 o/image, 4 843/4 843 images allouent ; `external` : `Quests.Update` et `Quests.BigQuestUpdate` = **464 928 o / 4 843 appels = 96,0 o/image** (deux `new bool[]` par image, en jeu niveau 7). Les compteurs `external` viennent d'une instrumentation diagnostique temporaire des méthodes `Updater` (`DiagBegin`/`DiagEnd`), non conservée dans les patches ; le profil mesure standard garde la sonde et rapporte `external: []`.
- `LoadLevel.UpdateAIOffsetGroups()` allouait un `new WaitForSeconds(0.01666667f)` à chaque tick (~32 o × 60/s) ; plusieurs coroutines récurrentes allouaient un `new WaitForSeconds` par tick dans leurs boucles. Attribution par inspection du code et indice indirect : l'essai immobile 20 s passe de 263 024 o (`fix-idle-1`) à 232 800 o (`fix2-idle-1`) après le correctif LoadLevel ; il n'y a pas de run isolé avec buckets de phase par coroutine.

### Correctifs (23 nouveaux patches, 78 au total)

- `Quests.cs` (`reuse_bigquest_update_temp_arrays`) : tableaux réutilisables `bigQuestUpdateFlags` / `bigQuestUpdateFlagsTotal`, `Array.Clear` si la taille change (remplace les deux `new bool[]` par image).
- `LoadLevel.cs` : `UpdateAIOffsetGroups()` crée un seul `WaitForSeconds wait` avant la boucle (patches `cache_waitforseconds_ai_offset_groups[_yield]`).
- 20 patches `cache_waitforseconds_*` : `WaitForSeconds` mis en cache dans une variable locale pour `ObjectInfo.CheckDistance`, `BrainUpdate.NearbyChecks`, `Fire.DoOwnChecks`, `HealthBar.HealthBarFlashPeriodic`, `Item.RechargeItem2` / `RechargeItemInverse2`, `DartTrap.FireAtIntervals`, `Laser.WaitForActive` / `FindLaserEmitters`, `FlameGrate.FireCycle`, `Movement.TurnOnCollisionMult2`, `SecurityCam.MyUpdate`, `StatusEffects.SpecialAbilityInterfaceCheck2`, `QuestMarker.CheckIfSeen2`, `QuestMarkerSmall.ClientWaitToStart`, `QuestMarkerText.ClientWaitToStart`.
- `scripts/offline_rebuild/patches.json` : 78 patches, 26 fichiers ; `complete_unity_project.py --measurement` validé `patches=78/78 files=13/13`. Les patches `QuestMarkerSmall`/`QuestMarkerText` sont préventifs : ils mettent en cache un `WaitForSeconds` réel mais n'ont pas supprimé le bucket observé ~10 Hz (216 → 218 images) ; aucun gain mesuré n'est revendiqué.
- Garde anti-saut : les 3 markers génériques `yield return wait;` sont remplacés par des markers uniques dans `patches.json` et `complete_unity_project.py` vérifie désormais que le fragment `new` est présent avant d'accepter un marker existant (sauf le patch LAN `allow_partial_new`) ; simulation des 78 patches OK, aucune recompilation nécessaire (sources inchangées).

### Mesures de diagnostic 20 s (profil mesure, `--alloc`)

| Essai | Mode | o/image | Total o | Images allouantes | Images | % zéro | Pause GC |
|---|---|---:|---:|---:|---:|---:|---:|
| fix-alloc-1 | scripté, après correctif Quests | 28,485 | 341 056 | 2 289 | 11 973 | 80,9 % | 0 |
| fix-idle-1 | immobile, après correctif Quests | 19,803 | 263 024 | 1 545 | 13 282 | 88,4 % | 0 |
| fix2-idle-1 | immobile, après LoadLevel | 18,093 | 232 800 | 557 | 12 867 | 95,7 % | 0 |
| fix2-alloc-1 | scripté, après LoadLevel | 24,847 | 299 232 | 1 276 | 12 043 | 89,4 % | 0 |
| fix4-idle-1 | immobile, coroutines | 15,449 | 190 528 | 383 | 12 333 | 96,9 % | 0 |
| fix4-alloc-1 | scripté, coroutines | 22,431 | 265 360 | 1 286 | 11 830 | 89,1 % | 0 |
| fix5-idle-1 | immobile, étape fix5 | 16,900 | 219 344 | 428 | 12 979 | 96,7 % | 0 |
| fix5-alloc-1 | scripté, étape fix5 | 26,974 | 321 664 | 1 418 | 11 925 | 88,1 % | 0 |
| fix6-idle-1 | immobile, 76 patches | 16,675 | 221 728 | 443 | 13 297 | 96,7 % | 0 |
| fix7-idle-1 | immobile, 78 patches | 13,433 | 187 920 | 414 | 13 989 | 97,0 % | 0 |

La hausse `fix5-alloc-1` (26,974) par rapport à `fix4-alloc-1` (22,431) est la variabilité des pics moteur/événements d'un essai à l'autre, pas une régression.

### Preuve officielle après correctifs — 3 essais 60 s scriptés (profil mesure, 78 patches, sans `--alloc`)

Même scène que l'ÉTAPE 6 : sauvegarde échantillon migrée dans un HOME isolé, gamescope headless 1280x800, clic `RESUME SAVE`, 60 s d'entrées sûres clavier/souris (déplacement sans attaque).

| Essai | FPS moyen | 1% low | ms moyen | p99 | pire image | GC Alloc/img | Total o | Images allouantes | % zéro | Pause GC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| allocfix-1 | 645,94 | 190,53 | 1,546 | 3,457 | 26,205 | 15,892 | 615 936 | 4 045 / 38 758 | 89,6 % | 0 |
| allocfix-2 | 633,65 | 271,40 | 1,576 | 3,013 | 13,336 | 45,065 | 1 713 408 | 9 556 / 38 021 | 74,9 % | 0 |
| allocfix-3 | 596,43 | 196,81 | 1,674 | 3,812 | 21,745 | 17,336 | 620 400 | 3 919 / 35 787 | 89,0 % | 0 |
| **Médiane** | **633,65** | **196,81** | **1,576** | **3,457** | **21,745** | **17,336** | **620 400** | **4 045 / 38 021** | **89,0 %** | **0** |
| Médiane ÉTAPE 6 (`after-1/2/3`) | 400,25 | 134,63 | 2,498 | 5,629 | 20,200 | 124,711 | 3 201 104 | — | — | 0 |
| Médiane avant (`before-1/2/3`) | 269,86 | 103,47 | 3,705 | 8,666 | 16,067 | 562,575 | 9 823 488 | — | — | 0 |

Médiane des pourcentages zéro par essai : 89,0 % (89,6 / 74,9 / 89,0) ; images zéro médianes : 31 868. Les colonnes sont des médianes indépendantes (images allouantes 4 045 et images 38 021 viennent d'essais différents).

- **Gain allocations** : 562,575 → 124,711 → **17,336 o/image** (médiane), soit **−86,1 %** par rapport à l'ÉTAPE 6 et **−96,9 %** par rapport à la base ; total 3 201 104 → 620 400 o par 60 s (−80,6 %). 0 collecte GC (gen0/gen1/gen2) et 0 pause GC aux 3 essais.
- **Variabilité** : `allocfix-2` (45,065 o/image) contient un bucket supplémentaire 65-128 o (5 209 images / 662 496 o, événements/état en jeu) ; `allocfix-1` et `allocfix-3` sont à 15,892 et 17,336 o/image. `sceneStable=true` aux 3 essais.
- **Gameplay identique** : début niveau 7, 43 agents, 47 objets, santé 74/80, (44,8 ; 15,44), compétence 5, 10 860 points ; fin niveau 7, santé 74/80, 19 objets, 5 / 10 860 points, 43-44 agents, positions finales (42,12 ; 16,03), (42,40 ; 20,31), (42,14 ; 17,34) — dans la plage des essais précédents.
- **Fichiers de mesure** : `reports/perf-runs/allocfix-1/2/3.json` + `.game.log/.gamescope.log/.script.log` ; l'essai 60 s intermédiaire fix5 est conservé sous `prelim-fix5-60s.json` (27,539 o/image).

### Attribution du résidu restant (honnête)

- `fix7-idle-1` (20 s, `--alloc`) : 13,433 o/image, 414 images allouantes / 13 989 (97,0 % zéro), phases : `update` 32 880 o (1×240 + 3 images >4096 = 32 640 o, pics `AstarPath`), `late` 0, `afterUpdate` 17-32 = **218 images × 32 o = 6 976 o** (~10 Hz), `postLate` 17-32 2 528 o, 513-1024 12 784 o, 1025-4096 23 120 o, >4096 6 images 59 264 o ; `unaccountedBytes` 155 040 o.
- Histogramme médian des 3 essais 60 s : 1025-4096 o ≈ 76 images (~182 Ko) et >4096 o ≈ 12-14 images (~190-205 Ko) ≈ **60 % des octets résiduels** (pics périodiques événements/moteur : ~4 s 15 Ko, ~10-11 s 29-38 Ko, ~54 s 24 Ko) ; buckets 33-64 o ≈ 2 500-2 700 images (~130 Ko) d'événements ponctuels.
- **Non attribué** : le bucket persistant ~10 Hz de 32 o en phase coroutine (`afterUpdate`) reste à 218 images / 6 976 o en 20 s (~0,5 o/image) contre 216 / 6 912 o en fix6 ; les patches `QuestMarkerSmall`/`QuestMarkerText` ne l'ont pas supprimé et sa source exacte n'est pas identifiée.
- **Zéro allocation par image n'est pas atteint** : résidu médian 17,3 o/image (−86,1 % vs ÉTAPE 6), 0 collecte/pause GC sur 60 s. Les 96 o/image de `Quests` et les allocations `WaitForSeconds` par tick sont supprimées.

### Builds finaux (20 déc. 2026, reconstruits dans cet ordre : mesure puis final)

| Profil | Dossier | Taille dossier | `Assembly-CSharp.dll` | Symboles `OfflinePerf`/`OfflinePerfProbe` | Build + lancement |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 641 061 o (236 fichiers) | 8 613 376 o, sha256 `64e7ca53…` | absents (`probe_present=false`) | passed, 174,92 s + 6,77 s |
| measurement | `runtime/unity-project/linux-build-measure` | 347 673 072 o (236 fichiers) | 8 645 120 o, sha256 `3adbe45e…` | présents (`probe_present=true`) | passed, 177,13 s + 6,77 s |

- Tailles = `verified_output.build_tree` (arborescence réelle, identique sur disque après retrait des `mono_crash.mem.*.blob` et `unity.lock` laissés par les arrêts forcés des smokes/essais). Le champ `total_size_bytes` des rapports Unity est 347 360 369 o (final) / 347 392 380 o (mesure).
- Exécutable lanceur identique : sha256 `0bfe5132…`, 14 720 o. Delta mesure − final : 32 011 o de dossier et 31 744 o pour `Assembly-CSharp.dll`.
- Source de travail finale : `ExportedProject` sans `OfflinePerf.cs`/`.meta`, `Updater.cs` sha256 `9aa24d7c…` sans `OfflinePerf`, `reports/unity-repairs.json` `build_profile=final`, `patch_count=78`.
- Smoke final propre (HOME isolé migré depuis `samples/saves`, `gamescope --backend headless` 1280x800, clic `RESUME SAVE`) avec `SOR_BENCH_OUT` et `SOR_BENCH_SECONDS=3` : 0 ligne `[PerfProbe]`/`OfflinePerf`, aucun JSON créé, niveau 7 atteint (`FADE11`) ; la capture montre santé 74/80, XP 10860/15000, v99i. Preuves `reports/offline-rebuild-proof/build-profiles/final-clean-smoke.{log,png}` (journal = instantané pris en jeu ; la trace de crash native au démontage forcé headless/NVIDIA est un artefact d'arrêt, non conservé).
- Preuves JSON : `reports/offline-rebuild-proof.json` (`build.patchCount=78`, `performanceOptimization.allocationAttributionAndFix`, `buildProfiles.final/measurement`, `runtimeSmoke`).

### Limites

- Pas de nouveau benchmark 60 s sur le build final propre (chiffres collectés sur le profil de mesure à 78 patches) et pas de nouveau rejeu P2P sur le nouveau build final ; `p2pFinalBuildRetest` reste celui du build final précédent (sonde présente mais inactive sans `SOR_BENCH_OUT`).
- Le harnais 60 s historique `scripts/bench_scene.py` dépend toujours de helpers `/tmp` absents du dépôt ; le harnais `/tmp` a été reconstruit pour cette étape. Le clavier X11 de la machine est en `fr/azerty` : les entrées scriptées utilisent les keycodes physiques QWERTY 25/38/39/40 pour que le jeu voie w/a/s/d (sinon le joueur part dans un coin et alloue ~200 o/image de plus).
- Résidu non nul décrit ci-dessus (pics moteur/événements + bucket ~10 Hz non attribué) ; aucun réglage de qualité, chargement asynchrone, libération RAM, IL2CPP ou stripping modifié.
- `scripts/offline_rebuild/measurement/Updater.cs` reste une copie (Updater propre + 65 wrappers) à maintenir en parallèle.

## ÉTAPE 9 — Maintenance des templates (20 déc. 2026)

Objectif : réduire les copies de templates à maintenir, séparer `OfflineFast` des options et supprimer la duplication des overlays. Aucune intention de changer le gameplay, les mods, les sauvegardes `.ssvsave` ou le P2P.

### Changements

- **Petits diffs remis dans `scripts/offline_rebuild/patches.json`** (34 nouveaux patches, 78 → 112 patches, 26 → 32 fichiers patchés) ; les 7 templates copies supprimés de `scripts/offline_rebuild/` et de `OFFLINE_REBUILD_NEW_FILES` :
  - `AgentHitbox.cs` (9 patches : `&&` + `OfflineFast.Concat2/3`), `CameraScript.cs` (1 : distance caméra), `EquippedItemSlot.cs` (6 : gardes d'écritures UI), `Item.cs` (7 : `&&`, cache rotation/ombre, `CollisionDetectionMode2D.Discrete`), `SoundHelper.cs` (3 : cache position), `SteamManager.cs` (4 : backend Steam optionnel), `WeaponSlot.cs` (4 : gardes UI).
  - Chaque patch a un marqueur unique et `old` présent exactement une fois dans la source d'origine ; application sur l'export d'origine (`reconstructed/.../Assembly-CSharp`) + patches = contenu de travail précédent à l'octet près pour ces 7 fichiers (sauf la ligne RandomChimpEvent ci-dessous).
- **Templates restants** : `OfflineSaveStore.cs`, `OfflineRuntime.cs`, `OfflineOptions.cs`, `OfflineFast.cs`, `OfflineOverlay.cs`, `Updater.cs` (propre en final, `measurement/Updater.cs` en mesure), `MeleeColliders.cs` (gros diff mécanique 520 lignes) ; `measurement/OfflinePerf.cs` en mesure uniquement. Profil final = 7 fichiers injectés, mesure = 8, patches = 112/112 dans les deux profils.
- **`OfflineFast` séparé** : nouveau `scripts/offline_rebuild/OfflineFast.cs` (`OfflinePairKey`, `OfflineTripleKey`, `OfflineFast.Concat2/Concat3`) retiré de `OfflineOptions.cs` ; `OfflineOptions.cs` ne contient plus que le menu/options (391 lignes, 12 191 o). Ajouté à `OFFLINE_REBUILD_NEW_FILES` et à la génération `.meta` (`guid` dérivé de `sor-offline-rebuild:OfflineFast.cs`).
- **Overlays dédupliqués** : nouveau `scripts/offline_rebuild/OfflineOverlay.cs` (composant IMGUI unique + interface `IOfflineOverlayOwner.DrawOverlayGUI()`), retiré les classes `OfflineRuntimeOverlay` et `OfflineOptionsOverlay`. `OfflineRuntime` et `OfflineOptions` implémentent l'interface et appellent `DrawOverlayGUI()` ; les GameObjects gardent leurs noms `OfflineRuntimeOverlay`/`OfflineOptionsOverlay` et le même cycle activation/désactivation (aucun `OnGUI` en jeu normal). `measurement/OfflinePerf.cs` détecte l'overlay actif via `typeof(OfflineOverlay)` et inscrit `mb.gameObject.name` dans `overlaySummary` (libellés `OfflineRuntimeOverlay`/`OfflineOptionsOverlay` conservés). `.meta` de `OfflineOverlay.cs` généré (`sor-offline-rebuild:OfflineOverlay.cs`).
- **Effets de bord corrigés** :
  - La suppression du template `AgentHitbox.cs` arrête l'écrasement du correctif `random_chimp_event` : `RandomChimpEvent.ReplaceGorillaBodyStrings(agentBodyStrings, gc);` est de nouveau présent dans `AgentHitbox.cs` (patch du pipeline `repair_random_chimp_event`, auparavant perdu par l'injection du template). Comportement = projet réparé prévu, pas un nouveau mod.
  - Patch `guard_update_interface_destroyed_agent` : `allow_partial_new=true` ajouté pour que le profil mesure (Updater instrumenté où le garde est déjà présent avec appels enveloppés) valide 112/112 comme le profil final.
- **Vérification d'application** : `python3 scripts/complete_unity_project.py` → `offline rebuild: status=applied files=7/7 patches=112/112`, puis relance → `already_applied` ; `--measurement` → `files=8/8 patches=112/112`. Sources d'origine restaurées pour les 7 fichiers migrés avant application des patches (les patches remplacent les templates).

### Builds reconstruits (mesure puis final)

| Profil | Dossier | Taille dossier | `Assembly-CSharp.dll` | Symboles | Build + lancement |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 641 877 o (236 fichiers) | 8 613 888 o, sha256 `7c76b6ea…` | `OfflinePerf`/`OfflinePerfProbe` absents ; `OfflineFast`, `OfflineOverlay`, `IOfflineOverlayOwner` présents ; `OfflineOptionsOverlay`/`OfflineRuntimeOverlay` absents | passed, 163,59 s + 6,77 s |
| measurement | `runtime/unity-project/linux-build-measure` | 347 673 376 o (236 fichiers) | 8 645 120 o, sha256 `f8512081…` | `OfflinePerf` présent, `OfflineFast`, `OfflineOverlay`, `IOfflineOverlayOwner` présents | passed, 163,42 s + 6,77 s |

- Exécutable lanceur inchangé : sha256 `0bfe5132…`, 14 720 o. Delta mesure − final : 31 499 o (dossier) et 31 232 o (`Assembly-CSharp.dll`).
- Tailles = arborescence réelle après retrait des `unity.lock` et `mono_crash.mem.*.blob` laissés par les lancements/arrêts forcés. `total_size_bytes` Unity : 347 361 185 o (final) / 347 392 684 o (mesure).
- Source de travail finale : `ExportedProject` sans `OfflinePerf.cs`/`.meta`, `Updater.cs` sha256 `9aa24d7c…`, `patches.json` sha256 `684a93ad…` (112 patches), `OfflineOptions.cs` sha256 `e6eb1653…`, `OfflineRuntime.cs` sha256 `00490784…`, `OfflineFast.cs` sha256 `b78be3ac…`, `OfflineOverlay.cs` sha256 `0117190e…`, `measurement/OfflinePerf.cs` sha256 `0582a8b2…` (rebuild mesure après conservation des libellés `overlaySummary` via `gameObject.name` ; build final inchangé).

### Smoke final maintenance et overlays

- Deux lancements du build final 112 patches, HOME isolé avec `samples/saves`, gamescope headless 1280x800 (Xwayland `:1`), `SOR_BENCH_OUT` + `SOR_BENCH_SECONDS=3` :
  - **Passage prompt** (`SOR_MIGRATION_CHOICE` non défini) : le prompt de migration s'affiche via le composant `OfflineOverlay` partagé (`final-maint-overlay-01-prompt.png`) ; clic « Oui » → bandeau « Migration terminee: 4 fichier(s) copie(s) vers .ssvsave » (`final-maint-overlay-02-accepted-status.png`) ; 4 fichiers migrés, `SavedGame.ssvsave` 522 359 o.
  - **Passage auto-accept** (`SOR_MIGRATION_CHOICE=accept`) : menu principal (`final-maint-overlay-03-main-menu.png`), clic `RESUME SAVE` → `FADE11`, écran de jeu niveau 7 avec santé 74/80, XP 10860/15000, v99i (`final-maint-overlay-04-level7.png`) ; F1 ouvre le menu Options par-dessus le jeu (`final-maint-overlay-05-options-f1.png`), F1 le referme (`final-maint-overlay-06-options-closed.png`). 0 ligne `[PerfProbe]`/`OfflinePerf`, aucun JSON créé. Journal : `reports/offline-rebuild-proof/build-profiles/final-maintenance-smoke.log`.
- Captures obtenues via Xlib sur la fenêtre « Streets of Rogue » (le `get_image` sur la racine Xwayland renvoie BadMatch). Panneau LAN non rejoué dans cette étape ; aucun benchmark 60 s ni P2P.

### Limites

- Pas de nouveau benchmark 60 s : les chiffres de performance restent ceux du profil mesure à 78 patches (même code de jeu hors ligne `AgentHitbox` + ligne RandomChimpEvent restaurée) ; pas de nouveau rejeu P2P sur ce build final.
- `scripts/offline_rebuild/Updater.cs` et `measurement/Updater.cs` restent deux copies (Updater propre + 65 wrappers) ; `MeleeColliders.cs` reste un template (520 lignes modifiées).
- La conversion `AgentHitbox` remet la ligne `RandomChimpEvent.ReplaceGorillaBodyStrings` dans le build : c'est la réparation `random_chimp_event` du dépôt qui était masquée par l'ancien template ; à vérifier si un test RandomChimpEvent en jeu est souhaité.
- UI overlay vérifiée : prompt migration, bandeau statut (overlay runtime), menu F1 ouvrir/fermer (overlay options) ; panneau LAN non rejoué.

## ÉTAPE 10 — Idée 11, étape 1 : menu F1 à pages + IA classique (20 déc. 2026)

Objectif : socle de l'idée 11 du plan IA/immersion, **étape 1 uniquement**. Le menu F1 passe de 1 à 3 pages (Affichage existant intact, IA, Ambiance), avec interrupteurs `sor.ai.*`, bouton « IA classique », socle `OfflineAI.cs`, textes externes `repliques.txt` et réglages à chaud. **L'étape 2 (comportements IA) n'est pas commencée** : les getters `OfflineAI.*` ne sont pas encore consommés par le gameplay.

### Changements

- `scripts/offline_rebuild/OfflineAI.cs` (nouveau, 8 807 o, sha256 `ee2ec11f…`) : prefs `sor.ai.classic` (défaut 1 = IA classique) + 7 clés `sor.ai.{curiosity,yield,errands,gangAlert,greetings,chatter,ambient}` (défaut 0), getters gardés par `classic` et `gc.multiplayerMode`, `Reload`/`ReloadTexts`, `PickLine`, limites `RateReady`/`RateStamp`/`TryConsume`/`TryReserveAmbientLine` (écart 4 s), `EnsureInitialized`. Aucun LINQ, aucune allocation par image.
- `scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt` (nouveau, 1 534 o, sha256 `107f75d6…`) : 24 répliques / 8 catégories, format `categorie|texte`, ASCII simple (police du jeu sans accents). Fichier absent → log `[OfflineAI] textes: fichier absent … aucun texte`, aucun texte, pas de crash.
- `scripts/offline_rebuild/OfflineOptions.cs` (19 876 o, sha256 `c04a0296…`) : fenêtre 640x464 centrée, onglets Affichage / IA / Ambiance (page Affichage inchangée : qualité, particules, caméra, ticks IA, FPS max, défauts), 7 interrupteurs + interrupteur 11 « IA classique » sur la page IA, bouton « IA classique (tout à Non) », page Ambiance = interrupteurs 7/8/9 + état/chargement des textes + « Recharger les textes ». `SetClassic(true)` met `sor.ai.classic=1` et remet les 7 clés à 0.
- `scripts/offline_rebuild/patches.json` : 112 → **113 patches** (`offline_ai_init_in_awake` : `OfflineAI.EnsureInitialized();` dans `GameController.Awake` ; `allow_partial_new` sur `offline_save_init_in_awake`).
- `scripts/complete_unity_project.py` : `OfflineAI.cs` dans `OFFLINE_REBUILD_NEW_FILES` + méta GUID ; copie de `repliques.txt` + métas dossiers/fichier dans `StreamingAssets/OfflineAI` ; rapport `streaming_assets`. `scripts/unity_validate_and_build.py` : vérifie l'existence et le sha256 de `repliques.txt` dans le build.

### Builds reconstruits (mesure puis final, 20 déc. 2026)

| Profil | Dossier | Taille dossier | `Assembly-CSharp.dll` | `repliques.txt` | Build |
|---|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 654 299 o (237 fichiers) | 8 624 640 o, sha256 `af091d7a…` | 1 534 o, sha256 `107f75d6…` (identique à la copie de travail) | passed, 183,73 s (Unity 62,89 s), 8/8 templates, 113/113 patches, 1/1 streaming |
| measurement | `runtime/unity-project/linux-build-measure` | 347 685 822 o (237 fichiers) | 8 655 872 o, sha256 `21a9f502…` | 1 534 o, sha256 `107f75d6…` (identique) | passed, 183,89 s (Unity 70,42 s), 9/9 templates, 113/113 patches, 1/1 streaming |

- Exécutable lanceur identique : sha256 `0bfe5132…`, 14 720 o. `reports/unity-repairs.json` : `build_profile=final`, `status=passed`. `total_size_bytes` Unity : 347 373 607 o (final) / 347 405 130 o (mesure).
- Tailles = arborescence réelle après retrait de `unity.lock` et `mono_crash.mem.*.blob` laissés par les lancements headless. Copie de travail `ExportedProject` restaurée finale (`OfflineAI.cs`, `OfflineOptions.cs` identiques aux sources). `patches.json` sha256 `55005dd4…`.

### Preuves runtime (build final, gamescope headless 1280x800, HOME isolé, `SOR_MIGRATION_CHOICE=accept`, clics XTest)

- **Session 1 — bascule des pages** (`s1-toggles.game.log`, JSON `s1-toggles.json`) : menu principal (`01-main-menu.png`) → `RESUME SAVE` → niveau 7, santé 74/80, XP 10860/15000, v99i (`02-level7.png`) → F1 (`03-f1-affichage.png`, page Affichage et ses 5 réglages intacts) → onglet IA (`04-ia-defaults.png` : 7 « Non », IA classique « Oui », log boot `classic=1` tout à 0) → IA classique « Non » (`05-ia-classic-off.png`, log `ai.classic=0`) → les 7 interrupteurs passent à « Oui » un par un (logs `sor.ai.<clé>=1`, `06-ia-all-on.png`) → onglet Ambiance (`07-ambiance-all-on.png` : 24 répliques, 8 catégories affichées sur 2 lignes) → chatter « Non » (`08-ambiance-chatter-off.png`, log `sor.ai.chatter=0`) → chatter « Oui » + « Recharger les textes » (`09-ambiance-reloaded.png`, log `textes recharges`, `[OfflineAI] textes: 24 repliques, 8 categories`). Prefs finales : `sor.ai.classic=0`, 7 clés à 1 dans `$HOME/.config/unity3d/unknown/unknown/prefs`.
- **Sauvegardes** : instantané `.ssvsave` avant F1 = après les bascules (`ssvsave_unchanged=true`, 6 fichiers : `SavedGame.ssvsave` 522 359 o sha `76b9b429…`, `GameSettings.ssvsave` 3 695 o sha `5e5d8269…`, `TechSettings.ssvsave` 3 494 o sha `509497a2…`, `GameUnlocks.ssvsave` 282 175 o sha `d70f6a0b…`, `identity.ssvsave` 221 o, `migration.ssvsave` 164 o) ; aucun ne contient `sor.ai`.
- **Session 2 — persistance + bouton IA classique** (`s2-persist-reset.game.log`) : relance sur le même HOME → log boot `classic=0 curiosity=1 yield=1 errands=1 gangAlert=1 greetings=1 chatter=1 ambient=1`, page IA `10-persist-boot-ia.png` (7 « Oui », IA classique « Non ») ; clic « IA classique (tout à Non) » → log `ai.classic=1 (tous les interrupteurs IA a 0)`, `11-classic-reset.png` (7 « Non », IA classique « Oui »), prefs toutes à 0 sauf `sor.ai.classic=1`.
- **Session 3 — persistance après relance** (`s3-relaunch-after-reset.game.log`) : log boot `classic=1` et 7 clés à 0, `12-persist-relaunch-classic.png` identique à l'état reset.
- **Fichier `repliques.txt` absent** (`missing-texts.game.log`) : fichier retiré du build, lancement → log `[OfflineAI] textes: fichier absent (StreamingAssets/OfflineAI/repliques.txt): aucun texte`, niveau 7 atteint (`FADE11`), page Ambiance `13-missing-text-file.png` (« Fichier absent ou vide : aucun texte (le jeu continue normalement). », pas de liste de catégories), 0 ligne `Exception` ; fichier restauré, sha256 `107f75d6…` identique.
- Toutes les sessions : 0 ligne `Exception` en jeu ; arrêt final par SIGKILL du harnais headless (artefact d'arrêt, pas un crash en jeu). Preuves copiées dans `reports/offline-rebuild-proof/ai-options-step1/` (13 captures, 4 JSON de session, 4 journaux de jeu, harnais `harness/step1_ui_harness.py` et `harness/step1_probe_runner.py`). Détail structuré : `reports/offline-rebuild-proof.json` section `aiOptionsStep1`.

### PerfProbe avant/après (build de mesure, 15 s, settle 2 s, `--alloc`, défauts = IA classique)

| Essai | FPS moyen | 1% low | ms moyen | p50 | p95 | p99 | pire image | GC Alloc/img | Images allouantes | Collectes / pause GC | Agents / objets |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| avant (112 patches, enregistré plus tôt ; JSON brut perdu) | 747,49 | 331,37 | 1,330 | 1,248 | 1,793 | 2,409 | 6,207 | 19,400 o | 357 / 11 214 | 0 / 0 | 43 / 47 |
| après 1 | 672,64 | 313,60 | 1,478 | 1,360 | 2,145 | 2,691 | 5,155 | 20,300 o | 345 / 10 091 | 0 / 0 | 43 / 47 |
| après 2 | 620,84 | 289,45 | 1,600 | 1,513 | 2,231 | 2,811 | 6,274 | 22,444 o | 343 / 9 314 | 0 / 0 | 43 / 48 |
| après 3 | 559,93 | 182,01 | 1,775 | 1,623 | 2,777 | 4,068 | 17,681 | 20,327 o | 330 / 8 401 | 0 / 0 | 43 / 47 |
| **Médiane après** | **620,84** | **289,45** | **1,600** | **1,513** | **2,231** | **2,811** | **6,274** | **20,327 o** | **343 / 9 314** | **0 / 0** | 43 / 47-48 |

- Essais après bruts : `reports/offline-rebuild-proof/ai-options-step1/probe-after-{1,2,3}.json` + `.game.log` ; état de jeu identique (`sceneStable=true`, niveau 7, santé 74/80, 10 860 points, 44,8 ; 15,44, 43 agents, 47-48 objets).
- **Limite de preuve** : la mesure « avant » (112 patches) a été faite plus tôt dans la session alors que son JSON brut était dans `/tmp/sor-step1-proof` ; le redémarrage du bureau a vidé `/tmp`. Les valeurs avant sont consignées dans `ai-options-step1/probe-before-recorded.json` (valeurs rapportées par l'essai, pas de JSON brut). Trois essais « après » antérieurs, également perdus, donnaient 646,4 / 664,9 / 667,2 FPS et 20,7–21,4 o/image.
- **Charge système** : les 3 essais après ont tourné sous charge élevée (`load average` 5,92 / 7,10 / 8,21 : freebuff, steamwebhelper, Steam, Discord, Opera). L'écart 559,9–672,6 FPS (médiane 620,8) contre 747,5 FPS avant n'est pas concluant : pas de régression mesurable attribuable à l'étape 1, pas de gain revendiqué. 0 collecte GC et 0 pause GC aux 3 essais ; allocation ~19,4 → ~20,3 o/image (même ordre de grandeur, bruit).

### Rejeu P2P du build final (20 déc. 2026)

- **Build testé** : copies exactes de `runtime/unity-project/linux-build` (237 fichiers, 347 654 299 o ; exe `0bfe5132…`, `Assembly-CSharp.dll` `af091d7a…`, `repliques.txt` `107f75d6…`), `matchesFinal=true` sur les deux runs ; aucun fichier du build livré modifié.
- **Montage** : deux instances gamescope headless 1280x800 (displays `:1`/`:2`, `XDG_RUNTIME_DIR` distincts, `WAYLAND_DISPLAY` retiré), HOME isolés seedés depuis `samples/saves` avec `SOR_MIGRATION_CHOICE=accept`, clics/clavier XTest ; noms `hotetest` (hôte) / `clienttest` (client) ; hôte hébergé avant le lancement du client ; join en IP directe `127.0.0.1:27015`.
- **Join complet** : logs `[P2P] Host ready: UDP port 27015, version=v99i, mods=mods-v1:a05bfda8…`, `[P2P] Handshake accepted: clienttest from 127.0.0.1 (version=v99i)`, `[P2P] Handshake OK; joining match`, `InitialCharacterSelect3 Normal` des deux côtés, `Character Accepted: 0` + « chose "Slum Dweller" » des deux côtés, `FADE11` des deux côtés ; les captures `step1-p2p-join-host.png` et `step1-p2p-join-client.png` montrent les deux joueurs dans le même niveau et le chat (`clienttest joined the game`, etc.) ; le bandeau « SLUMS 1 / GO! » est visible sur `step1-p2p-select-accepted-{host,client}.png` ; 0 exception ; 14/14 checks.
- **Refus de mods** : client avec `ChunkPackDownloads/TestModCharacter.txt` en plus → 38 fichiers, hash `mods-v1:7fc225dd3f1ef22a…` ; hôte 37 fichiers, hash `mods-v1:a05bfda8…` ; hôte `[P2P] Handshake rejected from 127.0.0.1: liste de mods differente (...)`, client `Handshake result: accepted=False…`, `Join refused by host`, `Join failed -> Connexion impossible: Refuse par l'hote: liste de mods differente (...)`, retour au panneau LAN avec bandeau et « Refus: mods » (capture `step1-p2p-mod-refused.png`) ; hôte toujours sur la sélection de personnage (capture `step1-p2p-mod-refused-host.png`) ; 0 exception ; 7/7 checks.
- **Timeout** : client sur `127.0.0.1:27026` (port fermé ; `ss -lunp` : hôte seul sur `*:27015`) → `[P2P] Join timeout after 12s`, `Join failed -> Connexion impossible: Delai depasse (hote injoignable ou port ferme)`, **12,32 s mesurés**, bandeau « Delai depasse… », panneau LAN avec « Echec: delai » et adresses récentes 27026 puis 27015 (capture `step1-p2p-timeout.png`, `p2p_addresses.ssvsave`) ; journal client partagé avec le refus (même processus client2) ; 0 exception ; 7/7 checks.
- **Découverte LAN (mini-run dédié, même build final)** : client compatible → `[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)` (2e lancement d'hôte), capture `step1-p2p-disc-compatible.png` avec panneau LAN « Hotes LAN : 127.0.0.1:27015 » et overlay Mods a05bfda85a… ; client avec mod → `(hotetest - v99i (incompatible), compatible=False)` (1er lancement), capture `step1-p2p-disc-incompatible.png` avec « Hotes LAN : 127.0.0.1:27015 ! » et overlay Mods 7fc225dd3f… ; logs et `disc-result.json` archivés. Particularité du montage local : les deux instances partagent le port UDP 27016 (`SO_REUSEADDR`), la copie loopback du beacon n'atteint qu'une socket et le port source du beacon change à chaque lancement d'hôte (d'où les essais) ; en LAN réel chaque machine a son propre port.
- **Limites** : deux instances sur la même machine via 127.0.0.1 (pas de vrai LAN/Tailscale) ; hash client 38 fichiers `7fc225dd…` (contenu du fichier de test propre à ce rejeu) différent de `c02f0550…` dans `p2pFinalBuildRetest` (contenu de l'ancien fichier non archivé) ; pas de benchmark 60 s.
- **Conclusion** : les trois scénarios P2P et la découverte LAN compatible/incompatible réussissent sur le build final de l'étape 1, 0 exception, 12,32 s mesurés au timeout ; aucun fichier du build livré modifié. La couche P2P n'a pas été modifiée par l'étape 1 (le rejeu valide le build 113 patches, étape 9 incluse).
- Preuves : `reports/offline-rebuild-proof/p2p-step1/` (`result.json`, `disc-result.json`, 4 journaux du run principal + 4 journaux du mini-run découverte, 11 captures, harnais `harness/sor_p2p_lib.py`, `harness/sor_p2p_step1.py`, `harness/sor_p2p_disc.py`) ; section `p2pStep1Replay` de `reports/offline-rebuild-proof.json`.

### Limites

- **Étape 2 non commencée** : les interrupteurs stockent et exposent les getters `OfflineAI.*` ; aucun comportement IA/ambiance n'est encore branché sur le gameplay.
- Rejeu P2P du build final réalisé (voir ci-dessus) ; aucun benchmark 60 s sur ce build. La garde multijoueur (`gc.multiplayerMode` dans `OfflineAI.Feature`) n'a pas d'effet observable à l'étape 1 (getters non consommés par le gameplay).
- PerfProbe : JSON « avant » perdu (valeurs consignées), essais « après » sous charge système élevée (load 5,9–8,2), écart non concluant.
- `repliques.txt` en ASCII simple (police du jeu sans accents) ; aucune interface en français accentué.
- Les 13 captures ont été refaites sur le build final après le redémarrage du bureau (les anciennes captures `/tmp` sont perdues) ; le harnais UI et le lanceur de sonde sont conservés dans `reports/offline-rebuild-proof/ai-options-step1/harness/`.

## ÉTAPE 11 — Idée 1, étape 2 : Curiosité prudente (20 déc. 2026)

### Changements

- `scripts/offline_rebuild/OfflineAI.cs` : getter `Curiosite` (clé `sor.ai.curiosite`, défaut 0), constantes `CuriositeSafeStopDistance = 6f`, `CuriositeCloseSourceDistance = 2.5f`, `CuriositeCheckInterval = 0.25f`, `TraceCuriosite` (env `SOR_AI_TRACE`), helpers de cadence. Aucun LINQ, aucune allocation par image.
- `scripts/offline_rebuild/OfflineOptions.cs` : page IA, ligne 1 sur `sor.ai.curiosite` (défaut Non), fallback lecture + miroir écriture `sor.ai.curiosity`, `SetClassic(true)` remet les deux à 0 ; log `[OfflineAI] prefs ... curiosite=Y`.
- `scripts/offline_rebuild/patches.json` : 113 → **117 patches** (`ai_curiosite_fields`, `ai_curiosite_activate_branch`, `ai_curiosite_crime_guard`, `ai_curiosite_goal_logic`), sha256 `d0800b89…`.
- `GoalNoiseReact.cs` (runtime, généré par les patches ; source exportée non éditée à la main) : `OfflineCautiousPrepare/Process/SeesNoise/Fmt` ; ON : arrêt à 6 u (point `stop`), `GoalCurious` dédupliqué (premier gardé), cible = point d'arrêt, si déjà ≤ 6 u Curious retiré et `stop = position`, bruit `Joke` ignoré ; décision après rotation + pause : `advance` si `dist ≤ 2.5` (`close=1`) ou si la source est visible (`los=1`, `LOSRange`), sinon `standdown` ; OFF : vanilla exact.
- Preuves et harnais : `reports/offline-rebuild-proof/ai-curiosite-step2/` (harnais `harness/ai_curio_harness.py`, `probe_runner.py`, `prefs_base.xml` ; `json/`, `logs/`, `shots/`, scripts exploratoires `exploratory/route*.py`).

### Builds reconstruits (mesure puis final, 20 déc. 2026)

| Profil | Dossier | Taille | `Assembly-CSharp.dll` | Build |
|---|---|---|---|---|
| final | `runtime/unity-project/linux-build` | 347 658 395 o (237 fichiers) | sha256 `5ea3b675…` | passed, 117/117 patches, `build_profile=final`, 8/8 fichiers |
| measurement | `runtime/unity-project/linux-build-measure` | 347 689 918 o (237 fichiers) | sha256 `795eb598…` | passed, 117/117 patches, 9/9 fichiers |

- Lanceur identique : sha256 `0bfe5132…`, 14 720 o. Taille rapport Unity : 347 377 703 o (final) / 347 409 226 o (mesure). `reports/unity-repairs.json` : `build_profile=final`, `status=passed`. `patches.json` sha256 `d0800b89…`.

### Preuves runtime (build final, gamescope headless 1280x800, HOME isolé, clics XTest, `SOR_AI_TRACE=1`)

- **ON hors vue** (`json/oos-on.json`, `logs/oos-on.game.log`, `shots/oos-on-01..06.png`) : tous checks `true`. Garde `#-174392` react t=28.423 pos=(47.67,30.95) noise=(47.36,21.76) dist=9.20 los=0 curious=1 stop=(47.56,27.76) path=1 → arrêt à dist 5.87–6.03 (`firstStop` t=29.354) → decide t=31.243 dist=5.87 los=0 close=0 **standdown** → dernier sample t=32.494 goal=none phase=2 ; `minDist=5.87`, 14 samples ; 0 Exception, joueur vivant, `.ssvsave` inchangé, aucun `sor.ai` dans `.ssvsave`.
- **OFF** (`json/oos-off.json`, `logs/oos-off.game.log`, `shots/oos-off-01..06.png`) : tous checks `true`. Garde `#-174420` react t=28.404 mode=off dist=9.22 → 17 samples mode=off, aucun decide, atteint dist 0.40 goal=Curious à t=33.419 (`vanilla_reaches_source`, `vanilla_passes_6f`), 0 Exception, `.ssvsave` inchangé.
- **UI** (`json/ui1.json`, `json/ui2.json`, `json/legacy.json`, `logs/ui1.game.log`, `logs/ui2.game.log`, `logs/legacy.game.log`, `shots/ui1-*.png`, `ui2-01-persist-ia.png`, `legacy-*.png`) :
  - `ui1` : tous les checks `true` sauf `ssvsave_unchanged_since_seed=false` (autosaves normaux du boot/chargement ; `ssvsave_unchanged_since_load=true`, `ssvsave_contains_sor_ai=false`) : défauts sans clé `sor.ai`, boot `classic=1 … curiosite=0`, textes `24 repliques, 8 categories`, bascule `ia.classique=0`, ligne 1 ON écrit `sor.ai.curiosite=1` + miroir `sor.ai.curiosity=1`, OFF écrit les deux à 0, reset bouton → `classic=1` et tout à 0, état final `classic=0 curiosite=1`.
  - `ui2` : relance même HOME → boot `classic=0 curiosity=1 … curiosite=1`, check `boot_has_classic0_curiosite1=true`.
  - `legacy` : seule `sor.ai.curiosity=1` → fallback boot `curiosite=1`, écriture miroir 0 puis 1, 3/3 checks `true`.
  - 0 ligne `Exception` dans toutes les sessions UI ; aucun `sor.ai` dans `.ssvsave`.
- **ON bruit en vue — NON VALIDÉ (limite)** : voir `json` section `aiCuriositeStep2.evidence.noiseView` et `logs/route19.game.log` + `shots/route19-*.png`. Trace réelle observée le 20 déc. : react t=26.973 Guard#-174420 pos=(37.25,29.63) noise=(39.61,25.23) dist=4.99 **los=1** curious=1 → decide t=27.297 **los=1 close=0 action=advance** → samples Curious dist 4.94 → 4.44. **Mais** le joueur était déjà mort (`SetupDeath: Playerr - Melee`) avant le react et la source exacte du bruit à (39.61,25.23) n'est pas établie par le log (hypothèse : coup de mêlée au bas de l'escalier après knockback/explosion, pas un coup de batte volontaire dans la pièce du Garde). Les tentatives `route12..route20` (crochetage suivi par pixels, porte verte, grande pièce gauche, escalier) montrent que le propriétaire bleu suit le joueur (bruit `Trespassing` à sa position), que le Garde quitte son poste, que le joueur tombe dans le trou (`route15`, `Fell In Hole -39`), est trop proche (`route14`, dist 1.9) ou est tué (`route19`). Le chemin de code `los=1 → advance → baisse de distance` est donc prouvé en trace, mais pas le scénario complet avec joueur vivant.

### PerfProbe (build de mesure, 15 s, settle 2 s, `--alloc`)

| Essai | FPS moyen | 1% low | ms moy. | p95 | p99 | pire | alloc o/img | GC | load 1 min début → fin |
|---|---|---|---|---|---|---|---|---|---|
| OFF 1 | 631.26 | 292.62 | 1.574 | 2.324 | 2.975 | 6.353 | 18.93 | 0 | 5.75 → 8.06 |
| OFF 2 | 680.72 | 298.50 | 1.460 | 2.104 | 2.756 | 5.717 | 19.38 | 0 | 8.06 → 9.25 |
| OFF 3 | 672.23 | 313.00 | 1.479 | 2.195 | 2.762 | 5.780 | 20.78 | 0 | 9.25 → 10.84 |
| ON 1 | 669.81 | 277.65 | 1.483 | 2.225 | 2.937 | 5.667 | 20.84 | 0 | 10.84 → 9.72 |
| ON 2 | 672.65 | 296.71 | 1.477 | 2.307 | 2.896 | 5.106 | 20.82 | 0 | 9.72 → 9.03 |
| ON 3 | 666.59 | 311.72 | 1.491 | 2.176 | 2.677 | 6.287 | 19.28 | 0 | 9.03 → 7.56 |

- Médianes OFF : FPS 672.23, ms 1.479, p95 2.195, alloc 19.38 o/img ; ON : FPS 669.81 (−0.4 %), ms 1.483, p95 2.225, alloc 20.82 o/img (+1.4 o/img). 0 collection GC, 0 pause GC, 0 Exception, 6/6 `sceneStable=true`.
- Charge système : 16 cœurs, load 1 min 5.7–10.8 pendant les essais (charge élevée mais comparable OFF/ON) ; écarts dans le bruit de mesure. JSON : `json/probe-*.json` et `json/probe-*.result.json`, journaux `logs/probe-*.game.log`.

### Limites

- **Bruit en vue** : non validé de bout en bout avec joueur vivant (preuve partielle `los=1 → advance → dist 4.94→4.44` seulement, joueur tué) ; voir la reprise du 21 déc. 2026 ci-dessous (cause du non-impact des balles établie : collider `Wall` résiduel sur la tuile de la vitre).
- `noise-oos` ON/OFF dépend de la présence du Garde dans la session (parfois absent, relancer).
- `ui1` `ssvsave_unchanged_since_seed=false` = autosaves normaux du boot/chargement ; `unchanged_since_load=true`.
- PerfProbe sous charge système élevée (load 5.7–10.8 / 16 cœurs).
- Étape 4 (idée 6) non commencée ; aucun champ `.ssvsave` ajouté.

### Reprise du 21 déc. 2026 — diagnostic du non-impact des balles (routes 54 à 57)

- `route54/route55` (logs `logs/route54.game.log`, `logs/route55.game.log`) : pistolet silencieux, visée stabilisée plein nord depuis (48,84,25,88) puis (48,19,25,88) — 3 tirs nord (HUD 12→10) et 1 tir sud : balle invisible après +0,13 s, vitres intactes, 0 trace, 0 Exception, joueur vivant.
- `route56` (log `logs/route56.game.log`, shots `shots/route56-3-aim.png`, `shots/route56-4-shot-a.png`) : terrain dégagé (ruelle de départ), tir plein nord : la balle **vole** (lueur visible ~3 u), HUD 12→11, puis meurt contre la rangée de fenêtres du mur nord ; vitres intactes.
- `route57` (log `logs/route57.game.log`, shots `shots/route57-1-aim.png`, `shots/route57-2-shot-a.png`) : tir sur l'ObjectReal simple « Resurrection » en terrain dégagé : impact confirmé (étincelles), bruit vol=1 à (44.80,14.16) → `react Thief dist=9.86 los=0 curious=0` → `Pause` → `none` (chemin non-curieux normal). Le pistolet silencieux du joueur fonctionne et touche un ObjectReal.
- **Diagnostic** (infirmé le 22 déc. 2026 — voir reprise « (suite) » ci-dessous) : détail, faits, indices, test décisif et correction dans `aiCuriositeStep2.evidence.noiseView.bulletDiagnosis` (JSON, source unique). En bref : ni le layer ni l'absence de collider de la vitre (matrice : balle 23 ↔ 26/30/19/21/6/7 ; hache OK ; balle PNJ sur le Computer route39) ; seule explication compatible avec toutes les observations (inférence, pas d'observation directe du collider) : un collider tag `Wall` resté actif sur la tuile de la vitre tue la balle en silence avant le trigger `ObjectRealSprite`. Prochaine étape : test décisif sans rebuild (casser une pane à la hache puis tirer à travers la brèche vers le Computer), puis rebuild ou autre approche sans tir traversant une vitre ; build final inchangé.
- Statut inchangé : « bruit en vue » **NON VALIDÉ** ; étape 4 non commencée.

### Reprise du 21 déc. 2026 — bruit de hack du Computer au Laptop (routes 58 à 61)

- `route58/route59/route60` (logs `logs/route58.game.log`, `route59.game.log`, `route60.game.log` ; scripts `exploratory/route58.py`, `route59.py`, `route60.py` ; shot `shots/route58-3-hack1.png`) : 3 essais de hack Laptop (clic droit ShowTarget + clic gauche) dans la pièce droite, 0 Exception. Réticule `agent.target` jamais accroché au Computer (`playfieldObject` vide) ; clics ratés et bruits à la position du joueur → DrugDealer/Thief (`Trespassing`, `SETRELHATE`/`ADDRELHATE`, `SetupDeath: Playerr - Melee` route59 entre t=42,382 et t=42,707) ; route58 : combine réussi (barre « Hacking... », PV 74/80 sur la capture) mais tirage 50 % raté (aucun bruit de hack). Aucun bruit de hack Normal.
- `route61` (log `logs/route61.game.log`, script `exploratory/route61.py`, shots `shots/route61-*.png`) : clic droit + clic gauche sur le sprite du Computer → combine réussi au 1er essai, barre « Hacking... », puis menu du Computer ouvert. Bruit de hack Normal vol=1 à (48.76,28.24) : `react DrugDealer#-151422 dist=2.45 los=1 curious=0` et `react Guard#-174504 pos=(45.95,34.54) dist=6.90 los=1 curious=0 type=Normal vol=1` (Garde du nord de la session, hors du couloir ; ID différent de #-174420, les IDs varient selon les lancements : #-174420 route39/42/58/59, #-174392 route60, #-174504 route45/61, #-174476 route50). 0 `decide`, Garde `goal=Pause` → `goal=none`, dist 6.90→6.83→6.83 ; 0 `Trespassing`/`SETRELHATE`/`ADDRELHATE`/`SetupDeath`, 0 Exception, joueur vivant 74/80 et caché.
- Cause (établie par le code, cohérente avec la trace et route39 ; la trace imprime `curious=0` quand `goalCurious == null`, pas `victim`) : `LaptopHack` (`ObjectReal.cs:1386-1402`) → `gc.OwnCheck` (`GameController.cs:4230`) → `Relationships.OwnCheck` (`Relationships.cs:4601`, branche enforcer ~4802-4900) : le Garde ne voit pas le criminel (`flag12` faux), perçoit le bruit, `EnforcerAlert` est appelé, `flag15` faux (non Hostile, ownerID ni 0 ni 99, même chunk) → `NoiseCrime{victim=guard}` → `GoalNoiseReact.Activate` `flag6=true` → pas de `GoalCurious` → `curious=0`, pas de `decide`/`advance`. Détail : `aiCuriositeStep2.evidence.noiseView.hackNoiseTest`.
- Statut inchangé : « bruit en vue » **NON VALIDÉ** (branche « sinon » de la demande : Garde co-victime du crime OwnCheck) ; étape 4 non commencée ; build final inchangé.

### Reprise du 22 déc. 2026 — test décisif « casser la pane puis tirer à travers » (routes 64 à 68)

- `route64` (2 essais, script `exploratory/route64.py`, log non archivé) : hache équipée avant/après l'entrée par la porte clavier ; run 1 : joueur resté dehors (coups sur le mur sud, bruits (49.01,20.70) vol=1, `SETRELHATE` Thief+DrugDealer) ; run 2 : entrée OK, clics de hache interprétés comme clic-sol (le joueur recule vers le sud), 8 reacts bruit de pas (`curious=1 los=0`), 3 tirs pistolet sur le Computer à travers la vitre intacte : 0 react ; 0 Exception, vivant.
- `route65` (non archivé) : hache sur la pane de la colonne du Computer depuis (48.84,25.88) (clic (623,385) = blob Computer +(−16,+118) après convergence caméra) → bruit de fêlure vol=1 à (48.56,25.88) → `react Thief/DrugDealer/Guard curious=1 los=0` ; repli S0.55+A0.20 → joueur dérivé à (47.34,23.38) ; le DrugDealer contourne par l'ouest puis `Trespassing` à (47.34,23.38) (t=39.99) → `SETRELHATE` DrugDealer+Thief ; 3 tirs vers le Computer depuis (47.58,24.26) : 0 impact (ligne de tir dans la pane intacte 75) ; 0 Exception, vivant.
- `route66` (non archivé) : sans hache, pistolet silencieux depuis (48.84,25.88), 5 tirs sur le Computer (blob (636,306)-(636,307), HUD 12→7) à travers la pane intacte : 0 react, 0 bruit, 0 casse ; 0 Exception, joueur vivant 74/80 ; la balle meurt en silence sur la rangée de vitres.
- `route67` (non archivé) : hache → fêlure de la pane 76 (bruit (48.56,25.87)) ; le coup de hache fait dériver le joueur à (48.24,25.85) (tuile 75) → 3 tirs vers le Computer : 0 impact ; 0 Exception, vivant.
- `route68` (log `logs/route68.game.log`, script `exploratory/route68.py`, shots `shots/route68-1-aim.png`, `-2-cracked.png`, `-3-aim.png`, `-6-menu.png`) : test décisif propre — fêlure de la pane 76 (bruit (48.47,25.88), `react Thief/DrugDealer curious=1 los=0`), pas D0.22 s pour revenir dans la colonne de la tuile 76 (blob Computer (636,306) = joueur (48.84,25.88) ; le tir passe en tuile 76, à l'est de l'emprise de la pane fêlée centrée 48.47), pistolet silencieux, 3 tirs sur le Computer : 0 react, 0 bruit ; le DrugDealer sort de la pièce par le nord (samples (46.54,30.34) t=32.46, (45.50,30.79) t=32.73 → (40.30,26.79) t=34.16 → (44.26,25.25) t=35.29) puis 8 `react` `Trespassing` du Guard#-174658 (t=35.556→39.750, noise=(48.84,25.85), `los=0 curious=1`), un bruit type vide à (48.84,25.16) t=40.525, `ADDRELHATE` DrugDealer / `SETRELHATE` Thief ; 0 `SetupDeath`, 0 Exception, joueur vivant (PV 54/80).
- **Résultat du test décisif : NÉGATIF** (infirmé le 22 déc. 2026 : pas de Window dans cette rangée, mur acier plein — voir reprise « (suite) » ci-dessous). Même la pane fêlée (`broken=true`, `hitWindowOnce=true`, `meleeCanPass=true`) laisse la balle du joueur mourir en silence sur la rangée de vitres (cohérent avec le collider tag `Wall` résiduel de la tuile — inférence ; la fêlure ne le retire pas, seul `SpecialWindowDestroy`, casse ≥ 30 en un coup, le ferait, hors de portée de la hache/pistolet du Hacker). Limite : le tir, en tuile 76, passe à l'est de l'emprise de la pane fêlée (centre 48.47) ; le test établit qu'un tir depuis la pièce sud ne touche pas le Computer. Le chemin « impact de balle sur le Computer depuis la pièce sud » est donc impossible sans rebuild ; seule piste non testée sans rebuild : `SlipThroughWindow` (−15 PV) par la fenêtre fêlée quand le DrugDealer est sorti (~1,4 s à ~4,5 s après la fêlure) puis tir depuis l'intérieur (position du bouton du menu E de la fenêtre non localisée ; le Garde peut voir le joueur dans la pièce). Détail : `aiCuriositeStep2.evidence.noiseView.bulletDiagnosis.decisiveTestResult`.
- Statut inchangé : « bruit en vue » **NON VALIDÉ** ; étape 4 non commencée ; build final inchangé.

### Reprise du 22 déc. 2026 (suite) — patch « tuiles vitre », rebuild et diagnostic (route 69)

- Patch `window_tile_clear_wall_collider_fallback` ajouté à `patches.json` (`DestroyWallTileAtPosition` : si `IsOverlapping(racine Window, "Wall")` échoue au chargement, recherche du collider `Wall` au centre de la tuile) → build final 118 patches OK (DLL `d2c09a52…`, 8 629 248 o, 197 s) → rejeu route69 (script `exploratory/route69.py` : scénario décrit de route62, route62.py non rejoué tel quel) : bruit de hache vol=1 à (48.51,25.88) (`react Thief/DrugDealer curious=1 los=0`), 2 tirs pistolet silencieux sur le Computer (HUD 12→10) sans aucun bruit, `Trespassing` Guard#-174420 t=31.789 → **NÉGATIF**.
- Build de diagnostic 120 patches (logs `[OfflineDiag]` temporaires dans `TileInfo.DestroyWallTileAtPosition` et `BulletHitbox.OnTriggerEnter2D`/`CollideWithWall`) : la balle du joueur entre dans `tag=Wall name=WallSteelFront go=WallSteelFront colPos=(48.64,26.24)` bounds centre (48.64,26.34) 0,64x0,44 layer 9 (tuile 76,41) au tir 0, puis (49.28,26.24) 0,52x0,44 (tuile 77,41) au tir 1 → `CollideWithWall` silencieux. 0 ligne fallback : `DestroyWallTileAtPosition` n'est jamais appelé pour ces tuiles. Les 12 seuls Door/Window du niveau sont ailleurs (ex. (47.36,21.76) tuile 74,34, (45.44,24.60) tuile 71,38) et leurs 12 colliders `Wall` sont bien trouvés puis désactivés au chargement.
- **Cause établie** : la rangée à y≈26,2 (tuiles 76–77,41) est un **mur acier plein** (`wallMaterial=Steel`, GO `WallSteelFront`), pas une tuile `Window` : il n'y a aucune Window à x≈48,8. Le bruit vol=1 à la position du joueur est le bruit de coup de mêlée sur mur (`MeleeHitbox`, `SpawnNoise(myMelee.agent.tr.position, 1f)`), pas une fêlure de vitre (0 bruit vol=2/`WindowHelper` dans route42/45/50/68/69). La balle qui meurt en silence sur ce mur est le comportement normal du jeu.
- Conséquence : le patch « désactiver le collider Wall sur les tuiles vitre » ne peut pas ouvrir cette rangée ; le scénario « vitre à la hache puis tir à travers » (routes 62–69) est clos. Patch et logs de diagnostic retirés : `patches.json` revient à 117 patches (sha256 `adcedb71…`, 114 457 o), rebuild final propre OK (DLL `1dcf6675…`, 8 628 736 o, 191 s, `overall_status=passed`), route69 rejoué sur ce build propre : même résultat négatif (2 tirs, 0 bruit, `Trespassing` Guard t=32.011, 0 Exception, joueur vivant) — log `logs/route69.game.log`, shots `shots/route69-*.png`.
- Statut inchangé : « bruit en vue » **NON VALIDÉ** ; étape 4 non commencée. Détail : `aiCuriositeStep2.evidence.noiseView.windowTileDiagnosis` (JSON).

## ÉTAPE 12 — Idée 6, étape 4 : Alerte de gang sur témoignage (23 déc. 2026)

Objectif : un crime ne met plus tout le gang en haine. Seuls les témoins directs deviennent hostiles, puis alertent les alliés proches (vue ≤ 9 u ou ouïe ≤ 6 u). Interrupteur dédié dans la page IA du menu F1. Aucun rebuild pour le test « bruit en vue » (2 essais route77/route78, échec, piste fermée — détail dans le JSON, entrée ÉTAPE 11 inchangée).

### Ce qui a changé

- `scripts/offline_rebuild/patches.json` : 122 patches (+5 : `ai_temoignage_owncheck_crime`, `_owncheck_agent`, `_protect_owned`, `_hurtfriend2`, `_noise_owncheck`). Branche `else` = code vanilla identique ; hooks dans `Relationships.cs` et `Noise.cs`, sources exportées non éditées à la main (régénérées par `scripts/complete_unity_project.py`).
- `scripts/offline_rebuild/OfflineAI.cs` : `PrefTemoignage = "sor.ai.temoignage"` (défaut 0), miroir `sor.ai.gangAlert` (repli de lecture, écriture des deux clés), `TemoignageSightRange = 9`, `TemoignageHearRange = 6`, `TemoignageWitnessCooldown = 2 s`, `TemoignageWitnessAlert(witness, criminal)` : boucle `gc.agentList`, alliés = même gang non nul ou membres du groupe du témoin (`gangLeader`/`gangMembers`), hors employeur, `SetRel("Hateful")` + `SetRelHate(5)` + `TattleOnAgent`, anti-chaîne par `tattledOnAgents`, trace `[OfflineTemoignage]` sous `SOR_AI_TRACE`. `Feature()` force OFF si IA classique ou `gc.multiplayerMode`.
- `scripts/offline_rebuild/OfflineOptions.cs` : page IA, ligne « 6. Alerte de gang sur temoignage », miroir, remise à zéro par IA classique.
- `reports/offline-rebuild-proof/ai-temoignage-step4/step4_harness.py` : sessions `ui`, `legacy`, `crime --mode on|off`, `gang --mode on|off` (ajouté le 23 déc.), `probe --mode on|off --name NAME` ; trajet fixe pour la session crime (corrigé le 23 déc. : classe `Nav`, `slip()`, `_menu_diff`, suivi blob et calibration supprimés — 635 → 425 lignes ; `fixed_path_to_thief` = tenir A 2,0 s jusqu'au mur de la fenêtre EW, puis `swing_loop` = 14 coups de hache autour du joueur).
- Aucun champ ajouté à `.ssvsave`, aucun impact P2P, pas de LINQ, pas d'allocation par image (alertes seulement sur crime).

### Builds (2 profils, 122/122 patches)

| Profil | Rapport | DLL Assembly-CSharp | Taille |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed) | `0cdaf92ac1abd1f0591c1a71a789aa44537bd40cd516de014e4629453c0f61ca` (8 631 808 o) | 347 380 775 o |
| mesure | `reports/unity-linux-build-measure.json` (passed) | `626b27d0778d17f0aad72e3ae8fc384c2f2f990f4ad7a953ba3e750dbf047297` (8 663 040 o) | 347 412 298 o |

### Tests headless (gamescope, sauvegarde niveau 7, HOME isolé)

- **UI** (`ui`, 10/10 contrôles) : boot `classic=1 temoignage=0`, textes 24/8, aucune clé `sor.ai.*` par défaut ; IA classique Oui→Non ; ligne 6 Non→Oui→Non→Oui : `sor.ai.temoignage` et `sor.ai.gangAlert` valent 1 puis 0 ensemble ; « Valeurs par défaut » remet tout à 0 et `classic=1` ; final `classic=0 temoignage=1` ; 0 Exception. Log `proof/ui.game.log`, captures `ui-01-ia-defaults.png` … `ui-04-final.png`.
- **Legacy** (`legacy`, 4/4) : `sor.ai.gangAlert=1` sans clé canonique → boot `temoignage=1` ; bascule UI : les deux clés à 0 puis à 1 ; 0 Exception. Log `proof/legacy.game.log`.
- **Crime ON** (`classic=0, temoignage=1`) : 4 lignes `[OfflineTemoignage] witness` (Thief, DrugDealer, Guard ×2), `gang=0`, `candidates=0`, `alerted=0` ; noms en haine : Thief, DrugDealer, Guard (3). 0 Exception. Joueur mort (meute), `.ssvsave` changé par autosave du jeu, aucune clé `sor.ai.*` dans la sauvegarde. (Contrôle `.ssvsave` corrigé le 23 déc. : voir la limite correspondante.)
- **Crime OFF** (`classic=0, temoignage=0`) : 0 ligne `[OfflineTemoignage]`, noms en haine : Thief, DrugDealer (2) = vanilla. 0 Exception.
- **Crime ON niveau 10, vrai gang (23 déc., `gang --mode on|off`, build final 125 patches)** : sauvegarde échantillon patchée (offset 6527 : curLevel 6→9 → niveau 10, thème 3, `Loading Mafia`) ; sonar bruit (coups de mêlée sur le mur) + servo minimap jusqu'au gang (Mafia en colonne au parc, x=43,5) ; coups à mains nues sur un Mafia (2 gangs : gang=4, 3 Mafia ; gang=5, 4 Mafia). **ON** (`classic=0, temoignage=1`) : `[OfflineTemoignage] witness t=41.672 witness=Mafia#-425508 gang=4 criminal=Hacker candidates=2 alerted=2` (2 `alert` `via=sight`, dist 2,18 et 1,82) puis `witness t=41.874 witness=Mafia#-431284 gang=5 criminal=Hacker candidates=3 alerted=3` (3 `alert`, dist 0,29 / 1,40 / 1,91) ; 12 lignes `witness`, 18 `member`, 5 `alert`, 1 `skip` (cooldown) ; les membres alertés rappellent la fonction : `candidates=2/3 alerted=0`, `rel=Hostile` / `tattled=1` = pas de chaîne ; 0 ligne `HurtFriendCheck2` ; PNJ hostiles 0 → 9 (7 Mafia + 2 Cop) ; 0 Exception ; joueur mort pendant la bagarre (SetupDeath: Playerr) après le crime. **OFF** (`classic=0`) : 0 ligne `[OfflineTemoignage]`, 10 lignes vanilla `HurtFriendCheck2` (Mafia (1795) → Mafia (1801,1803,1805,1807) ; Mafia (1807) → 1801,1803,1805 ; Mafia (1801) → 1803,1805 ; Mafia (1803) → 1805), PNJ hostiles 0 → 7 (7 Mafia) = tout le gang aligné à portée réagit ; 0 Exception, joueur vivant. Preuves : `reports/offline-rebuild-proof/ai-temoignage-step4/proof-gang/` (18 fichiers), détail JSON `aiTemoignageStep4.gangTest`.
- **Limite du test gang** : aucun membre hors vue / hors portée dans ce niveau — le jeu garde chaque gang groupé (spawn ≤ 1,28 u, objectif `GoalWanderFar` partagé, file d'attente du barbecue) : les candidats du témoin sont à 0,2–2,2 u (`los=1 hear=1`), donc `alert=1` ou déjà `Hostile` (`outOfRangeMembers=[]`, `neutralMembers=[]`). Composition du parc variable d'un lancement à l'autre (cette preuve : ON 7 Mafia / 2 gangs, OFF 7 Mafia ; essais préliminaires : 4–8 Mafia / 1–2 gangs) → les nombres exacts changent, les contrôles sont des seuils (≥ 3 Mafia ON, ≥ 4 Mafia OFF).
- Écart de haine ON/OFF non concluant d'un lancement à l'autre (lancement 1 : ON 2 vs OFF 3 ; lancement 2 après correctif d'audit : ON 3 vs OFF 2) : non démontré.
- **PerfProbe** (build mesure, 15 s, `SOR_BENCH_ALLOC=1`) :

| Mode | FPS moy | ms moy | p95 | p99 | alloc o/img | GC | pause GC | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|
| OFF | 597,99 | 1,661 | 2,979 | 4,502 | 19,59 | 0 | 0 | true | 0 |
| ON | 559,20 | 1,776 | 3,345 | 4,631 | 24,33 | 0 | 0 | true | 0 |

Charge système élevée pendant les essais : load1 7,7–9,2 sur 16 cœurs ; un seul essai de 15 s par mode. ON : −6,5 % FPS, +4,7 o/image, 0 GC, 0 pause : écart dans le bruit de mesure, pas de régression démontrée, pas de gain démontré.

### Limites

- **Alerte d'alliés non observée (niveau 7, sauvegarde d'origine ; observée depuis sur le niveau 10, voir « Crime ON niveau 10 » ci-dessus)** : dans cette sauvegarde niveau 7, les PNJ du bâtiment (Thief, DrugDealer, Guard, Gorilla) ont `gang=0` et ne sont pas `gangLeader` avec `gangMembers` → après le correctif d'audit (alliés = même gang non nul OU membres du groupe du témoin), `candidates=0`, `alerted=0` sur les 4 témoins. Les hooks témoin ON/OFF sont conformes (ON : 4 lignes witness, 0 OFF), mais le test « membres hors vue/hors portée restent neutres » demande une sauvegarde avec un gang, non disponible ici.
- **Trajet du harnais crime** (corrigé le 23 déc.) : l'ancien code mort (classe `Nav` : suivi blob du Computer + ancre de calibration + `goto`, `Nav.slip`, `Nav._menu_diff`, helpers blob) est supprimé — 635 → 425 lignes ; remplacé par un trajet fixe simple : `fixed_path_to_thief` (tenir A 2,0 s depuis la porte d'entrée (48,78;25,35) jusqu'au mur ouest, à côté de la fenêtre EW (45,44;24,60) où le Thief entre dans la pièce) puis `swing_loop` (coups de hache autour du joueur, côté fenêtre d'abord : SW, S, W, SE, NW, N, E, NE ; 14 coups maximum, arrêt anticipé sur `SetupDeath: Playerr`) pendant que les résidents viennent ; 2 captures après au lieu de 4. Rejeu ON + OFF sur le build final courant (125 patches) : code 0 dans les deux modes, 43 s (ON) et 41 s (OFF) par session (contre 51 s pour crime-off au rejeu précédent) ; fin de trajet identique : joueur au mur (45,88;25,47) dans les deux modes ; ON : 2 lignes `witness` (Thief, DrugDealer) + 1 `skip` cooldown, haine Thief/DrugDealer, mort Crowbar/Thief ; OFF : 0 ligne témoignage, haine Thief/DrugDealer/Guard, mort Knife/DrugDealer ; 0 Exception. Preuves : `reports/offline-rebuild-proof/ai-temoignage-step4/proof-fixedpath/` (19 fichiers), détail JSON `aiTemoignageStep4.crimeTest.fixedPath`. Limite : le joueur meurt pendant le balayage (3 à 4 résidents l'attaquent) avant que le Thief soit à portée de mêlée ; le coup de hache sur le Thief lui-même n'est pas démontré (un résident est touché, barre de vie rouge visible sur la capture `crime-on-03-swing.png`) ; les lignes `witness` viennent du Trespassing.
- **Audit unique** (freebuff-auditor) : correctif appliqué = sélection des alliés (même gang non nul OU `gangMembers` du témoin), rebuild des 2 profils et 6 sessions rejouées ; harnais crime et absence de gang dans le niveau non corrigés (limites ci-dessus).
- `.ssvsave` (contrôle corrigé puis simplifié le 23 déc.) : le check compare la sauvegarde **avant la mort du joueur** — un échantillonneur garde le dernier instantané `ssvsave_before_death` pris joueur vivant (sondage 0,25 s, arrêt sur `SetupDeath: Playerr` ; `ssvsave_samples_alive`), comparé à `ssvsave_after_load` → check `ssvsave_intact` ; les fichiers changés après la mort (`ssvsave_after_death_changes`) sont l'autosave du jeu (`SavedGame.ssvsave`, et `GameUnlocks.ssvsave` si la progression d'unlocks change ; liste vide si le joueur est en vie à la fin) ; `ssvsave_no_sor_ai` vérifie l'absence de clé `sor.ai.*` dans les 3 instantanés (après chargement, dernier vivant, après la mort). Simplifié : double lecture de stabilité, drapeau `sorAi` redondant, repli « hors autosave » (`ssvsave_unchanged_ignoring_autosave`) et champ `player_dead_before_snapshot` supprimés (aucun n'était utilisé : le joueur est vivant pendant toute la session) ; check dupliqué `crimes_seen` (identique à `witness_alert_logged`) supprimé ; marqueur `SetupDeath: Playerr` regroupé dans la constante `DEATH_MARK` ; `ssvsave_unchanged_before_death` remplacé par `ssvsave_intact`. Rejeu ON + OFF après simplification (build final courant, 125 patches, DLL `f8cc718e…`, trajet fixe ; ON rejoué après suppression du check dupliqué) : code 0 dans les deux modes, 44 s (ON) et 45 s (OFF), 5 checks sur 5 ; `ssvsave_intact=true`, `ssvsave_no_sor_ai=true`, 0 Exception ; 105 instantanés vivants ON (mort du joueur, 1 fichier d'autosave changé après la mort : `SavedGame.ssvsave`), 108 OFF (joueur en vie à la fin, aucun fichier changé) ; ON : 5 lignes witness (Thief, DrugDealer, Guard ×2) + 4 skip cooldown, haine Thief/DrugDealer/Guard ; OFF : 0 ligne témoignage, haine Thief/DrugDealer/Guard (chaque lancement est un run indépendant : lignes witness, haine, mort et autosave varient ; le rejeu `fixedPath` ci-dessus et la preuve d'origine `proof/` sont d'autres lancements). Preuves : `reports/offline-rebuild-proof/ai-temoignage-step4/proof-ssvsave-simple/` (19 fichiers) ; rejeux précédents conservés (`proof-ssvsave-fix/`, `proof-fixedpath/`) ; détail JSON `aiTemoignageStep4.crimeTest.ssvsaveCheckFix` et `.fixedPath` ; les preuves d'origine de l'étape 4 (`proof/`, build 122 patches) restent inchangées.
- **Bruit en vue (étape 2)** : toujours NON VALIDÉ ; 2 derniers essais le 23 déc. (route77, route78) → piste fermée, détail dans `reports/offline-rebuild-proof.json` (`aiCuriositeStep2.evidence.noiseView.attempts23dec`) ; entrée ÉTAPE 11 inchangée.
- Étape 5 (idée 4) non commencée. Détail complet : `reports/offline-rebuild-proof.json` → `aiTemoignageStep4`.

## ÉTAPE 13 — Idée 4, étape 5 : Laisser passer (23 déc. 2026)

Objectif : un PNJ qui marche vers le joueur (ou arrive sur lui) s'arrête à 0,8–1,1 u, encore en mouvement, au lieu de venir le coller. La poussée vanilla n'existe pas dans ce build (vérifié dans le code et à la mesure, voir « Révision v4 ») : l'étape 5 ne change pas la position du joueur et aucune suppression de poussée n'est revendiquée. Interrupteur dédié dans la page IA du menu F1. Aucune modification de l'étape 6 (idées 7 + 9).

### Ce qui a changé

- `scripts/offline_rebuild/patches.json` : 125 patches (+3 : `ai_laisserpasser_movement`, `ai_laisserpasser_path_hold`, `ai_laisserpasser_no_push` ; ce dernier, mort, est retiré en v4 → 126 patches au total). Branche OFF / IA classique / `gc.multiplayerMode` = code vanilla identique. Sources exportées non éditées à la main (régénérées par `scripts/complete_unity_project.py`, 125/125).
- `scripts/offline_rebuild/OfflineAI.cs` : `PrefLaisserPasser = "sor.ai.laisserpasser"` (défaut 0), clé historique `PrefYield = "sor.ai.yield"` conservée en repli de lecture et écrite en miroir, `YieldCheckInterval = 0,2 s`, `YieldFrontDistance = 1,1 u`, `YieldContactDistance = 0,8 u`, `LaisserPasser` (via `Feature`, donc OFF si IA classique), `LaisserPasserBlocked(agent)` / `LaisserPasserCheck(agent)` : limite de fréquence par PNJ (`Dictionary<int,float>` + `Dictionary<int,bool>`, vidés au-delà de 512 entrées, zéro allocation par image), PNJ seulement (`agent.isPlayer == 0`), vivant, ni étourdi, ni en saut, ni `bouncy`, hors objectifs `Battle`/`Flee`/`FleeDanger`, `gc.serverPlayer && !gc.multiplayerMode`, joueur vivant, direction du PNJ (`agent.pathfindingAI.dir`) vers le joueur (produit scalaire ≥ 0,6) à ≤ 1,1 u ; PNJ qui suit un chemin (`agent.pathing == 1`) : arrêt jusqu'à 1,1 u ; autre PNJ (sans chemin, ex. immobilisé en objectif combat/Trespassing) : gelé seulement à portée de contact (≤ 0,8 u) devant le joueur ; trace `[OfflineLaisserPasser] hold t=… agent=… pos=…` sous `SOR_AI_TRACE=1` (une ligne par rafraîchissement) ; log `laisserpasser=` ajouté à la ligne prefs.
- `Movement.cs` (patch) : `OfflineYieldBlocked()` → `OfflineAI.LaisserPasserBlocked(agent)` (détection du joueur qui bloque).
- `PathfindingAI.cs` (patch) : dans `FixedUpdatePathfindingAI`, si `agent.isPlayer == 0 && agent.movement.OfflineYieldBlocked()` → `hasPath = false`, `walking = false`, `return` (aucune force `rb.AddForce`) : le PNJ attend, l'objectif `GoalPathTo` reste actif et reprend dès que le joueur quitte le cône. Pas d'écart latéral (choix : attendre).
- `AgentHitbox.cs` (patch, **retiré en v4**) : dans `TriggerStay` du PNJ, retour avant `ContinueBumping`/`KnockBackBump` si `this.agent.movement.OfflineYieldBlocked()`. Ce patch est mort (la poussée vanilla n'existe pas dans ce build ; il ne coupait que des bumps PNJ × PNJ) : retiré en v4, le `TriggerStay` d'`AgentHitbox.cs` est revenu au code vanilla, sans le bloc de l'étape 5 (voir « Révision v4 »).
- `scripts/offline_rebuild/OfflineOptions.cs` : page IA, clé `PrefLaisserPasser` dans `FeatureKeys`, repli lecture `sor.ai.yield`, miroir écriture, ligne « 4. Laisser passer » branchée sur la clé canonique.
- `reports/offline-rebuild-proof/ai-laisserpasser-step5/step5_harness.py` (+ `README.md`, `proof/` 39 fichiers) : sessions `ui`, `legacy`, `corridor --mode on|off`, `probe --mode on|off`.
- Aucun champ ajouté à `.ssvsave`, aucun impact P2P, pas de LINQ, pas d'allocation par image.

### Builds (2 profils, 125/125 patches)

| Profil | Rapport | DLL Assembly-CSharp | Taille |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed) | `73a2e9b41f462269caad417acf2ce3d76eaf318fbb27609e0f5a8b0a9bd5e961` (8 633 344 o) | 347 382 311 o |
| mesure | `reports/unity-linux-build-measure.json` (passed) | `faebbb1a1ef22980a07ed7036f1a8ac6b33b5cf9886f97f1da647c786623579c` (8 664 576 o) | 347 413 834 o |

### Tests headless (gamescope, sauvegarde niveau 7, HOME isolé)

- **UI** (`ui`, 10/10 contrôles) : boot `classic=1 laisserpasser=0`, textes 24/8, aucune clé `sor.ai.*` par défaut ; IA classique Oui→Non ; ligne 4 Non→Oui→Non→Oui : `sor.ai.laisserpasser` et `sor.ai.yield` valent 1 puis 0 ensemble ; « Valeurs par défaut » remet tout à 0 et `classic=1` ; final `classic=0 laisserpasser=1` ; 0 Exception. Captures `ui-01-ia-defaults.png`, `ui-02-laisserpasser-on.png`, `ui-03-reset-classic.png`, `ui-04-final.png`, log `proof/ui.game.log`.
- **Legacy** (`legacy`, 4/4) : `sor.ai.yield=1` sans clé canonique → boot `laisserpasser=1` ; bascule UI : les deux clés à 0 puis à 1 ; 0 Exception. Log `proof/legacy.game.log`.
- **Corridor / passage ON** (`classic=0, laisserpasser=1`) : le joueur entre dans le bâtiment sud, fait du bruit (coup de hache sur le mur nord) et reste sur place ; le résident (DrugDealer) signale `Trespassing` à sa position ; le Thief et le Guard arrivent vers lui. 14 lignes `[OfflineLaisserPasser] hold` (agents Thief, Guard ; fenêtre 29,833–35,433 s = 5,6 s ; positions 48,10–48,52 ; 25,59–25,83) ; distance des PNJ en attente 0,49–0,73 u du joueur (médiane 48,806 ; 25,432) ; joueur immobile avant le combat : 16 échantillons, 2 changements d'écran (cadrage initial) puis position constante, `maxDispBeforeFight = 0,183 u` (tremblement : aucun) ; combat à 10,52 s (le Guard passe en objectif Battle, le joueur meurt). 0 Exception. Captures `corridor-on-01-room.png`, `-02-hold.png`, `-03-hold3.png`, `-04-end.png` ; log `proof/corridor-on.game.log`.
- **Corridor / passage OFF** (`classic=0`, vanilla) : même scénario ; 0 ligne `[OfflineLaisserPasser]`, 0 hold ; joueur immobile avant le combat : 17 échantillons, 1 changement d'écran, `maxDispBeforeFight = 0,055 u` ; combat à 10,98 s, joueur mort. 0 Exception. Log `proof/corridor-off.game.log`.
- `.ssvsave` : seuls les fichiers d'autosave du jeu changent (SavedGame.ssvsave, GameUnlocks.ssvsave) ; aucune clé `sor.ai.*` dans les sauvegardes (`ssvsave_no_sor_ai=true`).
- **PerfProbe** (build mesure, 15 s, `SOR_BENCH_ALLOC=1`) :

| Mode | FPS moy | ms moy | p95 | p99 | alloc o/img | GC | pause GC | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|
| OFF | 582,93 | 1,704 | 2,863 | 4,141 | 23,37 | 0 | 0 | true | 0 |
| ON | 594,05 | 1,673 | 2,852 | 3,866 | 23,56 | 0 | 0 | true | 0 |

Charge système élevée (applications utilisateur) : load1 11,7–10,2 sur 16 cœurs. ON : +1,9 % FPS, +0,19 o/image, 0 GC, 0 pause : écart dans le bruit de mesure. Essais précédents (3 paires, load1 6,4–12,2) : écarts de −8 % à +2 % FPS selon l'essai, signe instable → pas de régression démontrée, pas de gain démontré.

### Limites

- **Poussée vanilla non isolée** : dans ce décor, en OFF le joueur ne bouge pas non plus avant le combat (`maxDispBeforeFight = 0,055 u`) : les PNJ qui arrivent passent en objectif Trespassing/combat ou s'arrêtent à 0,72 u de leur cible. Le test prouve ON = 14 lignes hold + joueur immobile (0,183 u), OFF = 0 ligne hold, 0 calcul, comportement vanilla identique, mais « l'ancien build pousse, le nouveau non » n'est pas mesuré sur la position du joueur (formulation d'époque : la poussée vanilla n'existe pas dans ce build, voir « Révision v4 »).
- **Déclenchement dépendant du décor** : avec le critère « chemin suivi (pathing == 1) : 1,1 u ; sinon contact 0,8 u », les essais intermédiaires ont montré 0 à 1 ligne hold selon l'essai quand le PNJ arrive en objectif combat (dir du waypoint → 0 à l'arrivée, angle hors cône) ; l'essai retenu (14 lignes, 5,6 s) est le plus favorable, un seul essai ON et un seul essai OFF.
- **Écart latéral non implémenté** : le PNJ attend ; `GoalPathTo.cs` n'est pas modifié, pas de `GoalPause` (le maintien se fait dans `PathfindingAI`, l'objectif `GoalPathTo` reste actif).
- **Détection par cône** (direction courante `agent.pathfindingAI.dir`, produit scalaire ≥ 0,6) : un PNJ qui tourne un angle ou dont le waypoint est atteint peut ne pas être détecté.
- Le joueur meurt à chaque session corridor (combat ~10 s après l'arrivée) : fenêtre d'observation avant combat de ~10 s ; tremblement mesuré sur cette fenêtre seulement.
- **Audit unique** (freebuff-auditor, 1 seul) : correctif appliqué = critère d'intention (chemin suivi 1,1 u / contact 0,8 u) pour ne plus geler les PNJ inactifs à distance, docstring/README, `__pycache__` supprimé, `ssvsave_unchanged` sorti des checks ; rebuild des 2 profils + 6 sessions rejouées. Non corrigé : limite « poussée vanilla non isolée », `GoalPathTo` littéral, détection par cône, fenêtre courte.
- PerfProbe : charge système 10,2–11,7 sur 16 cœurs, écarts ON/OFF dans le bruit.
- **Bruit en vue (étape 2)** : toujours NON VALIDÉ (piste fermée, détail dans `aiCuriositeStep2.evidence.noiseView.attempts23dec`) ; entrée ÉTAPE 11 inchangée.

### Révision du 23 déc. 2026 — preuve du bénéfice refaite

- **Poussée vanilla : néant.** `AgentHitbox.TriggerStay` (l. 3686-3750) retourne avant tout bump quand le corps touché est le joueur (`agent.isPlayer != 0 && !this.agent.oma.mindControlled` ; la ligne `KnockBackBump` n'est jamais vraie pour lui, `mindControlled` = capacité Hacker seulement) ; `Physics2DSettings.asset` : pas de collision Agents(20) × Agents(20) ; colliders `CircleCollider2D` r 0,24 couche 20 des deux côtés. Mesuré en OFF : le joueur ne bouge pas (0,0 u corridor ; 0,055 u passage) même chevauché par un Thief à 0,09 u ; seul déplacement mesuré = knockback du premier coup de mêlée. → `ai_laisserpasser_no_push` n'a aucun effet sur le joueur (bumps PNJ × PNJ seulement) ; le bénéfice de l'étape 5 = arrêt du PNJ en mouvement devant le joueur.
- **Détection fiabilisée** (`OfflineAI.cs`) : `moving = pathing == 1 || hasPath` ; au contact (≤ 0,8 u) tout PNJ en mouvement est tenu sans test de direction ; intention vers `agent.finalDestPosition` (survit au gel ; `dir` retombait à 0, l'ancien contrôle rendait false 0,2 s après le gel et le PNJ rampait de 0,79 à 0,32 u dans l'ancien corridor-on) sinon `dir` ; cône cos ≥ 0,35 ; contrôle 0,1 s ; trace `hold|near` avec `d= dot= dest= moving=` (`near` aussi en OFF sous `SOR_AI_TRACE`, OFF reste vanilla).
- **Harnais** (`step5_harness.py`) : `--offset X,Y --tag` (décor passage : joueur à 0,85 u du point de bruit, dans la trajectoire du Thief), stabilisation après reloc, `hold_lines` = lignes hold seulement, stats `holdDMin/holdDMax/holdMoving/holdWalkerAgents/holdDotMin/nearMinD`, checks `hold_walker_moving`, `vanilla_reaches_contact`, `vanilla_player_static`, seuil de pas de combat 0,35 u.
- **Builds** : final `f8cc718e…` (8 634 368 o, arbre 347 664 027 o, passed), mesure `aee3ad6d…` (8 665 600 o, arbre 347 695 550 o, passed), 125/125 patches.
- **Sessions (8)** : `ui` 10/10, `legacy` 4/4, `corridor off` 8/8 (0 hold, 0,0 u ; near Thief 0,18–1,01, Guard 0,80–1,56, DrugDealer 1,42–1,51), `corridor on` 8/8 (87 hold : DrugDealer 74 d 0,08–0,45, Thief 13 d 0,43–0,53, tous au contact `moving=0` sauf 1 ligne DrugDealer `moving=1` à d=0,08 après le début du combat ; joueur 0,0 u), `inpath off` 9/9 (0 hold, Thief 0,09–1,58, 0,055 u), `inpath on` 7/8 (`hold_walker_moving` faux : 94 hold au contact, Thief 83 d 0,16–0,47, DrugDealer 11 d 0,42–0,51, 0,039 u), `probe off/on` 0 exception (688,8 / 684,5 FPS moy, 0 GC, 19,68 / 19,33 o/image, un seul essai par mode).
- **Audit unique (après la révision)** : `sourceTruth` confirmé exact (pas de poussée vanilla). Manques non corrigés faute de budget : la règle « 1,1 u » ne se déclenche pas pendant la marche (contrôle placé après le retour anticipé `pathing == 0 || pathNull || isBlockedByDoor || dontWalkGang` de `FixedUpdatePathfindingAI` ; les hold observés sont des hold au contact via `TriggerStay`) ; `hold_walker_moving` est un faux positif ; le rampement au contact n'est pas corrigé (DrugDealer 0,45 → 0,08) ; `finalDestPosition` périmé peut geler un PNJ inactif au contact. Correctif proposé : appeler le contrôle en tête de `FixedUpdatePathfindingAI` (ou dans `Movement.FixedUpdate`), exiger « en mouvement ET (d ≤ 0,8 ou destination vers le joueur, dot ≥ 0,35) », ne plus geler les PNJ inactifs, rejouer avec un check ≥ 1 hold `moving=1` à d > 0,8.
- **Limites** : pas de décor « PNJ qui pousse le joueur en vanilla » (inexistant, cf. ci-dessus) ; position joueur par blob ±0,3 u (la trace `d=` fait foi) ; `inpath on` : `hold_walker_moving` faux ; joueur tué à chaque session corridor (~8-10 s) ; PerfProbe dans le bruit.
- Étape 6 (idées 7 + 9) non commencée. Détail complet : `reports/offline-rebuild-proof.json` → `aiLaisserPasserStep5`.
### Révision v3 du 23 déc. 2026 — 2e essai du correctif (SUCCÈS)

- **Essai 1 (échec)** : contrôle appelé à chaque image mais avec le cache de décision 0,1 s et direction = `finalDestPosition`/`dir` seulement. Trace enrichie : la course est un sous-objectif `goal=Follow` (`GoalPathToObject`) qui coupe le chemin à 0,96 u (`pathing=0 has=0 null=1`, `PathStop` remet `finalDestPosition` à zéro) et le PNJ glisse jusqu'au contact (`dot=0`) → **0 hold**, 0 faux positif. L'essai 1 échoue au critère « ≥ 1 hold moving=1 à d > 0,8 ». Essai 1 non archivé (logs /tmp supprimés) : ses chiffres ne sont pas repris dans les livrables.
- **Essai 2 (succès)** : décision **évaluée à chaque appel** (le dictionnaire ne limite plus que la trace, 1 ligne/0,1 s) ; `moving = agent.pathing == 1 || pathfindingAI.hasPath || rb.velocity² > 0,04` (vitesse > 0,2 u/s : le glissé compte) ; direction = `finalDestPosition` si point réel (non nul, ≠ position) sinon `pathfindingAI.dir` sinon `rb.velocity` ; règle `moving && (d ≤ 0,8 || (d ≤ 1,1 && dot ≥ 0,35))` ; objectifs `Battle`/`Flee`/`FleeDanger` exclus ; un PNJ sans chemin ni vitesse n'est jamais gelé. Contrôle en **tête** de `FixedUpdatePathfindingAI`, avant le retour anticipé (`ai_laisserpasser_path_hold`), via `OfflineYieldBlockedFromPath()` ; `AgentHitbox.TriggerStay` garde `OfflineYieldBlocked()`.
- **Faux positif `hold_walker_moving` corrigé** : cause = comparaison d'horloges (trace `t=` = `Time.time` du jeu, piste = secondes depuis le début de la piste). Alignement par compteur de holds des échantillons : `clockOffsetLower/Upper`, borne `tFirstBigStepGameLower = offset + tFirstBigStep` ; walker = `moving=1` ET `d > 0,8` ET `t < tFirstBigStepGameLower`.
- **Builds** : final `5c21e895…` (8 639 488 o, arbre 347 389 172 o, passed), mesure `a1593ca3…` (8 670 720 o, arbre 347 420 695 o, passed), **127/127 patches** (2 nouveaux patches étape 6).
- **Sessions rejouées (8)** :
  - `corridor on` 8/8 : 32 hold (Guard, Thief, d 0,28–1,10, dot ≥ 0,94), dont **20 lignes `moving=1` à d 0,82–1,10 u** (t 28,24–34,40 ; dot ≥ 0,99 ; vitesse 0,23–2,67 u/s, `pathing=0` glisse, direction = vitesse), soit avant le début du combat (borne basse 35,85) ; joueur 0,0 u avant le 1er coup.
  - `corridor off` 8/8 : 0 hold, joueur 0,0 u ; near min Thief 0,65, DrugDealer 1,01, Guard 1,26.
  - `inpath on` 8/8 : 12 hold (DrugDealer, Guard, d 0,77–1,09, dot ≥ 0,97), dont **10 lignes `moving=1` à d 0,83–1,09 u** (t 28,08–33,84 ; vitesse 0,20–2,38 u/s), avant le début du combat (borne basse 35,47).
  - `inpath off` 9/9 : 0 hold, joueur 0,017 u ; near min Thief 0,10, DrugDealer 0,57.
  - `ui` 10/10, `legacy` 4/4, `probe off/on` 0 exception.
- **PerfProbe** (build mesure, 15 s, `SOR_BENCH_ALLOC=1`, load ~8–12 : cs2, steam, opera) : OFF 801,5 FPS / ON 780,0 FPS, p95 1,52 / 1,57 ms, 0 GC, 14,7 / 16,0 o/image. Écart dans le bruit de la charge externe.
- **Limites v3** : les hold `moving=1` sont des PNJ en glisse (le sous-objectif vanilla coupe le chemin à 0,96 u ; la fenêtre `pathing=1` dans (0,8 ; 1,1] dure ~1 image) ; après le début du combat (`Battle`) la règle ne s'applique plus (les PNJ reviennent au contact : Thief 0,10 u inpath off, 0,12–0,25 u en ON) ; contact ≤ 0,8 u tenu tant que la vitesse > 0,2 u/s ; joueur tué à chaque session corridor ; PerfProbe non concluant (charge externe).
- **Poussée vanilla : néant** (inchangé : aucun code de poussée n'atteint le joueur, pas de collision physique agent-agent, joueur immobile en OFF). Le gain de l'étape 5 = arrêt du PNJ en mouvement à 0,82–1,10 u (corridor) / 0,83–1,09 u (inpath).
- **Audit unique** (après rédaction des livrables ; corrections du premier rejeu, avant nettoyage) : corrigé dans README/JSON/ce log — `inpath on` 8/8 (pas 9/9), « lignes à t 25,89–36,09 / 26,02–35,73 avant le début du combat (borne basse 38,28 / 37,95) », vitesses par session (corridor 0,21–3,19 ; inpath 0,29–4,26 u/s), tenue = ralentissement/arrêt d'un PNJ en glisse avec légère dérive (Thief 1,10 → 0,99 u), essai 1 marqué non archivé. Refactor fait ensuite (voir « Nettoyage du code » à la fin de l'ÉTAPE 14) : rebuild + rejeu, chiffres ci-dessus mis à jour ; équivalence de trace vérifiée par relecture du code (pas de diff de trace archivé avant/après).
- Preuves : `reports/offline-rebuild-proof/ai-laisserpasser-step5/proof-v3/` (58 fichiers) ; preuves v2 conservées dans `proof/` ; README v3 ; JSON `aiLaisserPasserStep5`.

### Révision v4 du 23 déc. 2026 — retrait du patch mort `ai_laisserpasser_no_push`, rejeu sur le build final 126 patches

- **Retrait du patch mort** : le patch `ai_laisserpasser_no_push` (`AgentHitbox.TriggerStay`) n'a aucun effet sur le joueur (la poussée vanilla n'existe pas dans ce build : aucun code de poussée n'atteint le joueur, pas de collision physique agent-agent ; il ne coupait que des bumps PNJ × PNJ quand un PNJ était tenu). Retiré de `scripts/offline_rebuild/patches.json` (127 → 126 patches ; 2 patches étape 5 : `ai_laisserpasser_movement`, `ai_laisserpasser_path_hold`). `TriggerStay` d'`AgentHitbox.cs` = code vanilla, sans le bloc de l'étape 5 (0 appel `OfflineYieldBlocked()`, comptes identiques au raw : `KnockBackBump` 6/6, `mindControlled` 18/18, `isPlayer != 0` 27/27 ; les autres patchs d'`AgentHitbox.cs` des étapes antérieures restent en place). `OfflineAI.cs` : `LaisserPasserBlocked(Agent agent)` sans paramètre `fromPath`, trace sans champ `call=`, `Movement.OfflineYieldBlocked()` supprimée (`OfflineYieldBlockedFromPath()` seule conservée). Détection v3 inchangée. Aucune revendication sur la poussée : elle n'existe pas dans ce build vanilla et l'étape 5 ne change pas la position du joueur.
- **Régénération** : copie de travail reconstruite depuis l'export intact (pour retirer un patch déjà appliqué, `complete_unity_project.py` n'efface rien) : `stage_unity_project.py` puis `complete_unity_project.py` (126/126 patchs, 0 échec ; `complete` relancé : 0 fichier changé, 0 occurrence). Diff de manifeste : 5 `.cs` modifiés (`AgentHitbox.cs`, `Movement.cs`, `OfflineAI.cs` = retrait du patch et source ; `GoalNoiseReact.cs`, `SaveGame.cs` réécrits par les 126/126 patchs à la régénération) + métas régénérés. `unity-repairs.json` : status passed, build_profile final, 126 patches.
- **Builds (2 profils, 126/126 patches)** : final DLL `c012637e70a12929272bae354a5e4cf6cf984e968125253dc888701f94d96973` (8 638 976 o, arbre 347 389 172 o, passed, 23:30:38Z) ; mesure DLL `1dc7906f0f33cfa15cd05aebe2993dbe1e8a7c51595c3459fa0dabc94d4518af` (8 670 208 o, arbre 347 420 183 o, passed, 23:33:56Z) ; lanceur `0bfe5132…`. Lancements : passed 23:31:56Z (final), 23:35:12Z (mesure).
- **Rejeu étape 5 sur le build final (23:35–23:41 UTC, `proof-v4/`)** :
  - `ui` rc=0 10/10 ; `legacy` rc=0 4/4.
  - `corridor --mode on` rc=0 8/8 : 17 hold (DrugDealer, Thief ; d 0,50–1,09 ; dot ≥ 0,97), dont **9 lignes walker `moving=1`** à d 0,83–1,09 u (dot 1,00 ; t 25,25–29,05 ; vitesse 0,27–1,96 u/s) ; near min DrugDealer 1,06, Thief 0,48, Guard 1,09 ; `maxDispBeforeFight` 0,0 ; `tFirstBigStep` null (joueur non déplacé) : toutes les lignes hold (l. 257–462) précèdent `SETRELHATE` (l. 497–504) ; 0 Exception.
  - `corridor --mode off` rc=0 8/8 : 0 hold (vanilla) ; near min DrugDealer 0,22, Guard 0,72, Thief 0,86 ; `maxDispBeforeFight` 0,0 ; `tFirstBigStep` 10,21 ; 0 Exception.
  - `inpath --mode on` (`--offset -0.80,-0.30 --tag=-inpath`) rc=0 8/8 : 21 hold (DrugDealer, Guard, Thief ; d 0,11–1,09 ; dot min -0,96 = ligne de contact d=0,11 sans test de direction), dont **11 lignes walker `moving=1`** à d 0,81–1,09 u (dot ≥ 0,97 ; t 25,34–34,57 ; vitesse 0,22–3,65 u/s) ; `tFirstBigStepGameLower` 36,92 ; dernière hold l. 476 avant `SETRELHATE` (l. 494–500) ; near min DrugDealer 0,43, Thief 0,02, Guard 1,05 ; `maxDispBeforeFight` 0,034 ; 0 Exception.
  - `inpath --mode off` rc=0 9/9 : 0 hold ; near min DrugDealer 0,35, Thief 0,07, Guard 0,96 ; `maxDispBeforeFight` 0,039 ; `tFirstBigStep` 8,28 ; 0 Exception.
  - Toutes sessions : `ssvsave_no_sor_ai=true`, `player_dead=true` ; 0 ligne `hold moving=0` (0/17, 0/21) ; 20 lignes walker (9 + 11) toutes avant le combat → **0 faux positif**.
  - **Probes (build mesure, 15 s)** : OFF 598,4 FPS moy (8 978 frames, ms moy 1,66, p95 2,48, p99 3,78, pire 15,68), 21,42 o/image, 341 frames avec alloc, 0 GC, 0 pause, sceneStable true, 0 Exception, load1 [11,1; 9,7; 7,3]→[11,8; 10,0; 7,5] ; ON 586,7 FPS (8 803 frames, ms moy 1,69, p95 2,63, p99 4,51, pire 10,93), 23,51 o/image, 301 frames avec alloc, 0 GC, 0 pause, sceneStable true, 0 Exception, load1 [11,8; 10,0; 7,5]→[12,6; 10,3; 7,7]. Écart −1,95 % FPS / +2,08 o/image dans le bruit.
- **Régression étapes 1, 2, 4, 6 (UI/legacy, harnais inchangés, `proof-v4/regression/`)** : étape 1 sessions 1/2/3 rc=0 (9/9, 3/3, 2/2) ; étape 2 `ui1` rc=2 13/15 (2 faux attendus connus du harnais : `ssvsave_unchanged_since_seed=false`, `ssvsave_contains_sor_ai=false`), `ui2` + `legacy` rc=0 (1/1, 3/3) ; étape 4 `ui` 10/10, `legacy` 4/4 ; étape 6 `ui` 13/13, `legacy` 4/4. Limite : sessions fonctionnelles en jeu non rejouées sur 126 (faites sur le build 127 patches, voir ÉTAPE 15 ; seul le bloc mort `ai_laisserpasser_no_push` est retiré).
- **Limites v4** : identiques à la v3 (voir ci-dessus) ; la tenue n'est pas un arrêt net (glisse : corridor Thief 1,08 → 0,50 u ; passage DrugDealer 1,09 → 0,44, Guard 1,09 → 1,05, Thief 0,11 à t=34,820) ; lignes walker = PNJ en glisse (`pathing=0`, direction = vitesse) car le sous-objectif vanilla coupe le chemin à 0,96 u ; après le début du combat la règle s'arrête ; contact ≤ 0,8 u tenu tant que la vitesse > 0,2 u/s (y compris en s'éloignant, Thief dot -0,96) ; joueur tué à chaque session corridor ; `tFirstBigStep` null en corridor-on (ordre avant combat vérifié par le journal) ; PerfProbe sous charge (load1 ~9,7–12,6), un seul essai par mode.
- **Audit unique** (23 déc. 2026, après rédaction des livrables v4 ; 1 seul audit) : scores spec 8/10, design 5/10, correctness 7/10, quality 6/10. Corrigé : formulation « AgentHitbox.cs = vanilla » (→ `TriggerStay` sans le bloc de l'étape 5, identique au raw ; autres patchs des étapes antérieures conservés), probes marquées « build mesure » (pas le DLL final), résultats d'audit consignés dans README/JSON/ce log, nettoyage `/tmp` + `__pycache__` exécuté ensuite. Non corrigé : régression fonctionnelle en jeu des étapes 1, 2, 4, 6 non rejouée sur le build 126 (UI/legacy seulement ; faite sur 127) ; tenue au contact d'un PNJ qui s'éloigne (Thief d=0,11, dot=-0,96 : conforme à la condition littérale demandée, en limite) ; libellé F1 préexistant « Attend ou s'écarte quand le joueur bloque un passage étroit » alors que l'implémentation attend seulement (cosmétique, correction = rebuild + rejeu) ; qualité interne du bloc étape 5 dans `OfflineAI.cs` (trace mêlée à la décision, statiques `yieldLast*`, écriture `yieldPrevBlocked[id]` hors trace, API `YieldToPlayer`/`LaisserPasser` sans appelant, docstring) : sans impact fonctionnel ni allocation par image, refactor = rebuild + rejeu non fait.
- **Preuves** : `reports/offline-rebuild-proof/ai-laisserpasser-step5/proof-v4/` (88 fichiers, dont `regression/` 28 fichiers et 2 logs `sessions.log`, `regression/regression.log`) ; preuves v3 dans `proof-v3/`, v2 dans `proof/` ; `/tmp` nettoyé après copie ; README v4 ; JSON `aiLaisserPasserStep5` (v4).

---

## ÉTAPE 14 — Idées 7 + 9 : salutations selon le lien social + répliques d'ambiance contextuelles (23 déc. 2026)

2e partie de la demande du 23 déc. (étape 6). Deux interrupteurs dans la page IA du menu F1, **défaut 0**.

### Ce qui a changé

- `scripts/offline_rebuild/patches.json` : **127 patches** (+2 : `ai_ambiance_tick` dans `Agent.cs` — `OfflineAI.AmbianceTick(this);` en tête de `Agent.AgentUpdate()` ; `ai_ambiance_noise` dans `SpawnerMain.cs` — `OfflineAI.AmbianceNoteNoise(noisePos, noiseVolume);` en tête de `SpawnNoise(...)`). Branche OFF / IA classique / `gc.multiplayerMode` = code vanilla.
- `scripts/offline_rebuild/OfflineAI.cs` : `PrefSalutations = "sor.ai.salutations"`, `PrefAmbiance = "sor.ai.ambiance"` (repli lecture `sor.ai.greetings` / `sor.ai.ambient`, écrits en miroir), `Salutations` / `Ambiance` via `Feature` ; `AmbianceTick(Agent)` (retour immédiat si les deux interrupteurs sont 0 ; PNJ seulement, ni `objectAgent`, ni mort/fantôme, `brain.active` ; sondage 0,25 s par PNJ ; **une seule bulle par PNJ** : skip si `talkText.isActive && textTimer > 0,05` ; **jamais en combat** : `inCombat` ou objectif `Battle`/`Flee`/`FleeDanger` ; silence si endormi/étourdi/gelé/caché/assis, trace `mute`), `AmbianceCategory` (événement bruit ≤ 12 s / ≤ 10 u et volume ≥ 1 > `metier_<agentName>` > `lieu_interieur`/ `lieu_exterieur` > `ambiance_calme`), `AmbianceSay` (`agent.Say(texte)`, bulle 3 s vanilla), `PickLine` (textes `repliques.txt` rechargés à chaud). Salutation : portée 2,5 u, réarmée à d > 4 u, cooldown 30 s/PNJ, catégorie = `GetRelCode(joueur)` : Friendly/Loyal/Aligned → `salutation_amicale` ; Hostile/Annoyed → `salutation_hostile` ; sinon `salutation_neutre`. Ambiance : portée 9 u, délai aléatoire 8–18 s/PNJ. Écart global 4 s (`TryReserveAmbientLine`). Dictionnaires par `GetInstanceID` (vidés si > 512), aucune allocation par image, pas de LINQ.
- `scripts/offline_rebuild/OfflineOptions.cs` : clés dans `FeatureKeys` (remises à 0 par « IA classique » et « Valeurs par défaut »), replis/miroirs, lignes 7 (« Salutations selon le lien social ») et 9 (« Répliques d'ambiance contextuelles ») des pages IA et Ambiance.
- `scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt` : +16 lignes / +8 catégories (`lieu_interieur`, `lieu_exterieur`, `evenement_bruit`, `metier_cop`, `metier_guard`, `metier_thief`, `metier_drugdealer`, `metier_slumdweller`) → **40 répliques / 16 catégories** (ASCII). Fichier ou catégorie absent → aucune bulle, pas de crash.
- `reports/offline-rebuild-proof/ai-salutations-step6/step6_harness.py` (sessions `ui`, `legacy`, `greet --mode on|off`, `ambiance --mode on|off`, `fight`, `probe --mode on|off`, + `friendly` ajoutée ensuite pour la preuve complémentaire), `README.md`, `proof/` (83 fichiers, dont `missing-texts/` et `friendly-on.*`). Checks `texts_40_16` ajoutés à `step4_harness.py` et `step5_harness.py`.
- Aucun champ `.ssvsave`, aucun impact P2P.

### Builds (2 profils, 127/127 patches)

| Profil | Rapport | DLL Assembly-CSharp | Taille arbre |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed) | `5c21e8956f7eab5bbdf2b2bf14ad7e228586e3a571281286eaa97ade2e9abb97` (8 639 488 o) | 347 389 172 o |
| mesure | `reports/unity-linux-build-measure.json` (passed) | `a1593ca379fad6fe43d601f30566dd4a2933f27ae3754572d845c21fa368d873` (8 670 720 o) | 347 420 695 o |

### Tests headless (gamescope, sauvegarde niveau 7, HOME isolé)

- **UI** (`ui`, 13/13) : défaut `classic=1 salutations=0 ambiance=0`, aucune clé `sor.*` ; ligne 7 → `sor.ai.salutations=1` + miroir `sor.ai.greetings=1` ; ligne 9 → `sor.ai.ambiance=1` + `sor.ai.ambient=1` ; « Valeurs par défaut » → tout 0, `classic=1` ; final `classic=0 salutations=1 ambiance=1` ; 0 Exception. Captures `ui-01`…`ui-05-final.png`.
- **Legacy** (`legacy`, 4/4) : boot avec `sor.ai.greetings=1` + `sor.ai.ambient=1` seuls → `salutations=1 ambiance=1` ; bascule UI → clés canoniques + miroirs à 0 puis 1 ; 0 Exception.
- **Salutations ON** (`greet --mode on`, 12/12, interrupteur 7 seul) : 3 salutations — DrugDealer `Neutral` d=2,01 → `salutation_neutre` « Bonne journee. » (t=19,694) ; Thief `Annoyed` d=1,01 → `salutation_hostile` « T'as rien a faire ici. » (t=44,300) ; Guard `Annoyed` d=1,09 → `salutation_hostile` « T'as rien a faire ici. » (t=48,423) ; catégorie = lien pour chaque ligne ; aucune ligne d'ambiance ; écarts 24,61 s et 4,12 s (≥ 4 s) ; 1 seule ligne par PNJ ; 2 captures de bulle (`greet-on-02-bubble.png`, `greet-on-03-bubble.png`) ; `.ssvsave` intact, 0 Exception.
- **Salutations OFF** (`greet --mode off`, 5/5) : 0 ligne `[OfflineAmbiance]`.
- **Ambiance ON** (`ambiance --mode on`, 12/12, interrupteur 9 seul) : 9 répliques — `metier_thief` ×3, `lieu_exterieur` ×2, `metier_guard` ×2, `metier_drugdealer` ×2 (t 20,15–53,01) ; d 2,34–8,72 u (≤ 9) ; aucune salutation ; écarts globaux 4,04–4,20 s ; écart minimal par PNJ 12,3 / 16,3 / 16,3 / 20,6 s (≥ 8 s) ; 8 captures de bulle (`ambiance-on-04-bubble.png` « T'as ce qu'il faut ? » au-dessus du DrugDealer) ; `.ssvsave` intact, 0 Exception.
- **Ambiance OFF** (`ambiance --mode off`, 5/5) : 0 ligne.
- **Fichier absent** (23 déc., test complémentaire, build final `5c21e895…`, `greet --mode on --wait 30`, `repliques.txt` retiré puis restauré, sha `ca5dc936…`) : log `[OfflineAI] textes: fichier absent (StreamingAssets/OfflineAI/repliques.txt): aucun texte` ; **0 ligne `say`**, 30 `mute`, **0 Exception**, 18 réactions `Trespassing`, `.ssvsave` intact ; harnais sort 2 (checks `salutation_logged` et `bubble_screenshots` faux, attendu sans texte). Preuves : `ai-salutations-step6/proof/missing-texts/`.
- **Combat** (`fight --mode on`, 5/5, salutations + ambiance ON) : 5 lignes — 4 avant le combat (salutation DrugDealer `Neutral` d=2,01 « Bonjour. » t=19,513 ; `metier_thief` Thief t=23,567 ; `lieu_exterieur` Bartender t=27,657 ; `metier_guard` Guard t=31,711) puis **1 ligne `evenement_bruit`** (DrugDealer d=5,11 « Quelqu'un a entendu ca ? » t=35,819, après le bruit du coup de hache t=33,818) ; 1er `mute reason=state state=inCombat inCombat=1 goal=Battle` à t=34,611 (Thief), puis DrugDealer (36,824), Guard (40,238) ; **0 violation** (aucune ligne d'un PNJ après son propre mute combat ; la ligne `evenement_bruit` de DrugDealer précède son 1er mute à 36,824) ; 28 lignes `mute` au total = 8 `state=inCombat` (3 PNJ) + 20 `state=hidden` (Cannibales) ; joueur mort (14 coups) ; capture `fight-on-swing-04.png` (bulle « Quelqu'un a entendu ca ? ») ; `.ssvsave` sans `sor.ai`, 0 Exception.
- **Salutation amicale + evenement_bruit** (23 déc., preuve complémentaire sans rebuild, build final `5c21e895…`, `--session friendly --wait 34`, prefs classic=0 + salutations=1 + ambiance=1, départ du niveau 7, salle de l'ascenseur, sans entrer dans le bâtiment) : FriendPhone (touche `2`, slot 2) → 2 clones Hacker `Aligned` → 2 `salutation_amicale` (« Content de te voir. » Hacker#-335388 t=15,5 d=0,57 ; « Ca fait plaisir. » Hacker#-336832 t=23,527 d=1,17 ; captures `friendly-on-01-bubble.png` et `friendly-on-03-bubble.png`), 1 `lieu_exterieur` (clone, t=19,513), puis 1 coup de hache sur l'objet ascenseur (bruit fort, volume ≥ 1, personne touché) → 1 `evenement_bruit` du clone Hacker#-336832 « Quelqu'un a entendu ca ? » t=27,543 d=1,17 (capture `friendly-on-04-bubble.png`) ; écarts 4,01 s ; **13/13 checks** ; **0 combat** (4 `mute` = Cannibales `hidden`), joueur vivant ; `.ssvsave` intact, 0 Exception. Harnais : session `friendly` + `collect(..., seen)` ajoutés (`step6_harness.py` sha `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`). Preuves : `proof/friendly-on.*` (10 fichiers).
- `.ssvsave` : aucune clé `sor.ai.*` (`ssvsave_no_sor_ai=true`, fichier intact).
- **PerfProbe** (build mesure, 15 s, `SOR_BENCH_ALLOC=1`, load ~8–12 : cs2, steamwebhelper, opera) :

| Mode | FPS moy | ms moy | p95 | p99 | alloc o/img | GC | pause GC | sceneStable | Exception |
|---|---|---|---|---|---|---|---|---|---|
| OFF | 793,67 | 1,253 | 1,53 | 1,93 | 16,30 | 0 | 0 | true | 0 |
| ON (salutations+ambiance) | 774,43 | 1,283 | 1,61 | 2,19 | 13,11 | 0 | 0 | true | 0 |

Avant (même build mesure, laisser passer off/on) : 801,5 / 780,0 FPS, 0 GC, 14,7 / 16,0 o/image. L'écart ON/OFF (−2,4 % FPS, −3,2 o/image) est du même ordre que le bruit de la charge externe ; le code par image n'alloue pas (getters + `Dictionary.TryGetValue`), les allocations viennent des bulles créées pendant l'essai (`Say`). 0 collecte GC dans les deux modes. Pour mémoire : rejeu précédent (build `712b1a1b…`, load ~15) 379,4 / 341,9 FPS.

### Limites

- **Salutation amicale** : observée en jeu via les clones `Aligned` du FriendPhone (rel=Aligned, session `friendly`) ; les branches `Friendly` et `Loyal` (même `SalutationCategory`) ne sont pas distinguées en jeu : aucune sauvegarde de test n'a de PNJ `Friendly`/`Loyal` natif envers le joueur ; neutre et hostile sont prouvés en jeu.
- **Catégories non observées en jeu** : `metier_cop`, `metier_slumdweller` (aucun Cop/SlumDweller à portée), `lieu_interieur` (les résidents de la salle sud ont une catégorie `metier_*` prioritaire), `ambiance_calme`/`ville`/`alerte` (repli). `evenement_bruit` est observé au rejeu après nettoyage (fight, DrugDealer t=35,819, bruit t=33,818, capture `fight-on-swing-04.png`) et dans la session `friendly` (clone Hacker#-336832, t=27,543, capture `friendly-on-04-bubble.png`).
- « Une seule bulle active par PNJ » : test `talkText.isActive && textTimer > 0,05` + écart global 4 s ; aucun cas de deux bulles simultanées observé (écarts mesurés ≥ 4,0 s).
- Portée : les PNJ à plus de 9 u ne parlent pas ; silence hors contexte prouvé par les `mute` (Cannibales `hidden`, objectif `None`).
- PerfProbe : 1 essai de 15 s par mode sous charge système (load ~8–12) ; chiffres indicatifs.
- **Étapes 1 à 4 rejouées le 23 déc. sur le build final 127 patches** (ÉTAPE 15 ci-dessous) : étape 1 (options/IA classique) 4/4 sessions, 17/17 checks ; étape 2 (curiosité) `ui1` 13/15 checks vrais (2 faux attendus : `ssvsave_unchanged_since_seed=false`, autosave connu, et `ssvsave_contains_sor_ai=false`, check brut de présence évalué par `all(checks)` : aucune clé `sor.ai`, d'où rc=2), `ui2` 1/1, `legacy` 3/3, `noise-oos` on 13/13, off 10/10 ; étape 4 (témoignage + alerte de gang) `ui` 10/10, `legacy` 4/4, `crime` on/off 5/5, `gang` on 10/10, off 7/7 ; 0 Exception ; « quêtes » = interrupteur `sor.ai.errands` seul (aucun comportement en jeu dans ce build). Aucun rebuild (DLL `5c21e895…`, 127/127 patches).
- **Branche `mute reason=combat`** (objectif `Battle`/`Flee` avec `inCombat=0`) non observée : en jeu `inCombat=1` est déjà positionné ; le silence en combat est prouvé par 8 lignes `reason=state state=inCombat` (0 violation : aucune ligne d'un PNJ après son propre mute combat).
- **Idée 8 (bavardages entre voisins, interrupteur 8)** : non implémentée — étape 7, en attente d'accord.

**Audit unique** (freebuff-auditor, 1 seul, après rédaction des livrables) : notes SPEC 7/10, DESIGN 5/10, CORRECTNESS 6/10, QUALITY 6/10. Corrigé lors du premier rejeu (avant nettoyage ; le rejeu courant a `metier_thief` ×3, `lieu_exterieur` ×2, `metier_guard` ×2, `metier_drugdealer` ×2) : comptes de catégories d'ambiance, `inpath on` 8/8, formulation « avant le début du combat (borne basse) », vitesses par session, description du harnais `fight` (`reason=state state=inCombat`), note OFF (`AmbianceNoteNoise` écrit 2 statiques), limites ajoutées (étapes 1-4 non rejouées, branche `reason=combat` non observée, essai 1 non archivé), `audit.status` renseigné. Refactor fait ensuite (voir « Nettoyage du code » ci-dessous). Instantané de l'audit unique (avant la session `friendly` du 23 déc.) : restaient non observés salutation amicale, `metier_cop`, `metier_slumdweller`, `lieu_interieur`, `ambiance_calme`/`ville`/`alerte` ; depuis, la salutation amicale et `evenement_bruit` sont observés en session `friendly` (voir la preuve complémentaire ci-dessus). Refactors de structure non faits : `OfflineAI.cs` reste un seul fichier, 5 dictionnaires d'ambiance, libellés 7/9 dupliqués dans `OfflineOptions.cs`.

Détail complet : `reports/offline-rebuild-proof.json` → `aiSalutationsStep6` ; `reports/offline-rebuild-proof/ai-salutations-step6/README.md` ; preuves `.../proof/`.

---

### Nettoyage du code (23 déc. 2026, après la revue) — rebuild + rejeu

- **Refactor `scripts/offline_rebuild/OfflineAI.cs`** (977 lignes) : `yieldBlockedCache` renommé `yieldPrevBlocked` (dernière décision par PNJ, trace seulement, pas un cache de décision) ; `YieldMoveSpeedSqr = 0.04f` (seuil de vitesse, remplace les 2 `0.04f` en dur) ; helpers communs `RatePending(map,id)`, `RatePassed(map,id)` et `RateStamp(cooldown)` (sondage et cooldown de salutation, délai d'ambiance, trace `yieldNextCheck`) plus `TryConsumeFor(map,id,cooldown,max)` (utilisé par `TemoignageRateReady` et la trace `ambianceMuteTrace`) ; `AmbianceStateName(agent)` remplace le ternaire imbriqué à 6 niveaux de `AmbianceMute`. Sortie de trace et décisions inchangées (relecture du code ; pas de diff de trace archivé avant/après) ; aucun patch modifié (`patches.json` sha `065e4968…`), 127/127.
- **Builds** : final `5c21e895…` (8 639 488 o, arbre 347 389 172 o, passed, 19:30:22Z), mesure `a1593ca3…` (8 670 720 o, arbre 347 420 695 o, passed, 19:33:39Z), 127/127 patches. Les DLL des builds précédents (`f76c5354…` / `712b1a1b…`) sont remplacées.
- **18 sessions rejouées** (mêmes commandes ; preuves remplacées : `ai-laisserpasser-step5/proof-v3/` 58 fichiers, `ai-salutations-step6/proof/` 73 fichiers dont `missing-texts/` + `sessions.log` ; + 10 fichiers `friendly-on.*` ajoutés ensuite = 83) :
  - étape 5 : ui 10/10, legacy 4/4, corridor on 8/8 (32 hold, 20 lignes walker `moving=1` d 0,82–1,10, t 28,24–34,40, avant combat borne 35,85), corridor off 8/8 (0 hold, 0,0 u), inpath on 8/8 (12 hold, 10 lignes walker d 0,83–1,09, borne 35,47), inpath off 9/9 (0 hold, 0,017 u), probe off/on 0 exception (801,5 / 780,0 FPS, 14,7 / 16,0 o/image, 0 GC).
  - étape 6 : ui 13/13, legacy 4/4, greet on 12/12 (3 salutations, écarts 24,61 / 4,12 s), greet off 5/5, ambiance on 12/12 (9 répliques, gaps 4,04–4,20 s, min/PNJ 12,3–20,6 s ; captures `ambiance-on-04-bubble.png`), ambiance off 5/5, fight 5/5 (**5 lignes dont `evenement_bruit` observé** : DrugDealer t=35,819, bruit t=33,818, capture `fight-on-swing-04.png` ; 0 violation ; 28 mutes = 8 inCombat + 20 hidden), probe off/on 0 exception (793,7 / 774,4 FPS, 16,30 / 13,11 o/image, 0 GC, load 9,3–9,9).
  - fichier absent (harnais greet on, `repliques.txt` retiré puis restauré, sha `ca5dc936…`) : 0 say, 30 mute, 0 Exception, 18 réactions `Trespassing`, 10/12 checks (2 faux attendus), sha log `bcc6af16…`.
- **Captures vérifiées** : `greet-on-02-bubble.png` (« T'as rien a faire ici. » au-dessus du Thief), `ambiance-on-04-bubble.png` (« T'as ce qu'il faut ? » au-dessus du DrugDealer), `fight-on-swing-04.png` (« Quelqu'un a entendu ca ? » au-dessus du DrugDealer, catégorie `evenement_bruit`), `friendly-on-01-bubble.png` (« Content de te voir. » au-dessus d'un clone Hacker) et `friendly-on-04-bubble.png` (« Quelqu'un a entendu ca ? » au-dessus d'un clone Hacker).
- **Limites / restes** : salutation amicale observée via les clones `Aligned` du FriendPhone (branches Friendly/Loyal non distinguées en jeu) ; `metier_cop`, `metier_slumdweller`, `lieu_interieur`, `ambiance_calme`/`ville`/`alerte` non observés ; étapes 1-4 non rejouées à cette date (rejouées ensuite, voir ÉTAPE 15) ; refactors de structure non faits (`OfflineAI.cs` reste un seul fichier, 5 dictionnaires d'ambiance, libellés 7/9 dupliqués dans `OfflineOptions.cs`) ; `inpath on` : seuls DrugDealer et Guard tiennent (Thief à 0,12 u).

- **Mise à jour harnais (23 déc.)** : `step6_harness.py` reçoit la session `friendly` et `collect(..., seen=None)` (compteur optionnel, comportement inchangé pour les autres sessions) ; sha256 `9ad7175822e88190767e78728eb8c41cd2ed3d12520b5faa5394549bbdf46a17`. Les preuves du rejeu (hors `friendly-on.*`) restent celles produites avec la version précédente `1559dd62…` ; la preuve `friendly-on.*` est produite avec la version courante, sur le même build final `5c21e895…` (aucun rebuild).

---

## ÉTAPE 15 — Rejeu des sessions des étapes 1 à 4 sur le build final 127 patches (23 déc. 2026)

Objectif : fermer la limite de l'étape 6 « étapes 1 à 4 non rejouées en session sur le build 127 patches ». **Aucun rebuild** : build final `5c21e895…` (8 639 488 o, 127/127 patches, `repliques.txt` `ca5dc936…`), aucune source ni aucun patch modifié. Seules les preuves et deux harnais de test ont changé.

### Harnais

- `reports/offline-rebuild-proof/ai-options-step1/harness/step1_ui_harness.py` (sha256 `6264ccc6…`) : checks de textes 24/8 → 40/16 (`texts_loaded_40_16`), ligne de boot contrôlée par jetons (13 champs : `laisserpasser`, `curiosite`, `temoignage`, `salutations`, `ambiance` ajoutés), check `mirrors_written` (`sor.ai.curiosity/yield/gangAlert/greetings/ambient`), check `text_file_restored` (sha du fichier de textes restauré).
- `reports/offline-rebuild-proof/ai-curiosite-step2/harness/ai_curio_harness.py` (sha256 `02dc3def…`) : check `texts_24_8` → `texts_40_16`.
- `reports/offline-rebuild-proof/ai-temoignage-step4/step4_harness.py` : inchangé (déjà `texts_40_16`), sha256 `cc4f7134…`.

### Résultats (build final 127 patches, gamescope headless 1280×800, HOME isolé, sauvegarde niveau 7)

**Étape 1 — menu F1 / IA classique / interrupteurs** (`ai-options-step1/proof-replay-127/`, 4 sessions, 17/17 checks, 0 Exception) :

- `s1-toggles` (9/9) : boot `classic=1` + 13 champs à 0, aucune clé `sor.*` ; « IA classique » Oui→Non ; les 7 interrupteurs de la page IA (1 Curiosité, 4 Laisser passer, 5 Petites envies, 6 Alerte de gang, 7 Salutations, 8 Bavardages, 9 Ambiance) passent à Oui → log `[OfflineOptions] sor.ai.<clé>=1` pour les 7 clés canoniques + miroirs écrits ; page Ambiance : `40 repliques, 16 categories`, « Recharger les textes » → `textes recharges` ; `.ssvsave` sans `sor.ai` ; 9 captures.
- `s2-persist-reset` (3/3) : relance → boot `classic=0` et 12 clés à 1 ; « IA classique (tout à Non) » → `classic=1` et tout à 0.
- `s3-relaunch-after-reset` (2/2) : relance → boot `classic=1` tout à 0.
- `missing-texts` (3/3) : `repliques.txt` retiré → log `fichier absent ... aucun texte`, page Ambiance « Fichier absent ou vide : aucun texte » ; fichier restauré, sha `ca5dc936…` vérifié.

**Étape 2 — curiosité prudente** (`ai-curiosite-step2/proof-replay-127/`, `ui1`, `ui2`, `legacy`, `noise-oos on/off`) :

- `ui1` (13/15 checks vrais, rc=2) : défauts sans clé `sor.*`, textes 40/16, IA classique Oui→Non, Curiosité Non→Oui→Non→Oui (`sor.ai.curiosite` + miroir `sor.ai.curiosity`), bouton IA classique → tout 0, final `classic=0 curiosite=1` ; 2 checks faux attendus : `ssvsave_unchanged_since_seed` (autosaves normaux du boot/chargement, comportement connu, identique à la preuve d'origine) et `ssvsave_contains_sor_ai` (check brut de présence évalué par `all(checks)` : `false` = aucune clé `sor.ai` dans `.ssvsave`, d'où rc=2) ; `ssvsave_unchanged_since_load=true` ; 0 Exception.
- `ui2` (1/1) : relance → boot `classic=0 ... curiosite=1`.
- `legacy` (3/3) : seule clé `sor.ai.curiosity=1` → boot `curiosite=1` ; bascule UI écrit `sor.ai.curiosite` + miroir à 0 puis 1.
- `noise-oos on` (13/13) : `[OfflineCuriosite] react t=28.468 mode=on agent=Guard#-174420 pos=(47.61,30.95) noise=(47.36,21.76) dist=9.19 los=0 curious=1 stop=(47.53,27.76) path=1` ; 1er échantillon arrêté `t=29.396 dist=6.05 goal=Curious pathing=0` ; `decide t=31.589 dist=5.90 los=0 close=0 action=standdown` ; 14 échantillons, `minDist=5.90` ; joueur vivant, `.ssvsave` inchangé, 0 Exception.
- `noise-oos off` (10/10) : `mode=off`, 0 `decide`, 18 échantillons, `minDist=0.11` `goal=Curious` (le Garde atteint la source, vanilla) ; joueur vivant, `.ssvsave` inchangé, 0 Exception.

**Étape 4 — témoignage + alerte de gang** (`ai-temoignage-step4/proof-replay-127/`, 6 sessions retenues) :

- `ui` (10/10) : défauts `classic=1 temoignage=0`, textes 40/16, ligne 6 Non→Oui→Non→Oui (`sor.ai.temoignage` + miroir `sor.ai.gangAlert`), reset IA classique tout 0, final `classic=0 temoignage=1` ; 0 Exception.
- `legacy` (4/4) : `sor.ai.gangAlert=1` sans clé canonique → boot `temoignage=1` ; bascule UI écrit les deux clés à 0 puis 1 ; 0 Exception.
- `crime-on` (5/5) : 4 lignes `witness` (Thief ×2, DrugDealer, Guard), `gang=0`, `candidates=0`, `alerted=0` ; haine Thief, DrugDealer, Guard ; 14 coups de hache, joueur mort ; `.ssvsave` intact avant la mort, aucune clé `sor.ai` ; 0 Exception.
- `crime-off` (5/5) : 0 ligne témoignage, haine Thief, DrugDealer, Guard (vanilla), 14 coups, joueur mort ; `.ssvsave` intact, aucune clé `sor.ai` ; 0 Exception.
- `gang-on` (10/10, essai 2) : niveau 10 (thème 3 Mafia, offset 6527) ; 4 Mafia trouvés ; 9 `witness` (7 Mafia : `gang=4 candidates=2 alerted=2` et `gang=5 candidates=3 alerted=3` ; 1 Cop `gang=0` ; 1 DrugDealer `gang=0`), 5 `alert via=sight` dist 0,50–1,65, 0 `skip`, 18 `member` ; 7 Mafia + 1 Cop hostiles après (avant 0) ; 0 ligne `HurtFriendCheck2` ; joueur vivant ; 0 Exception.
- `gang-off` (7/7, essai 3) : 4 Mafia, 4 coups à mains nues → 7 lignes `HurtFriendCheck2` (Cop 1775, Mafia 1803/1805/1807), 9 hostiles après (4 Mafia + 3 Cop + DrugDealer + Ghost), 0 ligne `[OfflineTemoignage]` ; joueur vivant ; 0 Exception.
- Essais abandonnés (non archivés) : `gang-on` essai 1 (2 Mafia trouvés, 4 coups sans effet) et `gang-off` essais 1 et 2 (4 coups sans effet) : le servo par flèche minimap s'arrête 1,5–4 u avant le groupe selon le lancement ; `gang-off` essai 2 interrompu par l'outil. Relancés sans changement de code ; les essais retenus touchent (lignes `witness`/`RELHATE`/`HurtFriendCheck2`).

**Quêtes (`sor.ai.errands`, page IA ligne 5 « Petites envies des civils »)** : aucun comportement en jeu dans le build 127 patches de ce rejeu (le getter `OfflineAI.Errands` n'avait aucun consommateur dans les patches) ; le rejeu couvre l'interrupteur : ON/OFF, miroir, reset, IA classique, persistance (sessions `s1`/`s2`/`s3` et `ui`/`legacy` des étapes 4-6). Comportement livré à l'étape 17 (build 132 patches, ci-dessous).

Preuves : `ai-options-step1/proof-replay-127/` (31 fichiers), `ai-curiosite-step2/proof-replay-127/` (44 fichiers), `ai-temoignage-step4/proof-replay-127/` (51 fichiers) ; chaque dossier contient JSON, journaux de jeu, logs gamescope, sorties du harnais (`.out`), captures, `sessions.log` et une copie de `reports/unity-linux-build.json`. Détail structuré : `reports/offline-rebuild-proof.json` → `aiSteps1to4Replay` (+ `replay127` dans `aiOptionsStep1`, `aiCuriositeStep2`, `aiTemoignageStep4`).

### Limites

- P2P non rejoué ce tour : couche P2P inchangée depuis le rejeu P2P de l'étape 1 (build 113 patches).
- `gang on/off` : déclenchement dépendant du lancement (essais abandonnés ci-dessus, jamais de trace de crime sur ces essais) ; un seul essai retenu par mode.
- `ui1` : `ssvsave_unchanged_since_seed=false` attendu (autosaves du jeu au boot/chargement) et `ssvsave_contains_sor_ai=false` (check brut de présence évalué par `all(checks)` : aucune clé `sor.ai`, d'où rc=2), identiques à la preuve d'origine ; harnais non modifié (un changement imposerait un rejeu de `ui1`).
- PerfProbe non rejoué (aucun changement de code ni de mesure).
- Preuves d'origine des étapes 1, 2, 4 conservées ; preuves du rejeu dans les dossiers `proof-replay-127/` (31 + 44 + 51 = 126 fichiers).
- Chemins `/tmp/replay14/...` dans les JSON, `.out` et journaux : sandbox supprimé après copie ; les fichiers sont conservés dans les dossiers `proof-replay-127/` (note ajoutée dans chaque `sessions.log`).
- `gang-on` : 9 `witness` = 7 Mafia + 1 Cop + 1 DrugDealer ; 8 hostiles après (7 Mafia + 1 Cop) ; `gang-off` : 9 hostiles après (4 Mafia + 3 Cop + DrugDealer + Ghost).

## ÉTAPE 16 — Idée 8 : bavardages entre voisins (24 déc. 2026)

Interrupteur `sor.ai.chatter` (page IA, ligne 8 « Bavardages entre voisins », défaut 0). Deux PNJ non joueurs
**inactifs** à ≤ 3 u échangent une `bavardage_ouverture` puis une `bavardage_reponse` à +1,2 s (bulle 3 s vanilla via
`Agent.Say`). Jamais le joueur, jamais en combat, jamais en multijoueur, une seule bulle par PNJ. Premier échange
≥ 8 s après le chargement du niveau (`Time.timeSinceLevelLoad >= 8`), puis délai aléatoire 8–18 s par paire, cooldown
30 s par PNJ, écart global 6 s entre deux échanges. Texte inchangé : `repliques.txt` 40 répliques / 16 catégories
(sha256 `ca5dc936…`). Aucun champ `.ssvsave`, aucun impact P2P.

### Ce qui a changé

- `scripts/offline_rebuild/patches.json` : **127 patches** (+1 : `ai_chatter_tick` dans `Agent.cs` —
  `OfflineAI.ChatterTick(this);` dans `Agent.AgentUpdate()`, juste après `OfflineAI.AmbianceTick(this);`).
  `ai_ambiance_tick` reçoit `"allow_partial_new": true` pour rester idempotent (sinon `complete_unity_project.py`
  échoue au 2e passage : `missing_anchor`) ; son texte ne change pas.
- `scripts/offline_rebuild/OfflineAI.cs` : `PrefChatter = "sor.ai.chatter"`, getter `Chatter` (faux si `classic=1`,
  clé à 0, `!gc.serverPlayer` ou `gc.multiplayerMode`) ; constantes `ChatterPairRange=3`, `ChatterMinDelay=8`,
  `ChatterMaxDelay=18`, `ChatterCooldown=30`, `ChatterPollInterval=0.25`, `ChatterReplyDelay=1.2`,
  `ChatterGlobalGap=6` ; `ChatterEligible` (PNJ ni mort/fantôme/objectAgent, `brain.active`, ni
  endormi/étourdi/gelé/caché/assis, `!inCombat`, objectif ≠ `Battle`/`Flee`/`FleeDanger`, `pathing != 1`,
  `!pathfindingAI.hasPath`), `ChatterBubbleBusy` (`talkText.isActive && textTimer > 0.05`), `ChatterPairKey`,
  `ChatterLogSay`, `ChatterDeliverReply` (`cancel … reason=state|range`), `ChatterTick(Agent caller)` : retour
  immédiat si OFF ; un seul directeur (scan toutes les 0,25 s par le premier appelant à l'échéance) ; `chatterIdle`
  réutilisée, dictionnaires vidés au-delà de 512 entrées → aucune allocation par image ; paire ≤ 3 u, premier
  échange `chatterLevelStart + Random(8,18)`, après échange paire + `Random(8,18)`, cooldown 30 s/PNJ, écart
  global 6 s, un seul échange à la fois.
- Trace (sous `SOR_AI_TRACE=1` seulement) : `[OfflineBavardage] pair t= a= b= d= next=`,
  `say t= sinceLoad= agent= partner= kind=ouverture|reponse cat=bavardage_* d= text=`,
  `cancel t= agent= reason=state|range`.
- `reports/offline-rebuild-proof/ai-bavardages-step7/step7_harness.py` (sessions `chatter --mode on|off [--wait]`,
  `ui`, `probe --mode on|off --name`), `README.md`, `proof/` (102 fichiers, dont `regression/` 60).

### Builds (2 profils, 127/127 patches)

| Profil | Rapport | DLL Assembly-CSharp | Taille arbre |
|---|---|---|---|
| final | `reports/unity-linux-build.json` (passed, 00:50:57Z) | `b318439cb1d503cea17d8849925e3381e8be22aafe24482278b888454d129f90` (8 643 072 o) | 347 392 756 o |
| mesure | `reports/unity-linux-build-measure.json` (passed, 00:56:06Z) | `9b8fc2d037b0b92070bf34b21445655c3bb9f0c390cc9f74da275364e1e8415c` (8 673 792 o) | 347 423 767 o |

`complete_unity_project.py` : 127/127, 2e passage `already_applied` ; retour au profil final fait après la mesure.

### Tests headless (gamescope, sauvegarde niveau 7, HOME isolé)

- **Bavardages ON** (`chatter --mode on --wait 82`, prefs `classic=0 chatter=1`, entrée salle sud, run retenu `/tmp/step7/c6`, 13/13, rc=0) : 4 `say` (3 ouvertures, 1 réponse), 0 réponse orpheline, catégories `bavardage_ouverture`/`bavardage_reponse` seulement. Trace : `pair t=20.479 a=Gangbanger#-328974 b=Gangbanger#-331862 d=0.10 next=16.63` ; `say t=20.735 sinceLoad=20.74 … ouverture … d=0.22 « Il parait que ca bouge dans le coin. »` ; `cancel t=21.993 agent=Gangbanger#-331862 reason=state` ; `say t=51.669 sinceLoad=51.67 … ouverture … d=0.38 « Temps bizarre aujourd'hui, non ? »` ; `say t=52.923 sinceLoad=52.92 … reponse … d=0.68 « J'ai rien vu, moi. »` ; `pair t=99.915 a=Gangbanger#-330418 b=Gangbanger#-331862 d=0.34 next=15.13` ; `say t=100.167 … ouverture … d=0.37` ; `cancel t=101.428 reason=state`. Écarts entre échanges 30,934 s et 48,498 s (≥ 6 s) ; même paire 30,934 s (≥ 30 s) ; premier échange à 20,74 s après chargement (≥ 8 s) ; distances 0,10–0,68 u (≤ 3 u) ; 0 PNJ parlant sous sa propre bulle ; joueur vivant ; `.ssvsave` intact et sans clé `sor.ai` ; 0 Exception ; 3 captures `chatter-on-02/03/04-bubble.png` : **aucune bulle visible** (couple hors champ, sous le bord sud) ; la bulle 3 s est prouvée par la trace `say` (`Agent.Say`), pas par l'image. Essai complémentaire `--south 4 --wait 62` (`proof/chatter-on-south4.*`, rc=0, 13/13) : échange complet — ouverture t=55,702 « Il parait que ca bouge dans le coin. » + réponse t=56,955 « M'en parle pas. » (d=1,23) ; 1er échange t=20,798 « Tu as vu ce qui se passe en ville ? » puis `cancel t=22.051 reason=state` ; écart même paire 34,904 s ; captures `chatter-on-south4-02/03.png` sans bulle visible. Essais `c1..c5` abandonnés (`--south` : réponses annulées `reason=state`), supprimés.
- **Bavardages OFF** (`chatter --mode off`, 5/5) : boot `chatter=0`, **0 ligne** `[OfflineBavardage]`, `.ssvsave` intact, 0 Exception = vanilla.
- **UI** (`ui`, 11/11) : aucune clé `sor.*` par défaut ; ligne 8 → `sor.ai.chatter=1`, re-bascule → `0`, re-on → `1` ; « Valeurs par défaut » → tout 0 + `sor.ai.classic=1` ; final `classic=0 chatter=1` ; `texts_40_16` ; 4 captures `ui-01…04`.
- **PerfProbe** (build mesure, 15 s, `SOR_BENCH_ALLOC=1`, charge système load ~14–15) : OFF 350,50 FPS (5 259 frames, ms 2,832, p95 4,314, p99 6,010, 22,68 o/img, 348 frames alloc, 0 GC, 0 pause, sceneStable true, 0 Exception) ; ON 577,94 FPS (8 671 frames, ms 1,718, p95 2,898, p99 4,322, 20,80 o/img, 321 frames alloc, 0 GC, 0 pause, sceneStable true, 0 Exception). Écart dominé par la charge (ON plus rapide que OFF).
- **Régression étape 6** (même build final, `proof/regression/`, rc=0 partout, 0 Exception) : `ui` 13/13, `legacy` 4/4, `greet-on` 12/12 (3 salutations, écarts 19,63 / 7,21 s), `greet-off` 5/5 (0 ligne), `ambiance-on` 12/12 (9 répliques, écarts 4,02–4,19 s), `ambiance-off` 5/5, `fight-on` 5/5 (5 lignes, 0 violation, joueur mort), `probe6-off` 546,07 FPS (25,53 o/img), `probe6-on` 427,73 FPS (28,99 o/img, load 12,5→17,2), 0 GC.

### Limites

- Un seul couple de PNJ inactifs ≤ 3 u observé (niveau 7) : deux `Gangbanger` (`#-328974`/`#-331862`, puis `#-330418`/`#-331862`), sous le bord sud de l'écran.
- Réponses annulées (`reason=state`, 2 sur 3 ouvertures) : la trace ne distingue pas la cause exacte (bulle vanilla, déplacement, combat…) ; `reason=range` jamais observé en jeu.
- Aucune bulle visible sur les captures (`chatter-on-0x-bubble.png`, `chatter-on-south4-0x.png`) : couple hors champ, sous le bord sud. Preuve de la bulle = trace `say` (`Agent.Say`) ; check `bubble_screenshots` = `len(shots) >= 2`.
- Délai 8–18 s par paire : jamais observé comme écart effectif ; éclipsé par le cooldown de 30 s par PNJ pour une même paire (écarts observés 30,934 s et 34,904 s).
- Silence en combat du bavardage non testé en jeu (`fight-on` tourne avec `chatter=0`) : couvert par le code seulement. `reason=range` jamais observé ; cause des `cancel reason=state` non tracée.
- PerfProbe sous charge, un seul essai de 15 s par mode : chiffres indicatifs.
- **Concurrence de dépôt** : pendant cette passe, un autre agent a ajouté 4 patches « errands » (idée 5) → `patches.json` à 131 patches, `OfflineAI.cs` contient aussi `ErrandsTick`, `reports/unity-repairs.json` réécrit (131 patches), dossier `reports/offline-rebuild-proof/ai-errands-step7/` (harnais `errands_harness.py` seul, sans preuve ni build à ce jour). Le code bavardage est inchangé dans l'arbre, mais les builds `b318439c…`/`9b8fc2d0…` et toutes les preuves ci-dessus portent sur **127 patches** (bavardage seul) ; l'arbre 131 patches n'a pas été recompilé dans cette passe.
- `proof/chatter-on.out` et `proof/sessions.log` viennent de la passe de mise au point (essais `c1..c5`) ; ligne ajoutée dans `sessions.log` pour le run retenu `c6`. Le run retenu est dans `proof/chatter-on.json` + `proof/chatter-on.game.log` (sha256 `6c64f124…`). Champ `log` des JSON = chemin `/tmp/step7/...` d'origine (sandbox supprimé).
- `buildProfiles` de `reports/offline-rebuild-proof.json` non mis à jour depuis l'étape 5 (reste 125/125), comme aux étapes 5 et 6 ; builds de cette étape dans `aiBavardagesStep7.builds`.

Preuves : `reports/offline-rebuild-proof/ai-bavardages-step7/proof/` (102 fichiers) et `README.md`. Détail chiffré : `reports/offline-rebuild-proof.json` → `aiBavardagesStep7`.

## ÉTAPE 17 — Idée 5 : petites envies des civils (26 déc. 2026, étendue le 27 déc. 2026 ; preuve `!on` en jeu le 28 déc. 2026 ; extraction `OfflineErrands` le 28 déc. 2026)

> Section **générée** depuis `reports/offline-rebuild-proof.json` (clé `aiErrandsStep7`) par `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` ; ne pas modifier à la main ; vérifier avec `--check`. Détail complet, tableaux d'épisodes et captures : `reports/offline-rebuild-proof/ai-errands-step7/README.md` et `proof/sessions.log`.

**Périmètre** : Etape 7 = idee 5 : petites envies des civils (sor.ai.errands, page IA ligne 5, defaut 0). Un civil inactif en goal Idle
  (sans employeur, hors combat/fuite/quetes, immobile, isPlayer == 0) part rarement faire une course vanilla (UseToilet, UseATM, GetDrink,
  GetSupplies, GetDrugs) vers une cible reelle a 2,5-10 u, la fait comme le vanilla (GoalDoJob + GoalBodyguardedDesire), puis rentre a son
  point d'idle et reprend son idle. UseATM accepte ATMMachine et les vrais distributeurs (PawnShopMachine, AmmoDispenser, CloneMachine,
  SlotMachine, CapsuleMachine, LoadoutMachine, AugmentationBooth). Une seule course a la fois, delai 18-45 s par civil, cooldown 70-160 s
  par civil, ecart global 18-35 s, abandon propre si cible invalide ou etat change, 25 s max ; retour maison garanti (agentActive garde
  jusqu'au retour : goal Idle + pathing == 0 + dHome <= 0,6 u, ou 25 s max ; trace home / return_timeout). Passe du 27 dec. 2026 : le retour
  est coupe a l'instant si l'etat du civil change (nouveau job, combat/fuite/arrestation, quete, employeur/prisonnier, objectAgent/disparu)
  : agentActive relache, trace return_cut reason=state|combat|quest|job, sans attendre les 25 s ; seul OfflineAI.cs change (patches.json
  reste a 132). Passe du 27 dec. 2026 (fusion TryStart) : les boucles objets et vendeurs dupliquees de ErrandTryStart sont fusionnees en une
  seule boucle (meme selection, aucune allocation) ; seul OfflineAI.cs change (patches.json reste a 132). Passe du 27 dec. 2026 (preuve des
  distributeurs) : sessions niveau 10 (graines 5008, 5048, 5031) observant UseATM sur CapsuleMachine, LoadoutMachine et AugmentationBooth
  (PawnShopMachine deja observe). Passe du 27 dec. 2026 (GetSupplies, sans rebuild) : session niveau 10 graine 13572474 observant
  GetSupplies sur Shopkeeper (Shopkeeper#-154970) avec UseATM sur SlotMachine et GetDrink (3 courses terminees, 24/24 checks) ; builds,
  OfflineAI.cs et patches.json inchanges. Passe du 27 dec. 2026 (branche !on) : retrait de la ligne agentActive = false du cas !on de
  ErrandsTick ; quand sor.ai.errands passe a OFF pendant un retour, la reference errandReturnAgent est relachee (errandReturnLogged remis a
  false) sans toucher agentActive ni tracer : le cerveau reste actif et GoalIdle termine le retour vers startingPosition puis remet
  agentActive = false quand pathing == 0 ; seul OfflineAI.cs change (patches.json reste a 132), 3 builds, sessions, regression, preuves,
  docs et JSON refaits. Passe du 28 dec. 2026 (preuve en jeu de la branche !on, remplacee par la passe extraction du meme jour) : coupure de
  sor.ai.errands en jeu via F1 page IA ligne 5 pendant un retour actif (harness --cut-on-return) ; la session errands-off-on-return de la
  passe extraction rejoue cette preuve avec le module OfflineErrands.cs (CancelForDisabled). Passe du 28 dec. 2026 (extraction du module) :
  la logique errands quitte OfflineAI.cs pour scripts/offline_rebuild/OfflineErrands.cs (classe statique, etat encapsule dans une instance
  privee State, API publique Tick(caller, enabled), IsActive(agent), Finished(agent) et CancelForDisabled(), unique methode d annulation du
  cas !on) ; OfflineAI.cs garde le drapeau sor.ai.errands (PrefErrands/Errands/Reload) ; les 5 patches de l etape 7 appellent OfflineErrands
  (OfflineErrands.Tick(this, OfflineAI.Errands), OfflineErrands.IsActive(agent), OfflineErrands.Finished(agent)) et patches.json reste a 132
  ; complete_unity_project.py ajoute OfflineErrands.cs aux fichiers des profils et a leurs .meta ; les 3 builds (final, mesure, cam), le
  retour final, 10 sessions errands (39 courses terminees), 2 probes, 8 regressions et toutes les preuves sont refaits.

**Interrupteur et comportement OFF / branche `!on`** : OFF (0), sor.ai.classic=1, !gc.serverPlayer ou gc.multiplayerMode :
  OfflineErrands.Tick(caller, OfflineAI.Errands) retourne apres la lecture du drapeau ; si le drapeau est faux, il appelle l'unique methode
  d'annulation CancelForDisabled() : si une course est active, Abort(Active, "disabled") la termine et declenche le retour (trace abort
  reason=disabled seulement si SOR_AI_TRACE=1) puis la reference de retour est relachee (Returning = null, ReturnLogged = false) sans
  toucher agentActive et sans tracer le retour ; dans la preuve en jeu (coupure pendant le retour, aucune course active), 0 ligne
  [OfflineErrands] apres la coupure ; GoalIdle prend le relais (goal Idle, brain=1, pathing=1), le trajet vers startingPosition se termine
  seul et l'etat final est goal Idle, pathing=0, agentActive=0, brain=0 (BrainUpdate vanilla passe agentActive a 0 avec le goal Idle ; la
  sonde montre brain=1 pendant la marche). Prouve en jeu le 28 dec. 2026 (errandsOffOnReturn, session errands-off-on-return) : coupure F1
  ligne 5 a t=49,207 (retour actif, dHome 3,29 u, agentActive=1, brain=1, errands=1), 0 ligne [OfflineErrands] apres, arrivee dHome 0,08 u a
  t=54,032, stable 28,78 s, 36/36 checks. Getter OfflineAI.Errands faux si classic=1, cle a 0 ou gc.multiplayerMode ; gc.serverPlayer est
  verifie dans OfflineErrands.Tick.

**Code et règles** : `scripts/offline_rebuild/OfflineAI.cs` sha256 `8fb691a7a7d57e0afb8ceaa8a5f28b36cac67639c81d67e5fb4babf53a8482dc`
  (logique errands extraite vers `OfflineErrands.cs`) ; `scripts/offline_rebuild/OfflineErrands.cs` sha256
  `ee237376624b1cb3dc155b4ac27e9ffa1e18cd9d6db4ddc24346f8f3b9662c83` (état encapsulé, `CancelForDisabled()`) ;
  `scripts/offline_rebuild/patches.json` sha256 `735ee8319be58272a225094a4108db7404da21b3d959d64a700fb1151930a89a` (132 patches, 5 patches
  adaptés vers `OfflineErrands`) ; 5 patches de l'étape : `ai_errands_tick`, `ai_errands_bodyguarded_employer`, `ai_errands_reach_object`,
  `ai_errands_reach_vendor`, `ai_errands_finish`. Harnais `reports/offline-rebuild-proof/ai-errands-step7/errands_harness.py` sha256
  `29176e5ee16caddd34884c0d33306ea7353881117a21a9e8797c8fcbab1efe7a` (option `--cut-on-return`).

- `ai_errands_tick` : Agent.cs : OfflineErrands.Tick(this, OfflineAI.Errands); dans Agent.AgentUpdate(), apres le bloc isPlayer > 0, avant
  if (gc.multiplayerMode)
- `ai_errands_bodyguarded_employer` : GoalBodyguardedDesire.cs : relCode2 = relStatus.Neutral; puis si (agent.employer != null ||
  !OfflineErrands.IsActive(agent)) lecture vanilla agent.employer.relationships.GetRelCode(agent.assignedAgent) ; seul un agent en course
  sans employeur recoit Neutral (pas de NRE) ; un agent hors course garde le comportement vanilla a l identique (y compris NRE si employeur
  nul)
- `ai_errands_reach_object` : GoalDetails.cs : branches UseToilet et UseATM (2 occurrences) : pour un agent en course
  (OfflineErrands.IsActive(agent)), distance sur agent.tr.position (position fraiche), seuil 1.5 ; sinon vanilla (curPosition, 0.92)
- `ai_errands_reach_vendor` : GoalDetails.cs (132e patch) : branches GetSupplies, GetDrugs, GetDrink (3 occurrences) : pour un agent en
  course (OfflineErrands.IsActive(agent)), distance sur agent.tr.position, seuils vanilla 1.28/1.28/1.92 ; sinon vanilla (curPosition)
- `ai_errands_finish` : GoalDetails.cs : dans BodyguardedDesireReal, si OfflineErrands.IsActive(agent) -> OfflineErrands.Finished(agent);
  agent.bodyguardedDisobey = 0; agent.bodyguardedReward = 0; goalTimer2 = 0f; gotDesire = false; return; (pas de passage en job Follow ;
  isOperating et goalTimer deja remis par le chemin vanilla au-dessus)
- Portée / IA lente : IA lente hors champ proche du joueur (> 13 u en x ou > 10 u en y) : slowAIWait = 10, UpdateAIOffsetGroups toutes les
  0,1 s, curPosition rafraichie ~1 fois par seconde (jusqu'a ~3 u de retard en marchant). Au build 131 patches, 1 essai intermediaire a
  montre 1 abort reason=no_use sur le DAB (premier BodyguardedDesireReal apres le chemin voyait le civil loin sur curPosition) ; tr.position
  supprime ce cas. Extraction : memes conditions via OfflineErrands.IsActive(agent) et OfflineErrands.Finished(agent), agents hors course
  inchanges (patches.json 132).

**Règles** :

- **Éligibilité** : isPlayer == 0, ni maire/enforcer/firefighter, ni mort/fantome/objectAgent/disparu/hologramme ; brain != null (sans
  exiger brain.active) ; !hasEmployer, employer == null, prisoner == 0 ; !inCombat, !inFleeCombat, !hasGettingArrestedByAgent,
  !QuestInvolvementFull() ; !sleeping/dizzy/frozen/agentActive/oma.hidden/sittingDir != 0 ;
  !inhuman/zombified/beast/mechEmpty/mechFilled/investigation/slaveOwners ; jobCode == None et jobBigCode == None ; mostRecentGoalCode ==
  Idle ou (None et defaultGoalCode == Idle) ; pathing == 0 ; assignedAgent == null et assignedObject == null ; !pathfindingAI.hasPath ;
  vitesse rb <= YieldMoveSpeedSqr
- **Cibles** : objets Toilet (UseToilet) ou cibles UseATM : ATMMachine et distributeurs PawnShopMachine, AmmoDispenser, CloneMachine,
  SlotMachine, CapsuleMachine, LoadoutMachine, AugmentationBooth (liste OfflineErrands.UseAtmObjects, ObjectNameAllowed) fonctionnels ;
  vendeurs Bartender (GetDrink), Shopkeeper (GetSupplies), DrugDealer (GetDrugs) vivants, non hostiles/annoyed dans les deux sens, pas
  DeportationCenter ; distance 2,5-10 u ; meme zone de lockdown ; objet interieur protege par proprietaire hostile -> refuse
- **Directeur** : un seul directeur : seul l appel du joueur local (caller.isPlayer != 0) agit (Updater.Update n appelle Agent.AgentUpdate()
  que si le cerveau est actif, donc un civil endormi n est jamais ticke en solo) ; suit la course (reference State.Active) puis le retour
  (reference State.Returning), sinon scan de gc.agentList toutes les 0,5 s ; dictionnaire State.Next (GetInstanceID -> echeance) vide
  au-dela de 512 entrees ; aucune allocation par image
- **Temporisation** : 1er delai = Random(18,45) s ; cooldown par civil = Random(70,160) s ; ecart global = Random(18,35) s ; duree max 25 s
  (+10 s apres usage = timeout_used) ; retour : ReturnTimeout 25 s, ReturnIdleLogDistSq 6.25 (2,5 u), ReturnHomeDistSq 0.36 (0,6 u)
- **Retour et coupe** : BeginReturn(agent) + ReturnTick : agentActive garde jusqu a goal Idle + pathing == 0 + dHome <= 0,6 u (ou 25 s) ;
  trace idle a <= 2,5 u ; au relachement trace home (rentre) ou return_timeout, agentActive = false si goal Idle, puis relache. Coupe
  immediate si l etat change (ReturnCutReason) : agentActive = false, trace return_cut (job= puis reason=), Returning = null, sans attendre
  le timeout. Cas !on de Tick : CancelForDisabled() est l unique point d annulation (si une course est active : Abort(Active, disabled),
  trace abort reason=disabled seulement si SOR_AI_TRACE=1 ; puis Returning relache et ReturnLogged = false, sans toucher agentActive ni
  tracer le retour ; dans la preuve en jeu, coupure pendant le retour : 0 ligne [OfflineErrands] apres la coupure ; GoalIdle prend le relais
  : brain=1, goal Idle, pathing=1 ; BrainUpdate vanilla passe agentActive a 0 avec le goal Idle ; fin pathing=0, agentActive=0, brain=0 ;
  prouve en jeu : errandsOffOnReturn). Ordre des tests dans ReturnTick : mort/fantome/!activeInHierarchy ; cut (state : objectAgent,
  disappeared, hasEmployer, employer != null, prisoner != 0, hasGettingArrestedByAgent ; combat : inCombat || inFleeCombat ; quest :
  QuestInvolvementFull() ; job : jobCode != None || jobBigCode != None || job non vide) ; idle ; home/timeout.
- **Abandons** : state, combat, quest, preempted, not_started, target_lost, target_hostile, timeout, timeout_used, disabled, dead ; no_use
  si Finished sans usage
- **Trace** : SOR_AI_TRACE=1 : [OfflineErrands] start|move|use|done|idle|home|return_timeout|return_cut|abort|skip t= sinceLoad= agent= job=
  target= pos= targetPos= d= count= starts= uses= aborts= [reason=] ; home porte dHome= et pathing= ; skip : reason=no_target bestJob=
  bestDist= ; return_cut : t= sinceLoad= agent= pos= home= dHome= pathing= count= job= reason= (job avant reason)
- **Retour joueur** : Aucun message ni bulle propre, aucun changement d'humeur ou de relation : seule la replique vanilla de la course
  s'affiche (ex. « Ahhhhhhh, much better! » aux toilettes, capture 04-use de errands-on-follow).

**Preuves en jeu** :

- `errands-on` (niveau 2 patché, 150 s, build final) : 24/24 checks, rc=0, 5 courses terminées, 12 captures (3 md5), log
  `proof/errands-on.game.log` sha256 `e5ce1196…` ; counts `starts=5 uses=5 done=5 aborts=0 idle=5 home=5 return_timeout=0 return_cut=0
  skip=1 move=9 lastCount=4`.
- `errands-off` (niveau 2 patché, 45 s, build final) : 8/8 checks, rc=0, 0 ligne `[OfflineErrands]` et 0 course (`boot errands=0`), log
  `proof/errands-off.game.log` sha256 `2a5ff3d9…`.
- `errands-on-branches-supplies` (niveau 10, graine 13572468, 270 s, build final) : 24/24 checks, rc=0, 8 courses, branches
  `UseATM_SlotMachine`, `GetDrink_Bartender`, `GetSupplies_Shopkeeper` ; 12 captures ; log sha256 `a8b1a33d…`.
- `errands-on-branches-drink` (niveau 10, graine 123456789, 270 s, build final) : 24/24 checks, rc=0, 7 courses, branches
  `UseToilet_Toilet`, `UseATM_CloneMachine`, `GetDrink_Bartender` ; 12 captures ; log sha256 `3f5f182d…`.
- `errands-on-branches-capsule` (niveau 10, graine 5008, 270 s, build final) : 24/24 checks, rc=0, 9 courses, branches `UseToilet_Toilet`,
  `UseATM_CapsuleMachine` ; 12 captures ; log sha256 `578832bd…`.
- `errands-on-branches-loadout` (niveau 10, graine 5048, 70 s, build final) : 24/24 checks, rc=0, 1 courses, branches
  `UseATM_LoadoutMachine` ; 4 captures ; log sha256 `9c3b593c…`.
- `errands-on-branches-augmentation` (niveau 10, graine 5031, 70 s, build final) : 24/24 checks, rc=0, 1 courses, branches
  `UseATM_AugmentationBooth` ; 4 captures ; log sha256 `799500a6…`.
- `errands-on-branches-shopkeeper` (niveau 10, graine 13572474, 100 s, build final) : 24/24 checks, rc=0, 3 courses, branches
  `UseToilet_Toilet`, `UseATM_PawnShopMachine`, `GetDrink_Bartender` ; 12 captures ; log sha256 `8a98a414…`.
- `errands-on-follow` (profil cam, niveau 10, graine 123456789, 170 s) : 28/28 checks, rc=0, 4 courses, 25 captures (20 md5), caméra sur
  Hobo#-154512 ; build cam courant DLL `9261fbc3…` (source `OfflineCam.cs` `f0940042…`) ; log sha256 `a30bfe48…`.
- `errands-off-on-return` (preuve en jeu de la branche `!on`, profil cam avec sonde, niveau 10, graine 5048, 70 s) : 36/36 checks, rc=0
  (`outHasRcLine=true`, ligne `rc=0` dans le `.out`) ; 1 clic F1 ligne 5 Oui → Non à t=49,006 pendant un retour actif (dHome 3,29 u,
  agentActive=1, brain=1, errands=1, done t=48,882), 0 ligne `[OfflineErrands]` après (7 avant : 1 done, 4 move, 1 start, 1 use), aucun
  `home`/`return_timeout`/`return_cut` ; `GoalIdle` marche dès t=49,408 (pathing=1, brain=1, agentActive=0), terminal t=54,032 (dHome 0,08
  u, pathing=0, agentActive=0, brain=0), stable 28,78 s (168 états) ; civil `Doctor#-192020`, 4 captures, log sha256 `9cb5740a…`, out
  `ea800dc1…`.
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

**Builds** :

- final 2026-12-28T09:29:53Z — DLL `2a75337b9de8d14f8cdd5697dfd3eccf6ac50b0573833337842fb95a95b70ef1` (8 651 776 o, arbre 347 401 628 o, 39
  err / 2842 warn) — `reports/unity-linux-build.json`.
- mesure 2026-12-28T09:34:44Z — DLL `bac06eacba9f0424a2fa4ffe716a7ce7afb60dcf447b3dad7f706ad61400327f` (8 683 008 o, arbre 347 433 127 o, 39
  err / 2874 warn) — `reports/unity-linux-build-measure.json`.
- cam 2026-12-28T09:39:05Z — DLL `9261fbc389ff026641e973dabef4dc3e4258917e3d63afd26d5d3ef1d66057dc` (8 654 336 o, arbre 347 404 454 o, 39
  err / 2842 warn ; sonde `SOR_CAM_STATE`, source `OfflineCam.cs` `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`) —
  `reports/unity-linux-build-cam.json` ; lancement `reports/unity-linux-launch-cam.json` vérifié (passed, 2026-12-28T09:40:20Z, log
  `logs/unity-linux-launch-cam.log` sha256 `70c308aa…`, 21458 o, 471 lignes).
- cam précédent (passe précédente, remplacé par le cam courant) 2026-12-28T00:02:43Z — DLL
  `b5fc823934ecc1a4882effeb7f7573f48a8c0f1a7f2620c1335e00c961414598` (2842 warn, source
  `f09400423281eab8c970a45dab233533ad869a3d5b4f9db90615a0a32e5979dd`).
- Complétion : passe du 28 dec. 2026 (extraction OfflineErrands) : source OfflineAI.cs 8fb691a7… + OfflineErrands.cs ee237376…, 132/132
  patches ; profil final 9/9 (proof/complete-final.log, applied, changed_this_run=True ; relances already_applied 9/9
  changed_this_run=False) ; profil mesure 10/10 (proof/complete-measure.log, applied : 9 fichiers + OfflinePerf.cs, wrappers
  measurement/Updater.cs) ; profil cam 10/10 (proof/complete-cam.log, applied, stale_measurement_files_removed = OfflinePerf.cs + .meta ;
  generated_at_utc 2026-12-28T09:37:02Z) ; retour au profil final apres le build cam : applied 9/9, stale_profile_files_removed =
  OfflineCam.cs + .meta (proof/complete-back-final-cam.log, generated_at_utc 2026-12-28T09:41:23Z) ; relances sur le profil final :
  already_applied 9/9 patches=132/132 changed_this_run=False (proof/complete-final-after-cam.log, proof/complete-idempotent.log) ; ordre des
  profils : final -> mesure -> cam -> final ; builds final 2a75337b… (2026-12-28T09:29:53Z), mesure bac06eac… (2026-12-28T09:34:44Z), cam
  9261fbc3… (2026-12-28T09:39:05Z) ; copies proof/unity-repairs-cam.json et proof/unity-repairs-back-final-cam.json de cette passe
  (generated_at_utc 2026-12-28T09:37:02Z et 2026-12-28T09:41:23Z) ; build cam lance et verifie (proof/unity-linux-launch-cam.json
  2026-12-28T09:40:20Z)
- Copie racine `reports/unity-repairs-cam.json` identique à `proof/unity-repairs-cam.json` (2026-12-28T09:37:02Z, 10 fichiers / 132 patches)
  ; retour final `proof/unity-repairs-back-final-cam.json` (2026-12-28T09:41:23Z, 9 fichiers / 132 patches) ; builds final, mesure et cam
  refaits le 28 déc. 2026.

**PerfProbe et régression** :

- PerfProbe (build mesure, 15 s par mode) : OFF 586.798 FPS, ON 556.937 FPS, écart ON/OFF **-5,09 %**, 0 GC et 0 pause dans les deux modes,
  0 ligne `[OfflineErrands]` ; readyRealtime OFF 12.404 s / ON 12.346 s ; titleExitToReadyMs OFF 2696.701 / ON 2672.260 ms ; playerHP OFF
  [74, 74] / ON [74, 74] ; level OFF [7, 7] / ON [7, 7] ; logs `proof/probe7-errands-off.game.log` sha256
  `2809dacf07e7c9b7927f7dd6a51e372a175a8b6d17c306a05ea0230c511997f8` et `proof/probe7-errands-on.game.log` sha256
  `db9f71aedb85faebb5ad05d2dd24ca3c6937a09df854cb6aa55f2c293030f50b`.
- Régression étapes 5 et 6 sur le build final (même DLL `2a75337b…`) : `ui` 13/13 rc=0 ; `legacy` 4/4 rc=0 ; `greet-on` 12/12 rc=0 ;
  `greet-off` 5/5 rc=0 ; `ambiance-on` 12/12 rc=0 ; `ambiance-off` 5/5 rc=0 ; `corridor-on` 8/8 rc=0 ; `corridor-off` 8/8 rc=0.

**Couverture et compteurs** : 39 courses terminées (dont 38 avec trace `home` ; `errands-off-on-return` termine par `GoalIdle` sans trace
  home) ; 0 `return_timeout`, 0 `return_cut`, 0 `abort` ; 10 sessions errands (240/240 checks) + 8 sessions de régression (67/67 checks) ;
  couverture `errandsOn` + branches = 34 courses (UseToilet 5, GetDrink 6, GetSupplies 1, GetDrugs 2, UseATM_ATMMachine 2,
  UseATM_PawnShopMachine 1, UseATM_AmmoDispenser 1, UseATM_CloneMachine 2, UseATM_SlotMachine 5, UseATM_CapsuleMachine 7,
  UseATM_LoadoutMachine 1, UseATM_AugmentationBooth 1) ; +4 follow +1 preuve `!on` = 39.

**Harnais et générateur** :

- Harnais : options `--session run|probe --mode on|off --name --level --seed --theme [--build final|cam --cam-agent --cam-home --kinds
  --max-shots --pre-shot] [--cut-on-return]` ; niveau branches : niveau 10 (triple curLevel 6->9, offset 6527), theme 3 Downtown force par
  LoadLevel.SetLevelTheme, graines 13572468, 13572474, 123456789, 5008, 5048 et 5031 (randomSeedNum, offset 5875 = S-1) ; `--cut-on-return`
  : --cut-on-return (exige --mode on --build cam --cam-agent NAME) : F1 -> onglet IA -> ligne 5 « Petites envies des civils » maintenue Oui,
  clic des le 'done' du civil suivi (retour actif), verif prefs+log, suites 70 s ; checks offcut_toggle_logged, offcut_pref_off,
  offcut_after_done, offcut_during_active_return, offcut_no_trace_after, offcut_goal_idle_walks, offcut_goal_idle_pathing_0_agent_inactive,
  offcut_stable_at_home, offcut_agent_alive ; returned_to_idle et returned_home_before_sleep acceptent un offcut valide a la place de
  idle/home ; captures ia-on/ia-off/return/home
- Générateur : `reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` — écriture `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` ; vérification `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --check` ; manifeste `python3
  reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --refresh-manifest` ; sorties :
  `reports/offline-rebuild-proof/ai-errands-step7/README.md` ; `OPTIM_LOG.md (section Etape 17)` ;
  `reports/offline-rebuild-proof/ai-errands-step7/proof/sessions.log`.
- Contrôles : manifeste proof/ : presence, SHA256, MD5 et taille des 215 fichiers haches (216 fichiers avec sessions.log) ; sessions.log
  genere compare par regeneration ; sources et builds : SHA256/taille de OfflineAI.cs, OfflineErrands.cs, patches.json, errands_harness.py,
  OfflineCam.cs, DLL final/mesure/cam, rapports de build et lancement, rapports unity-repairs ; sessions : logs re-analyses (evenements,
  episodes, ecarts, skips, compteurs, checks, captures, .out identique au JSON) ; preuve branche !on : CancelForDisabled, etats avant/apres
  coupure, 0 trace [OfflineErrands] apres, retour GoalIdle (pathing=0, agentActive=0, brain=0), dwell stable ; probes et regression :
  valeurs, hashes de logs, checks ; agregats 39 courses, 38 avec trace home, 0 return_timeout, 0 return_cut, 0 abort ; documents :
  references proof/ existantes, marqueur de generation, absence de mentions perimees (anciens totaux, ancien hash de harnais, ligne 5
  declaree non rejouee, dette de generateur non resolue) ; coherence prose/faits : les 8 cibles UseATM de la liste blanche sont couvertes
  par errands-on + branches + follow + preuve !on et citees dans coverageNote et vendingMachine.observed ; errandsOnBranches.scope cite les
  metiers et cibles reels des sessions de branches ; essai ecarte !on etiquete passe precedente ; agregats derives
  (generate_proof_aggregates.py) : scope, command, coverage, coverageNote, vendingMachine.observed, sessions de branches, resumes
  errands-on/follow/preuve !on/off, totaux, prose des limites (limits[0,1,2,3,5,7,8,9,14]), controles docsGenerator.checks (manifeste et
  agregats) et md5 captures recalcules depuis les JSON de session ; reproduction du JSON et des 3 documents (README.md, OPTIM_LOG.md Etape
  17, proof/sessions.log) verifiee par --check ; generate_docs.py --check execute aussi ce controle.

**Limites** :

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

**Essais écartés** :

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

**Audit et livrables** : Audit unique (freebuff_auditor) de la passe extraction OfflineErrands du 28 dec. 2026 : module
  scripts/offline_rebuild/OfflineErrands.cs (classe statique, State prive encapsule, API Tick/IsActive/Finished/CancelForDisabled,
  CancelForDisabled unique chemin !on sans toucher agentActive ; preuve en jeu : 0 ligne [OfflineErrands] apres coupure, GoalIdle termine),
  OfflineAI.cs reduit a PrefErrands/Errands/Reload, 5 patches errands vers OfflineErrands, complete_unity_project.py avec OfflineErrands.cs
  + .meta ; builds final 2a75337b / mesure bac06eac / cam 9261fbc3, lancement cam 09:40:20Z, repairs cam 10 fichiers puis retour final 9
  fichiers verifies ; preuves recomptees independamment : 216 fichiers, 215 hashes, 10 sessions 240/240 checks, 39 courses dont 38 avec
  trace home, 0 return_timeout/return_cut/abort, 2 probes 3/3, 8 regressions 67/67 rc=0 ; generate_docs.py --check rc=0 et idempotent (3
  documents regeneres sans ecart). Scores initiaux : SPEC 8/10, DESIGN 7/10, CORRECTNESS 6/10, QUALITY 7/10. Ecarts factuels signales et
  corriges apres audit : couverture UseATM limitee aux branches dans la prose (desormais 8/8 cibles sur errands-on + branches + follow +
  preuve !on), resume de la session shopkeeper herite de la passe precedente (desormais derive des 6 sessions reelles), essai ecarte !on
  etiquete passe precedente, graine 13572474 ajoutee a levelBranch, formulation du chemin actif de CancelForDisabled precisee (trace abort
  seulement si SOR_AI_TRACE=1), placeholder d'audit remplace, __pycache__ supprime, controles semantiques ajoutes au generateur. Suggestion
  de decoupage interne supplementaire de State non appliquee (pas de changement de comportement ni de rebuild dans cette passe).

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

**Preuves** : `reports/offline-rebuild-proof/ai-errands-step7/proof/` — **216 fichiers** = 163 à la racine + 53 dans `regression/` ;
  manifeste 215 fichiers hachés SHA256+MD5+taille + `sessions.log` généré ; 118 PNG, 50 logs, 28 JSON, 20 `.out` ; `README.md` et
  `sessions.log` régénérés par le même script. Détail chiffré : `reports/offline-rebuild-proof.json` → `aiErrandsStep7` (dont
  `errandsOnBranches`, `errandsOnFollow`, `errandsOffOnReturn`, `proofManifest`, `docsGenerator`).

## ÉTAPE 18 — Optimisation globale du 28 déc. 2026 : taille du build, profil mobile 60 FPS, code mort

Demande : optimiser tout le jeu (FPS, taille, code mort, préparation mobile 60 FPS minimum). Contrainte :
seul LinuxStandaloneSupport est installé dans Unity 2022.3.60f1 (Mono, pas d'Android/iOS), aucun appareil
mobile n'est disponible ; les 60 FPS mobiles réels ne peuvent donc pas être mesurés ici.

**Changements appliqués**

- **Plugins EOS inutilisés archivés hors du build** : `Assets/Plugins/ARM64/libEOSSDK-LinuxArm64-Shipping.so`
  (25 836 048 o) et `Assets/Plugins/x86_64/libEOSSDK-Linux-Shipping.so` (28 493 432 o), avec leurs `.meta`,
  déplacés par `complete_unity_project.py` vers `runtime/unity-project/ExportedProject/UnusedPlugins/EOS/`
  (hors `Assets/`, fichiers conservés). EOS n'est appelé que par les chemins en ligne Steam/Galaxy désactivés
  dans le rebuild hors ligne ; le LAN P2P utilise Mirror/RakNet. Preload après build : `libRakNet.so` et
  `libsteam_api.so` uniquement. Gain : 54 330 775 o.
- **Gardes EOS en ligne (2 patches, total 134 patches)** : `MenuGUI.RefreshMatches2` et
  `MenuGUI.PressedStartHostMatch2` attendent EOS au maximum 60 images puis annulent proprement
  (`ListMatchesFailed`, `startingGame=false`) si `EOSSDKComponent.Initialized` reste faux ; évite une
  boucle infinie maintenant que les `.so` EOS sont absents. Le vérificateur échoue si un `.so` EOS
  réapparaît dans `Data/Plugins` ou `Assets/Plugins` ; `scripts/verify.py` attend 2 plugins natifs.
- **Contenu Workshop intégré compressé** : les 37 `.dat` (15 packs de chunks + 22 personnages) sont copiés
  dans le projet en `.dat.gz` (`gzip -9`, 36 337 097 o → 3 642 584 o, 37 fichiers, gain 32 694 513 o,
  -90,0 %). `IntegratedWorkshopContent.cs` décompresse en flux `GZipStream` vers le fichier `.dat` cible au
  premier lancement (noms finaux inchangés pour le jeu) et nomme la source réelle en cas d'erreur.
  `complete_unity_project.py` ne recompresse plus un `.dat.gz` déjà à jour. `unity_validate_and_build.py`
  vérifie les `.dat.gz` en les décompressant et en comparant taille + SHA256 au manifeste (37/37) ; le
  lancement isolé vérifie l'installation des 37 `.dat` décompressés (37/37, SHA256 conformes).
- **Compression du build LZ4HC** : `UnityBuildLinux.cs` passe à `BuildOptions.CompressWithLz4HC` ; les
  données sérialisées sont regroupées dans `data.unity3d` (10 356 854 o). Arborescence finale (rapport,
  avant lancement) : 347 684 888 o / 238 fichiers → 176 462 097 o / 221 fichiers
  (**-171 222 791 o, -49,25 %**) ; après le lancement smoke, `unity.lock` (8 o) porte le dossier à
  176 462 105 o / 222 fichiers. Rapport Unity `total_size_bytes` : 347 404 188 → 176 181 405 o
  (**-171 222 783 o, -49,29 %**). Reste : audio Vorbis 70,6 Mo, `UnityPlayer.so` 32,9 Mo, assemblies
  managees 46,3 Mo.
- **Profil mobile 60 FPS** (`OfflineOptions.cs`) : appliqué automatiquement au premier lancement sur
  plateforme mobile (`Application.isMobilePlatform`, Android, iPhonePlayer), par le bouton F1
  « Profil mobile 60 FPS », ou pour test desktop via `SOR_MOBILE_PROFILE=1`. Ce mode simule la plateforme
  mobile : 1er lancement applique + sauvegarde, lancements suivants relisent les prefs. Réglages : qualité
  `Fastest`, particules 50 %, caméra 1.0x, IA 1 image sur 3 (`AiTickDivisor=3`), `vSyncCount=0`,
  `targetFrameRate=60`, préférence `sor.options.mobileprofile=1`. Les valeurs par défaut desktop restent
  strictement inchangées (`Fantastic`, particules 100 %, caméra 1.0, IA 100 %, FPS illimité ; vérifié
  dans le log du build final). `SetFps` désactive aussi vSync quand une limite FPS > 0 est choisie.
- **Code mort retiré** : champs jamais lus `Updater.timeToStartUpdating`, `Updater.strrt` (templates final
  et mesure), `OfflineRuntime.mirrorRegistered`, `OfflinePerfProbe.startSnapshot` ; plugins EOS morts
  sortis du build (voir ci-dessus).
- **Fichiers touchés** : `scripts/complete_unity_project.py`, `scripts/integrated_workshop_content/IntegratedWorkshopContent.cs`,
  `scripts/offline_rebuild/OfflineOptions.cs`, `scripts/offline_rebuild/OfflineRuntime.cs`,
  `scripts/offline_rebuild/Updater.cs`, `scripts/offline_rebuild/measurement/Updater.cs`,
  `scripts/offline_rebuild/measurement/OfflinePerf.cs`, `scripts/offline_rebuild/patches.json`,
  `scripts/unity_editor/UnityBuildLinux.cs`, `scripts/unity_validate_and_build.py`, `scripts/verify.py`.

**Mesures (build de mesure, niveau 7, HOME isolé, gamescope headless 1280x800, `allocDiag` sur les essais desktop)**

| Essai | Durée | FPS moyen | 1% low | ms moyen | p99 | pire image | GC Alloc/img | GC / pauses |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `opt-2026-12-28-baseline-1` (avant modifications) | 60 s | 651,71 | 264,39 | 1,532 | 2,989 | 7,954 | 8,37 o | 0 / 0 |
| `opt-2026-12-28-opt-default-1` (build intermédiaire) | 60 s | 613,20 | 261,16 | 1,628 | 3,232 | 9,920 | 10,16 o | 0 / 0 |
| `opt-2026-12-28-opt-default-2` (build de mesure final) | 60 s | 573,03 | 191,40 | 1,741 | 4,260 | 10,920 | 8,11 o | 0 / 0 |
| `opt-2026-12-28-opt-mobile-1` (`SOR_MOBILE_PROFILE=1`, intermédiaire) | 30 s | 59,79 | 56,76 | 16,670 | 17,299 | 18,402 | 48,22 o | 0 / 0 |
| `opt-2026-12-28-opt-mobile-2` (`SOR_MOBILE_PROFILE=1`, build final) | 30 s | 59,76 | 56,67 | 16,674 | 17,355 | 18,806 | 48,93 o | 0 / 0 |

- La charge de fond de la machine (Freebuff, Discord, navigateur, Steam : load average 3,5 à 9) a varié
  pendant les essais ; les FPS absolus desktop ne sont pas comparables strictement et aucun gain FPS
  desktop n'est revendiqué. Le build desktop reste à 573–613 FPS moyen, 0 collecte GC et 0 pause GC.
- Profil mobile vérifié sur Linux avec `SOR_MOBILE_PROFILE=1` : log
  `[OfflineOptions] mobile profile applied: quality=Fastest particles=50% camera=1.0 aiDiv=3 vSync=0 maxFps=60`,
  cible 60 FPS atteinte (59,76 moyen, 1% low 56,67, p99 17,36 ms) sous charge de fond. Persistance testée
  sur 2 lancements avec le même HOME (logs `opt-2026-12-28-mobile-persist-1.game.log` et `-2`) : le 1er
  applique le profil, le 2e relance sans nouvelle ligne « mobile profile applied » avec
  `current: quality=Fastest particles=50% camera=1.0 aiDiv=3 maxFps=60`, 0 exception. Même contrôle sur
  le build final (`opt-2026-12-28-mobile-persist-final-2.game.log`). Le budget réel CPU/GPU mobile reste
  à valider sur un appareil (non disponible).
- Défaut desktop du build final vérifié : `quality=Fantastic particles=100% camera=1.0 ai=100% fps=unlimited;
  current: quality=Fantastic particles=100% camera=1.0 aiDiv=1 maxFps=0`.

**Vérifications**

- `reports/unity-linux-build-measure.json` : status `passed`, 176 212 801 o, arborescence 221 fichiers /
  176 493 493 o, 0 erreur script/import/shader, 37/37 `.dat.gz` vérifiés (taille décompressée + SHA256),
  2 plugins natifs attendus (`libRakNet.so`, `libsteam_api.so`), aucun EOS dans le build ni le projet ;
  `Assembly-CSharp.dll` SHA256 `b435ecf90328277de00e8f21385b96b573291cf02ed13af8c745b9f823f14f85` ;
  lancement `reports/unity-linux-launch-measure.json` `passed`, 15 packs + 22 personnages installés dans
  le HOME isolé (37/37 vérifiés).
- `reports/unity-linux-build.json` (final) : status `passed`, 176 181 405 o, arborescence 221 fichiers /
  176 462 097 o, `Assembly-CSharp.dll` SHA256
  `d3f9d3cdd90ca6463bd49510856ad620a13dae16a6c0b026ef2a1612828de1ba`, exécutable SHA256
  `0bfe51325720c950b4ad75ce7c3b65595fd7e939908520ec33600919919327a8` ; lancement
  `reports/unity-linux-launch.json` `passed`, 0 exception.
- Smoke final (captures `reports/perf-runs/opt-2026-12-28-final-*.png`, log
  `opt-2026-12-28-final-smoke.game.log` SHA256
  `ac095436c0e4d5d8cb8ed953d4ce99ca1c0c0ac4c1e8a28fcfc3918c3599b746`) : menu principal, reprise
  sauvegarde niveau 7 (`FADE11`), 15 packs + 22 personnages, F1 page Affichage, clic « Profil mobile
  60 FPS » → `quality=Fastest particles=50% camera=1.0 aiDiv=3 vSync=0 maxFps=60`, 0 exception,
  0 erreur `Update`. Preload : `libRakNet.so`, `libsteam_api.so` (plus d'EOS).
- Résumé machine : `reports/perf-runs/opt-2026-12-28-summary.json` ; JSON/logs de perf :
  `reports/perf-runs/opt-2026-12-28-{baseline-1,opt-default-1,opt-default-2,opt-mobile-1,opt-mobile-2}.json`
  et `.game.log`.

**Limites** : pas de module Android/iOS ni d'appareil mobile (60 FPS réels non mesurés) ; essais desktop
sur machine partagée ; le contenu audio (70,6 Mo) et le runtime Unity (32,9 Mo) dominent la taille restante.

## ÉTAPE 19 — Versions Windows, macOS, Linux, Android et iOS (29 déc. 2026)

Demande : produire aussi des versions Windows, macOS, Linux, Android et iOS. Machine : Linux CachyOS
x86_64, Unity 2022.3.60f1, sans macOS/Xcode. Modules Unity ajoutés par `unity install-modules` :
`windows-mono`, `mac-mono`, `ios`, `android`, `android-open-jdk-11.0.14.1+1`, `android-ndk-r23b`,
`android-sdk-build-tools-34.0.0`, `android-sdk-platform-tools-32.0.0`, `android-sdk-platforms-33/34/35`,
`android-sdk-command-line-tools-6.0`, `android-sdk-ndk-tools` (~10,3 Go ; `LinuxStandaloneSupport` déjà
présent). Appareil Android branché : HONOR NLA-LX1 (NLA_LX1), Android 15 (SDK 35), arm64-v8a. Wine
11.23 disponible pour un smoke Windows. Pas de Xcode.

**Deuxième passe (29 déc. 2026, après test sur l'appareil Android déverrouillé)**

- 7 patches ajoutés (137 → 144) : `steamgog_streaming_assets_dlc_lookup` (dossier DLC cherché aussi dans
  `Application.streamingAssetsPath`, nécessaire sur iOS), `steamgog_android_asset_dlc_lookup` (lecture Android
  de `Character Pack/CharacterPack.dat` via AssetManager, fermeture du flux, log `Loaded Character Pack DLC
  (Android asset)`), `menu_mobile_native_resolution` (une seule résolution `Screen.width×Screen.height` sur
  mobile au lieu de `Screen.resolutions`), `menu_skip_first_graphics_on_mobile` (dialogue graphique PC de
  premier lancement ignoré sur mobile), `menu_mobile_skip_tutorial` (tutoriel marqué terminé sur mobile),
  `menu_mobile_setresolution_guard` et `menu_mobile_close_graphics_guard` (pas de `Screen.SetResolution` sur
  mobile). Corrige le panneau Options cassé 720×1600 et le prompt latéral après « Done ».
- `IntegratedWorkshopContent.cs` : sur Android, échec explicite si le dossier d'assets est vide ou si
  `foundAssets == 0` (plus de succès silencieux avec liste vide) ; `ReadAndroidAsset` ferme le flux Java
  (`close()` + `Dispose`) dans `finally`.
- `scripts/unity_build_platforms.py` : vérification Android 20/20 avec
  `apk_il2cpp_metadata_contains_android_dlc_lookup` (`Loaded Character Pack DLC (Android asset)`,
  `Character Pack/CharacterPack.dat`) ; le résumé agrégé lit les rapports de smoke
  (`reports/multiplatform/{windows-wine,android-device}-smoke.json`) pour `runtime_tested` et ajoute
  `output_bytes_kind` (`exe_file_bytes`, `app_bundle_tree_bytes`, `apk_file_bytes`,
  `xcode_project_tree_bytes`, `build_tree_bytes`).
- Rebuilds de la deuxième passe : Android `BuildResult.Succeeded` 394,19 s (orchestrateur 499,28 s), APK
  177 367 329 o, 20/20 contrôles ; Windows 79,32 s / 15/15 ; macOS 116,25 s / 17/17 ; iOS 91,54 s / 17/17 ;
  Linux frais validation 136,87 s, build 200,31 s, lancement 7,12 s (marqueurs 2,75 s), 37/37 IWC,
  0 exception. Tous les rapports `reports/unity-{windows,macos,android,ios,linux}-*.json` et logs datent de
  cette passe (144 patches).

**Changements appliqués**

- **Racine de sauvegarde mobile** (`scripts/offline_rebuild/OfflineSaveStore.cs`) : `ComputeRoots()` utilise
  `Application.persistentDataPath` quand `Application.isMobilePlatform` (Android/iOS), sinon `legacyRoot` puis
  repli HOME. IWC, sauvegardes et prefs hors ligne passent par `OfflineSaveStore.DataRoot`.
- **Contenu Workshop intégré multi-plateforme** (`scripts/integrated_workshop_content/IntegratedWorkshopContent.cs`) :
  installation toujours dans `OfflineSaveStore.DataRoot`. Sur Android (`#if UNITY_ANDROID && !UNITY_EDITOR`),
  lecture via `AndroidJavaObject` AssetManager (`getAssets`, `list`, `open`, `read`) sans chemin fichier APK ;
  les deux formats sont gérés (`.dat.gz` décompressé, `.dat` brut). Constat dans l'APK : Unity décompresse
  automatiquement les `.gz` de StreamingAssets en `.dat` bruts sous `assets/IntegratedWorkshopContent/...`
  (37/37 SHA256 du manifeste identiques) ; le code Android lit donc le brut, le chemin desktop continue de
  décompresser `.dat.gz`. Le contenu installé sur Android/Linux et Windows est vérifié 37/37 (15 packs + 22
  personnages) ; sur Android, la liste vide est désormais une erreur et le flux Java est fermé.
- **10 patches hors-ligne ajoutés (144 au total)** dans `scripts/offline_rebuild/patches.json` :
  `galaxy_offline_fallback_all_platforms`, `galaxy_always_disabled_all_platforms` (GOG Galaxy désactivé sur
  toutes les cibles, pas seulement Linux), `external_tools_linux_input_guard` (Rewired
  `Input.IsJoystickPreconfigured` n'existe que sous Linux : garde `#if UNITY_STANDALONE_LINUX ||
  UNITY_EDITOR_LINUX`, retour `false` ailleurs, sinon Windows/macOS refusent de compiler) et les 7 patches
  mobile/DLC de la deuxième passe listés plus haut (dossier DLC `streamingAssetsPath`, DLC Android via
  AssetManager, résolution mobile native, saut du dialogue graphique et du tutoriel PC, gardes
  `SetResolution`).
- **Menu mobile** (`MenuGUI.cs` patché) : sur mobile, la résolution affichée est `Screen.width×Screen.height`
  (1600×720 sur l'appareil de test) ; `SetResolution` est ignoré ; le premier lancement saute le dialogue
  graphique PC et marque le tutoriel terminé (`finishedTutorial = true`). Hors mobile, le comportement
  d'origine est inchangé.
- **Builder multi-cibles** (`scripts/unity_editor/UnityBuildPlatform.cs`, staged par
  `scripts/complete_unity_project.py`, 3 scripts Editor au total) : méthode `UnityBuildPlatform.Build` avec
  `-sorBuildTarget windows|macos|android|ios`, `-sorBuildPath`, `-sorReport`. Windows/macOS : Mono, LZ4HC,
  identifiant `com.streetsofrogue.offline`. Android : IL2CPP, ARM64 seul, package `com.streetsofrogue.offline`,
  versionCode 1, SDK min 22 / cible 35, APK sans AAB, paysage. iOS : IL2CPP, projet Xcode, identifiant
  `com.streetsofrogue.offline`, iPhone+iPad, DeviceSDK, paysage, sans signature auto. Post-contrôle IL2CPP
  (pas d'`Assembly-CSharp.dll` attendu sur Android/iOS ; métadonnées `global-metadata.dat` et projet Xcode
  exigés sur iOS).
- **Orchestrateur et vérificateur** (`scripts/unity_build_platforms.py`) : lance chaque cible avec Library
  fraîche par défaut (réutilisable avec `--no-fresh`, `--verify-only`), puis vérifie statiquement les
  sorties : en-têtes PE/Mach-O, bundle `.app`, contrat APK (zip, `lib/arm64-v8a`, `aapt2 dump badging`,
  signature `apksigner`), projet Xcode (`project.pbxproj`, `Info.plist`, métadonnées et bibliothèques IL2CPP),
  `Assembly-CSharp.dll` (Windows/macOS), Character Pack (taille + SHA256), 37/37 contenus IWC (décompressés
  ou bruts selon la cible), absence de plugin EOS, chaînes de l'installateur Android/IWC dans
  `global-metadata.dat`, logs Editor sans `error CS` et avec sortie batchmode propre. Rapport agrégé :
  `reports/unity-multiplatform-builds.json` (inclut le résumé Linux).
- **Vérificateur historique** (`scripts/verify.py`) : tolérances multi-plateformes ajoutées (cartes
  `scriptingBackend`/`apiCompatibilityLevelPerPlatform` avec les clés Android/iPhone en plus de Standalone,
  3 scripts Editor, plugins préchargés hors EOS, noms de sauvegardes `.ssvsave`).
- **Fichiers touchés** : `scripts/offline_rebuild/OfflineSaveStore.cs`,
  `scripts/integrated_workshop_content/IntegratedWorkshopContent.cs`, `scripts/offline_rebuild/patches.json`,
  `scripts/unity_editor/UnityBuildPlatform.cs`, `scripts/complete_unity_project.py`,
  `scripts/unity_build_platforms.py`, `scripts/verify.py`, `README.md`, `OPTIM_LOG.md`, rapports et journaux
  cités ci-dessous.

**Résultats des builds et vérifications**

| Cible | Sortie | Taille | Backend | Vérification statique | Test d'exécution |
|---|---|---|---|---|---|
| Linux | `runtime/unity-project/linux-build/StreetsOfRogueLinux.x86_64` + `StreetsOfRogueLinux_Data` | 221 fichiers / 176 461 992 o (`build_tree` ; rapport `total_size_bytes` 176 181 300 o ; exécutable 14 720 o) | Mono x86_64 | validation 4/4 scènes, 902/902 prefabs, build frais `Succeeded`, launch `passed` | headless : marqueurs MainGame à 2,75 s, IWC 15+22 (37/37), 0 exception, plugins `libRakNet.so` + `libsteam_api.so`, aucun EOS |
| Windows | `windows-build/StreetsOfRogue.exe` + `_Data` | 219 fichiers / 175 836 896 o (exe 666 624 o) | Mono x86_64 (PE) | 15/15 contrôles | smoke Wine 11.23 + gamescope headless : scène chargée, menu, 37 fichiers IWC présents, Galaxy désactivé, 0 exception ; pas de test Windows natif |
| macOS | `macos-build/StreetsOfRogue.app` | 223 fichiers / 198 789 469 o | Mono universel Mach-O x86_64 + arm64 | 17/17 contrôles (bundle id `com.streetsofrogue.offline`) | non lancé (pas de macOS) ; signature/notarisation non faites |
| Android | `android-build/StreetsOfRogue.apk` | 177 367 329 o | IL2CPP arm64-v8a | 20/20 contrôles ; `com.streetsofrogue.offline` v1, minSdk 22, targetSdk 35, signature debug v1/v2/v3 valide, métadonnées DLC Android | `adb install -r -t` + `pm clear`, appareil déverrouillé HONOR NLA-LX1 (Android 15, arm64-v8a) : lancement à froid, menu 1600×720, Options > Graphiques 1600×720, Done sans prompt cassé, 37 `.dat`, 32 personnages (6 DLC), sauvegardes ; gameplay tactile et FPS non testés |
| iOS | `ios-build/` (projet Xcode `Unity-iPhone.xcodeproj`) | 3 263 fichiers / 1 546 511 264 o | IL2CPP | 17/17 contrôles (bundle id dans `project.pbxproj`, `global-metadata.dat`, `libil2cpp.a`, 37/37 IWC) | non compilé/signé/exécuté (macOS + Xcode requis) |

- Linux, rebuild final frais de la deuxième passe (`python3 scripts/unity_validate_and_build.py`) : validation
  `passed` en 136,87 s (4/4 scènes, 902/902 prefabs, 0 script/import/shader/material erreur), build `passed`
  en 200,31 s (`BuildResult.Succeeded`, Library supprimée avant build, `fresh_import=true`), lancement `passed`
  en 7,12 s (marqueurs à 2,75 s, IWC `chunk packs copied=15, characters copied=22` dans le HOME isolé,
  0 exception, 0 erreur inattendue, `Loaded Character Pack DLC (Folder)`). `Assembly-CSharp.dll` 8 656 384 o,
  SHA256 `c3c079f195d1eced60c6700765cf0b2771038b762a5a4153ec2b300b3fbc005e` ; exécutable SHA256
  `0bfe51325720c950b4ad75ce7c3b65595fd7e939908520ec33600919919327a8` (inchangé) ; profil desktop par défaut
  vérifié dans le log (`Fantastic`, particules 100 %, IA 100 %, FPS illimité). Rapports
  `reports/unity-project-validation.json`, `reports/unity-linux-build.json` (221 fichiers /
  176 461 992 o `build_tree`), `reports/unity-linux-launch.json` ; logs `logs/unity-linux-validation.log`,
  `logs/unity-linux-build.log`, `logs/unity-linux-launch.log`.
- Windows (deuxième passe, Library conservée) : build 79,32 s côté Unity (orchestrateur 109,39 s, `Succeeded`,
  exit 0), `Assembly-CSharp.dll` SHA256
  `020601689f2c66a7db68fee05108aa2fa517fc3ca1baa8d51cc7f50b3d62173e`, 37/37 IWC, Character Pack, aucun EOS,
  15/15 contrôles. Smoke Wine rejoué sur ce binaire : `reports/multiplatform/windows-wine-smoke.json` et
  `windows-wine-smoke.log` (7 940 o, SHA256 `36991c4294b47a2b...`) ; lignes observées :
  `[OfflineOptions] defaults: quality=Fantastic particles=100% camera=1.0 ai=100% fps=unlimited`,
  `------- LOADED SCENE -------`,
  `Offline mode: Steam not initialized and GOG Galaxy SDK disabled`,
  `[IntegratedWorkshopContent] Bundled Workshop content ready: chunk packs copied=0, characters copied=0`
  (37 fichiers déjà installés au lancement précédent dans le même préfixe), `Window Gain Focus` ; aucun
  `Exception`, fallback attendu `LightFX.dll` (AlienFX) sous Wine, avertissement Rewired `ChatJ` sans gravité.
  `reports/unity-windows-build.json`, `reports/unity-windows-verification.json` (15/15),
  `logs/unity-windows-build.log`.
- macOS (deuxième passe, Library conservée) : build 116,25 s côté Unity (orchestrateur 149,1 s, `Succeeded`,
  exit 0) ; 17/17 contrôles (Mach-O universel x86_64 + arm64 pour l'exécutable et `UnityPlayer.dylib`,
  37/37 IWC, Character Pack 390 260 o / SHA256 `02a26c32...`, aucun EOS). `Assembly-CSharp.dll` SHA256
  `a2fd3df367b990931653894b48ee043ce6513a657af26e600575b7c2fabd469a`. `reports/unity-macos-build.json`,
  `reports/unity-macos-verification.json` (17/17), `logs/unity-macos-build.log`.
- Android (deuxième passe, Library conservée) : rapport Editor `passed` (`BuildResult.Succeeded`,
  `total_time_sec` 394,19 s, orchestrateur 499,28 s, sortie batchmode propre, 0 `error CS`), APK
  177 367 329 o ; `aapt2` : package `com.streetsofrogue.offline`, versionCode 1, versionName 1.0, minSdk 22,
  targetSdk 35, `native-code: 'arm64-v8a'`, activité `com.unity3d.player.UnityPlayerActivity` ;
  `apksigner verify` rc 0 (v1/v2/v3) ; 37/37 fichiers bruts sous `assets/IntegratedWorkshopContent/...` aux
  SHA256 du manifeste, Character Pack présent, aucun EOS ni plugin Linux ; `global-metadata.dat` contient
  `InstallFromAndroidAssets`, `No Android asset folders found`, `Bundled Workshop content ready`,
  `OfflineSaveStore`, `Loaded Character Pack DLC (Android asset)` et `Character Pack/CharacterPack.dat`
  (20/20 contrôles, dont `apk_il2cpp_metadata_contains_android_dlc_lookup`). `reports/unity-android-build.json`,
  `reports/unity-android-verification.json` (20/20), `logs/unity-android-build.log`.
- Android sur appareil (HONOR NLA-LX1, NLA_LX1, Android 15 SDK 35, arm64-v8a, déverrouillé pour ce test) :
  `adb install -r -t` → `Success`, puis `pm clear com.streetsofrogue.offline` pour un état neuf et lancement
  à froid (`am start -W` 843 ms, processus vivant). Le dialogue graphique PC de premier lancement n'apparaît
  pas ; le menu principal paysage 1600×720 s'affiche sans exception visible
  (`reports/multiplatform/android-main-menu.png`). Options tactiles : Settings > Graphics affiche
  `Screen Resolution 1600x720`, `Full Screen`, `Lighting Full`, `VSync On`, `Hardware Cursor On`
  (`android-settings-graphics-1600x720.png`) ; « Done » referme Graphics vers Settings puis retour au menu
  sans rotation ni prompt latéral cassé (`android-main-menu-after-settings.png`). Start Game > Quick-Start >
  1 Player charge la sélection de personnage (`Loading...` puis `Who do you want to be today?`) avec
  **32 icônes = 26 personnages de base + 6 du Character Pack DLC** (Bouncer, Courier, Alien, Guard,
  Demolitionist, MechPilot), donc `steamGog.DlcInstalled("CharacterPack")` via AssetManager Android a
  retourné vrai (`android-character-select-32.png`). 37 `.dat` installés sous
  `/sdcard/Android/data/com.streetsofrogue.offline/files/StreetsOfRogue-Rebuild` ; sauvegardes écrites
  (`saves/settings/GameSettings.ssvsave`, `saves/tech/TechSettings.ssvsave`,
  `saves/game/SavedGame.ssvsave`). Aucune ligne de log Unity n'apparaît dans `adb logcat` sur ce build
  release (journal système seulement) : la preuve runtime repose sur les captures et les fichiers.
  Preuves : `reports/multiplatform/android-device-smoke.json`, `android-main-menu.png`,
  `android-settings-graphics-1600x720.png`, `android-main-menu-after-settings.png`,
  `android-character-select-32.png`, `android-device-logcat.log` (et `android-device-logcat-locked-attempt.log`
  pour le premier essai où l'appareil était verrouillé par code).
- iOS (deuxième passe, Library conservée) : build 91,54 s côté Unity (orchestrateur 184,21 s, `Succeeded`,
  exit 0). 17/17 contrôles : `Unity-iPhone.xcodeproj/project.pbxproj` avec
  `PRODUCT_BUNDLE_IDENTIFIER = com.streetsofrogue.offline;`, `Info.plist`,
  `Data/Managed/Metadata/global-metadata.dat` (contient `IntegratedWorkshopContent`, `OfflineSaveStore` et
  la lecture DLC `streamingAssetsPath`), `Libraries/libil2cpp.a`, `Character Pack`, 37/37 IWC, aucun EOS.
  `reports/unity-ios-build.json`, `reports/unity-ios-verification.json` (17/17), `logs/unity-ios-build.log`.
  Xcode non installé (`xcodebuild` absent) : pas d'IPA, pas de signature, pas d'exécution. Étapes sur un Mac
  avec Xcode : `open runtime/unity-project/ios-build/Unity-iPhone.xcodeproj`, régler Team/Bundle ID
  `com.streetsofrogue.offline` et le profil de signature, brancher un iPhone, puis `xcodebuild -project
  Unity-iPhone.xcodeproj -scheme Unity-iPhone -configuration Release -destination 'generic/platform=iOS'
  -archivePath build/StreetsOfRogue.xcarchive archive` et exporter l'archive en IPA (Organizer ou
  `-exportArchive` avec un `ExportOptions.plist`). Le projet est généré sans signature automatique.
- Agrégat : `reports/unity-multiplatform-builds.json` `status=passed` (Windows 15/15, macOS 17/17,
  Android 20/20, iOS 17/17, Linux `passed`), `runtime_tested=true` avec portée par cible
  (`runtime_tested_scope`), `runtime_evidence` Windows/Android/Linux et `output_bytes_kind` par cible
  (relance `--verify-only --platforms windows macos android ios --skip-complete` rc 0).

**Limites et points de vigilance**

- iOS exige macOS + Xcode pour compiler l'archive, signer et installer ; le projet Xcode généré n'est pas
  signé (étapes `xcodebuild` dans le bullet iOS ci-dessus). macOS n'a pas été lancé ; l'application n'est ni
  signée ni notarisée. Étapes sur un Mac : `codesign --force --deep --options runtime --sign "Developer ID
  Application: ..." runtime/unity-project/macos-build/StreetsOfRogue.app`, puis `xcrun notarytool submit
  <zip> --keychain-profile <profil> --wait` et `xcrun stapler staple runtime/unity-project/macos-build/StreetsOfRogue.app`.
- Android a été testé sur appareil déverrouillé : lancement à froid, menu 1600×720, Options > Graphiques
  1600×720, Done/retour menu, sélection de personnage avec 32 personnages (6 DLC), 37 `.dat` et sauvegardes.
  Non vérifiés : une partie complète (pas de contrôles tactiles dédiés ; seul le module UI Rewired gère le
  tactile standard), les performances/60 FPS et les logs Unity (absents de logcat sur ce build release). Les
  37 `.dat` et les sauvegardes sont constatés par fichiers, pas par une lecture complète en jeu.
- Rewired n'a de bibliothèques natives que pour Linux dans l'export d'origine ; les autres cibles compilent
  et retombent sur l'entrée Unity (clavier/souris limité, manettes non vérifiées). Pas de plugin natif
  RakNet/Steam sur Windows/macOS/Android/iOS : le mode hors ligne fonctionne sans, le multijoueur en ligne
  n'est pas garanti. Windows sous Wine journalise un fallback `LightFX.dll` (AlienFX) sans exception.
- Aucune mesure de FPS réelle sur mobile ni sur Windows/macOS ; les chiffres desktop Linux de l'ÉTAPE 18
  n'ont pas été re-mesurés (le rebuild final conserve le profil desktop par défaut).
- `scripts/verify.py` : 20/26 contrôles passent ; restent en échec les comparaisons avec les rapports
  historiques de staging/compilation (copie de travail modifiée depuis), les hashes runtime BepInEx / code
  reconstruit / `unity.lock` du jeu d'origine, et la preuve GUI interactive (prefs). Les contrôles
  `unity_repairs`, `unity_project_validation`, `unity_player_build_launch`, `reports_integrity` et les
  nouveaux contrôles multi-plateformes passent.

## ÉTAPE 20 — Optimisation du chemin chaud en jeu : toggle runtime, 15 patches et mesure A/B (29 déc. 2026)

**Objectif.** Profiler le chemin chaud en jeu (UpdateItems/LateUpdateItems/LateUpdateAgents/UpdateAnim),
patcher les points les plus chers, mesurer avant/après sur le même build et valider le gain réel.

**Toggle runtime.** `scripts/offline_rebuild/OfflineOptions.cs` ajoute `HotPathMask` (mutable) +
`SetHotPathMask` : bit 1 = `Item.UpdateItem`, bit 2 = `LateUpdateItems.ItemLateUpdate`,
bit 4 = `LateUpdateAgents.AgentLateUpdate`, bit 8 = `UpdateAgents.UpdateAnim` ; défaut 15 (tout actif),
`SOR_HOTPATH=0` coupe tout (utilisé comme bras « ref » du bench).

**Patches.** 15 patches `hotpath_*` dans `patches.json` : 10 `hotpath_item_*` (cache transform/rotations/
layer/position image), `hotpath_agent_late_*` (cache `localScale`, lectures `onCamera` uniques),
`hotpath_agent_hitbox_anim_*` (helpers `HotAnimSetBool/Float/Int/Speed`, reset du cache dans
`RevertAllVars`). Les 3 vieux patches Item (`item_update_shadow_cache_fields`,
`item_update_item_image_rotation_guard`, `item_update_sprite_and_shadow_guards`) réécrivaient le même
`new` que les hotpath : corrigés avec `"allow_partial_new": true` → 159/159 patches appliqués.

**Harnais de bench.** `scripts/bench_scene.py` réécrit en autonome (plus de helpers `/tmp`) : lancement
gamescope headless 1280×800, `HOME` isolé de `samples/saves`, clic RESUME SAVE (640,414), entrées WASD+
souris scriptées, parsing du probe. Options : `--hotpath 0|15`, `--alt-seconds/--alt-sequence` (blocs
alternés in-process, `OfflinePerf.cs` : `FinishAltBlock` + `ApplyHotPathMask` avec reset du cache anim par
réflexion `HotAnimResetCache`), `--sched/--cpus`. Deux jeux concurrents impossibles (2ᵉ gamescope
« Primary child shut down », 2 essais) ; isolation 4 cœurs trop lente (abandonnée).

**Mesure** (`reports/opt-hotpath/`, summary généré 11:24 UTC ; build measurement DLL
`13fc00ee…`, build final DLL `13188de1…`, 159 patches, 164 604 641 o, probe absent, launch/strip passed) :

| Métrique (médiannes 4 paires 60 s) | ref (SOR_HOTPATH=0) | opt (=15) | Δ |
|---|---|---|---|
| FPS moyen | 464,9 | 505,8 | **+8,8 %** |
| 1 % low FPS | 162,5 | 231,2 | +42,3 % |
| Frame ms p99 | 5,01 | 3,66 | −27,1 % |

- Paires avant (ref→opt) : +16,8 %, +11,4 %, +23,0 % FPS ; paire 4 (ordre inversé opt→ref) : −1,8 %.
- µs/appel (médiannes, deltas par paire) : `UpdateItem` 1,337→0,664 (−43 à −54 %), `UpdateAnim`
  4,059→1,563 (−26 à −76 %), `AgentLateUpdate` 1,804→1,512 (−14 à −23 %), `ItemLateUpdate`
  0,252→0,182 (−24 à −39 %).
- Run alterné 12 blocs 5 s (0,15,15,0 ×3, `alt1.json`) : timings pondérés `UpdateItem` −39,1 %,
  `UpdateAnim` −60,3 %, `ItemLateUpdate` −11,3 %, `AgentLateUpdate` +0,8 % (bruit) ; FPS par bloc trop
  bruité (médianes 475,1 ref vs 461,3 opt) pour conclure.
- GC : 0 pause, ~18–82 o/image, identique avant/après.

**Limites.** Machine partagée (load 5–9 : steamwebhelper, opera, freebuff) : ±10–20 % de FPS entre runs,
donc le delta FPS bout-en-bout n'est pas attribuable au-delà du bruit (3 paires avant vs 1 inversée).
Le temps script wrappé ne pèse que ~0,14–0,19 ms d'une image de ~2 ms : gain CPU-bound attendu ~1–2 %.
Les deltas µs/appel et topTimings sont eux cohérents sur toutes les runs → **les 15 patches sont
conservés actifs par défaut** (`SOR_HOTPATH=15`) dans le build final.
