# M07 — the F1 menu moved into a new tab of the game Settings screen

Status: **done and observed in game (title screen Settings).**

## What changed

The F1 overlay is gone: `F1` no longer opens or closes anything and the pre-load
"Options [F1]" hint is removed. The three pages (Display, AI, Ambiance) now open from a new
row **Offline options** in the game's existing Settings screen (title screen: Settings).

- **`OfflineOptions.cs`**:
  - no `KeyCode.F1` handling in `Update`; the overlay is enabled only while open;
  - `EnsureSettingsTab()` clones the "LanguagesButton" row (same `MenuButtonHelper`,
    `Button`, `Image`, `Text`), names it `OfflineButton`, places it at the last row position
    (Done moved one 80 px row down, still inside the 640 px content), clears the copied
    `onClick` listeners and adds its own (`OnSettingsTabClicked` → `OpenSettingsOverlay`);
  - the row label is forced to `OfflineLang.T("settings_tab")` each frame (the game's
    `MenuButtonHelper.SetupText3` puts an `E_OfflineButton` placeholder for unknown names),
    with the per-language font from `OfflineLang.MenuFont`;
  - opening hides the Settings children except `SettingsBackground` (click blocker) and draws
    the same overlay as before; the last button reads `Back` (`OfflineLang.T("back")`) and
    calls `CloseOverlay()` which restores the children and selects the new row again;
  - if the game closes Settings while the overlay is open (Done, Escape, language change),
    `Update` sees `settings.activeSelf == false`, restores the children state and closes the
    overlay (`[OfflineOptions] settings tab closed by game`);
  - logs: `[OfflineOptions] settings tab added (OfflineButton)`, `settings tab opened`,
    `settings tab closed`, `settings tab closed by game`;
  - behaviour, defaults and prefs (`sor.options.*`, `sor.ai.*`) are unchanged: same pages,
    same switches, same `SetClassic` / `SetFeature` code.
- **`OfflineLang.cs`**: 2 new keys × 8 languages (`settings_tab`, `back`), 50 keys total.
- **`patches.json`** (3 new MenuGUI patches, 167/167 total):
  - `offline_settings_tab_down` (`SelectDown`: LanguagesButton → OfflineButton → DoneButtonSettings);
  - `offline_settings_tab_up` (`SelectUp`: DoneButtonSettings → OfflineButton → LanguagesButton);
  - `offline_settings_tab_select` (`SelectButton`: `case "OfflineButton": OfflineOptions.PressedSettingsTab();`).
  Keyboard/gamepad navigation therefore reaches the new row; mouse clicks use `Button.onClick`.

## Build (31 Dec. 2026 00:xx UTC, 167/167 patches, final profile)

`python3 scripts/complete_unity_project.py` then
`python3 scripts/unity_validate_and_build.py --skip-validation --build-profile final`:
`[build] status=passed`, `[launch] status=passed`, size 164,678,405 B, report
`generated_at_utc` 2026-12-30T23:39:09Z; `Assembly-CSharp.dll` 8,717,824 B, sha256
`b93cbed2dc238abf5f7147d9ef49d4316a9ca9b8a56216cedb32df9c50b43d5a`.

## Evidence in game (`proof/`, 12 files)

`settings_tab_harness.py` (headless gamescope 1280×800, isolated home, title screen),
result JSON `settings-tab.json`, exit code 0, all 9 checks true:

| Step | Observed |
|---|---|
| `[OfflineOptions] settings tab added (OfflineButton)` in the log | `tab_added_log` |
| title → Settings → **Offline options** row visible between Languages and Done (`-02-settings.png`) | screenshot |
| click the row → log `settings tab opened`, pages Display / AI / Ambiance (`-03/-04/-05`) | `overlay_opened_from_settings` |
| AI page: "Classic AI" Yes → No writes `sor.ai.classic=0` + log `[OfflineOptions] ai.classic=0`; No → Yes writes `sor.ai.classic=1` and all feature keys 0 | `classic_switch_prefs`, `classic_switch_log` |
| **Back** returns to the Settings list (`-07-back-settings.png`, row highlighted) + log `settings tab closed` | `back_returns_to_settings` |
| `F1` on the Settings list does nothing (no new `settings tab opened`, screenshot `-08`) | `f1_does_nothing` |
| open again then `Escape`: game closes Settings, overlay follows (`-10-after-escape.png` = main menu) + log `settings tab closed by game` | `escape_closes_overlay_and_settings` |
| 0 exception, no `sor.ai` in any `.ssvsave` | `zero_exceptions`, `ssvsave_no_sor_ai` |

Screenshots looked at: Settings list with the new row, overlay Display page with the `Back`
button and the dimmed title behind, Settings list after Back, Settings list after F1, main
menu after Escape.

## Limits

- The Settings screen of the in-game pause menu was not exercised by the harness (same
  injected row and same `MenuGUI` instance) and the keyboard/gamepad `SelectUp`/`SelectDown`
  transitions were not pressed in the harness.
- The row is injected at runtime (no scene YAML change); if the game ever has no
  "LanguagesButton"/"AudioButton"/"DoneButtonSettings" row the injection is skipped.
- Chinese/Korean label font uses the OS CJK font through `OfflineLang.MenuFont`.
