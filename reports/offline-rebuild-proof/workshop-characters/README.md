# M09 — 22 Workshop characters in the character selector (proof, 31 Dec. 2026)

Status: **verified**. All 22 bundled Workshop characters are listed in the in-game
**LOAD CHARACTER** selector (Character Creation → Load Character) and one of them was loaded,
saved into a custom slot and played in level 1.

## Where the 22 characters appear

- The character-select grid has 32 base/DLC portraits (26 base + 6 DLC) and **16 dark custom
  slots** (slots 32..47). The 22 Workshop characters are **not** extra grid icons — this is the
  game's normal design, it explains the Android test result (32 icons).
- Custom characters live in `CloudData/Characters/<Name>/<Name>.dat`. Clicking an empty custom
  slot opens Character Creation; its **Load Character** list reads that folder and shows the
  22 bundled Workshop characters (15 visible + 7 after scrolling).

The 22 names (from `IntegratedWorkshopContent/Characters/`):
Dr. Robotnik (Eggman), The Board of Investors, The Co-Stars, The Death Knight, The Diplomat,
The Fellowship of the Rogue, The Ghost, The Gourmet, The Heretic, The LoyaIty Shopper,
The Manager, The Monster Hunter, The Necrons, The Overlord, The Pokéman™ Trainer,
The Pokéman™ Trainer REMIXED, The Retributionist, The Riot Guard, The Super Collider,
The Trapper, The Void Lord, The X-COM Operative.

## Harness

`reports/offline-rebuild-proof/workshop-characters/character_harness.py` (headless gamescope
1280x800, isolated HOME, XTest clicks, no code change, final build 171/171 patches, DLL
`9fa72e45…`):

1. Title → START GAME (640,458) → Quick-Start (640,267) → 1 Player (640,314) → HomeBase and the
   in-game character select ("Who do you want to be today?").
2. Click an empty custom slot (slot 32, 450,551) → Character Creation ("The Manager" screen opens
   empty, "Clear Slot").
3. **Load Character** (233,76) → **LOAD CHARACTER** list: first 15 names visible, wheel down shows
   the last 7 ("The Pokéman™ Trainer REMIXED" … "The X-COM Operative").
4. Click **The Manager** (440,523) → Character Creation fills with The Manager (description, 20/20
   points, Enslave, 5 traits, Taser, Guard Duty).
5. **Add Character** (1062,76) → save prompt → **Yes** (540,464) → back to character select with
   **The Manager** in slot 32 (portrait, stats, "Accept [E]").
6. **E** → level 1 in game as The Manager (health 80/80, stats 1/4, XP 0/1000).

## Checks (all true, exit 0)

- `bundled_22_characters`: 22 folders in `IntegratedWorkshopContent/Characters/`.
- `iwc_22_copied`: log `[IntegratedWorkshopContent] Bundled Workshop content ready: chunk packs copied=15, characters copied=22`.
- `manager_saved_in_unlocks`: decoded `unlocks/GameUnlocks.ssvsave` contains `The Manager`
  (custom character slot saved).
- `chosen_custom_character`: log `Player 1 Chose Character: Custom`.
- `level1_as_custom`: log `LEVEL NUM: 1 - 1` and `Player Info: Playerr (Agent) - Custom`.
- `zero_exceptions`: 0 exception in the game log; player alive.

## Limits

- One character (The Manager) was loaded, saved and played; the other 21 were verified as
  visible in the Load Character list (screenshots), not each loaded.
- The stored custom slot (`customCharacterSlots`) is in the unlocks save; a new game on an
  existing profile in the character select grid was not replayed.
- The list has no text dump in the log; names are read on the screenshots.

## Files

- `character_harness.py` — harness.
- `proof/characters.json` — harness result (all checks true, exit 0).
- `proof/characters.game.log` — game log.
- `proof/characters-04-char-select.png` … `proof/characters-12-level1.png` — screenshots:
  char select grid (32 portraits + 16 custom slots), Character Creation, Load list top/bottom
  (22 names), The Manager loaded, save prompt, char select with The Manager, level 1.
