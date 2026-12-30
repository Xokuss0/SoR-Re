#!/usr/bin/env python3
"""Ambiance context categories harness (idea 9: ambiance_alerte / ambiance_ville / ambiance_calme).

Reuses step6_harness.py helpers (headless gamescope 1280x800, isolated HOME, level 7 save).

Session trespass --mode on : prefs classic=0 + ambiance=1. Enter the south building, wait
  (outdoor / metier lines), then one axe swing on the wall (Trespassing noise -> residents and
  Guard become Annoyed = danger for the speaker). Collects every [OfflineAmbiance] say line
  with its category and its ctx (in/out, neighbours within 7 u, danger flag).
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROOF = os.environ.get('SOR_AMBIANCE_PROOF', '/tmp/ambcat-context')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S  # noqa: E402
import ai_curio_harness as H  # noqa: E402
H.PROOF = PROOF


def ctx_fields(line):
    out = S.say_fields(line)
    m = re.search(r' ctx=([^ ]+)', line)
    out['ctx'] = m.group(1) if m else None
    return out


def session_trespass(mode, wait_s=70.0):
    name = 'context-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if mode == 'on':
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.ambiance': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': mode, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = S.boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in S.log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = S.enter_building(ui)
        t0 = time.time()
        S.collect(name, ctx, ui, res, t0 + 20.0)
        # walk into the south room so the residents see the player inside (Trespassing -> Annoyed)
        ui.move(640, 400); time.sleep(0.2)
        ui.hold(H.KC_A, 0.55); time.sleep(0.12)
        ui.hold(H.KC_S, 0.55); time.sleep(0.12)
        ui.hold(H.KC_A, 0.45); time.sleep(0.25)
        res['walkInside'] = True
        S.collect(name, ctx, ui, res, t0 + 30.0)
        # hit the plain green barrel in the room (not the DESTROY target): loud noise -> residents come -> see the player inside (Trespassing -> Annoyed, no fight)
        res['hits'] = 0
        for _ in range(8):
            ui.click(588, 327, pause=0.6, button=1)
            res['hits'] += 1
            S.collect(name, ctx, ui, res, time.time() + 1.4)
            if [l for l in S.log_lines(ctx) if '[OfflineCuriosite] react' in l]:
                break
        res['hitAt'] = round(time.time() - t0, 2)
        S.collect(name, ctx, ui, res, t0 + wait_s)
        say_lines = S.say_lines(ctx)
        says = [ctx_fields(l) for l in say_lines]
        res['sayLines'] = say_lines
        res['says'] = says
        res['kinds'] = sorted(set(s.get('kind') for s in says if s.get('kind')))
        res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
        res['rels'] = sorted(set(s.get('rel') for s in says if s.get('rel')))
        res['sayCount'] = len(says)
        res['badCats'] = [s for s in says if s.get('cat') not in S.AMB_CATS]
        res['salutationWhileAmbOnly'] = [s for s in says if s.get('kind') == 'salutation']
        tests = S.gap_checks(says, res)
        res['player_dead'] = S.DEATH_MARK in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        checks = {
            'boot_ambiance_' + ('1' if mode == 'on' else '0'): res['boot_prefs_line'] is not None and ('ambiance=' + ('1' if mode == 'on' else '0')) in res['boot_prefs_line'],
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        if mode == 'on':
            checks['ambiance_logged'] = any(s.get('kind') == 'ambiance' for s in says)
            checks['context_categories_only'] = len(res['badCats']) == 0
            checks['only_ambiance_switch'] = len(res['salutationWhileAmbOnly']) == 0
            checks['no_player_death'] = not res['player_dead']
            checks.update(tests)
        else:
            checks['vanilla_off_no_line'] = len(says) == 0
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


def session_alert(wait_s=75.0):
    """Quiet danger: enter the south building, walk inside (Trespassing -> residents Annoyed/Hostile =
    danger for the speaker) and make NO noise (no axe hit): waiting for an ambiance_alerte line."""
    name = 'context-alert'
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.ambiance': 1})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': 'on', 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = S.boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in S.log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = S.enter_building(ui)
        t0 = time.time()
        S.collect(name, ctx, ui, res, t0 + 18.0)
        ui.move(640, 400); time.sleep(0.2)
        ui.hold(H.KC_A, 0.55); time.sleep(0.12)
        ui.hold(H.KC_S, 0.55); time.sleep(0.12)
        ui.hold(H.KC_A, 0.45); time.sleep(0.25)
        res['walkInside'] = True
        S.collect(name, ctx, ui, res, t0 + wait_s)
        say_lines = S.say_lines(ctx)
        says = [ctx_fields(l) for l in say_lines]
        res['sayLines'] = say_lines
        res['says'] = says
        res['kinds'] = sorted(set(s.get('kind') for s in says if s.get('kind')))
        res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
        res['sayCount'] = len(says)
        res['badCats'] = [s for s in says if s.get('cat') not in S.AMB_CATS]
        res['mutes'] = [l.strip() for l in S.log_lines(ctx) if '[OfflineAmbiance] mute' in l]
        res['player_dead'] = S.DEATH_MARK in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        tests = S.gap_checks(says, res)
        checks = {
            'boot_ambiance_1': res['boot_prefs_line'] is not None and 'ambiance=1' in res['boot_prefs_line'],
            'ambiance_logged': any(s.get('kind') == 'ambiance' for s in says),
            'context_categories_only': len(res['badCats']) == 0,
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        checks.update(tests)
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
    ap.add_argument('--session', required=True, choices=['trespass', 'alert'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    ap.add_argument('--wait', type=float, default=0.0)
    a = ap.parse_args()
    if a.session == 'alert':
        r = session_alert(a.wait or 75.0)
    else:
        r = session_trespass(a.mode, a.wait or 70.0)
    print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': True}).values())
    sys.exit(0 if ok else 2)
