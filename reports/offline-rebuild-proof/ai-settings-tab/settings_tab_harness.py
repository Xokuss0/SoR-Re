#!/usr/bin/env python3
"""Settings tab harness (M07: the F1 menu moved into the game Settings screen).

Headless gamescope 1280x800, isolated HOME, title screen (no save needed).
Flow: main menu -> Settings -> new "Offline options" row -> overlay pages (Display / AI /
Ambiance) -> toggle one AI switch (prefs sor.ai.classic 1 -> 0 -> 1) -> Back returns to
the Settings list -> F1 key does nothing -> open again, Escape closes the overlay and the
game Settings screen together.
Reuses step6_harness.py / ai_curio_harness.py helpers.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROOF = os.environ.get('SOR_TAB_PROOF', '/tmp/sor-tab')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S  # noqa: E402
import ai_curio_harness as H  # noqa: E402
H.PROOF = PROOF

# Title menu (1280x800): SETTINGS button. Settings list: new row "Offline options" last.
SETTINGS_BTN = (640, 505)
# Settings list row of the new tab (below Languages, above Done), 1280x800 screenshot.
OFFLINE_ROW = (640, 536)
# Overlay geometry (same as the old F1 overlay): 640x464 centered -> x=320 y=168.
TAB_AI = (577, 212)
TAB_AMB = (735, 212)
CLASSIC_BTN = (868, 528)
BACK_BTN = (876, 587)


def new_row_y(shot_path):
    """Find the y of the last settings row by scanning the button column for the blue-violet
    fill (R<110, B>150) under the Settings list. Returns list of row centers (top to bottom)."""
    from PIL import Image
    im = Image.open(shot_path).convert('RGB')
    px = im.load()
    rows = []
    in_row = False
    start = 0
    for y in range(120, 720):
        hit = False
        for x in range(560, 720, 4):
            r, g, b = px[x, y]
            if b > 140 and r < 120 and g < 120:
                hit = True
                break
        if hit and not in_row:
            in_row = True
            start = y
        elif not hit and in_row:
            in_row = False
            if y - start >= 25:
                rows.append((start + y) // 2)
    return rows


def session(wait_s=10.0, row_y=None):
    name = 'settings-tab'
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, name, {})
    ui = None
    res = {'session': name, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        H.boot(ctx)  # title screen + settle
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)
        res['shot_title'] = ui.shot(os.path.join(PROOF, name + '-01-title.png'))
        res['log_has_tab_added'] = 'settings tab added (OfflineButton)' in H.read_text(ctx['log'])
        ui.click(SETTINGS_BTN[0], SETTINGS_BTN[1], pause=0.8)
        time.sleep(0.5)
        res['shot_settings'] = ui.shot(os.path.join(PROOF, name + '-02-settings.png'))
        y = row_y if row_y else OFFLINE_ROW[1]
        res['rowClicked'] = y
        ui.click(OFFLINE_ROW[0], y, pause=0.8)
        time.sleep(0.6)
        opened1 = H.read_text(ctx['log']).count('[OfflineOptions] settings tab opened')
        res['opened1'] = opened1
        res['shot_display'] = ui.shot(os.path.join(PROOF, name + '-03-display.png'))
        ui.click(TAB_AI[0], TAB_AI[1], pause=0.5)
        res['shot_ai'] = ui.shot(os.path.join(PROOF, name + '-04-ai.png'))
        ui.click(TAB_AMB[0], TAB_AMB[1], pause=0.5)
        res['shot_amb'] = ui.shot(os.path.join(PROOF, name + '-05-ambiance.png'))
        ui.click(TAB_AI[0], TAB_AI[1], pause=0.5)
        res['prefs_before'] = H.sor_prefs(home)
        ui.click(CLASSIC_BTN[0], CLASSIC_BTN[1], pause=0.7)  # classic Oui -> Non
        res['prefs_after_on'] = H.sor_prefs(home)
        ui.click(CLASSIC_BTN[0], CLASSIC_BTN[1], pause=0.7)  # classic Non -> Oui
        res['prefs_after_off'] = H.sor_prefs(home)
        res['shot_ai_toggled'] = ui.shot(os.path.join(PROOF, name + '-06-ai-after-toggle.png'))
        ui.click(BACK_BTN[0], BACK_BTN[1], pause=0.8)  # Back -> Settings list
        res['shot_back'] = ui.shot(os.path.join(PROOF, name + '-07-back-settings.png'))
        closed1 = H.read_text(ctx['log']).count('[OfflineOptions] settings tab closed')
        # F1 must do nothing now
        ui.key('F1', pause=0.6)
        res['shot_f1'] = ui.shot(os.path.join(PROOF, name + '-08-after-f1.png'))
        opened_after_f1 = H.read_text(ctx['log']).count('[OfflineOptions] settings tab opened')
        # open again from the Settings list, then Escape: game closes Settings, overlay follows
        ui.click(OFFLINE_ROW[0], y, pause=0.8)
        time.sleep(0.5)
        res['shot_reopen'] = ui.shot(os.path.join(PROOF, name + '-09-reopen.png'))
        ui.key('Escape', pause=0.8)
        time.sleep(0.6)
        res['shot_escape'] = ui.shot(os.path.join(PROOF, name + '-10-after-escape.png'))
        txt = H.read_text(ctx['log'])
        res['log_lines'] = [l.strip() for l in txt.splitlines() if '[OfflineOptions]' in l]
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['ssvsave_snapshot'] = H.ssvsave_snapshot(home)
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_snapshot'].values())
        res['closed1'] = closed1
        res['opened_after_f1'] = opened_after_f1
        res['closed_by_game'] = '[OfflineOptions] settings tab closed by game' in txt
        res['opened_total'] = txt.count('[OfflineOptions] settings tab opened')
        checks = {
            'tab_added_log': res['log_has_tab_added'],
            'overlay_opened_from_settings': opened1 >= 1,
            'classic_switch_prefs': res['prefs_before'].get('sor.ai.classic', '1') == '1'
                and res['prefs_after_on'].get('sor.ai.classic') == '0'
                and res['prefs_after_off'].get('sor.ai.classic') == '1',
            'classic_switch_log': '[OfflineOptions] ai.classic=0' in txt and 'classic=1' in ' '.join(res['log_lines']),
            'back_returns_to_settings': closed1 >= 1,
            'f1_does_nothing': opened_after_f1 == opened1,
            'escape_closes_overlay_and_settings': res['closed_by_game'],
            'zero_exceptions': res['exception_count'] == 0,
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
        }
        res['checks'] = checks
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
    ap.add_argument('--row-y', type=int, default=None)
    a = ap.parse_args()
    r = session(row_y=a.row_y)
    print('RESULT ' + json.dumps({k: v for k, v in r.items() if k != 'log_lines'}, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': False}).values())
    sys.exit(0 if ok else 2)
