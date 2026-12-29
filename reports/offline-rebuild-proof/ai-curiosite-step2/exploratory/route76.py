"""Route 76 - ON bruit en vue, other track: axe swings near the EW window, E-menu slip attempt (window not broken; Guard came in, SETRELHATE).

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
name = 'route76'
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
    box = (30, 120, 1250, 770)
    if comp_last[0] is not None:
        lx, ly = comp_last[0]
        box = (max(30, lx - 110), max(120, ly - 110), min(1250, lx + 110), min(770, ly + 110))
    pred = lambda r, g, b: g > 90 and g > r + 25 and g > b + 25
    for bx in (box, (30, 120, 1250, 770)) if box != (30, 120, 1250, 770) else (box,):
        cs = blobs_img(im, pred, bx, 440, 760)
        cands = [c for c in cs if 25 <= c[5] - c[3] <= 40 and 34 <= c[6] - c[4] <= 54]
        if cands:
            if comp_last[0] is None:
                best = max(cands, key=lambda c: c[0])
            else:
                lx, ly = comp_last[0]
                best = min(cands, key=lambda c: (c[1] - lx) ** 2 + (c[2] - ly) ** 2)
                if box == (30, 120, 1250, 770) and (best[1] - lx) ** 2 + (best[2] - ly) ** 2 > 170 ** 2:
                    return None
            comp_last[0] = (best[1], best[2])
            return best
    return None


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




SP = [4.2]  # observed walk speed, units per wall second (adaptive, CPU load varies)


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


def go_x(tx, tol=0.12, maxit=10, hi=0.90, ylo=None, yhi=None):
    p = None
    for i in range(maxit):
        p = ppos()
        if p is None:
            print('go_x no blob', i, flush=True); return None
        if ylo is not None and not (ylo <= p[1] <= yhi):
            py = (ylo + yhi) / 2.0
            print('go_x y out', (round(p[0], 2), round(p[1], 2)), '->', round(py, 2), flush=True)
            p = go_y(py, tol=0.08, maxit=5, hi=0.30)
            if p is None: return None
            continue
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


def fire(tag, wait=0.9):
    n0 = len(comp_reacts())
    b = find_comp(grab())
    if not b:
        print('fire', tag, 'NO AIM', flush=True)
        return False
    ax, ay = b[1], b[2]
    p = ppos()
    print('fire', tag, 'aim', (ax, ay), 'pos', None if p is None else (round(p[0], 2), round(p[1], 2)), flush=True)
    ui.move(ax, ay); time.sleep(0.14)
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
    # 1) unlock the south door and enter the player's room (hidden spot, route61/69 prefix)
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
    if anchor is not None:
        # 3) line up with the real EW window (45.44,24.60): y to 24.60 while hidden, then A through it to x<=45.03
        go_y(24.60, tol=0.10, maxit=6, hi=0.30)
        stalls = 0
        for i in range(14):
            p = ppos()
            if p is None:
                print('win no blob', i, flush=True); break
            if p[0] <= 45.03:
                break
            if not (24.45 <= p[1] <= 24.80):
                p = go_y(24.62, tol=0.08, maxit=4, hi=0.25)
                if p is None: break
                continue
            dx = p[0] - 45.00
            sec = max(0.07, min(0.45, dx / SP[0] * 0.9))
            x0 = p[0]
            print('win', i, 'pos', (round(p[0], 2), round(p[1], 2)), 'dx', round(dx, 2), 'sec', round(sec, 2), flush=True)
            hold_meas(H.KC_A, sec)
            q = ppos()
            if q is not None:
                mv = x0 - q[0]
                print('  win moved', round(mv, 2), flush=True)
                if mv > 0.04:
                    SP[0] = max(0.8, min(6.0, 0.6 * SP[0] + 0.4 * mv / sec))
                else:
                    stalls += 1
                    nk = H.KC_W if (stalls % 2) else H.KC_S
                    print('  stall at', (round(q[0], 2), round(q[1], 2)), 'nudge', 'W' if nk == H.KC_W else 'S', flush=True)
                    hold_meas(nk, 0.08)
        p = ppos()
        shot('3-window')
        print('at window', None if p is None else (round(p[0], 2), round(p[1], 2)), 'sp', round(SP[0], 2), 'danger', danger()[-3:], flush=True)
        if p is not None and p[0] <= 46.0 and 24.4 <= p[1] <= 24.8:
            # 3b) break the real EW window (45.44,24.60) with the axe: equip axe (Q cell (207,587)), swings on the tile
            ui.key('q', pause=0.36); ui.click(207, 587, pause=0.22, button=3); ui.key('q', pause=0.30)
            ui.move(640, 400); time.sleep(0.25)
            for k in range(4):
                p = ppos()
                if p is None: break
                sx = int(640 + (45.44 - p[0]) * 58); sy = int(400 - (24.60 - p[1]) * 58)
                print('swing', k, 'p', (round(p[0], 2), round(p[1], 2)), 'click', (sx, sy), flush=True)
                ui.move(sx, sy); time.sleep(0.12)
                ui.click(sx, sy, pause=0.30, button=1)
                time.sleep(0.25)
                rl = [l for l in react_lines() if 'WindowHelper' in l or '(45.44,24.60)' in l or '(45.4' in l]
                print('  react@win', len(rl), flush=True)
                for l in rl[-3:]: print('  WR', l[:200], flush=True)
                if rl and k >= 1: break
            shot('4-broken')
            # 3c) E menu on the window -> SlipThroughWindow (first rows), detect the menu by image diff
            gone = False
            im0 = grab()
            for row in range(3):
                ui.key('e', pause=0.55)
                im1 = grab()
                xs = []; ys = []
                px0 = im0.load(); px1 = im1.load()
                for y in range(380, 770, 2):
                    for x in range(300, 1000, 2):
                        a0 = px0[x, y]; b0 = px1[x, y]
                        if abs(a0[0] - b0[0]) + abs(a0[1] - b0[1]) + abs(a0[2] - b0[2]) > 90:
                            xs.append(x); ys.append(y)
                if not xs:
                    print('menu nopix row', row, flush=True); ui.key('e', pause=0.2); break
                bx0 = min(xs); bx1 = max(xs); by0 = min(ys); by1 = max(ys)
                print('menu row', row, 'bbox', (bx0, by0, bx1, by1), flush=True)
                cx = (bx0 + bx1) // 2
                cy = by0 + 24 + row * 32
                print('  click', (cx, cy), flush=True)
                ui.move(cx, cy); time.sleep(0.12)
                ui.click(cx, cy, pause=0.30, button=1)
                time.sleep(0.35)
                q = ppos()
                print('  after', None if q is None else (round(q[0], 2), round(q[1], 2)), flush=True)
                if q is not None and q[0] <= 45.3:
                    gone = True; break
                im0 = grab()
            shot('4-slipped')
            p = ppos()
            print('after slip', None if p is None else (round(p[0], 2), round(p[1], 2)), 'gone', gone, 'danger', danger()[-4:], flush=True)
            if p is not None and p[0] <= 45.35:
                # 4) re-equip silent pistol (Q cell (137,557)); dash: A to lane x~42.55, W to y~33.0, D to ~44.35
                ui.key('q', pause=0.36); ui.click(137, 557, pause=0.22, button=3); ui.key('q', pause=0.30)
                ui.move(640, 400); time.sleep(0.15)
                shot('4-armed')
                p = go_x(42.55, tol=0.18, maxit=4, hi=0.75)
                shot('5-lane')
                if p is not None:
                    for k in range(5):
                        p = ppos()
                        if p is None: break
                        if p[1] >= 32.85: break
                        dy = 33.0 - p[1]
                        sec = max(0.08, min(0.80, dy / SP[0]))
                        y0 = p[1]
                        hold_meas(H.KC_W, sec)
                        q = ppos()
                        if q is not None:
                            mv = q[1] - y0
                            print('  dash W moved', round(mv, 2), 'in', round(sec, 2), flush=True)
                            if mv > 0.04:
                                SP[0] = max(0.8, min(6.0, 0.6 * SP[0] + 0.4 * mv / sec))
                            else:
                                kk = H.KC_D if k == 0 else (H.KC_A if k == 1 else (H.KC_D if k == 2 else H.KC_W))
                                print('  W stall at', (round(q[0], 2), round(q[1], 2)), 'sidestep', flush=True)
                                hold_meas(kk, 0.10)
                    shot('5-north')
                    p = go_x(44.35, tol=0.15, maxit=4, hi=0.60)
                    ui.move(640, 400); time.sleep(0.05)
                    shot('5-hall')
                    print('dash done; danger', danger()[-4:], flush=True)
                    b = find_comp(grab())
                    if b:
                        ax0, ay0 = abs_pos(b)
                        print('LOS spot est', (round(ax0, 2), round(ay0, 2)), flush=True)
                hit = fire('a')
                if not hit:
                    hold_meas(H.KC_D, 0.16)
                    hit = fire('b')
                if not hit:
                    hold_meas(H.KC_W, 0.16)
                    hold_meas(H.KC_D, 0.16)
                    hit = fire('c')
                if hit:
                    shot('5-impact')
                    time.sleep(0.25); shot('5-after1')
                    time.sleep(0.35); shot('5-after2')
                    hold_meas(H.KC_A, 0.60)
                    hold_meas(H.KC_S, 0.40)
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
    for l in react_lines()[-20:]:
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
