# Idea 7-9 — F1 menu and `repliques.txt` in all 8 game languages

Status: **done and observed in game in the 8 languages handled by the game.**

## Scope

The game itself already translates its own text into the 8 values of
`sessionDataBig.gameLanguage`: `english`, `french`, `german`, `spanish`, `brazilian`, `russian`,
`schinese`, `koreana` (`GameController.Awake3`, `NameDB`, `GameController.ChangeFont`). The
offline additions were French only: the F1 menu labels (`OfflineOptions.cs`) and the ambient /
greeting lines (`StreamingAssets/OfflineAI/repliques.txt`).

## Changes

- **New `scripts/offline_rebuild/OfflineLang.cs`** (`Assets/Scripts/Assembly-CSharp/OfflineLang.cs`):
  - table of 48 UI keys × 8 languages (same column order as `gameLanguage`);
  - `Code()` reads `GameController.gameController.sessionDataBig.gameLanguage` (unknown or
    missing → `english`), `T(key)` / `T(key, lang)` give the string with English fallback, then
    the key itself; `Arg(text, n)` replaces `%d`;
  - `MenuFont(gc, baseFont)`: Russian → `gc.russianFont`; French/German/Spanish/Brazilian →
    `gc.munroExpandedFont` (accents); Chinese/Korean → dynamic OS font
    (`Font.CreateDynamicFontFromOSFont`, Noto CJK / YaHei / Malgun / WenQuanYi / PingFang) because
    the bundled Munro fonts have no CJK glyphs; otherwise `gc.munroFont`. Nothing is stored.
- **`OfflineOptions.cs`**: every label, hint, tab, button, step "(default)" suffix and status line
  now calls `OfflineLang.T(...)`; `GameFont()` asks `OfflineLang.MenuFont(...)`; the feature rows
  store keys (`f1_title`/`f1_hint` … `f7_*`). All `sor.options.*` / `sor.ai.*` prefs, defaults and
  behaviour are unchanged.
- **`OfflineAI.cs` text loader**: line format `categorie[@langue]|texte`. A plain line is the
  default/English line and the fallback for any missing language; `categorie@langue|texte` adds a
  line for one language. `GetLines(category)` picks the current game language, else the default
  line. Logs: `[OfflineAI] textes: 40 repliques, 16 categories (…) total=320` at load and
  `[OfflineAI] langue active=<lang> lignes=40` on the first lookup in that language.
  Menu status shows the line count for the current language.
- **`StreamingAssets/OfflineAI/repliques.txt`**: 40 English (default) lines + 40 lines for each of
  the 7 other languages = 320 lines, 16 categories, same line count per category in every
  language, UTF-8 (accents, Cyrillic, Chinese, Korean). File stays external and editable.
- `complete_unity_project.py`: `OfflineLang.cs` added to `OFFLINE_REBUILD_NEW_FILES` and to the
  `.meta` generation list (14/14 files staged).

## Build (30 Dec. 2026, 164/164 patches, final profile)

`python3 scripts/complete_unity_project.py` then
`python3 scripts/unity_validate_and_build.py --skip-validation --build-profile final`:
`[build] status=passed`, `[launch] status=passed`, size 164,675,333 B, report
`generated_at_utc` 2026-12-30T23:10:51Z; `Assembly-CSharp.dll` 8,714,752 B, sha256
`bf53c82462ae4ad4706d17dc8ec743167e54637154885730c1c0e773a48ea1`.

## Evidence in game (`proof/`, 56 files)

`i18n_harness.py --wait 35` (reuses `step6_harness.py` / `ai_curio_harness.py`, headless gamescope
1280×800, isolated home; the game language is set by patching the `gameLanguage` string in the
copy of `CloudData/GameSettings.dat`). For each of the 8 languages: resume level 7 with
`sor.ai.classic=0`, `sor.ai.ambiance=1`, `SOR_AI_TRACE=1`; screenshots of the level (vanilla UI in
that language), of the three F1 pages, and of a speech bubble when an ambiance line appears.

| Language | Say lines (trace text) | Checks |
|---|---|---|
| english | `Saw nothing, heard nothing.` (Thief, `metier_thief`) | all 7 true |
| french | `Rien vu, rien entendu.` / `Faut pas rester dans le coin.` | all 7 true |
| german | `Nichts gesehen, nichts gehört.` | all 7 true |
| spanish | `No vi nada, no oí nada.` / `Mejor no quedarse por aquí.` | all 7 true |
| brazilian | `Não vi nada, não ouvi nada.` / `Melhor não ficar por aqui.` | all 7 true |
| russian | `Ничего не видел, ничего не слышал.` | all 7 true |
| schinese | `没看见，没听见。` | all 7 true |
| koreana | `본 것도 들은 것도 없어.` / `이 근처엔 있지 않는 게 좋아.` | all 7 true |

Checks per language: `textes_line_lang` (`total=320`), `active_lang_40` (`langue active=<lang>
lignes=40`), `say_lines_present`, `say_texts_in_language` (every say text belongs to that
language's lines in `repliques.txt`, no foreign text), `zero_exceptions`, `ssvsave_intact`,
`ssvsave_no_sor_ai`. Harness exit code 0 for the 8 sessions. Screenshots reviewed: menu labels
and fonts render in French, German, Russian, Chinese and Korean (accents, Cyrillic, CJK), and
bubbles show the localized line in the game bubble. JSON: `<lang>.json`, logs `<lang>.game.log`.

## Limits

- Chinese and Korean in the IMGUI menu use a dynamic OS font (installed on this machine: Noto CJK).
  A system without a CJK font would fall back to the Munro font and show missing glyphs.
- The offline LAN overlay (`OfflineRuntime.cs`) was not translated; the task covers the game text,
  the F1 menu and `repliques.txt`.
- The `[OfflineAI] textes:` line no longer prints the boot-time language (settings are loaded after
  this first load); the active language is logged by `[OfflineAI] langue active=` on first lookup.
- The menu is still the F1 overlay: moving it into the game Settings screen is the next open M07 task.
