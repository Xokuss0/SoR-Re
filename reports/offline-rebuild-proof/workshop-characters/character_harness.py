#!/usr/bin/env python3
"""Workshop characters in the character selector harness (M09).

Headless gamescope 1280x800, isolated HOME, XTest clicks. Flow:
  title -> START GAME -> Quick-Start -> 1 Player -> HomeBase + in-game character select
  -> click an empty custom slot (slot 32, row 5 col 1 at 450,551) -> Character Creation
  -> Load Character (233,76) -> LOAD CHARACTER list: 15 entries visible, scroll down -> 7 more
  -> back up, click "The Manager" (440,523) -> Character Creation shows The Manager
  -> Add Character (1062,76) -> save prompt -> Yes (540,464) -> back to character select with
  The Manager in slot 32 -> Accept [E] -> level 1 played as the custom character.
"""
import argparse
import base64
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROOF = os.environ.get('SOR_CHAR_PROOF', '/tmp/sor-char2')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S  # noqa: E402
import ai_curio_harness as H  # noqa: E402
H.PROOF = PROOF

BUNDLED_CHARS = os.path.join(ROOT, 'runtime/unity-project/ExportedProject/Assets/StreamingAssets/IntegratedWorkshopContent/Characters')


def bundled_character_names():
    if not os.path.isdir(BUNDLED_CHARS):
        return []
    return sorted(d for d in os.listdir(BUNDLED_CHARS) if os.path.isdir(os.path.join(BUNDLED_CHARS, d)))


def decoded_saves_contain(home, needle):
    """Return which decoded .ssvsave payloads contain the UTF-8 needle."""
    root = os.path.join(home, '.local/share/StreetsOfRogue-Rebuild/saves')
    out = {}
    for dp, _, fs in os.walk(root):
        for f in sorted(fs):
            if not f.endswith('.ssvsave'):
                continue
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            raw = open(p, 'rb').read()
            hit = needle.encode('utf-8') in raw
            if not hit and b'\n{' in raw:
                try:
                    payload = json.loads(raw.split(b'\n', 2)[2].decode('utf-8'))
                    data = base64.b64decode(payload.get('data', ''))
                    hit = needle.encode('utf-8') in data
                except Exception:
                    pass
            out[rel] = hit
    return out


def session(name='characters'):
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, name, {})
    ui = None
    res = {'session': name, 'shots': [], 'bundled_names': bundled_character_names(),
           'loadAtStart': list(os.getloadavg())}
    try:
        H.boot(ctx)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)

        def shot(label, wait=0.6):
            time.sleep(wait)
            p = os.path.join(PROOF, '%s-%02d-%s.png' % (name, len(res['shots']) + 1, label))
            res['shots'].append(ui.shot(p)['file'])

        shot('title', 0.3)
        ui.click(640, 458, pause=0.8)  # START GAME
        shot('start-menu', 0.6)
        ui.click(640, 267, pause=0.8)  # Quick-Start
        shot('quickstart-modal', 0.6)
        ui.click(640, 314, pause=0.8)  # 1 Player
        H.wait_log(ctx['log'], 'InitialCharacterSelect3 HomeBase', 40)
        time.sleep(2.5)
        shot('char-select', 0.4)
        ui.click(450, 551, pause=1.0)  # empty custom slot 32 (row 5, col 1)
        shot('character-creation', 1.0)
        ui.click(233, 76, pause=1.2)  # Load Character
        shot('load-list-top', 1.0)
        for _ in range(10):
            ui.click(440, 500, pause=0.12, button=5)  # wheel down
        shot('load-list-bottom', 0.8)
        for _ in range(12):
            ui.click(440, 500, pause=0.12, button=4)  # wheel up
        time.sleep(0.4)
        ui.click(440, 523, pause=1.5)  # The Manager row
        shot('manager-loaded', 1.2)
        ui.click(1062, 76, pause=1.0)  # Add Character (save to slot 32)
        shot('save-prompt', 0.8)
        ui.click(540, 464, pause=1.5)  # Yes
        shot('char-select-manager', 2.0)
        ui.key('e', pause=1.5)  # Accept choice
        shot('after-accept', 1.0)
        H.wait_log(ctx['log'], 'LEVEL NUM: 1 - 1', 35)
        time.sleep(3.0)
        shot('level1', 0.4)

        txt = H.read_text(ctx['log'])
        res['trace'] = {
            'iwc_line': next((l.strip() for l in txt.splitlines() if 'Bundled Workshop content ready' in l), None),
            'chosen_lines': [l.strip() for l in txt.splitlines() if 'Chose Character' in l],
            'player_info_lines': [l.strip() for l in txt.splitlines() if 'Player Info: Playerr' in l],
            'level_lines': [l.strip() for l in txt.splitlines() if 'LEVEL NUM' in l],
        }
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['exception_lines'] = [l.strip() for l in txt.splitlines() if 'Exception' in l][:10]
        unlocked = decoded_saves_contain(home, 'The Manager')
        res['manager_in_decoded_saves'] = unlocked
        res['manager_saved_in_unlocks'] = bool(unlocked.get('unlocks/GameUnlocks.ssvsave'))
        res['checks'] = {
            'bundled_22_characters': len(res['bundled_names']) == 22,
            'iwc_22_copied': bool(res['trace']['iwc_line']) and 'characters copied=22' in res['trace']['iwc_line'],
            'manager_saved_in_unlocks': res['manager_saved_in_unlocks'],
            'chosen_custom_character': any('Player 1 Chose Character: Custom' in l for l in res['trace']['chosen_lines']),
            'level1_as_custom': 'LEVEL NUM: 1 - 1' in txt and any('Player Info: Playerr (Agent) - Custom' in l for l in res['trace']['player_info_lines'][-2:]),
            'zero_exceptions': res['exception_count'] == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    with open(os.path.join(PROOF, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='characters')
    a = ap.parse_args()
    r = session(name=a.name)
    print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': False}).values())
    sys.exit(0 if ok else 2)
