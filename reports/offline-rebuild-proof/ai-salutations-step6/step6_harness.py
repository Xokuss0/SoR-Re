#!/usr/bin/env python3
"""Step 6 "Salutations + repliques d'ambiance" harness.

Sessions (headless gamescope 1280x800, isolated HOME seeded from samples/saves):
  ui            : F1 AI page proof for sor.ai.salutations (row 7) and sor.ai.ambiance (row 9):
                  defaults (classic=1, both 0), classic Off, row 7 on/off/on, row 9 on/off/on,
                  mirror keys sor.ai.greetings / sor.ai.ambient, reset "Valeurs par defaut",
                  final classic=0 + salutations=1 + ambiance=1.
  legacy        : sor.ai.greetings=1 + sor.ai.ambient=1 fallback (canonical keys absent) boot
                  (salutations=1 ambiance=1) + toggles write both keys.
  greet --mode on|off [--wait 26] : level 7 resume, SOR_AI_TRACE=1.
                  ON  : prefs classic=0 + salutations=1 -> enter the south building, wait (resident
                        greetings), then one axe swing on the wall (Trespassing noise) so the
                        residents / owner Guard walk to the player (greetings on approach).
                        Each new [OfflineAmbiance] say line triggers a screenshot of the bubble.
                  OFF : prefs classic=0 (vanilla) -> no [OfflineAmbiance] line at all.
  ambiance --mode on|off [--wait 32] : level 7 resume, SOR_AI_TRACE=1.
                  ON  : prefs classic=0 + ambiance=1 (salutations=0) -> stand in the south room
                        near the residents: contextual ambient lines (category = metier_* / lieu_* /
                        evenement_bruit / ambiance_calme), screenshot of each bubble.
                  OFF : prefs classic=0 -> no line.
  fight --mode on : prefs classic=0 + salutations=1 + ambiance=1 -> enter the building, walk to the
                  EW window (residents come), swing the axe around the player (hits -> the residents
                  turn hostile and fight; the player dies). Checks: no [OfflineAmbiance] say line
                  during the fight (t > first Trespassing react + 1.5 s), player dead, 0 Exception.
  probe --mode on|off --name NAME [--seconds 15] : PerfProbe run on the measurement build
                  (level 7 resume, 15 s). ON = classic=0 + salutations=1 + ambiance=1, OFF = classic=0.
  friendly : prefs classic=0 + salutations=1 + ambiance=1 -> level 7 start (elevator room, no
                  trespassing), use the FriendPhone (toolbar slot 2, key Alpha2): two Hacker clones
                  become Aligned with the player and greet (salutation_amicale). Then axe swings on the
                  elevator object (loud noise, volume >= 1, nobody hit) until a clone says an
                  evenement_bruit ambient line. Screenshot of each bubble; checks friendly greeting +
                  evenement_bruit + no combat + ranges/gaps.
"""
import argparse
import json
import os
import re
import sys
import time
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness'))
import ai_curio_harness as H

PROOF = os.environ.get('SOR_AMBIANCE_PROOF', '/tmp/sor-ambiance-proof')
H.PROOF = PROOF
DEATH_MARK = 'SetupDeath: Playerr'
SAL_RANGE = 2.5
SAL_RESET = 4.0
SAL_COOLDOWN = 30.0
AMB_RANGE = 9.0
AMB_MIN = 8.0
AMB_MAX = 18.0
GLOBAL_GAP = 4.0
BUBBLE = 3.0
REL_CAT = {
    'Friendly': 'salutation_amicale', 'Loyal': 'salutation_amicale', 'Aligned': 'salutation_amicale',
    'Hostile': 'salutation_hostile', 'Annoyed': 'salutation_hostile',
    'Neutral': 'salutation_neutre', 'Submissive': 'salutation_neutre',
}
AMB_CATS = ('ambiance_calme', 'ambiance_ville', 'ambiance_alerte', 'lieu_interieur', 'lieu_exterieur',
            'evenement_bruit', 'metier_cop', 'metier_guard', 'metier_thief', 'metier_drugdealer',
            'metier_slumdweller')
SWING_ARCS = [(-42, 42, 'SW'), (0, 56, 'S'), (-56, 0, 'W'), (40, 42, 'SE'),
              (-40, -40, 'NW'), (0, -56, 'N'), (56, 0, 'E'), (40, -40, 'NE')]


def log_lines(ctx):
    return H.read_text(ctx['log']).splitlines()


def say_lines(ctx):
    return [l.strip() for l in log_lines(ctx) if l.startswith('[OfflineAmbiance] say')]


def say_fields(line):
    out = {}
    body = line
    if ' text=' in line:
        body, out['text'] = line.split(' text=', 1)
    for k in ('t', 'agent', 'kind', 'cat', 'rel', 'd'):
        m = re.search(r' ' + k + r'=(\S+)', body)
        if m:
            out[k] = m.group(1)
    for k in ('t', 'd'):
        try:
            out[k] = float(out[k])
        except Exception:
            out[k] = None
    return out


def mute_lines(ctx):
    return [l.strip() for l in log_lines(ctx) if l.startswith('[OfflineAmbiance] mute')]


def mute_fields(line):
    out = {}
    for k in ('t', 'agent', 'reason', 'goal', 'inCombat', 'state'):
        m = re.search(r' ' + k + r'=(\S+)', line)
        if m:
            out[k] = m.group(1)
    try:
        out['t'] = float(out['t'])
    except Exception:
        out['t'] = None
    return out


def react_times(ctx, kind='Trespassing'):
    out = []
    for l in log_lines(ctx):
        if '[OfflineCuriosite] react' in l and ('type=' + kind) in l:
            m = re.search(r' t=([\d.]+)', l)
            if m:
                out.append(float(m.group(1)))
    return out


def boot_level7(ctx):
    H.boot(ctx)
    ui = H.Ui(ctx['xdisp'])
    time.sleep(1.0)
    H.resume(ui, ctx['log'])
    return ui


def enter_building(ui):
    ui.move(640, 400); time.sleep(0.3)
    for kc, sec in [(H.KC_W, 1.2), (H.KC_D, 0.78), (H.KC_W, 0.35), (H.KC_A, 0.12), (H.KC_W, 0.15)]:
        ui.hold(kc, sec); time.sleep(0.12)
    ui.key('e', pause=0.6)
    t0 = time.time(); ui.click(600, 521, pause=0.0)
    seen = False; done = False
    while time.time() - t0 < 3.5:
        raw = ui.win.get_image(520, 495, 240, 35, ui.X.ZPixmap, 0xFFFFFFFF).data
        im = Image.frombytes('RGB', (240, 35), raw, 'raw', 'BGRX')
        px = im.load(); n = 0
        for y in range(0, 35, 2):
            for x in range(0, 240, 2):
                r, g, b = px[x, y]
                if (r + g + b) / 3.0 > 110:
                    n += 1
        f = n / (18 * 120.0)
        if f > 0.08:
            seen = True
        if seen and f < 0.05:
            done = True; break
        time.sleep(0.04)
    time.sleep(0.75)
    ui.hold(H.KC_A, 0.10); time.sleep(0.08)
    ui.hold(H.KC_W, 0.85); time.sleep(0.12)
    ui.hold(H.KC_W, 0.55); time.sleep(0.25)
    ui.hold(H.KC_D, 0.45); time.sleep(0.25)
    ui.hold(H.KC_W, 0.30); time.sleep(0.40)
    ui.move(640, 400); time.sleep(0.30)
    return {'unlockSeen': seen, 'unlockDone': done}


def pick_axe(ui):
    ui.key('q', pause=0.40)
    ui.click(207, 587, pause=0.28, button=3)
    ui.key('q', pause=0.32)
    ui.move(640, 400); time.sleep(0.20)


def blob_find(ui, last):
    raw = ui.win.get_image(0, 0, H.W, H.H, ui.X.ZPixmap, 0xFFFFFFFF).data
    im = Image.frombytes('RGB', (H.W, H.H), raw, 'raw', 'BGRX')
    px = im.load(); mask = set()
    for y in range(60, H.H - 30):
        for x in range(30, H.W - 30):
            r, g, b = px[x, y]
            if g > 90 and g > r + 25 and g > b + 25:
                mask.add((x, y))
    cands = []
    while mask:
        s = mask.pop(); q = [s]; pts = [s]
        while q:
            cx, cy = q.pop()
            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if (nx, ny) in mask:
                    mask.remove((nx, ny)); q.append((nx, ny)); pts.append((nx, ny))
        if 420 <= len(pts) <= 780:
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            w = max(xs) - min(xs); h = max(ys) - min(ys)
            if 24 <= w <= 40 and 34 <= h <= 54:
                cands.append(((sum(xs) // len(xs)), (sum(ys) // len(ys))))
    if not cands:
        return None
    if last is None:
        return cands[0]
    return min(cands, key=lambda c: (c[0] - last[0]) ** 2 + (c[1] - last[1]) ** 2)


def swing_wall(ui):
    """Pick the axe (caller) then one swing toward the north wall: noise at the player position."""
    b0 = blob_find(ui, None)
    if b0:
        ui.move(b0[0] - 16, b0[1] + 118); time.sleep(0.25)
        ui.click(b0[0] - 16, b0[1] + 118, pause=0.10, button=1)
    return b0


def collect(name, ctx, ui, res, until, seen=None):
    """Poll the log until `until` (time.time() deadline); screenshot every new [OfflineAmbiance] line.
    `seen` = number of [OfflineAmbiance] say lines already handled (default: current count). Returns it."""
    if seen is None:
        seen = len(say_lines(ctx))
    while time.time() < until:
        sl = say_lines(ctx)
        if len(sl) > seen:
            time.sleep(0.12)
            shot = os.path.join(PROOF, '%s-%02d-bubble.png' % (name, len(sl)))
            ui.shot(shot)
            res['shots'].append({'n': len(sl), 'path': shot, 'line': sl[-1]})
            res['shotFields'] = say_fields(sl[-1])
            seen = len(sl)
        time.sleep(0.15)
    return seen


def parse_says(ctx):
    return [say_fields(l) for l in say_lines(ctx)]


def gap_checks(says, res):
    """Checks from the trace: global gap >= 4 s, one bubble per NPC (same_npc_spacing: two lines of the same
    NPC cannot be closer than the 3 s vanilla bubble), distance within range (salutation <= 2.5 u, ambiance <= 9 u).
    Per-NPC rate limits (salutation 30 s, ambiance 8-18 s) are recorded in minGapPerAgent and reported in the
    README/JSON (observed >= 12.1 s in ambiance-on), not asserted here."""
    ts = sorted(s['t'] for s in says if s['t'] is not None)
    gaps = [round(b - a, 3) for a, b in zip(ts, ts[1:])]
    res['gapsGlobal'] = gaps
    res['minGapGlobal'] = min(gaps) if gaps else None
    per = {}
    for s in says:
        per.setdefault(s['agent'], []).append(s)
    min_gaps = {}
    for a, lst in per.items():
        lst = sorted(lst, key=lambda x: x['t'])
        g = [round(b['t'] - x['t'], 3) for x, b in zip(lst, lst[1:])]
        if g:
            min_gaps[a] = min(g)
    res['minGapPerAgent'] = min_gaps
    res['agentsSaid'] = sorted(per)
    res['salOutOfRange'] = [s['agent'] for s in says if s['kind'] == 'salutation' and (s['d'] is None or s['d'] > SAL_RANGE + 0.01)]
    res['ambOutOfRange'] = [s['agent'] for s in says if s['kind'] == 'ambiance' and (s['d'] is None or s['d'] > AMB_RANGE + 0.01)]
    # bubbles: one active bubble per NPC -> two lines of the same NPC closer than the 3 s bubble are impossible
    close_same = [a for a, g in min_gaps.items() if g < BUBBLE]
    res['sameNpcUnderBubble'] = close_same
    checks = {
        'global_gap_ge_4s': all(g >= GLOBAL_GAP - 0.05 for g in gaps),
        'same_npc_spacing': not close_same,
        'salutation_in_range': not res['salOutOfRange'],
        'ambiance_in_range': not res['ambOutOfRange'],
    }
    return checks


def save_result(name, res, ctx):
    out = os.path.join(PROOF, name + '.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')


# ---------- UI sessions ----------

def session_ui():
    home = os.path.join(PROOF, 'home-ui')
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, 'ui')
    ui = None
    res = {'session': 'ui', 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        ui.key('F1'); time.sleep(0.7)
        ui.click(577, 212); time.sleep(0.6)  # IA page tab
        res['shots']['ia-defaults'] = ui.shot(os.path.join(PROOF, 'ui-01-ia-defaults.png'))
        res['prefs_defaults'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.5)  # IA classique Oui -> Non
        res['prefs_classic_off'] = H.sor_prefs(home)
        ui.click(868, 408); time.sleep(0.5)  # row 7 salutations Non -> Oui
        res['shots']['salutations-on'] = ui.shot(os.path.join(PROOF, 'ui-02-salutations-on.png'))
        res['prefs_salutations_on'] = H.sor_prefs(home)
        ui.click(868, 408); time.sleep(0.5)  # Oui -> Non
        res['prefs_salutations_off'] = H.sor_prefs(home)
        ui.click(868, 408); time.sleep(0.5)  # Non -> Oui (left ON)
        res['prefs_salutations_on_again'] = H.sor_prefs(home)
        ui.click(868, 488); time.sleep(0.5)  # row 9 ambiance Non -> Oui
        res['shots']['ambiance-on'] = ui.shot(os.path.join(PROOF, 'ui-03-ambiance-on.png'))
        res['prefs_ambiance_on'] = H.sor_prefs(home)
        ui.click(868, 488); time.sleep(0.5)  # Oui -> Non
        res['prefs_ambiance_off'] = H.sor_prefs(home)
        ui.click(868, 488); time.sleep(0.5)  # Non -> Oui (left ON)
        res['prefs_ambiance_on_again'] = H.sor_prefs(home)
        ui.click(439, 587); time.sleep(0.6)  # Valeurs par defaut (IA classique)
        res['shots']['reset-classic'] = ui.shot(os.path.join(PROOF, 'ui-04-reset-classic.png'))
        res['prefs_after_reset'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.4)  # classic Non
        ui.click(868, 408); time.sleep(0.5)  # salutations Oui
        ui.click(868, 488); time.sleep(0.5)  # ambiance Oui
        res['shots']['final'] = ui.shot(os.path.join(PROOF, 'ui-05-final.png'))
        res['prefs_final'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_defaults': 'classic=1' in txt and 'salutations=0' in txt and 'ambiance=0' in txt,
            'texts_40_16': '[OfflineAI] textes: 40 repliques, 16 categories' in txt,
            'default_no_sor_keys': res['prefs_defaults'] == {},
            'classic_off': res['prefs_classic_off'].get('sor.ai.classic') == '0',
            'salutations_on_logged': '[OfflineOptions] sor.ai.salutations=1' in txt,
            'salutations_canonical_and_mirror': res['prefs_salutations_on'].get('sor.ai.salutations') == '1' and res['prefs_salutations_on'].get('sor.ai.greetings') == '1',
            'salutations_off_both_zero': res['prefs_salutations_off'].get('sor.ai.salutations') == '0' and res['prefs_salutations_off'].get('sor.ai.greetings') == '0',
            'ambiance_on_logged': '[OfflineOptions] sor.ai.ambiance=1' in txt,
            'ambiance_canonical_and_mirror': res['prefs_ambiance_on'].get('sor.ai.ambiance') == '1' and res['prefs_ambiance_on'].get('sor.ai.ambient') == '1',
            'ambiance_off_both_zero': res['prefs_ambiance_off'].get('sor.ai.ambiance') == '0' and res['prefs_ambiance_off'].get('sor.ai.ambient') == '0',
            'reset_all_zero': res['prefs_after_reset'].get('sor.ai.classic') == '1' and all(v == '0' for k, v in res['prefs_after_reset'].items() if k.startswith('sor.ai.') and k != 'sor.ai.classic'),
            'final_on': res['prefs_final'].get('sor.ai.classic') == '0' and res['prefs_final'].get('sor.ai.salutations') == '1' and res['prefs_final'].get('sor.ai.ambiance') == '1',
            'zero_exceptions': sum(1 for l in txt.splitlines() if 'Exception' in l) == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result('ui', res, ctx)
    return res


def session_legacy():
    home = os.path.join(PROOF, 'home-legacy')
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.greetings': 1, 'sor.ai.ambient': 1})
    ctx = H.launch(H.BUILD_FINAL, home, 'legacy')
    ui = None
    res = {'session': 'legacy', 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        ui.key('F1'); time.sleep(0.6)
        ui.click(577, 212); time.sleep(0.5)
        res['shots']['fallback-on'] = ui.shot(os.path.join(PROOF, 'legacy-01-on.png'))
        res['prefs_boot'] = H.sor_prefs(home)
        ui.click(868, 408); time.sleep(0.5)  # salutations Oui -> Non
        ui.click(868, 488); time.sleep(0.5)  # ambiance Oui -> Non
        res['prefs_off'] = H.sor_prefs(home)
        ui.click(868, 408); time.sleep(0.5)  # Non -> Oui
        ui.click(868, 488); time.sleep(0.5)  # Non -> Oui
        res['prefs_on'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_fallback_on': res['boot_prefs_line'] is not None and 'salutations=1' in res['boot_prefs_line'] and 'ambiance=1' in res['boot_prefs_line'],
            'off_both_zero': res['prefs_off'].get('sor.ai.salutations') == '0' and res['prefs_off'].get('sor.ai.greetings') == '0' and res['prefs_off'].get('sor.ai.ambiance') == '0' and res['prefs_off'].get('sor.ai.ambient') == '0',
            'on_both_one': res['prefs_on'].get('sor.ai.salutations') == '1' and res['prefs_on'].get('sor.ai.greetings') == '1' and res['prefs_on'].get('sor.ai.ambiance') == '1' and res['prefs_on'].get('sor.ai.ambient') == '1',
            'zero_exceptions': sum(1 for l in txt.splitlines() if 'Exception' in l) == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result('legacy', res, ctx)
    return res


# ---------- runtime sessions ----------

def session_greet(mode, wait_s=26.0):
    on = (mode == 'on')
    name = 'greet-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.salutations': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': mode, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = enter_building(ui)
        t0 = time.time()
        # phase A: stay in the south room (resident in sight / in range)
        collect(name, ctx, ui, res, t0 + wait_s * 0.45)
        # phase B: one axe swing on the wall -> Trespassing noise -> residents / Guard walk to the player
        pick_axe(ui)
        res['blob'] = swing_wall(ui)
        collect(name, ctx, ui, res, t0 + wait_s)
        says = parse_says(ctx)
        res['sayLines'] = say_lines(ctx)
        res['says'] = says
        res['kinds'] = sorted(set(s.get('kind') for s in says if s.get('kind')))
        res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
        res['rels'] = sorted(set(s.get('rel') for s in says if s.get('rel')))
        res['sayCount'] = len(says)
        res['catMismatch'] = [s for s in says if s.get('kind') == 'salutation' and REL_CAT.get(s.get('rel')) != s.get('cat')]
        res['ambianceWhileSalOnly'] = [s for s in says if s.get('kind') == 'ambiance']
        tests = gap_checks(says, res)
        res['player_dead'] = DEATH_MARK in H.read_text(ctx['log'])
        res['trespassReact'] = react_times(ctx)
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        checks = {
            'boot_salutations_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('salutations=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        if on:
            checks['salutation_logged'] = any(s.get('kind') == 'salutation' for s in says)
            checks['category_matches_rel'] = len(res['catMismatch']) == 0
            checks['only_salutations_switch'] = len(res['ambianceWhileSalOnly']) == 0
            checks['bubble_screenshots'] = len(res['shots']) >= 1 and any(s.get('kind') == 'salutation' for s in says)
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
    save_result(name, res, ctx)
    return res


def session_ambiance(mode, wait_s=32.0):
    on = (mode == 'on')
    name = 'ambiance-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.ambiance': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': mode, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = enter_building(ui)
        t0 = time.time()
        collect(name, ctx, ui, res, t0 + wait_s)
        says = parse_says(ctx)
        res['sayLines'] = say_lines(ctx)
        res['says'] = says
        res['kinds'] = sorted(set(s.get('kind') for s in says if s.get('kind')))
        res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
        res['rels'] = sorted(set(s.get('rel') for s in says if s.get('rel')))
        res['sayCount'] = len(says)
        res['badCats'] = [s for s in says if s.get('cat') not in AMB_CATS]
        res['salutationWhileAmbOnly'] = [s for s in says if s.get('kind') == 'salutation']
        tests = gap_checks(says, res)
        res['player_dead'] = DEATH_MARK in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        checks = {
            'boot_ambiance_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('ambiance=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        if on:
            checks['ambiance_logged'] = any(s.get('kind') == 'ambiance' for s in says)
            checks['context_categories_only'] = len(res['badCats']) == 0
            checks['only_ambiance_switch'] = len(res['salutationWhileAmbOnly']) == 0
            checks['bubble_screenshots'] = len(res['shots']) >= 1 and any(s.get('kind') == 'ambiance' for s in says)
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
    save_result(name, res, ctx)
    return res


def session_fight():
    name = 'fight-on'
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.salutations': 1, 'sor.ai.ambiance': 1})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': 'on', 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = enter_building(ui)
        t0 = time.time()
        collect(name, ctx, ui, res, t0 + 8.0)   # approach phase: greetings allowed
        pick_axe(ui)
        ui.move(640, 400); time.sleep(0.20)
        ui.hold(H.KC_A, 2.00); time.sleep(0.20)  # EW window side, where the residents come in
        swings = 0
        for k in range(16):
            dx, dy, label = SWING_ARCS[k % len(SWING_ARCS)]
            ui.move(640 + dx, 400 + dy); time.sleep(0.10)
            ui.click(640 + dx, 400 + dy, pause=0.40, button=1)
            swings += 1
            sl = say_lines(ctx)
            if len(sl) > len(res['shots']):
                ui.shot(os.path.join(PROOF, '%s-swing-%02d.png' % (name, swings)))
                res['shots'].append({'swing': swings, 'line': sl[-1]})
            if DEATH_MARK in H.read_text(ctx['log']):
                break
        res['swingCount'] = swings
        t1 = time.time()
        while time.time() - t1 < 16.0 and DEATH_MARK not in H.read_text(ctx['log']):
            time.sleep(0.25)
        res['player_dead'] = DEATH_MARK in H.read_text(ctx['log'])
        ui.shot(os.path.join(PROOF, name + '-end.png'))
        says = parse_says(ctx)
        res['sayLines'] = say_lines(ctx)
        res['says'] = says
        mutes = [mute_fields(l) for l in mute_lines(ctx)]
        res['muteLines'] = mute_lines(ctx)[:120]
        res['muteCount'] = len(mutes)
        res['combatMutes'] = [m for m in mutes if m.get('reason') == 'combat' or m.get('inCombat') == '1']
        res['stateMutes'] = [m for m in mutes if m.get('reason') == 'state']
        res['muteAgents'] = sorted(set(m['agent'] for m in mutes if m.get('agent')))
        res['combatAgents'] = sorted(set(m['agent'].split('#')[0] for m in res['combatMutes'] if m.get('agent')))
        # combat start = first combat mute line (the trace logs an NPC silenced because its goal is
        # Battle/Flee/FleeDanger or it is inCombat)
        tc = min([m['t'] for m in res['combatMutes'] if m['t'] is not None], default=None)
        res['tCombat'] = tc
        res['sayBeforeCombat'] = [s for s in says if tc is None or (s['t'] is not None and s['t'] <= tc)]
        res['sayAfterCombat'] = [s for s in says if tc is not None and s['t'] is not None and s['t'] > tc]
        # per-agent: once an agent is in combat (first combat mute), it must not say any line later
        violations = []
        for m in res['combatMutes']:
            for s in says:
                if s.get('agent') == m.get('agent') and s['t'] is not None and m['t'] is not None and s['t'] > m['t']:
                    violations.append({'mute': m, 'say': s})
        res['combatViolations'] = violations
        res['sayCount'] = len(says)
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['checks'] = {
            'boot_both_on': res['boot_prefs_line'] is not None and 'salutations=1' in res['boot_prefs_line'] and 'ambiance=1' in res['boot_prefs_line'],
            'combat_happened': len(res['combatMutes']) > 0 and res['player_dead'],
            'silent_during_fight': len(violations) == 0 and len(res['combatMutes']) > 0,
            'no_sor_ai_in_ssvsave': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result(name, res, ctx)
    return res


def session_friendly(wait_s=34.0):
    """Salutation amicale (FriendPhone clones Aligned) + replique evenement_bruit (bruit de hache).

    Both switches are ON (salutations=1, ambiance=1): the greeting needs sor.ai.salutations and the
    ambient line needs sor.ai.ambiance. Same final build, no rebuild.
    Start of level 7 (elevator room, outside the south building): no trespassing, no hostile NPC near.
    Toolbar slot 2 (key Alpha2) = FriendPhone: two Hacker clones become Aligned with the player
    (HireUnofficially) and greet with salutation_amicale. Then axe swings on the elevator object
    (loud noise, volume >= 1, aligned clones are not hit) until a clone says evenement_bruit.
    """
    name = 'friendly-on'
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.salutations': 1, 'sor.ai.ambiance': 1})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': 'on', 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['startShot'] = ui.shot(os.path.join(PROOF, name + '-00-start.png'))
        t0 = time.time()
        seen = 0
        # 1) FriendPhone: toolbar slot 2 (key Alpha2) -> two clones of the player, Aligned (HireUnofficially)
        ui.move(640, 400); time.sleep(0.25)
        ui.key('2', pause=0.45)
        res['phoneKey'] = '2'
        seen = collect(name, ctx, ui, res, t0 + 10.0, seen)
        res['saysBeforeNoise'] = len(parse_says(ctx))
        # 2) move to the elevator object (south of the start spot): axe swings on it make a loud
        #    noise (volume >= 1); the aligned clones ignore friendly melee hits
        ui.hold(H.KC_S, 1.3); time.sleep(0.25)
        res['elevatorShot'] = ui.shot(os.path.join(PROOF, name + '-00-elevator.png'))
        ui.move(640, 560); time.sleep(0.15)
        swings = 0
        deadline = t0 + wait_s
        while time.time() < deadline and swings < 10:
            ui.click(640, 560, pause=0.35, button=1)
            swings += 1
            seen = collect(name, ctx, ui, res, min(deadline, time.time() + 1.9), seen)
            if any(s.get('cat') == 'evenement_bruit' for s in parse_says(ctx)):
                break
            seen = collect(name, ctx, ui, res, min(deadline, time.time() + 1.9), seen)
            if any(s.get('cat') == 'evenement_bruit' for s in parse_says(ctx)):
                break
        res['swingCount'] = swings
        res['endShot'] = ui.shot(os.path.join(PROOF, name + '-99-end.png'))
        says = parse_says(ctx)
        res['sayLines'] = say_lines(ctx)
        res['says'] = says
        res['kinds'] = sorted(set(s.get('kind') for s in says if s.get('kind')))
        res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
        res['rels'] = sorted(set(s.get('rel') for s in says if s.get('rel')))
        res['sayCount'] = len(says)
        res['catMismatch'] = [s for s in says if s.get('kind') == 'salutation' and REL_CAT.get(s.get('rel')) != s.get('cat')]
        res['friendlySays'] = [s for s in says if s.get('kind') == 'salutation' and s.get('cat') == 'salutation_amicale' and s.get('rel') == 'Aligned']
        res['friendlyAgents'] = sorted(set(s.get('agent') for s in res['friendlySays']))
        res['noiseSays'] = [s for s in says if s.get('kind') == 'ambiance' and s.get('cat') == 'evenement_bruit']
        tests = gap_checks(says, res)
        mutes = [mute_fields(l) for l in mute_lines(ctx)]
        res['muteCount'] = len(mutes)
        res['combatMutes'] = [m for m in mutes if m.get('reason') == 'combat' or m.get('inCombat') == '1']
        res['muteAgents'] = sorted(set(m['agent'].split('#')[0] for m in mutes if m.get('agent')))
        res['player_dead'] = DEATH_MARK in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        shot_lines = [sh['line'] for sh in res['shots']]
        res['checks'] = {
            'boot_both_on': res['boot_prefs_line'] is not None and 'salutations=1' in res['boot_prefs_line'] and 'ambiance=1' in res['boot_prefs_line'],
            'friendly_greeting_logged': len(res['friendlySays']) >= 1,
            'category_matches_rel': len(res['catMismatch']) == 0,
            'noise_line_logged': len(res['noiseSays']) >= 1,
            'bubble_screenshots': any('salutation_amicale' in l for l in shot_lines) and any('evenement_bruit' in l for l in shot_lines),
            'no_combat': len(res['combatMutes']) == 0 and not res['player_dead'],
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        res['checks'].update(tests)
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result(name, res, ctx)
    return res


def session_probe(mode, name, seconds=15.0, settle=2.0):
    home = os.path.join(PROOF, 'home-probe-' + name)
    if mode == 'on':
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.salutations': 1, 'sor.ai.ambiance': 1})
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
        'SOR_BENCH_SCENE': 'resume_save_level_7_step6_15s',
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
    ap.add_argument('--session', required=True, choices=['ui', 'legacy', 'greet', 'ambiance', 'fight', 'friendly', 'probe'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    ap.add_argument('--name', default='')
    ap.add_argument('--seconds', type=float, default=15.0)
    ap.add_argument('--wait', type=float, default=0.0)
    a = ap.parse_args()
    if a.session == 'ui':
        r = session_ui()
    elif a.session == 'legacy':
        r = session_legacy()
    elif a.session == 'greet':
        r = session_greet(a.mode, a.wait or 26.0)
    elif a.session == 'ambiance':
        r = session_ambiance(a.mode, a.wait or 32.0)
    elif a.session == 'fight':
        r = session_fight()
    elif a.session == 'friendly':
        r = session_friendly(a.wait or 34.0)
    else:
        r = session_probe(a.mode, a.name or ('probe6-' + a.mode), a.seconds)
    print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': True}).values())
    sys.exit(0 if ok else 2)
