# FPS lighting-mode proof (STEP 34, 31 Dec. 2026)

Final build (172 patches, DLL `f5cb0c19…`, 164,684,549 B), headless gamescope 1280x800,
isolated HOME seeded from `samples/saves`. Harness: `lighting_harness.py` (reuses the
`ai_curio_harness.py` helpers). Run:

```
python3 reports/offline-rebuild-proof/lighting-fps/lighting_harness.py
```

Result: `proof/summary.json` (`ok=true`, exit 0), 0 exception in every session.

| Session | What it proves | Evidence |
|---|---|---|
| `env-med` | `SOR_LIGHTING=Med` replaces the game lighting mode at startup and at RESUME SAVE; level 7 loads | `env-med.json`, `env-med.game.log` (`lighting override: Full -> Med (SOR_LIGHTING)` twice), `env-med-in-game.png` |
| `pref-none` | Pref `sor.options.lighting=None` (the key the F1 row writes, base64 in the prefs XML) applies `Full -> None (F1 setting)`; level 7 loads | `pref-none.json`, `pref-none.game.log`, `pref-none-in-game.png` |
| `ui` | Title Settings → Offline options → Display page: lighting row starts at `Full (default)`, clicks `>` `>` `<` `<` give `Med`, `None`, `Med`, `Full (default)`; prefs `Med`, `None`, `Med`, key removed; logs `lighting=… (applied at next level)` | `ui.json`, `ui.game.log`, `ui-01-title.png`, `ui-02-settings.png`, `ui-03-display.png`, `ui-04-after-right1/right2/left1/left2.png` |

Measurement behind the numbers (`reports/perf-runs/lighting-summary.json`): Full 544.2 FPS,
Med 625.7 FPS (+15.0 %), None 1,057.4 FPS (+94.3 %).

Limits: settings apply at the next level start (the current level keeps its spawned lights until
then); the game's own Lighting option (same `lightingType` field) still applies; FPS measured on
the headless bench only (no real desktop/device measurement); the HOME folders and the gamescope
logs were removed after the run.
