"""Route 77 - ON bruit en vue, ESSAI 1: line-of-fire diagnosis in the player room + corrected shot through the broken EW window.

A) Enter the south room (proven prefix), equip the silent pistol, aim at the Computer blob and fire:
   the bullet dies on the steel wall row (no impact, no noise).
B) Corrected shot: from (46.0, ~24.7) fire through the broken EW window (45.44,24.60) toward the
   west wall of the Thief's room (~42.0,24.4, 0.75 north of the Thief at 42.24,23.68):
   impact noise there -> Thief react los=1 curious=1 -> decide advance -> distance drop.
C) E-menu screenshot on the window (for the SlipThroughWindow button position).
"""
import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name = 'route77'
home = '/tmp/sor-route77-home'
H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.curiosite': 1})
ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
ui = None
S = 58.0
COMP = (48.76, 28.24)


def grab():
    raw = ui.win.get_image(0, 0, H.W, H.H, ui.X.ZPixmap, 0xFFFFFFFF).data
    return Image.frombytes('RGB', (H.W, H.H), raw, 'raw', 'BGRX')


def shot(s):
    p = os.path.join(H.PROOF, name + '-' + s + '.png')
    ui.shot(p)
    print('SHOT', p, flush=True)


def blobs_img(im, pred, box, minsz, maxsz):
    px = im.load(); mask = set()
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            r, g, b = px[x, y]
            if pred(r, g, b): mask.add((x, y))
    out = []
    while mask:
        s = mask.pop(); q = deque([s]); pts = [s]
        while q:
            cx, cy = q.popleft()
            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if (nx, ny) in mask:
                    mask.remove((nx, ny)); q.append((nx, ny)); pts.append((nx, ny))
        if minsz <= len(pts) <= maxsz:
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            out.append((len(pts), sum(xs) // len(pts), sum(ys) // len(pts), min(xs), min(ys), max(xs), max(ys)))
    out.sort(reverse=True)
    return out


comp_last = [None]


def find_comp(im):
    cs = blobs_img(im, lambda r, g, b: g > 90 and g > r + 25 and g > b + 25, (30, 120, 1250, 770), 440, 760)
    cands = []
    for c in cs:
        w = c[5] - c[3]; h = c[6] - c[4]
        if 25 <= w <= 40 and 34 <= h <= 54:
            cands.append(c)
    if not cands:
        return None
    if comp_last[0] is None:
        best = max(cands, key=lambda c: c[0])
    else:
        lx, ly = comp_last[0]
        best = min(cands, key=lambda c: (c[1] - lx) ** 2 + (c[2] - ly) ** 2)
        if (best[1] - lx) ** 2 + (best[2] - ly) ** 2 > 170 ** 2:
            return None
    comp_last[0] = (best[1], best[2])
    return best


def txt():
    try:
        return H.read_text(ctx['log'])
    except Exception:
        return ''


def react_lines():
    return [l for l in txt().splitlines() if 'OfflineCuriosite] react' in l]


def comp_reacts():
    return [l for l in react_lines() if 'noise=(48.76,28.24)' in l]


def danger():
    out = []
    for l in txt().splitlines():
        if any(k in l for k in ('Trespassing', 'ADDRELHATE', 'SETRELHATE', 'SetupDeath: Playerr', 'BulletHitAgent', 'ADDRELNEUT')):
            out.append(l[:200])
    return out


anchor = None
cur = [None, None]


def abs_pos(b):
    return (COMP[0] - (b[1] - 640) / S, COMP[1] - (400 - b[2]) / S)


def ppos():
    b = find_comp(grab())
    if b is None and anchor is not None:
        comp_last[0] = None
        b = find_comp(grab())
    if b and anchor is not None:
        px = anchor[2] + (anchor[0] - b[1]) / S
        py = anchor[3] + (b[2] - anchor[1]) / S
        cur[0], cur[1] = px, py
        return (px, py)
    if b:
        p = abs_pos(b)
        cur[0], cur[1] = p
        return p
    return None


SP = [4.2]


def hold_meas(kc, sec):
    ui.hold(kc, sec)
    time.sleep(0.32)


def go_y(ty, tol=0.10, maxit=10, hi=0.90):
    p = None
    for i in range(maxit):
        p = ppos()
        if p is None:
            print('go_y no blob', i, flush=True); return None
        dy = ty - p[1]
        print('go_y', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'dy', round(dy, 2), 'sp', round(SP[0], 2), flush=True)
        if abs(dy) <= tol: return p
        sec = max(0.07, min(hi, abs(dy) / SP[0] * 0.9))
        y0 = p[1]
        hold_meas(H.KC_S if dy < 0 else H.KC_W, sec)
        q = ppos()
        if q is not None:
            mv = (q[1] - y0) * (1 if dy > 0 else -1)
            print('  go_y moved', round(mv, 2), 'in', round(sec, 2), flush=True)
            if mv > 0.04:
                SP[0] = max(0.8, min(6.0, 0.6 * SP[0] + 0.4 * mv / sec))
            else:
                print('go_y stall at', (round(q[0], 2), round(q[1], 2)), flush=True)
                break
    return ppos()


def go_x(tx, tol=0.12, maxit=10, hi=0.90):
    p = None
    for i in range(maxit):
        p = ppos()
        if p is None:
            print('go_x no blob', i, flush=True); return None
        dx = tx - p[0]
        print('go_x', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'dx', round(dx, 2), 'sp', round(SP[0], 2), flush=True)
        if abs(dx) <= tol: return p
        sec = max(0.07, min(hi, abs(dx) / SP[0] * 0.9))
        x0 = p[0]
        hold_meas(H.KC_A if dx < 0 else H.KC_D, sec)
        q = ppos()
        if q is not None:
            mv = (q[0] - x0) * (1 if dx > 0 else -1)
            print('  go_x moved', round(mv, 2), 'in', round(sec, 2), flush=True)
            if mv > 0.04:
                SP[0] = max(0.8, min(6.0, 0.6 * SP[0] + 0.4 * mv / sec))
            else:
                print('go_x stall at', (round(q[0], 2), round(q[1], 2)), flush=True)
                break
    return ppos()


def barfrac():
    raw = ui.win.get_image(520, 495, 240, 35, ui.X.ZPixmap, 0xFFFFFFFF).data
    im = Image.frombytes('RGB', (240, 35), raw, 'raw', 'BGRX')
    px = im.load(); n = 0
    for y in range(0, 35, 2):
        for x in range(0, 240, 2):
            r, g, b = px[x, y]
            if (r + g + b) / 3.0 > 110: n += 1
    return n / (18 * 120.0)


def trace_tail(t0):
    tr = H.parse_trace(ctx['log'], None)
    for x in tr['react']:
        if x['t'] >= t0:
            print('R', x['raw'][:230], flush=True)
    for x in tr['decide']:
        if x['t'] >= t0:
            print('D', x['raw'][:230], flush=True)
    return tr


try:
    H.boot(ctx); ui = H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640, 400); time.sleep(0.4)
    shot('0-start')
    # 1) unlock the south door and enter the player's room (route61/69 prefix)
    for kc, sec in [(H.KC_W, 1.2), (H.KC_D, 0.78), (H.KC_W, 0.35), (H.KC_A, 0.12), (H.KC_W, 0.15)]:
        ui.hold(kc, sec); time.sleep(0.12)
    ui.key('e', pause=0.6)
    t0 = time.time(); ui.click(600, 521, pause=0.0)
    seen = False; done = False
    while time.time() - t0 < 3.5:
        f = barfrac()
        if f > 0.08: seen = True
        if seen and f < 0.05:
            done = True; break
        time.sleep(0.04)
    print('unlock', seen, done, '%.2f' % (time.time() - t0), flush=True)
    time.sleep(0.75)
    ui.hold(H.KC_A, 0.10); time.sleep(0.08)
    ui.hold(H.KC_W, 0.85); time.sleep(0.12)
    ui.hold(H.KC_W, 0.55); time.sleep(0.25)
    ui.hold(H.KC_D, 0.45); time.sleep(0.25)
    ui.hold(H.KC_W, 0.30); time.sleep(0.35)
    ui.move(640, 400); time.sleep(0.30)
    shot('1-room')
    print('prefs:', next((l.strip() for l in txt().splitlines() if '[OfflineAI] prefs' in l), None), flush=True)
    # 2) equip the silent pistol (Q cell (137,557))
    ui.key('q', pause=0.36); ui.click(137, 557, pause=0.20, button=3); ui.key('q', pause=0.30)
    ui.move(640, 400); time.sleep(0.30)
    comp_last[0] = None
    b = find_comp(grab())
    print('room blob', None if not b else b[:7], flush=True)
    if b:
        ap = abs_pos(b)
        anchor = (b[1], b[2], ap[0], ap[1])
        cur[0], cur[1] = ap
        print('anchor', (b[1], b[2]), (round(ap[0], 2), round(ap[1], 2)), flush=True)
    shot('2-armed')
    # 3) ESSAI 1 A: aim at the Computer blob from the room and fire
    tg = [l.strip() for l in txt().splitlines() if 'OfflineCuriosite' in l]
    tl0 = trace_tail(0)
    nA = len(comp_reacts())
    b = find_comp(grab())
    if b:
        print('fire A aim', (b[1], b[2]), flush=True)
        ui.move(b[1], b[2]); time.sleep(0.16)
        ui.click(b[1], b[2], pause=0.02, button=1)
        time.sleep(0.10); shot('3A-bullet')
        time.sleep(0.95); shot('3A-after')
    print('A comp reacts', len(comp_reacts()) - nA, 'new react lines', flush=True)
    tA = time.time()
    # 4) move to the EW window line while hidden: y~24.72, x~46.02
    go_y(24.72, tol=0.08, maxit=7, hi=0.45)
    p = go_x(46.02, tol=0.10, maxit=7, hi=0.60)
    ui.move(640, 400); time.sleep(0.15)
    shot('4-windowline')
    print('at window line', None if p is None else (round(p[0], 2), round(p[1], 2)), 'danger', danger()[-3:], flush=True)
    if p is not None:
        # 5) ESSAI 1 B: corrected shot through the broken EW window toward (~42.0, 24.42)
        TX, TY = 42.0, 24.42
        sx = int(640 + (TX - p[0]) * S); sy = int(400 - (TY - p[1]) * S)
        print('fire B target', (TX, TY), 'click', (sx, sy), 'from', (round(p[0], 2), round(p[1], 2)), flush=True)
        nlines = len(react_lines())
        tB = 0.0
        try:
            last = [l for l in txt().splitlines() if 'OfflineCuriosite] ' in l]
            tB = float(last[-1].split('t=')[1].split()[0]) if last else 0.0
        except Exception:
            tB = 0.0
        ui.move(sx, sy); time.sleep(0.16)
        ui.click(sx, sy, pause=0.02, button=1)
        time.sleep(0.10); shot('5B-bullet')
        time.sleep(0.32); shot('5B-react')
        time.sleep(1.25); shot('5B-advance')
        time.sleep(1.25); shot('5B-late')
        print('--- trace after shot B (t>=%s) ---' % tB, flush=True)
        tr = trace_tail(tB - 0.01)
        by = {}
        for sm in tr['samples']:
            if sm['t'] >= tB - 0.01:
                by.setdefault(sm['agent'], []).append((sm['t'], sm['dist'], sm['goal'], sm['noise']))
        for a, v in by.items():
            print('SAMPLES', a, flush=True)
            for z in v[:14]:
                print('   ', z, flush=True)
        print('--- trace noise (42.0,24.42)-like: react with noise x<43 ---', flush=True)
        for x in tr['react']:
            if x['t'] >= tB - 0.01 and x['noise'][0] < 43:
                print('R2', x['raw'][:230], flush=True)
        for x in tr['decide']:
            if x['t'] >= tB - 0.01 and x['noise'][0] < 43:
                print('D2', x['raw'][:230], flush=True)
    # 6) E-menu on the window (screenshot for the SlipThroughWindow button position)
    time.sleep(0.4)
    ui.key('e', pause=0.60)
    shot('6-menu')
    ui.key('escape', pause=0.35)
    time.sleep(0.3)
    shot('6-closed')
    print('--- react lines tail ---', flush=True)
    for l in react_lines()[-10:]:
        print('RL', l[:220], flush=True)
    print('--- danger tail ---', flush=True)
    for l in danger()[-10:]:
        print('E', l[:200], flush=True)
    t = txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
finally:
    if ui:
        try:
            ui.shot(os.path.join(H.PROOF, name + '-9-final.png'))
        except Exception:
            pass
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
