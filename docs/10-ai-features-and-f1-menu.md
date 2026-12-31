# AI Features and the F1 In-Game Menu

The offline build adds an in-game menu and a set of optional NPC behaviours, all implemented as
offline patches and proved in `reports/offline-rebuild-proof.json` (steps `aiOptionsStep1` …
`aiErrandsStep7`). Everything is off by default: the game ships with classic AI
(`sor.ai.classic = 1`) until you turn a feature on.

![F1 menu — Display page](../reports/perf-runs/opt-2026-12-28-final-options-display.png)

## The F1 menu (3 pages)

- **Display** — untouched vanilla display settings, plus the mobile 60 FPS profile
  (see [`08-multiplatform-ports.md`](08-multiplatform-ports.md)) and, since 31 Dec. 2026, the
  **Lighting** row (Full default / Med / None; pref `sor.options.lighting`; applied at the next
  level; measured +15 % FPS with Med and +94 % with None, see
  [`06-hotpath-optimization.md`](06-hotpath-optimization.md), STEP 34).
- **AI** — one toggle per optional behaviour (keys `sor.ai.*`), plus a "classic AI" switch.
- **Ambiance** — the ambient-line settings.

Settings apply live (no restart), and the feature texts live in an external `repliques.txt`
file (2,131 English lines in 76 categories, all 76 categories translated into the 7 other game
languages: 2,234 lines per language, including 103 extra PEGI-18 insult lines per language)
so they can be edited without recompiling.

The menu uses a HUD-like skin since 30 Dec. 2026: the game pixel font (`gc.munroFont`), a dark panel
with a pale border, white/grey text and the health-bar yellow for the active tab and enabled toggles
(screenshots: `reports/opt-ui/f1-*-hud.png`).

## Optional NPC behaviours

| Toggle | Behaviour | Key facts |
|---|---|---|
| `sor.ai.curiosite` | Cautious curiosity | On a noise, the NPC stops at 6 u, looks at the source, and only moves closer with line of sight or at ≤ 2.5 u; otherwise a short alert, then back to its goal |
| `sor.ai.temoignage` | Gang alert on witness | A crime no longer turns the whole gang hostile; direct witnesses become hostile and alert nearby allies (sight 9 u / hearing 6 u) via `SetRel Hateful` + `SetRelHate 5` + `TattleOnAgent`, with no chain propagation (2 s cooldown per witness) |
| `sor.ai.laisserpasser` | Let others pass | A moving NPC stops 0.8–1.1 u in front of the player instead of walking through them; v4 fixed the v3 detection bug and dropped the deadly-push patch |
| `sor.ai.salutations` | Greetings | Speech bubble driven by the social link between agents |
| `sor.ai.ambiance` | Ambient lines | Contextual one-liners: recent noise -> alert (danger nearby or speaker hostile/annoyed) -> `metier_*` -> indoors/outdoors -> busy (>= 4 neighbours within 7 u) / calm (<= 1) / outdoor; never in combat, one bubble per NPC, 4 s minimum global gap |
| `sor.ai.chatter` | Neighbour chatter | Two idle non-player NPCs within 3 u exchange an opening line and a reply (+1.2 s); first exchange ≥ 8 s after load, 8–18 s delay per pair |
| `sor.ai.errands` | Civilian small wants | An idle civilian rarely leaves to do a vanilla errand (`UseToilet`, `UseATM`, `GetDrink`, `GetSupplies`, `GetDrugs`) at a real target 2.5–10 u away, exactly like vanilla |

All bubbles use the vanilla 3-second `Agent.Say` display, so nothing new is drawn on screen.

![F1 menu — mobile profile](../reports/perf-runs/opt-2026-12-28-final-options-mobile.png)

## How it is built and proved

- The behaviours are offline source patches (the `offline` patch set in
  `scripts/offline_rebuild/patches.json`) plus the `OfflineAI` component, split into partial-class
  modules (`OfflineAI.cs` core/settings/texts, `OfflineAITemoignage.cs`, `OfflineAILaisserPasser.cs`,
  `OfflineAISalutations.cs`, `OfflineAIChatter.cs`); the F1 menu lives in `OfflineOptions.cs`,
  which shares one feature-row table between the IA and Ambiance pages and one per-NPC state
  record for all ambiance timers. See [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) for
  the patch system.
- Each step has a runtime proof in `reports/offline-rebuild-proof.json` with its date, scope and
  decision record — for example `aiCuriositeStep2` (2026-12-20) and `aiTemoignageStep4`
  (2026-12-23). The BepInEx harness used for these observations is described in
  [`05-runtime-validation.md`](05-runtime-validation.md).

## Settings tab instead of F1 (30 Dec. 2026)

The F1 key no longer opens the menu and the "Options [F1]" hint is gone. The same 3-page overlay now
opens from a new row **Offline options** in the game's Settings screen (title screen: Settings,
between Languages and Done). `OfflineOptions.EnsureSettingsTab` clones the `LanguagesButton` row at
runtime (`OfflineButton`, same `MenuButtonHelper`, its own `onClick`), forces the label from
`OfflineLang.T("settings_tab")` each frame (the game's `SetupText3` would put `E_OfflineButton`),
moves Done one 80 px row down, hides the Settings children except `SettingsBackground` while the
overlay is open, and gives the overlay a **Back** button (`OfflineLang.T("back")`) instead of
Close. The Settings object stays active: Escape/Done go through the game's own `CloseSettings` and
`Update` sees `settings.activeSelf == false` to close the overlay too (`settings tab closed by
game`). Three MenuGUI patches (`offline_settings_tab_down/up/select`, 167/167 patches) add the row
to keyboard/gamepad navigation (`SelectDown`, `SelectUp`, `SelectButton` →
`OfflineOptions.PressedSettingsTab()`). Prefs and switch code are unchanged. Evidence: title screen
sessions in `reports/offline-rebuild-proof/ai-settings-tab/` (proof JSON `aiSettingsTab`): row
visible, overlay opens, classic AI switch writes `sor.ai.classic=0` then `1`, Back returns to the
list with the row selected, F1 does nothing, Escape closes overlay and Settings, 0 exception.
Limits: the in-game pause Settings screen and keyboard focus movement were not run in the harness.

## Languages (30 Dec. 2026)

The game translates its own text into the 8 `gameLanguage` values (`english`, `french`, `german`,
`spanish`, `brazilian`, `russian`, `schinese`, `koreana`). The offline additions now follow the
same language: `OfflineLang.cs` holds the 52 offline menu strings for all 8 languages and picks the
menu font (Munro, Munro expanded for accented Latin, Russian font, dynamic OS CJK font);
`OfflineOptions.cs` takes every label, hint, tab, button and status line from `OfflineLang.T`.
`repliques.txt` uses `categorie[@langue]|texte`: a plain line is the English default and fallback,
`suffix @langue` adds a language; the default English pools hold 2,131 lines in 76 categories (greetings, noise/alert, indoor/outdoor, 6 level themes, floors 1..15, 40 jobs, 82 chatter pairs). Lines are drawn from shuffle bags so a pool runs out before it repeats. Neutral strangers say at most one short "hi" once; Slavemaster uses only contempt lines; rich/authority NPCs toward a poor player on floors 3..5 use snob/police lines; ambient/salutation/chatter delays are longer (15 s global gap, 40-90 s ambient delay, 35-80 s chatter delay). All 76 categories (greetings, ambiance, jobs, floors, chatter pairs) now exist in french, german, spanish, brazilian, russian, schinese and koreana (2,131 translated lines per language), plus 103 extra hand-written PEGI 18 insult lines per language in the six insult-bearing categories (`salutation_hostile`, `salutation_snob_vers_pauvre`, `salutation_flic_vers_pauvre`, `salutation_pauvre_vers_riche`, `salutation_slavemaster`, `ambiance_alerte`): 2,234 lines per language, with English as the fallback for any missing line.
`OfflineAI.GetLines` picks the current language and logs
`[OfflineAI] langue active=<lang> lignes=40`. Evidence: in-game sessions in the 8 languages
(menu pages, speech bubble, zero exceptions, .ssvsave intact) in
`reports/offline-rebuild-proof/ai-i18n/` and proof JSON `aiLocalization`. Limits: Chinese/Korean
IMGUI labels need an OS CJK font; the offline LAN overlay (`OfflineRuntime.cs`) is not translated.

## Known gaps

Open observations, tracked as tasks: the "noise in view" curiosity proof still needs a real
window (the level-10 scene had a solid steel wall), the Friendly/Loyal greeting branches need
cloned aligned NPCs, and the gang-member out-of-sight case is not yet proved. Ambiance categories
(30 Dec. 2026): `ambiance_ville` and `ambiance_calme` are now reachable and observed in game
(see `reports/offline-rebuild-proof/ai-ambiance-categories/`), `ambiance_alerte` has a code path
but was not emitted yet (danger was only seen inside the 12 s noise window), and `metier_cop`,
`metier_slumdweller`, `lieu_interieur` are still not observed. The `OfflineAI` split into modules and the duplicated
menu labels / ambiance dictionaries are done (30 Dec. 2026).

## References

- [`02-offline-rebuild-pipeline.md`](02-offline-rebuild-pipeline.md) — the patch system that installs these features.
- [`05-runtime-validation.md`](05-runtime-validation.md) — the observation harness.
- [`08-multiplatform-ports.md`](08-multiplatform-ports.md) — the mobile profile behind the F1 Display page.
- [`../reports/offline-rebuild-proof.json`](../reports/offline-rebuild-proof.json) — per-step proofs and decisions.
- [`../OPTIM_LOG.md`](../OPTIM_LOG.md) — the journal entries for the AI steps.
