#!/usr/bin/env python3
"""Step 5 "Laisser passer" harness.

Sessions (headless gamescope 1280x800, isolated HOME seeded from samples/saves):
  ui            : F1 AI page proof for sor.ai.laisserpasser (default 0, toggle, mirror sor.ai.yield,
                  reset "Valeurs par defaut", classic, persist).
  legacy        : sor.ai.yield=1 fallback (canonical key absent) boot + toggle writes both keys.
  corridor --mode on|off [--offset X,Y] [--tag TAG] : level 7 resume, enter the building's south
                  room, make noise (axe on the north wall, noise at the player position) and stay
                  on that spot (or at --offset from the noise point, e.g. -0.61,-0.23: the player
                  then stands IN the walkway, 0.65 u before the noise point, and the Curious walk
                  to the noise point goes through his cell in vanilla).
                  The resident (DrugDealer) sees the trespasser, reports Trespassing at the player
                  position and the resident NPCs / owner Guard walk to that position.
                  ON  : prefs classic=0 + laisserpasser=1 -> the walking NPCs are held in front of
                        the player (<= 1.1 u, trace [OfflineLaisserPasser] hold d=.. dot=.. dest=..
                        moving=..), player position must not drift.
                  OFF : prefs classic=0 (vanilla) -> same walk without any hold line; the trace
                        [OfflineLaisserPasser] near lines (d <= 1.6 u) give the NPC approach and
                        its stop distance to the player (contact/overlap in vanilla, no push).
                  Player world position is tracked through a fixed green-screen blob on screen
                  (the camera follows the player), calibrated on the Trespassing noise position.
  probe --mode on|off --name NAME : PerfProbe run on the measurement build (level 7 resume, 15 s).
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

PROOF = os.environ.get('SOR_YIELD_PROOF', '/tmp/sor-yield-proof')
H.PROOF = PROOF
S = 58.0


def log_lines(ctx):
    return H.read_text(ctx['log']).splitlines()


def hold_lines(ctx):
    return [l.strip() for l in log_lines(ctx) if l.startswith('[OfflineLaisserPasser] hold')]


def near_lines(ctx):
    return [l.strip() for l in log_lines(ctx) if l.startswith('[OfflineLaisserPasser] near')]


def hold_field(line, key):
    try:
        return float(line.split(' ' + key + '=')[1].split(' ')[0])
    except Exception:
        return None


def react_lines(ctx, kind=None):
    out = []
    for l in log_lines(ctx):
        if '[OfflineCuriosite] react' not in l:
            continue
        if kind is not None and ('type=' + kind) not in l and not ('type=' + kind + ' ') in l:
            continue
        out.append(l.strip())
    return out


def parse_xy(line, key):
    if key not in line:
        return None
    try:
        a = line.split(key)[1].split(')')[0].split(',')
        return (float(a[0]), float(a[1]))
    except Exception:
        return None


def boot_level7(ctx, home, tag):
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
    # enter south room, approach north pane row (same prefix as step 4)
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


# ---------- UI sessions ----------

def session_ui():
    home = os.path.join(PROOF, 'home-ui')
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, 'ui')
    ui = None
    res = {'session': 'ui', 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx, home, 'ui')
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        ui.key('F1'); time.sleep(0.7)
        ui.click(577, 212); time.sleep(0.6)  # IA page tab
        res['shots']['ia-defaults'] = ui.shot(os.path.join(PROOF, 'ui-01-ia-defaults.png'))
        res['prefs_defaults'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.5)  # IA classique Oui -> Non
        res['prefs_classic_off'] = H.sor_prefs(home)
        ui.click(868, 288); time.sleep(0.5)  # row 4 laisser passer Non -> Oui
        res['shots']['yield-on'] = ui.shot(os.path.join(PROOF, 'ui-02-laisserpasser-on.png'))
        res['prefs_yield_on'] = H.sor_prefs(home)
        ui.click(868, 288); time.sleep(0.5)  # Oui -> Non
        res['prefs_yield_off'] = H.sor_prefs(home)
        ui.click(868, 288); time.sleep(0.5)  # Non -> Oui (left ON)
        res['prefs_yield_on_again'] = H.sor_prefs(home)
        ui.click(439, 587); time.sleep(0.6)  # Valeurs par defaut (IA classique)
        res['shots']['reset-classic'] = ui.shot(os.path.join(PROOF, 'ui-03-reset-classic.png'))
        res['prefs_after_reset'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.4)  # classic Non
        ui.click(868, 288); time.sleep(0.5)  # laisser passer Oui
        res['shots']['final'] = ui.shot(os.path.join(PROOF, 'ui-04-final.png'))
        res['prefs_final'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_defaults': 'classic=1' in txt and 'laisserpasser=0' in txt,
            'texts_40_16': '[OfflineAI] textes: 40 repliques, 16 categories' in txt,
            'default_no_sor_keys': res['prefs_defaults'] == {},
            'classic_off': res['prefs_classic_off'].get('sor.ai.classic') == '0',
            'on_logged': '[OfflineOptions] sor.ai.laisserpasser=1' in txt,
            'on_canonical_and_mirror': res['prefs_yield_on'].get('sor.ai.laisserpasser') == '1' and res['prefs_yield_on'].get('sor.ai.yield') == '1',
            'off_both_zero': res['prefs_yield_off'].get('sor.ai.laisserpasser') == '0' and res['prefs_yield_off'].get('sor.ai.yield') == '0',
            'reset_all_zero': res['prefs_after_reset'].get('sor.ai.classic') == '1' and all(v == '0' for k, v in res['prefs_after_reset'].items() if k.startswith('sor.ai.') and k != 'sor.ai.classic'),
            'final_on': res['prefs_final'].get('sor.ai.classic') == '0' and res['prefs_final'].get('sor.ai.laisserpasser') == '1',
            'zero_exceptions': sum(1 for l in txt.splitlines() if 'Exception' in l) == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    return res


def session_legacy():
    home = os.path.join(PROOF, 'home-legacy')
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.yield': 1})
    ctx = H.launch(H.BUILD_FINAL, home, 'legacy')
    ui = None
    res = {'session': 'legacy', 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx, home, 'legacy')
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        ui.key('F1'); time.sleep(0.6)
        ui.click(577, 212); time.sleep(0.5)
        res['shots']['fallback-on'] = ui.shot(os.path.join(PROOF, 'legacy-01-on.png'))
        res['prefs_boot'] = H.sor_prefs(home)
        ui.click(868, 288); time.sleep(0.5)  # Oui -> Non
        res['prefs_off'] = H.sor_prefs(home)
        ui.click(868, 288); time.sleep(0.5)  # Non -> Oui
        res['prefs_on'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_fallback_on': res['boot_prefs_line'] is not None and 'laisserpasser=1' in res['boot_prefs_line'],
            'off_both_zero': res['prefs_off'].get('sor.ai.laisserpasser') == '0' and res['prefs_off'].get('sor.ai.yield') == '0',
            'on_both_one': res['prefs_on'].get('sor.ai.laisserpasser') == '1' and res['prefs_on'].get('sor.ai.yield') == '1',
            'zero_exceptions': sum(1 for l in txt.splitlines() if 'Exception' in l) == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    return res


# ---------- corridor / door session ----------

def session_corridor(mode, wait_s=34.0, offset=(0.0, 0.0), tag=''):
    on = (mode == 'on')
    name = 'corridor-' + mode + tag
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.laisserpasser': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': mode, 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx, home, name)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = enter_building(ui)
        res['shots']['room'] = ui.shot(os.path.join(PROOF, name + '-01-room.png'))
        # make a noise in the room (axe swing at the north wall, same gesture as step 4) so the
        # resident reports Trespassing at the player position and the owner Guard walks to it.
        pick_axe(ui)
        b0 = blob_find(ui, None)
        res['blob0'] = b0
        if b0:
            ui.move(b0[0] - 16, b0[1] + 118); time.sleep(0.25)
            ui.click(b0[0] - 16, b0[1] + 118, pause=0.10, button=1)
        # wait for the Trespassing react (= player position) and anchor the fixed world blob on it
        t0 = time.time()
        anchor = None
        last = b0
        while time.time() - t0 < 14 and anchor is None:
            for l in react_lines(ctx, 'Trespassing'):
                xy = parse_xy(l, 'noise=(')
                if xy:
                    bb = blob_find(ui, last)
                    if bb:
                        last = bb
                        anchor = (bb[0], bb[1], xy[0], xy[1])
                    break
            time.sleep(0.30)
        res['anchor'] = list(anchor) if anchor else None
        res['blob1'] = last
        print('anchor', anchor, 'blob', last, 'reacts', len(react_lines(ctx)), flush=True)

        def wpos():
            nonlocal last
            bb = blob_find(ui, last)
            if bb is None or anchor is None:
                return None
            last = bb
            return (anchor[2] + (anchor[0] - bb[0]) / S, anchor[3] + (bb[1] - anchor[1]) / S)

        # keep the player on the noise spot: the residents path to that point (they must reach it
        # through the player).
        reloc = []
        if anchor is not None:
            tx, ty = anchor[2] + offset[0], anchor[3] + offset[1]  # spot / offset of the noise point
            for it in range(12):
                p = wpos()
                if p is None:
                    break
                reloc.append([it, round(p[0], 3), round(p[1], 3)])
                dx = tx - p[0]; dy = ty - p[1]
                if abs(dx) <= 0.12 and abs(dy) <= 0.12:
                    break
                if abs(dy) > 0.15:
                    ui.hold(H.KC_S if dy < 0 else H.KC_W, max(0.05, min(0.22, abs(dy) / 4.0 * 0.85)))
                    time.sleep(0.28)
                    p = wpos()
                    if p is None:
                        break
                    dx = tx - p[0]; dy = ty - p[1]
                if abs(dx) > 0.15:
                    ui.hold(H.KC_A if dx < 0 else H.KC_D, max(0.05, min(0.22, abs(dx) / 4.0 * 0.85)))
                    time.sleep(0.28)
            ui.move(640, 400); time.sleep(0.55)
        res['reloc'] = reloc
        res['posAtWindow'] = None
        p_w = wpos()
        if p_w is not None:
            res['posAtWindow'] = [round(p_w[0], 3), round(p_w[1], 3)]
        print('reloc', reloc, 'at', res['posAtWindow'], flush=True)

        track = []
        t_start = time.time()
        shot_at = 0
        while time.time() - t_start < wait_s:
            el = round(time.time() - t_start, 2)
            bb = blob_find(ui, last)
            if bb is not None:
                last = bb
            wp = None
            if last is not None and anchor is not None:
                wp = (round(anchor[2] + (anchor[0] - last[0]) / S, 3), round(anchor[3] + (last[1] - anchor[1]) / S, 3))
            track.append([el, None if last is None else last[0], None if last is None else last[1], wp[0] if wp else None, wp[1] if wp else None, len(hold_lines(ctx))])
            n = len(hold_lines(ctx))
            if shot_at == 0 and n > 0 and el > 1.0:
                res['shots']['hold'] = ui.shot(os.path.join(PROOF, name + '-02-hold.png'))
                shot_at = 1
            if shot_at == 1 and n >= 3:
                res['shots']['hold3'] = ui.shot(os.path.join(PROOF, name + '-03-hold3.png'))
                shot_at = 2
            time.sleep(0.45)
        res['shots']['end'] = ui.shot(os.path.join(PROOF, name + '-04-end.png'))
        res['track'] = track
        px = [t for t in track if t[1] is not None]
        res['trackSamples'] = len(track)
        res['trackPosSamples'] = len(px)
        if px:
            x0, y0 = px[0][1], px[0][2]
            res['startScreen'] = [x0, y0]
            ex, ey = px[-1][1], px[-1][2]
            res['endScreen'] = [ex, ey]
            res['maxScreenDispPx'] = round(max(((t[1] - x0) ** 2 + (t[2] - y0) ** 2) ** 0.5 for t in px), 2)
            res['maxDisplacement'] = round(res['maxScreenDispPx'] / S, 3)
            jumps = []
            for i in range(1, len(px)):
                d = ((px[i][1] - px[i - 1][1]) ** 2 + (px[i][2] - px[i - 1][2]) ** 2) ** 0.5
                jumps.append([px[i][0], round(d / S, 3)])
            res['maxStepPerSample'] = max(j[1] for j in jumps) if jumps else 0.0
            res['bigSteps'] = [j for j in jumps if j[1] > 0.12]
            res['jitterMeanStep'] = round(sum(j[1] for j in jumps) / len(jumps), 4) if jumps else 0.0
            wpx = [t for t in track if t[3] is not None]
            if wpx:
                res['worldPosStart'] = [wpx[0][3], wpx[0][4]]
                res['worldPosEnd'] = [wpx[-1][3], wpx[-1][4]]
                res['worldMaxDisplacement'] = round(max(((t[3] - wpx[0][3]) ** 2 + (t[4] - wpx[0][4]) ** 2) ** 0.5 for t in wpx), 3)
        # displacement until the first big step (the fight with the owner Guard starts there)
        t_fight = None
        if px:
            for j in jumps:
                if j[1] > 0.35:
                    t_fight = j[0]
                    break
            res['tFirstBigStep'] = t_fight
            pre = [t for t in px if t_fight is None or t[0] < t_fight]
            if pre:
                x0, y0 = pre[0][1], pre[0][2]
                res['maxDispBeforeFight'] = round(max(((t[1] - x0) ** 2 + (t[2] - y0) ** 2) ** 0.5 for t in pre) / S, 3)
                w0 = [t for t in pre if t[3] is not None]
                if w0:
                    res['maxWorldDispBeforeFight'] = round(max(((t[3] - w0[0][3]) ** 2 + (t[4] - w0[0][4]) ** 2) ** 0.5 for t in w0), 3)
            # displacement in the first 8 s (approach window of the residents)
            early = [t for t in px if t[0] <= 8.0]
            if early:
                x0, y0 = early[0][1], early[0][2]
                res['maxDispFirst8s'] = round(max(((t[1] - x0) ** 2 + (t[2] - y0) ** 2) ** 0.5 for t in early) / S, 3)
        res['minDistHold'] = None
        if holds := hold_lines(ctx):
            t2 = [t for t in track if t[3] is not None]
            best = None
            for l in holds:
                hp = parse_xy(l, 'pos=(')
                if hp and t2:
                    dmin = min((((t[3] - hp[0]) ** 2 + (t[4] - hp[1]) ** 2) ** 0.5) for t in t2)
                    if best is None or dmin < best:
                        best = dmin
            if best is not None:
                res['minDistHold'] = round(best, 3)
        res['holdCount'] = len(holds)
        res['holds'] = holds[:400]
        res['holdAgents'] = sorted(set(l.split('agent=')[1].split('#')[0] for l in holds if 'agent=' in l))
        # v3 check: a hold counts as "walker" only when the NPC was walking (moving=1) ahead of contact
        # (d > 0.8 u) and before the fight started. The trace t= is the game clock (Time.time); the
        # track clock (track[i][0]) is seconds since tracking start. Align both clocks through the hold
        # counter recorded in each track sample (track[i][5] = holds seen so far): hold c-1 happened at
        # or before offset+el_i (lower bound of offset) and after offset+el_{i-1} (upper bound).
        off_lb = off_ub = None
        if holds:
            seen = 0
            for i, t in enumerate(track):
                c = min(int(t[5]), len(holds))
                if c > seen:
                    th = hold_field(holds[c - 1], 't')
                    if th is not None:
                        lb = th - t[0]
                        off_lb = lb if off_lb is None else max(off_lb, lb)
                        if i > 0:
                            ub = th - track[i - 1][0]
                            off_ub = ub if off_ub is None else min(off_ub, ub)
                    seen = c
        res['clockOffsetLower'] = None if off_lb is None else round(off_lb, 3)
        res['clockOffsetUpper'] = None if off_ub is None else round(off_ub, 3)
        t_fight_game = None if (t_fight is None or off_lb is None) else round(off_lb + t_fight, 3)
        res['tFirstBigStepGameLower'] = t_fight_game
        walker = [l for l in holds if ' moving=1' in l
                  and (hold_field(l, 'd') or 0) > 0.8
                  and (t_fight_game is None or (hold_field(l, 't') is not None and hold_field(l, 't') < t_fight_game))]
        res['holdWalkerLines'] = walker[:60]
        res['holdWalkerAgents'] = sorted(set(l.split('agent=')[1].split('#')[0] for l in walker if 'agent=' in l))
        wd = [x for x in (hold_field(l, 'd') for l in walker) if x is not None]
        res['holdWalkerDMin'] = min(wd) if wd else None
        res['holdWalkerDMax'] = max(wd) if wd else None
        near = near_lines(ctx)
        res['nearCount'] = len(near)
        res['near'] = near[:400]
        hd = [x for x in (hold_field(l, 'd') for l in holds) if x is not None]
        res['holdDMin'] = min(hd) if hd else None
        res['holdDMax'] = max(hd) if hd else None
        res['holdMoving'] = sorted(set(l.split(' moving=')[1].split()[0] for l in holds if ' moving=' in l))
        res['holdDotMin'] = min([x for x in (hold_field(l, 'dot') for l in holds) if x is not None]) if holds else None
        nd = {}
        for l in near:
            if 'agent=' not in l:
                continue
            ag = l.split('agent=')[1].split('#')[0]
            dv = hold_field(l, 'd')
            if dv is not None and dv < nd.get(ag, 99.0):
                nd[ag] = dv
        res['nearMinD'] = nd
        res['nearMinAll'] = min(nd.values()) if nd else None
        res['reacts'] = react_lines(ctx)
        res['tresspassReact'] = [l for l in res['reacts'] if 'Trespassing' in l]
        res['player_dead'] = 'SetupDeath: Playerr' in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_unchanged'] = res['ssvsave_after_load'] == res['ssvsave_after']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['extras'] = [l.strip() for l in txt.splitlines() if ('Offline' in l and ('Curiosite' not in l and 'LaisserPasser' not in l and 'prefs' not in l and 'textes' not in l))][:20]
        res['checks'] = {
            'boot_yield_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('laisserpasser=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'anchor': anchor is not None,
            'track_samples': len(px) >= 20,
            'ssvsave_no_sor_ai': bool(res.get('ssvsave_no_sor_ai')),
            'zero_exceptions': res['exception_count'] == 0,
            'hold_logged': (len(holds) > 0) if on else (len(holds) == 0),
        }
        if px and res.get('maxDispBeforeFight') is not None:
            if on:
                res['checks']['player_not_pushed_before_fight'] = res['maxDispBeforeFight'] < 0.45
                res['checks']['hold_walker_moving'] = len(res['holdWalkerAgents']) > 0
            else:
                res['checks']['vanilla_no_hold'] = len(holds) == 0
                if offset != (0.0, 0.0):
                    res['checks']['vanilla_reaches_contact'] = res['nearMinAll'] is not None and res['nearMinAll'] <= 0.45
                res['checks']['vanilla_player_static'] = res['maxDispBeforeFight'] < 0.45
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    out = os.path.join(PROOF, name + '.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    return res


def session_probe(mode, name, seconds=15.0, settle=2.0):
    home = os.path.join(PROOF, 'home-probe-' + name)
    if mode == 'on':
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.laisserpasser': 1})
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
        'SOR_BENCH_SCENE': 'resume_save_level_7_step5_15s',
    }
    ctx = H.launch(H.BUILD_MEASURE, home, name, extra_env=env)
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
        res['exceptions'] = sum(1 for l in H.read_text(ctx['log']).splitlines() if 'Exception' in l)
        res['prefs_boot_line'] = next((l.strip() for l in H.read_text(ctx['log']).splitlines() if '[OfflineAI] prefs' in l), None)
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
    ap.add_argument('--session', required=True, choices=['ui', 'legacy', 'corridor', 'probe'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    ap.add_argument('--name', default='')
    ap.add_argument('--seconds', type=float, default=15.0)
    ap.add_argument('--wait', type=float, default=34.0)
    ap.add_argument('--offset', default='0,0')
    ap.add_argument('--tag', default='')
    a = ap.parse_args()
    if a.session == 'ui':
        r = session_ui()
    elif a.session == 'legacy':
        r = session_legacy()
    elif a.session == 'corridor':
        off = tuple(float(v) for v in a.offset.split(','))
        r = session_corridor(a.mode, a.wait, off, a.tag)
    else:
        r = session_probe(a.mode, a.name or ('probe-' + a.mode), a.seconds)
    print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': True}).values())
    sys.exit(0 if ok else 2)
