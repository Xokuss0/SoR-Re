"""Route 78 - ON bruit en vue, ESSAI 2: axe swing at the broken EW window tile, Thief witness in view.

Enter the south room (proven prefix), equip the axe, measure the player position from the window
glass tile on screen (camera centred on the player, mouse at 640,400), walk west until blocked
on the window tile (x~45.70), move south to y~24.52 (visible band of the Thief at 42.24,23.68),
swing the axe west into the wall tile (70,38): noise vol=1 at the player position -> Thief
react los=1 curious=1 -> decide advance -> distance drop; retreat east/south (hidden), stay alive.
"""
import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name = 'route78'
home = '/tmp/sor-route78-home'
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


def find_glass(im):
    # window glass pane: muted green/olive tile, ~20x36 px, somewhere left/up of the room
    cs = blobs_img(im, lambda r, g, b: 70 <= r <= 145 and g >= r + 8 and g <= 205 and b <= g + 8 and b >= r - 45, (30, 80, 1250, 770), 150, 2500)
    cands = [c for c in cs if 20 <= c[6] - c[4] <= 46 and 12 <= c[5] - c[3] <= 46]
    if not cands:
        return None
    return cands[0]


def txt():
    try:
        return H.read_text(ctx['log'])
    except Exception:
        return ''


def react_lines():
    return [l for l in txt().splitlines() if 'OfflineCuriosite] react' in l]


def danger():
    out = []
    for l in txt().splitlines():
        if any(k in l for k in ('Trespassing', 'ADDRELHATE', 'SETRELHATE', 'SetupDeath: Playerr', 'BulletHitAgent')):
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


def barfrac():
    raw = ui.win.get_image(520, 495, 240, 35, ui.X.ZPixmap, 0xFFFFFFFF).data
    im = Image.frombytes('RGB', (240, 35), raw, 'raw', 'BGRX')
    px = im.load(); n = 0
    for y in range(0, 35, 2):
        for x in range(0, 240, 2):
            r, g, b = px[x, y]
            if (r + g + b) / 3.0 > 110: n += 1
    return n / (18 * 120.0)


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
    ui.hold(H.KC_W, 0.30); time.sleep(0.55)
    ui.move(640, 400); time.sleep(0.35)
    shot('1-room')
    print('prefs:', next((l.strip() for l in txt().splitlines() if '[OfflineAI] prefs' in l), None), flush=True)
    # 2) equip the axe (Q cell (207,587))
    ui.key('q', pause=0.36); ui.click(207, 587, pause=0.22, button=3); ui.key('q', pause=0.30)
    ui.move(640, 400); time.sleep(0.90)
    comp_last[0] = None
    im = grab(); b = find_comp(im)
    if b:
        ap = abs_pos(b)
        anchor = (b[1], b[2], ap[0], ap[1])
        print('anchor', (b[1], b[2]), (round(ap[0], 2), round(ap[1], 2)), flush=True)
    g = find_glass(im)
    if not g:
        print('glass NOT FOUND', flush=True)
        shot('2-noglass')
    else:
        gx, gy = g[1], g[2]
        y0 = 24.64 + (400 - gy) / S
        x0 = 45.76 + (640 - gx) / S
        print('glass', g[:7], 'player real est', (round(x0, 2), round(y0, 2)), flush=True)
        shot('2-armed')
        trk0 = ppos()
        print('tracked0', None if trk0 is None else (round(trk0[0], 2), round(trk0[1], 2)), flush=True)
        # 3) A bump west on the window tile (x real ~45.70)
        c0 = None
        tA = time.time()
        ui.hold(H.KC_A, 1.80); time.sleep(0.30)
        c1 = ppos()
        tA1 = time.time()
        print('after A-bump tracked', None if c1 is None else (round(c1[0], 2), round(c1[1], 2)), 'in', round(tA1 - tA, 2), 's', flush=True)
        if c1 is not None and trk0 is not None:
            sp = max(1.0, min(6.0, (trk0[0] - c1[0]) / max(0.3, 1.80)))
            print('SP est', round(sp, 2), flush=True)
            # 4) move S to real y 24.52 (target tracked y = c1.y - (y1_real - 24.52))
            dy = y0 - 24.52
            print('S move dy', round(dy, 2), flush=True)
            ty = c1[1] - dy
            for i in range(4):
                q = ppos()
                if q is None: break
                d = q[1] - ty
                print('S it', i, 'tracked', (round(q[0], 2), round(q[1], 2)), 'd', round(d, 2), flush=True)
                if abs(d) <= 0.07: break
                sec = max(0.05, min(0.60, abs(d) / sp))
                ui.hold(H.KC_S if d > 0 else H.KC_W, sec); time.sleep(0.10)
            q = ppos()
            print('at window tile tracked', None if q is None else (round(q[0], 2), round(q[1], 2)), 'real y ~24.52', 'danger', danger()[-2:], flush=True)
        # 5) swing the axe west into the wall tile (70,38)
        nlines = len(react_lines())
        try:
            last = [l for l in txt().splitlines() if 'OfflineCuriosite] ' in l]
            tB = float(last[-1].split('t=')[1].split()[0]) if last else 0.0
        except Exception:
            tB = 0.0
        ui.move(560, 400); time.sleep(0.14)
        ui.click(560, 400, pause=0.02, button=1)
        time.sleep(0.14); shot('3S-swing')
        time.sleep(0.36); shot('3S-react')
        time.sleep(0.55); shot('3S-advance')
        time.sleep(0.35)
        # 6) retreat east then south (hidden, out of the window wedge)
        ui.hold(H.KC_D, 0.45); time.sleep(0.06)
        ui.hold(H.KC_S, 0.50); time.sleep(0.10)
        ui.move(640, 400); time.sleep(0.25)
        shot('4R-retreat')
        time.sleep(1.0); shot('4R-after1')
        time.sleep(1.5); shot('4R-after2')
        time.sleep(1.5); shot('4R-after3')
        print('--- trace after swing (t>=%s) ---' % tB, flush=True)
        tr = H.parse_trace(ctx['log'], None)
        for x in tr['react']:
            if x['t'] >= tB - 0.2:
                print('R', x['raw'][:230], flush=True)
        for x in tr['decide']:
            if x['t'] >= tB - 0.2:
                print('D', x['raw'][:230], flush=True)
        noisy = set()
        for x in tr['react']:
            if x['t'] >= tB - 0.2 and 45.0 < x['noise'][0] < 46.2:
                noisy.add(tuple(x['noise']))
        for nz in noisy:
            print('--- noise', nz, '---', flush=True)
            by = {}
            for sm in tr['samples']:
                if tuple(sm['noise']) == nz and sm['t'] >= tB - 0.2:
                    by.setdefault(sm['agent'], []).append((sm['t'], sm['dist'], sm['goal']))
            for a, v in by.items():
                print('SAMPLES', a, 'first', v[0], 'min', min(v, key=lambda z: z[1]), 'last', v[-1], 'n', len(v), flush=True)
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
    print('DONE', flush=True)
