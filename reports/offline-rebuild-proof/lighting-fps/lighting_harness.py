#!/usr/bin/env python3
"""FPS lighting-mode proof harness (STEP 34).

Final build, headless gamescope 1280x800, isolated HOME seeded from samples/saves.
Sessions:
  env-med   : SOR_LIGHTING=Med, resume level 7 -> override line in the log.
  pref-none : prefs sor.options.lighting=None (same key the F1 row writes), resume -> override.
  ui        : main menu Settings -> "Offline options" -> Display page lighting row:
              > -> Med, > -> None, < -> Med, < -> Full (default); log + prefs + screenshots.
Reuses ai_curio_harness helpers (launch, boot, resume, Ui, prefs).
"""
import argparse
import base64
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROOF = os.environ.get('SOR_LIGHTING_PROOF', os.path.join(HERE, 'proof'))
os.makedirs(PROOF, exist_ok=True)
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness'))
import ai_curio_harness as H  # noqa: E402
H.PROOF = PROOF

# Title menu Settings button (1280x800) and overlay geometry: 640x464 centered -> x=320 y=168.
SETTINGS_BTN = (640, 505)
# Display page lighting row: buttons "<" at x+24..68 and ">" at x+76..120, cy=y+142..168.
LIGHT_LEFT = (366, 323)
LIGHT_RIGHT = (418, 323)


def set_str_pref(home, key, value):
    # Unity PlayerPrefs stores string values base64-encoded in the prefs XML.
    pp = os.path.join(home, H.PREF_REL)
    txt = H.read_text(pp)
    entry = '\t<pref name="%s" type="string">%s</pref>\n' % (key, base64.b64encode(value.encode('utf-8')).decode('ascii'))
    pat = re.compile(r'\t<pref name="%s" type="[^"]+">[^<]*</pref>\n' % re.escape(key))
    if pat.search(txt):
        txt = pat.sub(entry, txt, count=1)
    else:
        txt = txt.replace('</unity_prefs>', entry + '</unity_prefs>')
    with open(pp, 'w', encoding='utf-8') as f:
        f.write(txt)


def new_row_y(shot_path):
    """Centers of the colored button rows of the Settings list (last one = Offline options)."""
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


def pref_lighting(home):
    v = H.sor_prefs(home).get('sor.options.lighting')
    if v is None:
        return None
    try:
        return base64.b64decode(v).decode('utf-8')
    except Exception:
        return v


def override_lines(log):
    return [l.strip() for l in H.read_text(log).splitlines() if 'lighting override' in l]


def finish(name, res, ctx, ui, checks):
    if ui:
        ui.close()
    txt = H.read_text(ctx['log'])
    res['log_lines'] = [l.strip() for l in txt.splitlines() if '[OfflineOptions]' in l]
    res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
    res['prefs'] = H.sor_prefs(ctx['home'])
    res['prefLightingFinal'] = pref_lighting(ctx['home'])
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    res['checks'] = checks
    res['ok'] = all(checks.values())
    res['loadAtEnd'] = list(os.getloadavg())
    H.stop(ctx['proc'], ctx['gsf'])
    out = os.path.join(PROOF, name + '.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('RESULT ' + name + ' ' + json.dumps({k: v for k, v in res.items() if k not in ('log_lines', 'shots')}, ensure_ascii=False))
    return res


def session_env(name, mode):
    res = {'session': name, 'loadAtStart': list(os.getloadavg()), 'shots': []}
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_LIGHTING': mode})
    ui = None
    checks = {}
    try:
        H.boot(ctx)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)
        H.resume(ui, ctx['log'])
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-in-game.png')))
        lines = override_lines(ctx['log'])
        res['override_lines'] = lines
        checks['override_applied'] = any(('-> %s (SOR_LIGHTING)' % mode) in l for l in lines)
        res['level_loaded'] = 'FADE11' in H.read_text(ctx['log'])
        checks['level_loaded'] = res['level_loaded']
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
        checks['no_error'] = False
    checks.setdefault('no_error', True)
    checks['zero_exceptions'] = sum(1 for l in H.read_text(ctx['log']).splitlines() if 'Exception' in l) == 0
    return finish(name, res, ctx, ui, checks)


def session_pref(name, mode):
    res = {'session': name, 'loadAtStart': list(os.getloadavg()), 'shots': []}
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home)
    set_str_pref(home, 'sor.options.lighting', mode)
    res['prefBefore'] = pref_lighting(home)
    ctx = H.launch(H.BUILD_FINAL, home, name, {})
    ui = None
    checks = {}
    try:
        H.boot(ctx)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)
        H.resume(ui, ctx['log'])
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-in-game.png')))
        lines = override_lines(ctx['log'])
        res['override_lines'] = lines
        checks['pref_written'] = res['prefBefore'] == mode
        checks['override_applied'] = any(('-> %s (F1 setting)' % mode) in l for l in lines)
        checks['level_loaded'] = 'FADE11' in H.read_text(ctx['log'])
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
        checks['no_error'] = False
    checks.setdefault('no_error', True)
    checks['zero_exceptions'] = sum(1 for l in H.read_text(ctx['log']).splitlines() if 'Exception' in l) == 0
    return finish(name, res, ctx, ui, checks)


def session_ui(name):
    res = {'session': name, 'loadAtStart': list(os.getloadavg()), 'shots': []}
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, name, {})
    ui = None
    checks = {}
    steps = []
    try:
        H.boot(ctx)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-01-title.png')))
        ui.click(SETTINGS_BTN[0], SETTINGS_BTN[1], pause=0.8)
        time.sleep(0.5)
        s = ui.shot(os.path.join(PROOF, name + '-02-settings.png'))
        res['shots'].append(s)
        rows = new_row_y(os.path.join(PROOF, s['file']))
        res['rowsFound'] = rows
        y = 536
        res['rowClicked'] = y
        ui.click(640, y, pause=0.8)
        time.sleep(0.6)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-03-display.png')))
        opened = H.read_text(ctx['log']).count('[OfflineOptions] settings tab opened')
        sequence = [(LIGHT_RIGHT, 'Med', 'after-right1'), (LIGHT_RIGHT, 'None', 'after-right2'),
                    (LIGHT_LEFT, 'Med', 'after-left1'), (LIGHT_LEFT, 'Full', 'after-left2')]
        for (pt, expect_mode, tag) in sequence:
            ui.click(pt[0], pt[1], pause=0.6)
            time.sleep(0.3)
            step = {'tag': tag, 'expect': expect_mode, 'prefLighting': pref_lighting(home)}
            res['shots'].append(ui.shot(os.path.join(PROOF, name + '-04-' + tag + '.png')))
            steps.append(step)
        res['steps'] = steps
        log = H.read_text(ctx['log'])
        checks['tab_opened'] = opened >= 1
        checks['log_med'] = '[OfflineOptions] lighting=Med (applied at next level)' in log
        checks['log_none'] = '[OfflineOptions] lighting=None (applied at next level)' in log
        checks['log_full'] = '[OfflineOptions] lighting=Full (applied at next level)' in log
        checks['pref_med'] = steps[0]['prefLighting'] == 'Med' and steps[2]['prefLighting'] == 'Med'
        checks['pref_none'] = steps[1]['prefLighting'] == 'None'
        checks['pref_full_removed'] = steps[3]['prefLighting'] is None
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
        checks['no_error'] = False
    checks.setdefault('no_error', True)
    checks['zero_exceptions'] = sum(1 for l in H.read_text(ctx['log']).splitlines() if 'Exception' in l) == 0
    return finish(name, res, ctx, ui, checks)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='', help='comma list: env-med,pref-none,ui')
    a = ap.parse_args()
    only = [x for x in a.only.split(',') if x]
    out = {}
    for name, fn in [('env-med', lambda: session_env('env-med', 'Med')),
                     ('pref-none', lambda: session_pref('pref-none', 'None')),
                     ('ui', lambda: session_ui('ui'))]:
        if only and name not in only:
            continue
        out[name] = fn()
    summary = {'sessions': {k: {'ok': v['ok'], 'checks': v['checks']} for k, v in out.items()},
               'ok': bool(out) and all(v['ok'] for v in out.values())}
    with open(os.path.join(PROOF, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('SUMMARY ' + json.dumps(summary, ensure_ascii=False))
    sys.exit(0 if summary['ok'] else 2)


if __name__ == '__main__':
    main()
