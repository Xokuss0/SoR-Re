#!/usr/bin/env python3
"""Step 4 "Alerte de gang sur temoignage" harness.

Sessions (headless gamescope 1280x800, isolated HOME seeded from samples/saves):
  ui            : F1 AI page proof for sor.ai.temoignage (default 0, toggle, mirror, reset, persist).
  legacy        : sor.ai.gangAlert=1 fallback (canonical key absent) boot + toggle writes both keys.
  crime --mode on|off : level 7 resume, enter the gang building, fixed key path west to the EW window
                  (45.44,24.60) where the Thief comes into the room, then an axe sweep around the
                  window side while the residents walk to the player (crime in front of a witness).
                  ON  : prefs classic=0 + temoignage=1.
                  OFF : prefs classic=0 (vanilla).
                  .ssvsave : a sampler keeps the last snapshot read while the player is alive (polled
                  until SetupDeath), compared to the post-load snapshot -> check ssvsave_intact ; the
                  files changed after the death (game autosave) go to ssvsave_after_death_changes ;
                  ssvsave_no_sor_ai scans the 3 snapshots.
  gang --mode on|off : level 10 (save patch curLevel 9 -> theme 3 "Mafia", real gangs gang != 0 + gangMembers).
                  Noise sonar (melee swing on the wall, noise vol 1 = 7.4 u) + [OfflineCuriosite] react traces
                  locate the Mafia, minimap-arrow servo walks the player to the gang, then unarmed hits
                  (crime) in front of the witness. ON: [OfflineTemoignage] member/alert/witness lines +
                  hostile count before/after. OFF: no temoignage trace, vanilla HurtFriendCheck2 lines
                  (the whole aligned Mafia reacts).
  probe --mode on|off --name NAME : PerfProbe run on the measurement build (level 7 resume, 15 s).
"""
import argparse
import json
import os
import re
import struct
import sys
import threading
import time
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness'))
import ai_curio_harness as H

PROOF = os.environ.get('SOR_TEMO_PROOF', '/tmp/sor-temoignage-proof')
H.PROOF = PROOF
DEATH_MARK = 'SetupDeath: Playerr'  # game log line when the player dies


def log_lines(ctx):
    return H.read_text(ctx['log']).splitlines()


def shots(ctx):
    return [l for l in log_lines(ctx) if l.startswith('[OfflineTemoignage]')]


def hates(ctx):
    out = []
    for l in log_lines(ctx):
        if l.startswith('SETRELHATE:') or l.startswith('ADDRELHATE:'):
            out.append(l.strip())
    return out


def uniq_hated_names(ctx):
    names = []
    for l in hates(ctx):
        m = re.match(r'(?:SETRELHATE|ADDRELHATE): ([A-Za-z0-9_]+) \(', l)
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return names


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
                if (r + g + b) / 3.0 > 110: n += 1
        f = n / (18 * 120.0)
        if f > 0.08: seen = True
        if seen and f < 0.05:
            done = True; break
        time.sleep(0.04)
    time.sleep(0.75)
    # enter south room, approach north pane row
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


# ---------- fixed path + axe sweep ----------

SWING_ARCS = [(-42, 42, 'SW'), (0, 56, 'S'), (-56, 0, 'W'), (40, 42, 'SE'),
              (-40, -40, 'NW'), (0, -56, 'N'), (56, 0, 'E'), (40, -40, 'NE')]


def fixed_path_to_thief(ui):
    """Fixed key path (no blob tracking, no menu): from the entry gap (48.78, 25.35) walk west until
    the west wall, next to the EW window (45.44, 24.60) where the Thief comes into the room."""
    ui.move(640, 400); time.sleep(0.20)
    ui.hold(H.KC_A, 2.00); time.sleep(0.20)
    ui.move(640, 400); time.sleep(0.20)


def swing_loop(ui, ctx, swings=14):
    """Swing the axe around the player (window side first) while the residents walk to the player.
    Stops early when the player dies. One line per swing: [index, direction, new hate lines, new
    [OfflineTemoignage] lines] since the start of the loop (raw log deltas: they include the
    Trespassing crime lines, not only the axe hits)."""
    out = []
    h0 = len(hates(ctx)); w0 = len(shots(ctx))
    for k in range(swings):
        dx, dy, label = SWING_ARCS[k % len(SWING_ARCS)]
        ui.move(640 + dx, 400 + dy); time.sleep(0.10)
        ui.click(640 + dx, 400 + dy, pause=0.40, button=1)
        out.append([k, label, len(hates(ctx)) - h0, len(shots(ctx)) - w0])
        if DEATH_MARK in H.read_text(ctx['log']):
            break
    ui.move(640, 400); time.sleep(0.15)
    return out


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
        ui.click(868, 368); time.sleep(0.5)  # row 6 temoignage Non -> Oui
        res['shots']['temoignage-on'] = ui.shot(os.path.join(PROOF, 'ui-02-temoignage-on.png'))
        res['prefs_temoignage_on'] = H.sor_prefs(home)
        ui.click(868, 368); time.sleep(0.5)  # Oui -> Non
        res['prefs_temoignage_off'] = H.sor_prefs(home)
        ui.click(868, 368); time.sleep(0.5)  # Non -> Oui (left ON)
        res['prefs_temoignage_on_again'] = H.sor_prefs(home)
        ui.click(439, 587); time.sleep(0.6)  # IA classique (tout a Non)
        res['shots']['reset-classic'] = ui.shot(os.path.join(PROOF, 'ui-03-reset-classic.png'))
        res['prefs_after_reset'] = H.sor_prefs(home)
        ui.click(868, 528); time.sleep(0.4)  # classic Non
        ui.click(868, 368); time.sleep(0.5)  # temoignage Oui
        res['shots']['final'] = ui.shot(os.path.join(PROOF, 'ui-04-final.png'))
        res['prefs_final'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_defaults': 'classic=1' in txt and 'temoignage=0' in txt,
            'texts_40_16': '[OfflineAI] textes: 40 repliques, 16 categories' in txt,
            'default_no_sor_keys': res['prefs_defaults'] == {},
            'classic_off': res['prefs_classic_off'].get('sor.ai.classic') == '0',
            'on_logged': '[OfflineOptions] sor.ai.temoignage=1' in txt,
            'on_canonical_and_mirror': res['prefs_temoignage_on'].get('sor.ai.temoignage') == '1' and res['prefs_temoignage_on'].get('sor.ai.gangAlert') == '1',
            'off_both_zero': res['prefs_temoignage_off'].get('sor.ai.temoignage') == '0' and res['prefs_temoignage_off'].get('sor.ai.gangAlert') == '0',
            'reset_all_zero': res['prefs_after_reset'].get('sor.ai.classic') == '1' and all(v == '0' for k, v in res['prefs_after_reset'].items() if k.startswith('sor.ai.') and k != 'sor.ai.classic'),
            'final_on': res['prefs_final'].get('sor.ai.classic') == '0' and res['prefs_final'].get('sor.ai.temoignage') == '1',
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
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.gangAlert': 1})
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
        ui.click(868, 368); time.sleep(0.5)  # Oui -> Non
        res['prefs_off'] = H.sor_prefs(home)
        ui.click(868, 368); time.sleep(0.5)
        res['prefs_on'] = H.sor_prefs(home)
        txt = H.read_text(ctx['log'])
        res['checks'] = {
            'boot_fallback_on': res['boot_prefs_line'] is not None and 'temoignage=1' in res['boot_prefs_line'],
            'off_both_zero': res['prefs_off'].get('sor.ai.temoignage') == '0' and res['prefs_off'].get('sor.ai.gangAlert') == '0',
            'on_both_one': res['prefs_on'].get('sor.ai.temoignage') == '1' and res['prefs_on'].get('sor.ai.gangAlert') == '1',
            'zero_exceptions': sum(1 for l in txt.splitlines() if 'Exception' in l) == 0,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    return res


# ---------- crime session ----------

def session_crime(mode):
    on = (mode == 'on')
    name = 'crime-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.temoignage': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'mode': mode, 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        ui = boot_level7(ctx, home, name)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        # The game autosaves after the player death (SavedGame.ssvsave, GameUnlocks.ssvsave). Keep the
        # last snapshot read while the player is alive, compared to the after-load snapshot
        # (ssvsave_intact); the post-death snapshot only lists the files the autosave changed.
        alive = {'stop': False, 'last': None, 'n': 0}

        def _alive_sampler():
            while not alive['stop'] and DEATH_MARK not in H.read_text(ctx['log']):
                snap = H.ssvsave_snapshot(home)
                if snap and DEATH_MARK not in H.read_text(ctx['log']):
                    alive['last'] = snap
                    alive['n'] += 1
                time.sleep(0.25)

        sampler = threading.Thread(target=_alive_sampler, daemon=True)
        sampler.start()
        enter_building(ui)
        res['shots']['room'] = ui.shot(os.path.join(PROOF, name + '-01-room.png'))
        pick_axe(ui)
        # fixed path to the EW window (45.44,24.60), where the Thief comes into the room
        fixed_path_to_thief(ui)
        res['fixedPath'] = 'entry gap (48.78,25.35) -> west wall / EW window 45.44,24.60 : hold A 2.00 s'
        res['shots']['path'] = ui.shot(os.path.join(PROOF, name + '-02-path.png'))
        # the residents (Thief, DrugDealer) walk to the player: axe sweep around the window side
        res['swingLog'] = swing_loop(ui, ctx)
        res['swingCount'] = len(res['swingLog'])
        res['shots']['swing'] = ui.shot(os.path.join(PROOF, name + '-03-swing.png'))
        for j, d in enumerate([0.6, 1.0]):
            time.sleep(d)
            res['shots']['after%d' % (j + 1)] = ui.shot(os.path.join(PROOF, name + '-04-after%d.png' % (j + 1)))
        txt = H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        alive['stop'] = True
        sampler.join(timeout=3.0)
        res['ssvsave_before_death'] = alive['last']
        res['ssvsave_samples_alive'] = alive['n']
        res['ssvsave_intact'] = res['ssvsave_before_death'] == res['ssvsave_after_load']
        # expected: saves/game/SavedGame.ssvsave, saves/unlocks/GameUnlocks.ssvsave (game autosave after death);
        # empty when the player is still alive at the end (OFF run)
        res['ssvsave_after_death_changes'] = sorted(
            k for k in set(res['ssvsave_after_load']) | set(res['ssvsave_after'])
            if res['ssvsave_after_load'].get(k, {}).get('sha256') != res['ssvsave_after'].get(k, {}).get('sha256'))
        res['ssvsave_no_sor_ai'] = not any(
            v['contains_sor_ai']
            for snap in (res['ssvsave_after_load'], res['ssvsave_before_death'] or {}, res['ssvsave_after'])
            for v in snap.values())
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['player_dead'] = DEATH_MARK in txt
        res['hates'] = hates(ctx)
        res['hatedNames'] = uniq_hated_names(ctx)
        res['temoignageLines'] = shots(ctx)
        res['temoignageAlerts'] = [l for l in shots(ctx) if '] alert ' in l]
        res['temoignageMembers'] = [l for l in shots(ctx) if '] member ' in l]
        res['temoignageWitness'] = [l for l in shots(ctx) if '] witness ' in l]
        res['hateFriendLines'] = [l.strip() for l in txt.splitlines() if 'HurtFriendCheck' in l]
        res['tresspassReact'] = [l.strip() for l in txt.splitlines() if '[OfflineCuriosite] react' in l and 'Trespassing' in l][:8]
        res['checks'] = {
            'boot_temoignage_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('temoignage=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'ssvsave_intact': bool(res.get('ssvsave_intact')),
            'ssvsave_no_sor_ai': bool(res.get('ssvsave_no_sor_ai')),
            'zero_exceptions': res['exception_count'] == 0,
        }
        if on:
            res['checks']['witness_alert_logged'] = len(res['temoignageWitness']) > 0
        else:
            res['checks']['no_temoignage_trace_off'] = len(shots(ctx)) == 0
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


# ---------- gang session (level 10, theme 3 = Mafia) ----------

SAVE_TRIPLE = struct.pack('<iii', 6, 6, 6) + b'\x00' + struct.pack('<i', 1) + b'\x00'
SAVE_PATCH_LEVEL = 9  # curLevel/curLevelEndless/curLevelActual -> level 10 (theme 3, 'Loading Mafia')
REACT_RX = re.compile(r'\[OfflineCuriosite\] react t=([\d.]+) mode=(\w+) agent=([A-Za-z0-9]+)#(-?\d+) '
                      r'pos=\(([\d.-]+),([\d.-]+)\) noise=\(([\d.-]+),([\d.-]+)\) dist=([\d.]+)')
KC = {'w': H.KC_W, 'a': H.KC_A, 's': H.KC_S, 'd': H.KC_D}


def patch_save_level(home, level=SAVE_PATCH_LEVEL):
    """The sample save stores curLevel=6 (-> level 7, no gang at all). Rewrite the triple to 9 so the game
    loads level 10 (theme 3, 'Loading Mafia'): Mafia gangs with gang != 0 and gangMembers."""
    p = os.path.join(home, '.config/unity3d/Streets of Rogue/Streets of Rogue/CloudData/SavedGame.dat')
    b = bytearray(open(p, 'rb').read())
    i = b.find(SAVE_TRIPLE)
    if i < 0 or b.find(SAVE_TRIPLE, i + 1) >= 0:
        raise RuntimeError('save triple curLevel not found / not unique')
    b[i:i + 12] = struct.pack('<iii', level, level, level)
    with open(p, 'wb') as f:
        f.write(b)
    return i


def player_pos(ui):
    """Player position from the minimap arrow (light-blue blob in the 160x160 panel at 1098,49; 1.5625 px/u)."""
    ui.d.sync()
    raw = ui.win.get_image(1098, 49, 160, 160, ui.X.ZPixmap, 0xFFFFFFFF).data
    im = Image.frombytes('RGB', (160, 160), raw, 'raw', 'BGRX')
    px = im.load()
    pts = set()
    for y in range(160):
        for x in range(160):
            r, g, b = px[x, y]
            if b >= 240 and r <= 220 and g <= 220 and abs(r - g) <= 25:
                pts.add((x, y))
    best = []
    left = set(pts)
    while left:
        stack = [left.pop()]
        comp = []
        while stack:
            p = stack.pop()
            comp.append(p)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (p[0] + dx, p[1] + dy)
                    if q in left:
                        left.remove(q)
                        stack.append(q)
        if len(comp) > len(best):
            best = comp
    # the red quest marker can cover part of the arrow: fall back to all arrow-coloured pixels
    if len(best) < 25:
        if len(pts) < 6:
            return None
        best = list(pts)
    cx = sum(p[0] for p in best) / len(best)
    cy = sum(p[1] for p in best) / len(best)
    return [round(cx / 1.5625 - 0.7, 2), round(102.4 - cy / 1.5625 + 0.75, 2)]


def _new_lines(ctx, seen):
    out = []
    for l in log_lines(ctx):
        if l in seen:
            continue
        if ('[OfflineTemoignage]' in l or '[OfflineCuriosite] react' in l or 'RELHATE' in l
                or 'HurtFriend' in l or 'SetupDeath' in l or 'Exception' in l):
            seen.add(l)
            out.append(l.strip())
    return out


def _swing(ui, dx, dy, pause=0.32):
    x, y = int(640 + dx * 80), int(385 + dy * 80)
    ui.move(x, y)
    time.sleep(0.06)
    ui.click(x, y, pause=pause, button=1)


def _hold(ui, k, sec):
    ui.hold(KC[k], sec)
    time.sleep(0.12)


def parse_temo(tlines):
    """Group the [OfflineTemoignage] traces by witness call (member/alert lines share the t of their witness line)."""
    wit = {}
    order = []
    kv = []
    for l in tlines:
        body = l.split('] ', 1)[1]
        tok = body.split(' ')
        d = dict(t.split('=', 1) for t in tok[1:] if '=' in t)
        kv.append((tok[0], d))
        if tok[0] == 'witness':
            g = {'t': d.get('t'), 'witness': d.get('witness'), 'gang': int(d.get('gang', 0)), 'criminal': d.get('criminal'),
                 'candidates': int(d.get('candidates', 0)), 'alerted': int(d.get('alerted', 0)), 'members': [], 'alerts': []}
            wit[(d.get('witness'), d.get('t'))] = g
            order.append(g)
    for kind, d in kv:
        g = wit.get((d.get('witness'), d.get('t')))
        if g is None:
            continue
        if kind == 'member':
            g['members'].append({'agent': d.get('agent'), 'dist': float(d.get('dist', 0)), 'los': int(d.get('los', 0)),
                                 'hear': int(d.get('hear', 0)), 'rel': d.get('rel'), 'tattled': int(d.get('tattled', 0)),
                                 'alert': int(d.get('alert', 0))})
        elif kind == 'alert':
            g['alerts'].append({'agent': d.get('agent'), 'dist': float(d.get('dist', 0)), 'via': d.get('via')})
    return order


def _hate_names(lines):
    """Unique hostile PNJ keys, e.g. 'Mafia (1795)' (SETRELHATE is only logged when relHate was 0 before;
    ADDRELHATE = same agent again)."""
    names = []
    for l in lines:
        m = re.match(r'(?:SETRELHATE|ADDRELHATE): ([A-Za-z0-9_]+ \(\d+\)) \(Agent\) - ', l)
        if m and m.group(1) not in names:
            names.append(m.group(1))
    return names


def session_gang(mode):
    on = (mode == 'on')
    name = 'gang-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.temoignage': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    ctx = None
    ui = None
    res = {'session': name, 'mode': mode, 'shots': {}, 'loadAtStart': list(os.getloadavg())}
    try:
        res['savePatchOffset'] = patch_save_level(home)
        ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
        ui = boot_level7(ctx, home, name)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        seen = set(log_lines(ctx))
        res['posStart'] = player_pos(ui)
        # fixed path: level start -> street -> into the club and north-west up to the park / barbecue
        for k, sec in [('s', 1.7), ('s', 1.7), ('d', 1.8), ('d', 1.8), ('w', 2.0), ('d', 0.55)]:
            _hold(ui, k, sec)
        res['posStreet'] = player_pos(ui)
        # noise sonar: one melee swing (left, on the wall) + step north per iteration; a swing that hits
        # makes a noise vol 1 (7.4 u) and every agent that hears it logs [OfflineCuriosite] react pos=(x,y)
        mafia = {}
        scan = []
        for i in range(18):
            _swing(ui, -1, 0)
            time.sleep(0.30)
            lines = _new_lines(ctx, seen)
            found = {}
            for l in lines:
                m = REACT_RX.search(l)
                if m and m.group(3) == 'Mafia':
                    found[m.group(4)] = [float(m.group(5)), float(m.group(6))]
            mafia.update(found)
            scan.append({'i': i, 'pos': player_pos(ui), 'mafia': found})
            if found:
                break
            if any('SetupDeath' in l for l in lines):
                break
            _hold(ui, 'w', 0.45)
        res['sonar'] = scan
        res['mafiaPositions'] = mafia
        res['shots']['sonar'] = ui.shot(os.path.join(PROOF, name + '-01-sonar.png'))
        if mafia:
            target = list(mafia.values())[-1]
            res['target'] = target
            # walk to the target with the minimap arrow (axis steps; blocked axis -> try the other axis once;
            # arrow hidden by the red quest marker -> keep stepping from the last known position)
            last = player_pos(ui) or res.get('posStreet')
            blind = 0
            steps = []
            for _ in range(100):
                p = player_pos(ui)
                if p is None:
                    blind += 1
                    p = last
                else:
                    blind = 0
                    last = p
                if p is None:
                    break
                dx, dy = target[0] - p[0], target[1] - p[1]
                if (dx * dx + dy * dy) ** 0.5 <= 1.15:
                    break
                horiz = abs(dx) > abs(dy)
                if blind >= 3:
                    horiz = not horiz
                    blind = 0
                k = ('d' if dx > 0 else 'a') if horiz else ('w' if dy > 0 else 's')
                k2 = ('w' if dy > 0 else 's') if horiz else ('d' if dx > 0 else 'a')
                _hold(ui, k, 0.20)
                p2 = player_pos(ui)
                moved = None if p2 is None else abs(p2[0] - p[0]) + abs(p2[1] - p[1])
                steps.append({'k': k, 'from': p, 'to': p2, 'moved': moved})
                if p2 is not None:
                    last = p2
                    if moved < 0.12:
                        _hold(ui, k2, 0.25)
            res['approach'] = steps[-8:]
            res['posNear'] = player_pos(ui) or last
            res['shots']['near'] = ui.shot(os.path.join(PROOF, name + '-02-near.png'))
            hate_before = hates(ctx)
            res['hateBefore'] = hate_before
            res['hatedBefore'] = _hate_names(hate_before)
            # the crime: unarmed hits aimed at the Mafia; stop after 4 swings or when the player dies
            hits = []
            for j in range(4):
                p = player_pos(ui) or res.get('posNear') or target
                _swing(ui, target[0] - p[0], target[1] - p[1], pause=0.45)
                time.sleep(0.35)
                lines = _new_lines(ctx, seen)
                hits.append({'i': j, 'temo': sum('Temoignage' in l for l in lines), 'hate': sum('RELHATE' in l for l in lines),
                             'hurt': sum(l.startswith('HurtFriend') for l in lines), 'react': sum('react' in l for l in lines)})
                res['shots']['hit%d' % j] = ui.shot(os.path.join(PROOF, name + '-03-hit%d.png' % j))
                if any('SetupDeath' in l for l in lines):
                    break
            res['hits'] = hits
        res['hateAfter'] = hates(ctx)
        res['hatedAfter'] = _hate_names(res['hateAfter'])
        res['newHate'] = [l for l in res['hateAfter'] if l not in res.get('hateBefore', [])]
        txt = H.read_text(ctx['log'])
        tlines = [l.strip() for l in txt.splitlines() if l.startswith('[OfflineTemoignage]')]
        res['temoignageLines'] = tlines
        res['temoignageWitness'] = [l for l in tlines if '] witness ' in l]
        res['temoignageMembers'] = [l for l in tlines if '] member ' in l]
        res['temoignageAlerts'] = [l for l in tlines if '] alert ' in l]
        res['temoignageSkips'] = [l for l in tlines if '] skip ' in l]
        res['gangAlerts'] = parse_temo(tlines)
        res['hurtFriendLines'] = [l.strip() for l in txt.splitlines() if l.startswith('HurtFriendCheck2:')]
        res['hurtAgents'] = []
        for l in res['hurtFriendLines']:
            part = l.split(': ', 1)[1].split(' - ')
            if len(part) >= 2:
                a = part[1].strip()
                if a not in res['hurtAgents']:
                    res['hurtAgents'].append(a)
        mem = [m for g in res['gangAlerts'] for m in g['members']]
        res['neutralMembers'] = [m for m in mem if m['alert'] == 0 and m['rel'] == 'Neutral']
        res['outOfRangeMembers'] = [m for m in mem if m['los'] == 0 and m['hear'] == 0]
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['player_dead'] = 'SetupDeath: Playerr' in txt
        res['checks'] = {
            'boot_temoignage_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('temoignage=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'mafia_sonar_found': len(mafia) > 0,
            'zero_exceptions': res['exception_count'] == 0,
        }
        if on:
            res['checks'].update({
                'witness_line_gang_nonzero': any(int(l.split(' gang=')[1].split(' ')[0]) > 0 for l in res['temoignageWitness']),
                'member_lines': len(res['temoignageMembers']) > 0,
                'alert_lines': len(res['temoignageAlerts']) > 0,
                'alerted_positive': any(' alerted=0' not in l and ' alerted=' in l for l in res['temoignageWitness']),
                'no_vanilla_hurtfriend_in_on': len(res['hurtFriendLines']) == 0,
                'hostile_after_gt_before': len(res['hatedAfter']) > len(res['hatedBefore']),
                'hostile_after_mafia_ge_3': sum(1 for x in res['hatedAfter'] if x.startswith('Mafia ')) >= 3,
            })
        else:
            res['checks'].update({
                'no_temoignage_trace_off': len(tlines) == 0,
                'vanilla_hurtfriend_lines': len(res['hurtFriendLines']) > 0,
                'vanilla_gang_reacts': len(res['hurtAgents']) >= 2,
                'hostile_after_mafia_ge_4': sum(1 for x in res['hatedAfter'] if x.startswith('Mafia ')) >= 4,
            })
        res['summary'] = {
            'mode': mode, 'boot': res['boot_prefs_line'], 'savePatchOffset': res['savePatchOffset'],
            'mafiaPositions': mafia, 'target': res.get('target'), 'posNear': res.get('posNear'), 'hits': res.get('hits'),
            'hatedBefore': res['hatedBefore'], 'hatedAfter': res['hatedAfter'],
            'hostileCount': {'before': len(res['hatedBefore']), 'after': len(res['hatedAfter']),
                             'mafiaAfter': sum(1 for x in res['hatedAfter'] if x.startswith('Mafia ')),
                             'copAfter': sum(1 for x in res['hatedAfter'] if x.startswith('Cop '))},
            'gangAlerts': [{'t': g['t'], 'witness': g['witness'], 'gang': g['gang'], 'candidates': g['candidates'],
                            'alerted': g['alerted'], 'members': g['members'], 'alerts': g['alerts']} for g in res['gangAlerts']],
            'hurtFriendLines': res['hurtFriendLines'], 'hurtAgents': res['hurtAgents'],
            'neutralMembers': res['neutralMembers'], 'outOfRangeMembers': res['outOfRangeMembers'],
            'checks': res['checks'],
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    if ctx:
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
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.temoignage': 1})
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
        'SOR_BENCH_SCENE': 'resume_save_level_7_step4_15s',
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
    ap.add_argument('--session', required=True, choices=['ui', 'legacy', 'crime', 'gang', 'probe'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    ap.add_argument('--name', default='')
    ap.add_argument('--seconds', type=float, default=15.0)
    a = ap.parse_args()
    if a.session == 'ui':
        r = session_ui()
    elif a.session == 'legacy':
        r = session_legacy()
    elif a.session == 'crime':
        r = session_crime(a.mode)
    elif a.session == 'gang':
        r = session_gang(a.mode)
    else:
        r = session_probe(a.mode, a.name or ('probe-' + a.mode), a.seconds)
    if a.session == 'gang':
        print('RESULT ' + json.dumps(r.get('summary', r), ensure_ascii=False))
    else:
        print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': True}).values())
    sys.exit(0 if ok else 2)
