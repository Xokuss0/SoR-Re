import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name = 'route70'
home = os.path.join(H.PROOF, 'home-' + name)
H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.curiosite': 1})
ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
ui = None
S = 58.0
COMP = (48.76, 28.24)

def barfrac():
    raw = ui.win.get_image(520, 495, 240, 35, ui.X.ZPixmap, 0xFFFFFFFF).data
    im = Image.frombytes('RGB', (240, 35), raw, 'raw', 'BGRX')
    px = im.load(); n = 0
    for y in range(0, 35, 2):
        for x in range(0, 240, 2):
            r, g, b = px[x, y]
            if (r + g + b) / 3.0 > 110: n += 1
    return n / (18 * 120.0)

def grab():
    raw = ui.win.get_image(0, 0, H.W, H.H, ui.X.ZPixmap, 0xFFFFFFFF).data
    return Image.frombytes('RGB', (H.W, H.H), raw, 'raw', 'BGRX')

def shot(s):
    p = os.path.join(H.PROOF, name + '-' + s + '.png')
    ui.shot(p); print('SHOT', p, flush=True)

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
    cs = blobs_img(im, lambda r, g, b: g > 90 and g > r + 25 and g > b + 25, (30, 30, 1250, 720), 450, 760)
    cands = []
    for c in cs:
        w = c[5] - c[3]; h = c[6] - c[4]
        if 22 <= w <= 38 and 36 <= h <= 54 and not (c[1] > 1250 or c[2] > 720):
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
        if any(k in l for k in ('Trespassing', 'ADDRELHATE', 'SETRELHATE', 'SetupDeath: Playerr')):
            out.append(l[:200])
    return out

anchor = None  # (bx, by, px, py)

def blob_xy(im):
    c = find_comp(im)
    if c:
        return (c[1], c[2])
    return None

def calibrate():
    """Anchor the blob tracker on the Computer screen, then equip the silent pistol."""
    global anchor
    im = grab(); b = blob_xy(im)
    if b:
        anchor = (b[0], b[1], 48.55, 25.88)
        print('anchor blob', b, 'assumed player (48.55,25.88)', flush=True)
    else:
        print('CALIB FAIL blob none', flush=True)
    shot('1-anchor')
    ui.key('q', pause=0.36)
    ui.click(137, 557, pause=0.20, button=3)
    ui.key('q', pause=0.30)
    ui.move(640, 400); time.sleep(0.20)
    b2 = blob_xy(grab())
    print('after equip blob', b2, flush=True)
    return anchor

cur = [None, None]

def ppos():
    im = grab(); b = blob_xy(im)
    if b and anchor is not None:
        px = anchor[2] + (anchor[0] - b[0]) / S
        py = anchor[3] + (anchor[1] - b[1]) / S
        cur[0], cur[1] = px, py
        return (px, py)
    return None

def move_key(key, sec):
    ui.hold(key, max(0.05, sec)); time.sleep(0.07)

def goto(tx, ty, label, maxit=14, tol=0.22):
    for i in range(maxit):
        p = ppos()
        if p is None:
            print(label, 'no blob it', i, 'last', cur, flush=True)
            # blind small move toward target with last known pos
            if cur[0] is not None:
                dx = tx - cur[0]; dy = ty - cur[1]
                if abs(dy) > 0.25:
                    move_key(H.KC_S if dy < 0 else H.KC_W, min(0.35, 0.07 + abs(dy) / 3.2))
                if abs(dx) > 0.25:
                    move_key(H.KC_A if dx < 0 else H.KC_D, min(0.35, 0.07 + abs(dx) / 3.2))
            time.sleep(0.25)
            continue
        dx = tx - p[0]; dy = ty - p[1]
        if i % 3 == 0 or (abs(dx) <= tol and abs(dy) <= tol):
            print(label, 'it', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'd', (round(dx, 2), round(dy, 2)), flush=True)
        if abs(dx) <= tol and abs(dy) <= tol:
            return p
        if abs(dy) > tol:
            move_key(H.KC_S if dy < 0 else H.KC_W, min(0.36, 0.07 + (abs(dy) - tol * 0.5) / 3.2))
        if abs(dx) > tol:
            move_key(H.KC_A if dx < 0 else H.KC_D, min(0.36, 0.07 + (abs(dx) - tol * 0.5) / 3.2))
    p = ppos()
    print(label, 'END pos', p, flush=True)
    return p

def aim_and_fire(tag, shots=1):
    n0 = len(comp_reacts())
    im = grab(); c = find_comp(im)
    if not c:
        print('fire', tag, 'NO BLOB', flush=True)
        return False
    ax, ay = c[1], c[2]
    ui.move(ax, ay); time.sleep(0.30)
    im = grab(); c2 = find_comp(im)
    if c2:
        ax, ay = c2[1], c2[2]
        ui.move(ax, ay); time.sleep(0.12)
    print('fire', tag, 'aim', (ax, ay), 'pos', cur, flush=True)
    ui.click(ax, ay, pause=0.05, button=1)
    for w in range(10):
        time.sleep(0.07)
        if len(comp_reacts()) > n0:
            break
    r = comp_reacts()[n0:]
    for l in r:
        print('  HIT', l[:230], flush=True)
    return len(r) > 0

def retreat():
    ui.hold(H.KC_A, 1.4); time.sleep(0.10)
    ui.hold(H.KC_S, 1.0); time.sleep(0.10)
    ui.hold(H.KC_A, 1.0); time.sleep(0.10)

try:
    H.boot(ctx); ui = H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640, 400); time.sleep(0.3)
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
    # enter south room, near north pane row (same as route42/69)
    ui.hold(H.KC_A, 0.10); time.sleep(0.08)
    ui.hold(H.KC_W, 0.85); time.sleep(0.12)
    ui.hold(H.KC_W, 0.55); time.sleep(0.25)
    ui.hold(H.KC_D, 0.45); time.sleep(0.25)
    ui.hold(H.KC_W, 0.30); time.sleep(0.40)
    ui.move(640, 400); time.sleep(0.3)
    shot('0-entered')
    anchor = calibrate()
    shot('1-calib')
    p = ppos(); print('start pos', p, 'danger', len(danger()), flush=True)
    # corrected line of fire: leave the room by the west window slot (45.44,24.60), go west out of the building,
    # north along the west street, then east into the north alley to hit the Computer from its open north side.
    goto(47.0, 24.65, 'w1', maxit=10)
    goto(45.44, 24.60, 'win', maxit=12)
    goto(44.1, 24.65, 'westroom', maxit=10)
    p = goto(41.2, 24.85, 'westexit', maxit=16)
    shot('2-westroom')
    print('danger after west room', len(danger()), flush=True)
    # try to pass the west side opening (window/door) around y=24.6..25.6
    out = None
    for wy in [24.85, 24.55, 25.25, 25.65]:
        goto(41.2, wy, 'wx%.2f' % wy, maxit=8)
        ui.hold(H.KC_A, 0.85); time.sleep(0.20)
        q = ppos()
        print('west try y=%.2f ->' % wy, q, flush=True)
        if q is not None and q[0] < 40.1:
            out = q
            break
        ui.hold(H.KC_D, 0.85); time.sleep(0.20)
    if out is None:
        print('WEST EXIT BLOCKED', flush=True)
    shot('3-outside')
    goto(39.55, 27.50, 'streetN', maxit=14)
    p = ppos(); print('street pos', p, flush=True)
    goto(39.55, 28.50, 'streetN', maxit=16)
    goto(39.55, 31.80, 'streetN2', maxit=16)
    goto(39.70, 33.20, 'alleyW', maxit=12)
    shot('4-alleyW')
    print('danger at alley', danger()[-4:], flush=True)
    hit = False
    for tag, (tx, ty) in [('a', (42.6, 33.4)), ('b', (44.4, 33.3)), ('c', (45.6, 33.4)), ('d', (46.3, 32.8))]:
        p = goto(tx, ty, 'alley' + tag, maxit=10)
        shot('5-pos' + tag)
        if aim_and_fire(tag):
            hit = True
            break
        if p is None:
            print('lost blob at', tag, flush=True)
    if hit:
        shot('6-hit')
        retreat()
        shot('7-retreat')
        for j, d in enumerate([0.35, 0.55, 0.75, 0.95, 1.2]):
            time.sleep(d); shot('8-after%d' % (j + 1))
        tr = H.parse_trace(ctx['log'], None)
        print('--- trace noise (48.76,28.24) ---', flush=True)
        for x in tr['react']:
            if tuple(x['noise']) == (48.76, 28.24):
                print('R', x['raw'][:230], flush=True)
        for x in tr['decide']:
            if tuple(x['noise']) == (48.76, 28.24):
                print('D', x['raw'][:230], flush=True)
        for s in tr['samples']:
            if tuple(s['noise']) == (48.76, 28.24) and (s['agent'].startswith('Guard') or s['agent'].startswith('DrugDealer')):
                print('S', s['raw'][:230], flush=True)
        # distance change per agent for noise (48.76,28.24)
        by = {}
        for s in tr['samples']:
            if tuple(s['noise']) == (48.76, 28.24):
                by.setdefault(s['agent'], []).append((s['t'], s['dist'], s['goal']))
        for a, v in by.items():
            if len(v) >= 2:
                print('DIST', a, 'first', v[0], 'min', min(v, key=lambda z: z[1]), 'last', v[-1], flush=True)
    else:
        shot('6-nohit')
        tr = H.parse_trace(ctx['log'], None)
        print('NO HIT on Computer; reacts', len(tr['react']), flush=True)
        for x in tr['react'][-8:]:
            print('  R', x['raw'][:220], flush=True)
    t = txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
    for l in danger()[-10:]:
        print('E', l[:200], flush=True)
finally:
    if ui:
        try:
            ui.shot(os.path.join(H.PROOF, name + '-9-final.png'))
        except Exception:
            pass
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
