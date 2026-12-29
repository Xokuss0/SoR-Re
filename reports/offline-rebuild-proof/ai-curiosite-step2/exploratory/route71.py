"""Route 71 - ON 'bruit en vue', other track than the south-room window.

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
name = 'route71'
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
    cs = blobs_img(im, lambda r, g, b: g > 90 and g > r + 25 and g > b + 25, (30, 30, 1250, 720), 450, 760)
    cands = []
    for c in cs:
        w = c[5] - c[3]; h = c[6] - c[4]
        if 22 <= w <= 38 and 36 <= h <= 54:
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


def walk_steps(key, n, sec, tag, check_blob=False):
    prev = sig(grab()); blocked = 0
    for i in range(n):
        move_key(key, sec)
        im = grab(); s = sig(im); d = diff(prev, s); prev = s
        b = find_comp(im) if check_blob else None
        print('walk', tag, key, 'step', i, 'diff %.1f' % d, 'blob', (b[1], b[2]) if b else None, 'danger', len(danger()), flush=True)
        if d < 0.8:
            blocked += 1
        else:
            blocked = 0
        if blocked >= 1:
            return False, im
    return True, im


def find_comp_any(im, near=None):
    """Wider fallback scan for the Computer green screen (partly occluded / animation)."""
    cs = blobs_img(im, lambda r, g, b: g > 90 and g > r + 25 and g > b + 25, (30, 30, 1250, 720), 200, 900)
    cands = []
    for c in cs:
        w = c[5] - c[3]; h = c[6] - c[4]
        if 16 <= w <= 46 and 26 <= h <= 60:
            cands.append(c)
    if not cands:
        return None
    if near is not None:
        return min(cands, key=lambda c: (c[1] - near[0]) ** 2 + (c[2] - near[1]) ** 2)
    return max(cands, key=lambda c: c[0])


def pos_abs():
    b = find_comp(grab())
    if b is None and comp_last[0] is not None:
        b = find_comp_any(grab(), comp_last[0])
        if b is not None:
            comp_last[0] = (b[1], b[2])
            print('fallback blob', (b[1], b[2]), 'area', b[0], 'wh', (b[5] - b[3], b[6] - b[4]), flush=True)
    if b is None:
        return None
    return abs_pos(b)


def step(key, sec):
    ui.hold(key, sec); time.sleep(0.22)


def goto_abs(tx, ty, label, maxit=44, tol=0.34):
    """Move with the Computer blob as an absolute position sensor (camera centred at 640,400)."""
    p = pos_abs()
    for i in range(maxit):
        if p is None:
            print(label, 'no blob it', i, 'last', cur, flush=True)
            time.sleep(0.35)
            p = pos_abs()
            if p is None:
                shot(label + '-lost')
                return None
        cur[0], cur[1] = p
        dx = tx - p[0]; dy = ty - p[1]
        if i % 2 == 0 or (abs(dx) <= tol and abs(dy) <= tol):
            print(label, 'it', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'd', (round(dx, 2), round(dy, 2)), flush=True)
        if abs(dx) <= tol and abs(dy) <= tol:
            return p
        if abs(dy) > tol:
            step(H.KC_S if dy < 0 else H.KC_W, min(0.34, 0.10 + (abs(dy) - tol * 0.4) / 4.0))
            q = pos_abs()
            if q is not None and abs(q[1] - p[1]) < 0.06:
                k = H.KC_A if dx < 0 else H.KC_D
                if abs(dx) <= tol:
                    k = H.KC_D if (i % 2) else H.KC_A
                print(label, 'blocked-v slide', 'A' if k == H.KC_A else 'D', flush=True)
                step(k, 0.28)
                q = pos_abs() or q
            p = q if q is not None else p
        if p is None:
            continue
        dx = tx - p[0]; dy = ty - p[1]
        if abs(dx) > tol:
            step(H.KC_A if dx < 0 else H.KC_D, min(0.34, 0.10 + (abs(dx) - tol * 0.4) / 4.0))
            q = pos_abs()
            if q is not None and abs(q[0] - p[0]) < 0.06:
                k = H.KC_W if dy > 0 else H.KC_S
                if abs(dy) <= tol:
                    k = H.KC_W if (i % 2) else H.KC_S
                print(label, 'blocked-h slide', 'W' if k == H.KC_W else 'S', flush=True)
                step(k, 0.28)
                q = pos_abs() or q
            p = q if q is not None else p
    p = pos_abs()
    print(label, 'END pos', p, flush=True)
    return p


try:
    H.boot(ctx); ui = H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640, 400); time.sleep(0.4)
    shot('0-start')
    # 1) standard entry prefix up to the south door front (do NOT unlock, do NOT enter the gang building)
    for kc, sec in [(H.KC_W, 1.2), (H.KC_D, 0.78), (H.KC_W, 0.35)]:
        ui.hold(kc, sec); time.sleep(0.15)
    shot('1-doorfront')
    print('prefs:', next((l.strip() for l in txt().splitlines() if '[OfflineAI] prefs' in l), None), flush=True)
    # 2) outside loop: east along the south front street, north along the east street
    for i in range(3):
        ui.hold(H.KC_D, 0.5); time.sleep(0.12)
    shot('2-east')
    ui.hold(H.KC_W, 0.62); time.sleep(0.35)
    ui.move(640, 400); time.sleep(0.25)
    p0 = pos_abs()
    shot('4-northpos')
    print('abs pos after east+north walk', p0, 'danger', len(danger()), flush=True)
    if p0 is not None:
        cur[0], cur[1] = p0
        # 3) north along the east street up to the corridor level, then west along the north side to
        #    the route39 position (45.95,33.45) with real LOS to the Computer
        for i in range(6):
            p = pos_abs()
            if p is None:
                shot('4-lost-%d' % i)
                break
            if p[1] >= 33.15:
                break
            step(H.KC_W, 0.32)
            p = pos_abs()
            print('north step', i, None if p is None else (round(p[0], 2), round(p[1], 2)), 'danger', len(danger()), flush=True)
        shot('5-north')
        p = goto_abs(45.95, 33.45, 'northpos', maxit=44)
        shot('6-atpos')
        print('at pos', p, 'danger', danger()[-4:], flush=True)
        if p is not None:
            # 4) equip the silent pistol (Q menu cell (137,557))
            ui.key('q', pause=0.36); ui.click(137, 557, pause=0.20, button=3); ui.key('q', pause=0.30)
            ui.move(640, 400); time.sleep(0.30)
            p = pos_abs()
            shot('7-armed')
            print('armed pos', p, flush=True)
            # 5) aim at the Computer blob and fire (up to 3 shots)
            hit = False
            for k in range(3):
                n0 = len(comp_reacts())
                b = find_comp(grab())
                if not b:
                    print('fire', k, 'NO BLOB', flush=True)
                    break
                ax, ay = b[1], b[2]
                ui.move(ax, ay); time.sleep(0.32)
                b2 = find_comp(grab())
                if b2:
                    ax, ay = b2[1], b2[2]
                    ui.move(ax, ay); time.sleep(0.14)
                print('fire', k, 'aim', (ax, ay), 'pos', cur, flush=True)
                ui.click(ax, ay, pause=0.05, button=1)
                for w in range(12):
                    time.sleep(0.07)
                    if len(comp_reacts()) > n0:
                        break
                r = comp_reacts()[n0:]
                for l in r:
                    print('  HIT', l[:230], flush=True)
                if r:
                    hit = True
                    break
                time.sleep(0.25)
            if hit:
                shot('8-impact')
                time.sleep(0.35); shot('8-after1')
                time.sleep(0.50); shot('8-after2')
                # retreat east/south out of the Guard's path
                ui.hold(H.KC_D, 1.0); time.sleep(0.10)
                ui.hold(H.KC_S, 0.6); time.sleep(0.10)
                shot('9-retreat')
                for j, d in enumerate([0.35, 0.55, 0.75, 1.0]):
                    time.sleep(d); shot('9-after%d' % (j + 1))
            else:
                shot('8-nohit')
            tr = H.parse_trace(ctx['log'], None)
            print('--- trace noise (48.76,28.24) ---', flush=True)
            for x in tr['react']:
                if tuple(x['noise']) == (48.76, 28.24):
                    print('R', x['raw'][:230], flush=True)
            for x in tr['decide']:
                if tuple(x['noise']) == (48.76, 28.24):
                    print('D', x['raw'][:230], flush=True)
            by = {}
            for s in tr['samples']:
                if tuple(s['noise']) == (48.76, 28.24):
                    by.setdefault(s['agent'], []).append((s['t'], s['dist'], s['goal']))
            for a, v in by.items():
                print('DIST', a, 'first', v[0], 'min', min(v, key=lambda z: z[1]), 'last', v[-1], flush=True)
    else:
        print('NO COMPUTER BLOB after east+north walk', flush=True)
        print('danger', danger()[-6:], flush=True)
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
