"""Route 74 - ON bruit en vue, other track: silent pistol shots from the player room (script fault: no impact on the Computer).

Silent pistol impact on the Computer (48.76,28.24) from the north side with a real LOS
(route39 position ~(45.93,33.39)) while the player stays out of the gang building,
hidden and alive. Walks around the building outside: south door front -> east street ->
north street -> west along the north street; anchors the blob tracker on the Computer
green screen when it becomes visible, then aims and fires.
"""
import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name = 'route74'
home = os.path.join(H.PROOF, 'home-' + name)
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


def sig(im):
    px = im.load(); out = []
    for y in range(100, 700, 40):
        for x in range(200, 1080, 40):
            r, g, b = px[x, y]
            out.append((r + g + b) // 3)
    return out


def diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))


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
        if any(k in l for k in ('Trespassing', 'ADDRELHATE', 'SETRELHATE', 'SetupDeath: Playerr', 'BulletHitAgent')):
            out.append(l[:200])
    return out


anchor = None  # (bx, by, px, py)
cur = [None, None]


def abs_pos(b):
    # camera centres the player transform on screen (640,400)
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


def move_key(key, sec):
    ui.hold(key, max(0.05, sec)); time.sleep(0.08)


def try_move(key, sec):
    move_key(key, sec)
    return ppos()


def goto(tx, ty, label, maxit=30, tol=0.28):
    p = ppos()
    for i in range(maxit):
        if p is None:
            print(label, 'no blob it', i, 'last', cur, flush=True)
            if cur[0] is not None:
                dx = tx - cur[0]; dy = ty - cur[1]
                if abs(dy) > 0.3:
                    move_key(H.KC_S if dy < 0 else H.KC_W, min(0.30, 0.07 + abs(dy) / 3.2))
                if abs(dx) > 0.3:
                    move_key(H.KC_A if dx < 0 else H.KC_D, min(0.30, 0.07 + abs(dx) / 3.2))
            time.sleep(0.2)
            p = ppos()
            continue
        dx = tx - p[0]; dy = ty - p[1]
        if abs(dx) <= tol and abs(dy) <= tol:
            print(label, 'pos', (round(p[0], 2), round(p[1], 2)), 'd', (round(dx, 2), round(dy, 2)), flush=True)
            return p
        if abs(dy) > tol:
            q = try_move(H.KC_S if dy < 0 else H.KC_W, min(0.34, 0.07 + (abs(dy) - tol * 0.4) / 3.2))
            if q is not None and abs(q[1] - p[1]) < 0.05:
                k = H.KC_A if dx < 0 else H.KC_D
                if abs(dx) <= tol:
                    k = H.KC_D if (i % 2) else H.KC_A
                print(label, 'blocked-v slide', 'A' if k == H.KC_A else 'D', flush=True)
                q2 = try_move(k, 0.30)
                q = q2 if q2 is not None else q
            p = q if q is not None else ppos()
        if p is None:
            continue
        dx = tx - p[0]; dy = ty - p[1]
        if abs(dx) > tol:
            q = try_move(H.KC_A if dx < 0 else H.KC_D, min(0.34, 0.07 + (abs(dx) - tol * 0.4) / 3.2))
            if q is not None and abs(q[0] - p[0]) < 0.05:
                k = H.KC_W if dy > 0 else H.KC_S
                if abs(dy) <= tol:
                    k = H.KC_W if (i % 2) else H.KC_S
                print(label, 'blocked-h slide', 'W' if k == H.KC_W else 'S', flush=True)
                q2 = try_move(k, 0.30)
                q = q2 if q2 is not None else q
            p = q if q is not None else ppos()
        if i % 2 == 0 or p is None:
            print(label, 'it', i, 'pos', None if p is None else (round(p[0], 2), round(p[1], 2)),
                  'd', None if p is None else (round(tx - p[0], 2), round(ty - p[1], 2)), flush=True)
    p = ppos()
    print(label, 'END pos', p, flush=True)
    return p



def barfrac():
    raw = ui.win.get_image(520, 495, 240, 35, ui.X.ZPixmap, 0xFFFFFFFF).data
    im = Image.frombytes('RGB', (240, 35), raw, 'raw', 'BGRX')
    px = im.load(); n = 0
    for y in range(0, 35, 2):
        for x in range(0, 240, 2):
            r, g, b = px[x, y]
            if (r + g + b) / 3.0 > 110: n += 1
    return n / (18 * 120.0)


def diag(k1, k2, sec):
    ui.keycode_down(k1); ui.keycode_down(k2)
    time.sleep(sec)
    ui.keycode_up(k1); ui.keycode_up(k2)
    time.sleep(0.05)


def fine(tx, ty, label, maxit=8, tol=0.14, toly=None, sp=4.4):
    if toly is None: toly = tol
    for i in range(maxit):
        comp_last[0] = None
        p = ppos()
        if p is None:
            print(label, 'no blob', i, flush=True); return None
        dx = tx - p[0]; dy = ty - p[1]
        print(label, 'it', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'd', (round(dx, 2), round(dy, 2)), flush=True)
        if abs(dy) > toly:
            move_key(H.KC_S if dy < 0 else H.KC_W, min(0.20, abs(dy) / sp + 0.02))
            continue
        if abs(dx) > tol:
            move_key(H.KC_A if dx < 0 else H.KC_D, min(0.20, abs(dx) / sp + 0.02))
            continue
        return p
    comp_last[0] = None
    return ppos()


def fire(tag, wait=1.0):
    n0 = len(comp_reacts())
    comp_last[0] = None
    b = find_comp(grab())
    if not b:
        print('fire', tag, 'NO AIM', flush=True)
        return False
    ax, ay = b[1], b[2]
    print('fire', tag, 'aim', (ax, ay), 'blob', b[:7], flush=True)
    p = ppos()
    print('  shot pos', None if p is None else (round(p[0], 2), round(p[1], 2)), flush=True)
    ui.move(ax, ay); time.sleep(0.16)
    ui.click(ax, ay, pause=0.02, button=1)
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(0.05)
        if len(comp_reacts()) > n0:
            break
    r = comp_reacts()[n0:]
    for l in r:
        print('  HIT', l[:230], flush=True)
    return len(r) > 0


try:
    H.boot(ctx); ui = H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640, 400); time.sleep(0.4)
    shot('0-start')
    # 1) unlock the south door and enter the player's room (hidden spot, route61/69)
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
    # 2) equip the silent pistol (Q menu cell (137,557)) while hidden in the room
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
    # 3) line up with the real EW window (45.44,24.60): S to tracker y=24.56 while hidden, then A to the window
    for i in range(5):
        comp_last[0] = None
        p = ppos()
        if p is None:
            print('S no blob', i, flush=True); break
        dy = 24.56 - p[1]
        print('S it', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'dy', round(dy, 2), flush=True)
        if abs(dy) <= 0.12: break
        move_key(H.KC_S if dy < 0 else H.KC_W, max(0.05, min(0.20, abs(dy) / 4.0 + 0.04)))
    # A walk to the window, across it to x<=45.05 (nudge south/north on stall, window opening y 24.32..24.96)
    stalls = 0; p = None
    for i in range(12):
        comp_last[0] = None
        p = ppos()
        if p is None:
            print('A no blob', i, flush=True); break
        dx = 45.05 - p[0]
        print('A it', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'dx', round(dx, 2), flush=True)
        if dx >= -0.05: break
        ui.hold(H.KC_A, max(0.06, min(0.30, dx / 4.2 + 0.03))); time.sleep(0.04)
        comp_last[0] = None
        q = ppos()
        if q is not None and p[0] - q[0] < 0.15:
            stalls += 1
            nk = H.KC_W if (stalls % 2) else H.KC_S
            print('  stall: nudge', 'W' if nk == H.KC_W else 'S', flush=True)
            ui.hold(nk, 0.07); time.sleep(0.04)
    comp_last[0] = None
    p = ppos()
    shot('3-window')
    print('at window', None if p is None else (round(p[0], 2), round(p[1], 2)), 'danger', danger()[-3:], flush=True)
    if p is not None and p[0] <= 45.3:
        # 4) dash: west to the stairs lane x~42.5 (west of the hole 43.16..44.62, east of the black room wall),
        #    north to y~33.1, then east to ~(44.3, 33.1): clear LOS to the Computer east of the wall top (45.44,31.0)
        dxl = p[0] - 42.55
        ui.hold(H.KC_A, max(0.2, dxl / 4.4 + 0.03)); time.sleep(0.04)
        shot('4-lane')
        ui.hold(H.KC_W, 1.90); time.sleep(0.04)
        shot('4-north')
        ui.hold(H.KC_D, 0.42); time.sleep(0.04)
        ui.move(640, 400); time.sleep(0.10)
        shot('4-hall')
        print('dash done; danger', danger()[-4:], flush=True)
        hit = fire('a')
        if not hit:
            ui.hold(H.KC_D, 0.20); time.sleep(0.06)
            hit = fire('b')
        if not hit:
            ui.hold(H.KC_D, 0.20); time.sleep(0.06)
            ui.hold(H.KC_W, 0.16); time.sleep(0.06)
            hit = fire('c')
        if hit:
            shot('5-impact')
            time.sleep(0.28); shot('5-after1')
            time.sleep(0.40); shot('5-after2')
            ui.hold(H.KC_A, 0.70); time.sleep(0.08)
            ui.hold(H.KC_S, 0.45); time.sleep(0.08)
            shot('6-retreat')
            for j, d in enumerate([0.30, 0.50, 0.70, 0.90]):
                time.sleep(d); shot('6-after%d' % (j + 1))
        else:
            shot('5-nohit')
    tr = H.parse_trace(ctx['log'], None)
    print('--- trace noise (48.76,28.24) ---', flush=True)
    for x in tr['react']:
        if tuple(x['noise']) == (48.76, 28.24):
            print('R', x['raw'][:230], flush=True)
    for x in tr['decide']:
        if tuple(x['noise']) == (48.76, 28.24):
            print('D', x['raw'][:230], flush=True)
    by = {}
    for sm in tr['samples']:
        if tuple(sm['noise']) == (48.76, 28.24):
            by.setdefault(sm['agent'], []).append((sm['t'], sm['dist'], sm['goal']))
    for a, v in by.items():
        print('DIST', a, 'first', v[0], 'min', min(v, key=lambda z: z[1]), 'last', v[-1], flush=True)
    print('--- react lines (all, tail) ---', flush=True)
    for l in react_lines()[-18:]:
        print('RL', l[:220], flush=True)
    t = txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
    for l in danger()[-14:]:
        print('E', l[:200], flush=True)
finally:
    if ui:
        try:
            ui.shot(os.path.join(H.PROOF, name + '-9-final.png'))
        except Exception:
            pass
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
