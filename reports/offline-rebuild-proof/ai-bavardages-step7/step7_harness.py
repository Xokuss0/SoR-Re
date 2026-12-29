#!/usr/bin/env python3
"""Step 7 "Bavardages entre voisins" harness (sor.ai.chatter).

Sessions (headless gamescope 1280x800, isolated HOME seeded from samples/saves):
  chatter --mode on|off [--wait 46] : level 7 resume, SOR_AI_TRACE=1, enter the south room
                  (same route as the step 6 ambiance session), stand still and collect the
                  [OfflineBavardage] trace lines; screenshot every new bubble.
                  ON  : prefs classic=0 + chatter=1 -> idle NPC pairs within 3 u exchange an
                        opening line (bavardage_ouverture) then a reply (bavardage_reponse).
                  OFF : prefs classic=0 (vanilla) -> no [OfflineBavardage] line at all.
  ui          : F1 AI page: defaults (classic=1, chatter=0, no sor.* key), classic Off,
                  row 8 "Bavardages entre voisins" Non -> Oui -> Non -> Oui (sor.ai.chatter),
                  reset "Valeurs par defaut", final classic=0 + chatter=1.
  probe --mode on|off --name NAME [--seconds 15] : PerfProbe on the measurement build,
                  ON = classic=0 + chatter=1, OFF = classic=0.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PROOF = os.environ.get('SOR_BAVARDAGE_PROOF', '/tmp/sor-bavardage-proof')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
os.environ['SOR_CURIO_PROOF'] = PROOF
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S6  # noqa: E402

H = S6.H
DEATH_MARK = S6.DEATH_MARK
PAIR_RANGE = 3.0
MIN_DELAY = 8.0
REPLY_DELAY = 1.2
GLOBAL_GAP = 6.0
COOLDOWN = 30.0
BUBBLE = 3.0


def log_lines(ctx):
    return H.read_text(ctx['log']).splitlines()


def bav_lines(ctx):
    return [l.strip() for l in log_lines(ctx) if l.startswith('[OfflineBavardage]')]


def say_lines(ctx):
    return [l for l in bav_lines(ctx) if ' say ' in l]


def pair_lines(ctx):
    return [l for l in bav_lines(ctx) if ' pair ' in l]


def fields(line):
    out = {}
    body = line
    if ' text=' in line:
        body, out['text'] = line.split(' text=', 1)
    for k in ('t', 'sinceLoad', 'agent', 'partner', 'kind', 'cat', 'd', 'a', 'b', 'next', 'reason'):
        m = re.search(r' ' + k + r'=(\S+)', body)
        if m:
            out[k] = m.group(1)
    for k in ('t', 'sinceLoad', 'd', 'next'):
        try:
            out[k] = float(out[k])
        except Exception:
            out[k] = None
    return out


def agent_name(tok):
    return (tok or '').split('#')[0]


def collect(name, ctx, ui, res, until):
    seen = len(say_lines(ctx))
    while time.time() < until:
        sl = say_lines(ctx)
        if len(sl) > seen:
            time.sleep(0.12)
            st = os.path.join(PROOF, '%s-%02d-bubble.png' % (name, len(sl)))
            ui.shot(st)
            res['shots'].append({'n': len(sl), 'path': st, 'line': sl[-1]})
            seen = len(sl)
        time.sleep(0.12)


def parse_says(ctx):
    return [fields(l) for l in say_lines(ctx)]


def exchange_starts(says):
    return [s for s in says if s.get('kind') == 'ouverture']


def gap_checks(says, res):
    ouvs = sorted([s for s in says if s.get('kind') == 'ouverture'], key=lambda s: s['t'])
    reps = sorted([s for s in says if s.get('kind') == 'reponse'], key=lambda s: s['t'])
    res['ouvertureCount'] = len(ouvs)
    res['reponseCount'] = len(reps)
    # every reply must answer a preceding opening line from the announced partner
    bad_replies = []
    used = set()
    for r in reps:
        match = None
        for i, o in enumerate(ouvs):
            if i in used:
                continue
            if (o['t'] is not None and r['t'] is not None and 0.0 < r['t'] - o['t'] <= 2.0
                    and o['agent'] == r['partner'] and o['partner'] == r['agent']):
                match = i
                break
        if match is None:
            bad_replies.append(r)
        else:
            used.add(match)
    res['unmatchedReplies'] = bad_replies
    # exchange starts: global gap >= 6 s, same pair >= 30 s
    starts = [o['t'] for o in ouvs if o['t'] is not None]
    gaps = [round(b - a, 3) for a, b in zip(starts, starts[1:])]
    res['exchangeGaps'] = gaps
    pair_last = {}
    pair_gaps = {}
    for o in ouvs:
        key = tuple(sorted([o['agent'], o['partner']]))
        if key in pair_last and o['t'] is not None:
            pair_gaps['+'.join(key)] = round(o['t'] - pair_last[key], 3)
        pair_last[key] = o['t']
    res['pairGaps'] = pair_gaps
    # one bubble per NPC: two lines of the same emitter are at least 3 s apart
    per = {}
    for s in says:
        per.setdefault(s['agent'], []).append(s['t'])
    same_under = []
    min_same = {}
    for a, ts in per.items():
        ts = sorted(t for t in ts if t is not None)
        g = [round(y - x, 3) for x, y in zip(ts, ts[1:])]
        if g:
            min_same[a] = min(g)
            if min(g) < BUBBLE - 0.001:
                same_under.append(a)
    res['minGapPerAgent'] = min_same
    res['sameNpcUnderBubble'] = same_under
    res['outOfRange'] = [s['agent'] for s in says if s['d'] is None or s['d'] > PAIR_RANGE + 0.01]
    res['firstSinceLoad'] = min([s['sinceLoad'] for s in says if s.get('sinceLoad') is not None], default=None)
    res['kinds'] = sorted(set(s.get('kind') for s in says if s.get('kind')))
    res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
    res['badCats'] = [s for s in says if s.get('cat') not in ('bavardage_ouverture', 'bavardage_reponse')]
    return {
        'exchange_opening_then_reply': len(ouvs) >= 1 and len(reps) >= 1 and not bad_replies,
        'within_3u': not res['outOfRange'],
        'first_exchange_ge_8s': res['firstSinceLoad'] is not None and res['firstSinceLoad'] >= MIN_DELAY - 0.01,
        'global_gap_ge_6s': all(g >= GLOBAL_GAP - 0.06 for g in gaps),
        'same_pair_cooldown_ge_30s': all(g >= COOLDOWN - 0.11 for g in pair_gaps.values()),
        'one_bubble_per_npc': not same_under,
        'only_chatter_categories': not res['badCats'],
    }


def save_result(name, res):
    with open(os.path.join(PROOF, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')


def session_chatter(mode, wait_s=46.0, enter=True, south=0.0):
    on = (mode == 'on')
    name = 'chatter-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.chatter': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': mode, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = S6.boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = S6.enter_building(ui) if enter else {'unlockSeen': None, 'unlockDone': None}
        if south > 0:
            ui.hold(H.KC_S, south); time.sleep(0.25)
            ui.move(640, 400); time.sleep(0.2)
        t0 = time.time()
        collect(name, ctx, ui, res, t0 + wait_s)
        says = parse_says(ctx)
        res['bavLines'] = bav_lines(ctx)[:200]
        res['pairLines'] = pair_lines(ctx)[:80]
        res['says'] = says
        res['sayCount'] = len(says)
        res['player_dead'] = DEATH_MARK in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        checks = {
            'boot_chatter_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('chatter=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        if on:
            checks.update(gap_checks(says, res))
            checks['bubble_screenshots'] = len(res['shots']) >= 2
            checks['player_alive'] = not res['player_dead']
        else:
            checks['vanilla_off_no_line'] = len(bav_lines(ctx)) == 0
        res['checks'] = checks
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result(name, res)
    return res


def session_ui():
    home = os.path.join(PROOF, 'home-ui')
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, 'ui')
    ui = None
    res = {'session': 'ui', 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = S6.boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        ui.key('F1'); time.sleep(0.7)
        ui.click(577, 212); time.sleep(0.6)  # IA page tab
        res['shots']['ia-defaults'] = ui.shot(os.path.join(PROOF, 'ui-01-ia-defaults.png'))
        res['prefs_defaults'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.5)  # IA classique Oui -> Non
        res['prefs_classic_off'] = H.sor_prefs(home)
        ui.click(868, 448); time.sleep(0.5)  # row 8 chatter Non -> Oui
        res['shots']['chatter-on'] = ui.shot(os.path.join(PROOF, 'ui-02-chatter-on.png'))
        res['prefs_chatter_on'] = H.sor_prefs(home)
        ui.click(868, 448); time.sleep(0.5)  # Oui -> Non
        res['prefs_chatter_off'] = H.sor_prefs(home)
        ui.click(868, 448); time.sleep(0.5)  # Non -> Oui
        res['prefs_chatter_on_again'] = H.sor_prefs(home)
        ui.click(439, 587); time.sleep(0.6)  # Valeurs par defaut
        res['shots']['reset'] = ui.shot(os.path.join(PROOF, 'ui-03-reset.png'))
        res['prefs_after_reset'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.4)  # classic Non
        ui.click(868, 448); time.sleep(0.5)  # chatter Oui
        res['shots']['final'] = ui.shot(os.path.join(PROOF, 'ui-04-final.png'))
        res['prefs_final'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_defaults': res['boot_prefs_line'] is not None and 'classic=1' in res['boot_prefs_line'] and 'chatter=0' in res['boot_prefs_line'],
            'texts_40_16': '[OfflineAI] textes: 40 repliques, 16 categories' in txt,
            'default_no_sor_keys': res['prefs_defaults'] == {},
            'classic_off': res['prefs_classic_off'].get('sor.ai.classic') == '0',
            'chatter_on_logged': '[OfflineOptions] sor.ai.chatter=1' in txt,
            'chatter_on': res['prefs_chatter_on'].get('sor.ai.chatter') == '1',
            'chatter_off': res['prefs_chatter_off'].get('sor.ai.chatter') == '0',
            'chatter_on_again': res['prefs_chatter_on_again'].get('sor.ai.chatter') == '1',
            'reset_all_zero': res['prefs_after_reset'].get('sor.ai.classic') == '1' and all(v == '0' for k, v in res['prefs_after_reset'].items() if k.startswith('sor.ai.') and k != 'sor.ai.classic'),
            'final_on': res['prefs_final'].get('sor.ai.classic') == '0' and res['prefs_final'].get('sor.ai.chatter') == '1',
            'zero_exceptions': sum(1 for l in txt.splitlines() if 'Exception' in l) == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result('ui', res)
    return res


def session_probe(mode, name, seconds=15.0, settle=2.0):
    home = os.path.join(PROOF, 'home-probe-' + name)
    if mode == 'on':
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.chatter': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    out = os.path.join(PROOF, name + '.json')
    for pth in (out, out + '.tmp'):
        if os.path.exists(pth):
            os.remove(pth)
    load_start = list(os.getloadavg())
    env = {
        'SOR_BENCH_OUT': out,
        'SOR_BENCH_SECONDS': str(seconds),
        'SOR_BENCH_SETTLE': str(settle),
        'SOR_BENCH_ALLOC': '1',
        'SOR_BENCH_LABEL': name,
        'SOR_BENCH_BUILD': 'measurement',
        'SOR_BENCH_SCENE': 'resume_save_level_7_step7_15s',
    }
    ctx = H.launch(H.BUILD_MEASURE, home, name, env)
    res = {'name': name, 'on': mode == 'on', 'loadStart': load_start, 'prefs': H.sor_prefs(home)}
    ui = None
    try:
        if not H.wait_log(ctx['log'], 'Window Gain Focus', 40):
            raise RuntimeError('main menu marker missing')
        time.sleep(4.5)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)
        ui.click(640, 414, pause=0.5)
        if not H.wait_log(ctx['log'], '[PerfProbe] START', 14):
            ui.click(640, 414, pause=0.5)
            if not H.wait_log(ctx['log'], '[PerfProbe] START', 40):
                raise RuntimeError('PerfProbe START missing')
        if not H.wait_log(ctx['log'], '[PerfProbe] DONE', 45):
            raise RuntimeError('PerfProbe DONE missing')
        end = time.time() + 10
        while time.time() < end and not (os.path.isfile(out) and os.path.getsize(out) > 100):
            time.sleep(0.2)
        time.sleep(0.5)
        data = json.load(open(out, encoding='utf-8'))
        res['loadEnd'] = list(os.getloadavg())
        data['driver'] = {
            'name': name, 'home': home, 'sourceLog': ctx['log'], 'sourceLogSha256': H.sha_file(ctx['log']),
            'buildDir': os.path.relpath(H.BUILD_MEASURE, H.ROOT),
            'prefs': H.sor_prefs(home), 'loadStart': load_start, 'loadEnd': res['loadEnd'],
            'env': {'SOR_BENCH_SECONDS': str(seconds), 'SOR_BENCH_SETTLE': str(settle), 'SOR_BENCH_ALLOC': '1'},
        }
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write('\n')
        res['data'] = {k: data.get(k) for k in ('frames', 'fpsAvg', 'fps1Low', 'frameMsAvg', 'frameMsP50', 'frameMsP95', 'frameMsP99',
                                                'frameMsWorst', 'gcAllocBytesPerFrame', 'gcAllocFrames', 'gcCollections', 'gcPauseCount',
                                                'gcPauseMsTotal', 'durationSeconds', 'sceneStable')}
        res['game'] = data.get('game')
        txt = H.read_text(ctx['log'])
        res['exceptions'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['prefs_boot_line'] = next((l.strip() for l in txt.splitlines() if '[OfflineAI] prefs' in l), None)
        res['sayCount'] = len(say_lines(ctx))
        res['checks'] = {
            'probe_done': True,
            'zero_exceptions': res['exceptions'] == 0,
            'prefs_on' if mode == 'on' else 'prefs_off': res['prefs_boot_line'] is not None and ('chatter=' + ('1' if mode == 'on' else '0')) in res['prefs_boot_line'],
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    with open(os.path.join(PROOF, name + '.result.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True, choices=['chatter', 'ui', 'probe'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    ap.add_argument('--name', default='')
    ap.add_argument('--seconds', type=float, default=15.0)
    ap.add_argument('--wait', type=float, default=0.0)
    ap.add_argument('--stay', action='store_true')
    ap.add_argument('--south', type=float, default=0.0)
    a = ap.parse_args()
    if a.session == 'chatter':
        r = session_chatter(a.mode, a.wait or 46.0, enter=not a.stay, south=a.south)
    elif a.session == 'ui':
        r = session_ui()
    else:
        r = session_probe(a.mode, a.name or ('probe7-' + a.mode), a.seconds)
    print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': True}).values())
    sys.exit(0 if ok else 2)
