#!/usr/bin/env python3
"""Step 2 "Curiosite prudente" runtime harness.

Headless gamescope 1280x800, isolated HOME seeded from samples/saves,
XTest clicks. Sessions:
  ui1, ui2, legacy  : F1 menu proof (key sor.ai.curiosite, default, mirror, migration, persist).
  noise-oos on/off  : level 7, DoorDetonator explosion at the keypad door (loud noise volume 3).
  noise-view        : exploratoire, non implemente dans ce harnais (voir exploratory/route*.py).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get('SOR_ROOT', os.path.abspath(os.path.join(HERE, '..', '..', '..', '..')))
BUILD_FINAL = os.path.join(ROOT, 'runtime/unity-project/linux-build')
BUILD_MEASURE = os.path.join(ROOT, 'runtime/unity-project/linux-build-measure')
SAMPLES = os.path.join(ROOT, 'samples/saves')
PROOF = os.environ.get('SOR_CURIO_PROOF', '/tmp/sor-curio-proof')
HARNESS = HERE
PREF_REL = '.config/unity3d/unknown/unknown/prefs'
BASE_PREFS = os.path.join(HARNESS, 'prefs_base.xml')
W, H = 1280, 800


def sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def read_text(p):
    try:
        with open(p, encoding='utf-8', errors='replace') as f:
            return f.read()
    except FileNotFoundError:
        return ''


def seed_home(home):
    if os.path.isdir(home):
        shutil.rmtree(home)
    cfg = os.path.join(home, '.config/unity3d/Streets of Rogue/Streets of Rogue')
    os.makedirs(os.path.dirname(cfg), exist_ok=True)
    shutil.copytree(SAMPLES, cfg)
    os.makedirs(os.path.join(home, '.local/share'), exist_ok=True)
    xdg = os.path.join(home, 'xdg')
    os.makedirs(xdg, mode=0o700, exist_ok=True)
    os.chmod(xdg, 0o700)


def make_home(home, ai=None, legacy_curiosity=None):
    """Seed home, write prefs with optional sor.ai.* integer entries.

    ai: dict key->int for exact prefs. legacy_curiosity: if not None, write only
    sor.ai.curiosity (no sor.ai.curiosite) to test the legacy fallback.
    """
    seed_home(home)
    pp = os.path.join(home, PREF_REL)
    os.makedirs(os.path.dirname(pp), exist_ok=True)
    txt = read_text(BASE_PREFS)
    entries = dict(ai or {})
    if legacy_curiosity is not None:
        entries['sor.ai.curiosity'] = legacy_curiosity
    for k, v in entries.items():
        txt = re.sub(r'\t<pref name="%s" type="int">[^<]*</pref>\n' % re.escape(k), '', txt)
        txt = txt.replace('</unity_prefs>', '\t<pref name="%s" type="int">%s</pref>\n</unity_prefs>' % (k, v))
    with open(pp, 'w', encoding='utf-8') as f:
        f.write(txt)
    return home


def prefs_values(home):
    txt = read_text(os.path.join(home, PREF_REL))
    return {m.group(1): m.group(3) for m in re.finditer(r'<pref name="([^"]+)" type="([^"]+)">([^<]*)</pref>', txt)}


def sor_prefs(home):
    return {k: v for k, v in prefs_values(home).items() if k.startswith('sor.')}


def ssvsave_snapshot(home):
    root = os.path.join(home, '.local/share/StreetsOfRogue-Rebuild')
    out = {}
    if not os.path.isdir(root):
        return out
    for dp, _, fs in os.walk(root):
        for f in sorted(fs):
            if f.endswith('.ssvsave'):
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, root).replace(os.sep, '/')
                with open(p, 'rb') as fh:
                    data = fh.read()
                out[rel] = {'bytes': len(data), 'sha256': sha_bytes(data), 'contains_sor_ai': b'sor.ai' in data}
    return out


def samples_hash():
    h = hashlib.sha256()
    n = 0
    for dp, _, fs in os.walk(SAMPLES):
        for f in sorted(fs):
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, SAMPLES).replace(os.sep, '/')
            with open(p, 'rb') as fh:
                data = fh.read()
            h.update(rel.encode('utf-8') + b'\0' + hashlib.sha256(data).digest())
            n += 1
    return n, h.hexdigest()


def launch(build_dir, home, name, extra_env=None):
    os.makedirs(PROOF, exist_ok=True)
    log = os.path.join(PROOF, name + '.game.log')
    gslog = os.path.join(PROOF, name + '.gamescope.log')
    for p in (log, gslog):
        if os.path.exists(p):
            os.remove(p)
    env = os.environ.copy()
    for k in ('XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'DISPLAY', 'WAYLAND_DISPLAY'):
        env.pop(k, None)
    env['HOME'] = home
    env['XDG_CONFIG_HOME'] = os.path.join(home, '.config')
    env['XDG_DATA_HOME'] = os.path.join(home, '.local/share')
    env['XDG_CACHE_HOME'] = os.path.join(home, '.cache')
    env['XDG_STATE_HOME'] = os.path.join(home, '.local/state')
    env['XDG_RUNTIME_DIR'] = os.path.join(home, 'xdg')
    env['SOR_MIGRATION_CHOICE'] = 'accept'
    if extra_env:
        env.update(extra_env)
    cmd = ['gamescope', '--backend', 'headless', '-W', str(W), '-H', str(H), '-w', str(W), '-h', str(H), '--',
           os.path.join(build_dir, 'StreetsOfRogueLinux.x86_64'), '-screen-fullscreen', '0',
           '-screen-width', str(W), '-screen-height', str(H), '-logFile', log]
    gsf = open(gslog, 'wb', buffering=0)
    proc = subprocess.Popen(cmd, cwd=build_dir, env=env, stdin=subprocess.DEVNULL,
                            stdout=gsf, stderr=subprocess.STDOUT, start_new_session=True)
    xdisp = None
    end = time.time() + 20
    while time.time() < end:
        m = re.search(r'Starting Xwayland on (:\d+)', read_text(gslog))
        if m:
            xdisp = m.group(1)
            break
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    if not xdisp:
        stop(proc, gsf)
        raise RuntimeError('no Xwayland display in ' + gslog)
    return {'proc': proc, 'gsf': gsf, 'log': log, 'gslog': gslog, 'xdisp': xdisp, 'home': home, 'name': name}


def stop(proc, gsf):
    try:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass
    try:
        gsf.close()
    except Exception:
        pass


def wait_log(log, needle, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if needle in read_text(log):
            return True
        time.sleep(0.15)
    return False


def wait_log_re(log, pattern, timeout):
    rx = re.compile(pattern)
    end = time.time() + timeout
    while time.time() < end:
        m = rx.search(read_text(log))
        if m:
            return m
        time.sleep(0.15)
    return None


def wait_log_count(log, needle, count, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if read_text(log).count(needle) >= count:
            return True
        time.sleep(0.15)
    return False


class Ui:
    def __init__(self, xdisp):
        from Xlib import display, X, XK
        from Xlib.ext import xtest
        self.X = X
        self.XK = XK
        self.xtest = xtest
        self.d = display.Display(xdisp)
        self.d.sync()
        self.win = None
        end = time.time() + 25
        while time.time() < end:
            try:
                root = self.d.screen().root
                stack = [root]
                while stack:
                    w = stack.pop()
                    try:
                        nm = w.get_wm_name()
                        if nm and 'Streets of Rogue' in str(nm):
                            g = w.get_geometry()
                            if g.width == W and g.height == H:
                                self.win = w
                                break
                        stack.extend(list(w.query_tree().children))
                    except Exception:
                        pass
                if self.win:
                    break
            except Exception:
                pass
            time.sleep(0.3)
        if self.win is None:
            raise RuntimeError('window Streets of Rogue 1280x800 not found')
        try:
            self.win.set_input_focus(self.X.RevertToParent, self.X.CurrentTime)
        except Exception:
            pass
        self.d.sync()

    def click(self, x, y, pause=0.35, button=1):
        xt = self.xtest
        X = self.X
        xt.fake_input(self.d, X.MotionNotify, x=x, y=y)
        self.d.sync()
        time.sleep(0.12)
        xt.fake_input(self.d, X.ButtonPress, button)
        self.d.sync()
        time.sleep(0.08)
        xt.fake_input(self.d, X.ButtonRelease, button)
        self.d.sync()
        time.sleep(pause)

    def key(self, name, pause=0.4):
        xt = self.xtest
        X = self.X
        kc = self.d.keysym_to_keycode(self.XK.string_to_keysym(name))
        xt.fake_input(self.d, X.KeyPress, kc)
        self.d.sync()
        time.sleep(0.06)
        xt.fake_input(self.d, X.KeyRelease, kc)
        self.d.sync()
        time.sleep(pause)

    def keycode_down(self, kc):
        self.xtest.fake_input(self.d, self.X.KeyPress, kc)
        self.d.sync()

    def keycode_up(self, kc):
        self.xtest.fake_input(self.d, self.X.KeyRelease, kc)
        self.d.sync()

    def hold(self, kc, seconds):
        self.keycode_down(kc)
        time.sleep(seconds)
        self.keycode_up(kc)

    def move(self, x, y):
        self.xtest.fake_input(self.d, self.X.MotionNotify, x=x, y=y)
        self.d.sync()

    def shot(self, path):
        self.d.sync()
        raw = self.win.get_image(0, 0, W, H, self.X.ZPixmap, 0xFFFFFFFF).data
        im = Image.frombytes('RGB', (W, H), raw, 'raw', 'BGRX')
        im.save(path, format='PNG')
        return {'file': os.path.basename(path), 'bytes': os.path.getsize(path), 'sha256': sha_file(path)}

    def close(self):
        try:
            self.d.close()
        except Exception:
            pass


# physical QWERTY keycodes (fr layout): w=25 a=38 s=39 d=40
KC_W, KC_A, KC_S, KC_D = 25, 38, 39, 40


def boot(ctx):
    if not wait_log(ctx['log'], 'Window Gain Focus', 40):
        stop(ctx['proc'], ctx['gsf'])
        raise RuntimeError('main menu marker missing')
    time.sleep(4.5)


def resume(ui, log):
    for _ in range(3):
        ui.click(640, 414, pause=0.5)
        if wait_log(log, 'FADE11', 12):
            time.sleep(4.0)
            return
        time.sleep(1.0)
    raise RuntimeError('FADE11 missing')


def base_result(name, ctx=None):
    res = {'session': name, 'loadAtStart': list(os.getloadavg()),
           'samplesHash': {'files': samples_hash()[0], 'sha256': samples_hash()[1]}}
    if ctx:
        res['log'] = ctx['log']
        res['log_sha256'] = sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
        res['home'] = ctx['home']
    return res


def finish(res, ctx, ui):
    if ui:
        ui.close()
    if ctx:
        txt = read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['exception_lines'] = [l.strip() for l in txt.splitlines() if 'Exception' in l][:10]
        res['prefs'] = sor_prefs(ctx['home'])
        res['log_sha256'] = sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
        res['loadAtEnd'] = list(os.getloadavg())
        stop(ctx['proc'], ctx['gsf'])
    out = os.path.join(PROOF, res['session'] + '.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('RESULT ' + res['session'] + ' ' + json.dumps({k: v for k, v in res.items() if k not in ('shots', 'traceSamples', 'traceReact', 'traceDecide')}, ensure_ascii=False))


# ---------------- UI sessions ----------------

def run_ui1():
    home = os.path.join(PROOF, 'home-ui1')
    make_home(home)  # no sor.ai.* => defaults
    ctx = launch(BUILD_FINAL, home, 'ui1')
    res = base_result('ui1', ctx)
    ui = None
    shots = {}
    ssv_before = ssvsave_snapshot(home)
    try:
        boot(ctx)
        ui = Ui(ctx['xdisp'])
        time.sleep(1.0)
        resume(ui, ctx['log'])
        ssv_after_load = ssvsave_snapshot(home)
        shots['ui1-01-level7'] = ui.shot(os.path.join(PROOF, 'ui1-01-level7.png'))
        ui.key('F1')
        time.sleep(0.7)
        shots['ui1-02-affichage'] = ui.shot(os.path.join(PROOF, 'ui1-02-affichage.png'))
        ui.click(577, 212)
        time.sleep(0.5)
        shots['ui1-03-ia-defaults'] = ui.shot(os.path.join(PROOF, 'ui1-03-ia-defaults.png'))
        res['prefs_defaults'] = sor_prefs(home)
        ui.click(868, 528)  # IA classique Oui -> Non
        time.sleep(0.5)
        shots['ui1-04-classic-off'] = ui.shot(os.path.join(PROOF, 'ui1-04-classic-off.png'))
        res['prefs_classic_off'] = sor_prefs(home)
        ui.click(868, 248)  # ligne 1 Curiosite prudente Non -> Oui
        time.sleep(0.5)
        shots['ui1-05-curiosite-on'] = ui.shot(os.path.join(PROOF, 'ui1-05-curiosite-on.png'))
        res['prefs_curiosite_on'] = sor_prefs(home)
        ui.click(868, 248)  # Oui -> Non
        time.sleep(0.5)
        res['prefs_curiosite_off'] = sor_prefs(home)
        ui.click(868, 248)  # Non -> Oui (left ON)
        time.sleep(0.5)
        res['prefs_curiosite_on_again'] = sor_prefs(home)
        ui.click(439, 587)  # bouton IA classique (tout a Non)
        time.sleep(0.6)
        shots['ui1-06-reset-classic'] = ui.shot(os.path.join(PROOF, 'ui1-06-reset-classic.png'))
        res['prefs_after_reset'] = sor_prefs(home)
        ui.click(868, 528)  # classic Non
        time.sleep(0.4)
        ui.click(868, 248)  # curiosite Oui
        time.sleep(0.5)
        shots['ui1-07-curiosite-on-final'] = ui.shot(os.path.join(PROOF, 'ui1-07-curiosite-on-final.png'))
        res['prefs_final'] = sor_prefs(home)
        ui.click(735, 212)
        time.sleep(0.5)
        shots['ui1-08-ambiance'] = ui.shot(os.path.join(PROOF, 'ui1-08-ambiance.png'))
        ssv_after = ssvsave_snapshot(home)
        txt = read_text(ctx['log'])
        res['boot_prefs_line'] = next((l.strip() for l in txt.splitlines() if '[OfflineAI] prefs' in l), None)
        res['checks'] = {
            'boot_defaults': 'classic=1' in txt and 'curiosite=0' in txt and '[OfflineAI] prefs' in txt,
            'texts_40_16': '[OfflineAI] textes: 40 repliques, 16 categories' in txt,
            'classic_off_logged': '[OfflineOptions] ai.classic=0' in txt,
            'curiosite_on_logged': '[OfflineOptions] sor.ai.curiosite=1' in txt,
            'curiosite_off_logged': '[OfflineOptions] sor.ai.curiosite=0' in txt,
            'classic_reset_logged': '[OfflineOptions] ai.classic=1 (tous les interrupteurs IA a 0)' in txt,
            'default_no_sor_keys': res['prefs_defaults'] == {},
            'classic_off_classic0': res['prefs_classic_off'].get('sor.ai.classic') == '0',
            'on_writes_canonical_and_mirror': res['prefs_curiosite_on'].get('sor.ai.curiosite') == '1' and res['prefs_curiosite_on'].get('sor.ai.curiosity') == '1',
            'off_writes_both_zero': res['prefs_curiosite_off'].get('sor.ai.curiosite') == '0' and res['prefs_curiosite_off'].get('sor.ai.curiosity') == '0',
            'reset_all_zero': res['prefs_after_reset'].get('sor.ai.classic') == '1' and all(v == '0' for k, v in res['prefs_after_reset'].items() if k.startswith('sor.ai.') and k != 'sor.ai.classic'),
            'final_on': res['prefs_final'].get('sor.ai.classic') == '0' and res['prefs_final'].get('sor.ai.curiosite') == '1',
            'ssvsave_unchanged_since_load': ssv_after_load == ssv_after,
            'ssvsave_unchanged_since_seed': ssv_before == ssv_after,
            'ssvsave_contains_sor_ai': any(v['contains_sor_ai'] for v in ssv_after.values()),
        }
        res['ssvsave_after_load'] = ssv_after_load
        res['ssvsave_after'] = ssv_after
        res['prefs_final_all'] = sor_prefs(home)
        res['shots'] = shots
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finish(res, ctx, ui)
    return res


def run_ui2():
    """Relaunch same uid home (ui1 left classic=0, curiosite=1) + legacy fallback session."""
    home = os.path.join(PROOF, 'home-ui1')
    ctx = launch(BUILD_FINAL, home, 'ui2')
    res = base_result('ui2', ctx)
    ui = None
    try:
        boot(ctx)
        txt = read_text(ctx['log'])
        res['boot_prefs_line'] = next((l.strip() for l in txt.splitlines() if '[OfflineAI] prefs' in l), None)
        ui = Ui(ctx['xdisp'])
        time.sleep(1.0)
        resume(ui, ctx['log'])
        ui.key('F1')
        time.sleep(0.6)
        ui.click(577, 212)
        time.sleep(0.5)
        res['shots'] = {'ui2-01-persist-ia': ui.shot(os.path.join(PROOF, 'ui2-01-persist-ia.png'))}
        res['checks'] = {
            'boot_has_classic0_curiosite1': res['boot_prefs_line'] is not None and 'classic=0' in res['boot_prefs_line'] and 'curiosite=1' in res['boot_prefs_line'],
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finish(res, ctx, ui)

    # legacy fallback: only sor.ai.curiosity=1 (canonical missing)
    home2 = os.path.join(PROOF, 'home-legacy')
    make_home(home2, ai={'sor.ai.classic': 0}, legacy_curiosity=1)
    ctx2 = launch(BUILD_FINAL, home2, 'legacy')
    res2 = base_result('legacy', ctx2)
    ui2 = None
    try:
        boot(ctx2)
        txt2 = read_text(ctx2['log'])
        res2['boot_prefs_line'] = next((l.strip() for l in txt2.splitlines() if '[OfflineAI] prefs' in l), None)
        ui2 = Ui(ctx2['xdisp'])
        time.sleep(1.0)
        resume(ui2, ctx2['log'])
        ui2.key('F1')
        time.sleep(0.6)
        ui2.click(577, 212)
        time.sleep(0.5)
        res2['shots'] = {'legacy-01-ia-fallback-on': ui2.shot(os.path.join(PROOF, 'legacy-01-ia-fallback-on.png'))}
        res2['prefs_boot'] = sor_prefs(home2)
        ui2.click(868, 248)  # Oui -> Non: writes both canonical and mirror
        time.sleep(0.5)
        res2['shots']['legacy-02-ia-fallback-off'] = ui2.shot(os.path.join(PROOF, 'legacy-02-ia-fallback-off.png'))
        res2['prefs_off'] = sor_prefs(home2)
        ui2.click(868, 248)
        time.sleep(0.5)
        res2['prefs_on'] = sor_prefs(home2)
        res2['checks'] = {
            'boot_fallback_curiosite1': res2['boot_prefs_line'] is not None and 'curiosite=1' in res2['boot_prefs_line'],
            'mirror_written_zero': res2['prefs_off'].get('sor.ai.curiosite') == '0' and res2['prefs_off'].get('sor.ai.curiosity') == '0',
            'mirror_written_one': res2['prefs_on'].get('sor.ai.curiosite') == '1' and res2['prefs_on'].get('sor.ai.curiosity') == '1',
        }
        res2['exception_count'] = sum(1 for l in txt2.splitlines() if 'Exception' in l)
    except Exception as e:
        res2['error'] = '%s: %s' % (type(e).__name__, e)
    finish(res2, ctx2, ui2)
    return res


# ---------------- level 7 movement helpers ----------------

def go_to_door_and_place(ui, name):
    """From level start: walk to the locked keypad door, open menu, place Detonator."""
    ui.move(640, 400)
    time.sleep(0.3)
    ui.hold(KC_W, 1.2)
    time.sleep(0.2)
    ui.hold(KC_D, 0.78)
    time.sleep(0.2)
    ui.hold(KC_W, 0.35)
    time.sleep(0.2)
    ui.hold(KC_A, 0.12)
    time.sleep(0.2)
    ui.hold(KC_W, 0.15)
    time.sleep(0.3)
    ui.key('e', pause=0.6)
    shots = {'door-menu': ui.shot(os.path.join(PROOF, name + '-01-door-menu.png'))}
    ui.click(635, 552, pause=0.5)  # Place Detonator (2)
    shots['placed'] = ui.shot(os.path.join(PROOF, name + '-02-placed.png'))
    return shots


def parse_trace(log, agent='Guard'):
    txt = read_text(log)
    rreact_on = re.compile(r'\[OfflineCuriosite\] react t=([\d.]+) mode=on agent=([A-Za-z]+)#(-?\d+) pos=\(([\d.-]+),([\d.-]+)\) noise=\(([\d.-]+),([\d.-]+)\) dist=([\d.]+) los=(\d) curious=(\d)(?: stop=\(([\d.-]+),([\d.-]+)\) path=(\d) losrange=([\d.]+))? type=(.*) vol=([\d.]+)')
    rreact_off = re.compile(r'\[OfflineCuriosite\] react t=([\d.]+) mode=off agent=([A-Za-z]+)#(-?\d+) pos=\(([\d.-]+),([\d.-]+)\) noise=\(([\d.-]+),([\d.-]+)\) dist=([\d.]+) los=(\d) type=(.*) vol=([\d.]+)')
    rsample = re.compile(r'\[OfflineCuriosite\] sample t=([\d.]+) agent=([A-Za-z]+)#(-?\d+) pos=\(([\d.-]+),([\d.-]+)\) noise=\(([\d.-]+),([\d.-]+)\) dist=([\d.]+) goal=(\w+) phase=(\d) pathing=(\d) mode=(\w+)')
    rdecide = re.compile(r'\[OfflineCuriosite\] decide t=([\d.]+) agent=([A-Za-z]+)#(-?\d+) pos=\(([\d.-]+),([\d.-]+)\) noise=\(([\d.-]+),([\d.-]+)\) dist=([\d.]+) los=(\d) close=(\d) action=(\w+)')
    out = {'react': [], 'samples': [], 'decide': []}
    for l in txt.splitlines():
        m = rreact_on.search(l)
        if m and (agent is None or m.group(2) == agent):
            out['react'].append({'raw': l, 't': float(m.group(1)), 'mode': 'on', 'agent': m.group(2), 'pos': [float(m.group(4)), float(m.group(5))], 'noise': [float(m.group(6)), float(m.group(7))], 'dist': float(m.group(8)), 'los': int(m.group(9)), 'curious': int(m.group(10)), 'stop': [float(m.group(11)), float(m.group(12))] if m.group(11) else None, 'path': int(m.group(13)) if m.group(13) else None, 'losrange': float(m.group(14)) if m.group(14) else None, 'type': m.group(15), 'vol': float(m.group(16))})
            continue
        m = rreact_off.search(l)
        if m and (agent is None or m.group(2) == agent):
            out['react'].append({'raw': l, 't': float(m.group(1)), 'mode': 'off', 'agent': m.group(2), 'pos': [float(m.group(4)), float(m.group(5))], 'noise': [float(m.group(6)), float(m.group(7))], 'dist': float(m.group(8)), 'los': int(m.group(9)), 'curious': None, 'stop': None, 'path': None, 'losrange': None, 'type': m.group(10), 'vol': float(m.group(11))})
            continue
        m = rsample.search(l)
        if m and (agent is None or m.group(2) == agent):
            out['samples'].append({'raw': l, 't': float(m.group(1)), 'agent': m.group(2), 'pos': [float(m.group(4)), float(m.group(5))], 'noise': [float(m.group(6)), float(m.group(7))], 'dist': float(m.group(8)), 'goal': m.group(9), 'phase': int(m.group(10)), 'pathing': int(m.group(11)), 'mode': m.group(12)})
            continue
        m = rdecide.search(l)
        if m and (agent is None or m.group(2) == agent):
            out['decide'].append({'raw': l, 't': float(m.group(1)), 'agent': m.group(2), 'pos': [float(m.group(4)), float(m.group(5))], 'noise': [float(m.group(6)), float(m.group(7))], 'dist': float(m.group(8)), 'los': int(m.group(9)), 'close': int(m.group(10)), 'action': m.group(11)})
    return out


def run_noise_oos(mode):
    """DoorDetonator explosion on the keypad door = loud noise (volume 3), Guard inside without LOS."""
    on = (mode == 'on')
    name = 'oos-' + mode
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.curiosite': 1})
    else:
        make_home(home, ai={'sor.ai.classic': 0})
    ctx = launch(BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    res = base_result(name, ctx)
    ui = None
    res['shots'] = {}
    try:
        boot(ctx)
        ui = Ui(ctx['xdisp'])
        time.sleep(1.0)
        resume(ui, ctx['log'])
        res['ssvsave_after_load'] = ssvsave_snapshot(home)
        res['prefs_boot'] = sor_prefs(home)
        res['boot_prefs_line'] = next((l.strip() for l in read_text(ctx['log']).splitlines() if '[OfflineAI] prefs' in l), None)
        res['shots'].update(go_to_door_and_place(ui, name))
        time.sleep(2.6)  # Operating 2 s
        ui.hold(KC_S, 2.4)
        time.sleep(0.15)
        ui.hold(KC_A, 0.8)
        time.sleep(0.2)
        res['shots']['away'] = ui.shot(os.path.join(PROOF, name + '-03-away.png'))
        # wait for explosion noise reaction of the Guard
        m = wait_log_re(ctx['log'], r'\[OfflineCuriosite\] react .*agent=Guard', 25)
        res['react_seen'] = bool(m)
        if m:
            time.sleep(0.4)
            res['shots']['react'] = ui.shot(os.path.join(PROOF, name + '-04-react.png'))
            if on:
                md = wait_log_re(ctx['log'], r'\[OfflineCuriosite\] decide .*agent=Guard', 14)
                res['decide_seen'] = bool(md)
                if md:
                    res['shots']['decide'] = ui.shot(os.path.join(PROOF, name + '-05-decide.png'))
                time.sleep(4.0)
                res['shots']['after'] = ui.shot(os.path.join(PROOF, name + '-06-after.png'))
            else:
                # vanilla: wait until Guard reaches the noise (dist <= 1)
                end = time.time() + 16
                reached = False
                next_shot = 0
                while time.time() < end:
                    tr = parse_trace(ctx['log'], 'Guard')
                    if any(s['dist'] <= 1.0 and s['goal'] == 'Curious' for s in tr['samples']):
                        reached = True
                        break
                    if time.time() >= next_shot:
                        ui.shot(os.path.join(PROOF, name + '-05-rush.png'))
                        next_shot = time.time() + 1.5
                    time.sleep(0.2)
                res['reached_noise'] = reached
                time.sleep(0.25)
                res['shots']['arrival'] = ui.shot(os.path.join(PROOF, name + '-06-arrival.png'))
        res['ssvsave_after'] = ssvsave_snapshot(home)
        res['ssvsave_unchanged'] = res.get('ssvsave_after_load') == res['ssvsave_after']
        tr = parse_trace(ctx['log'], 'Guard')
        res['traceReact'] = [x['raw'] for x in tr['react']]
        res['traceDecide'] = [x['raw'] for x in tr['decide']]
        res['traceSamples'] = tr['samples']
        res['guard_summary'] = {
            'react': tr['react'],
            'decide': tr['decide'],
            'sampleCount': len(tr['samples']),
            'minDist': min((s['dist'] for s in tr['samples']), default=None),
            'maxDist': max((s['dist'] for s in tr['samples']), default=None),
            'firstStop': next((s for s in tr['samples'] if s['dist'] <= 6.5 and s['goal'] == 'Curious' and s['pathing'] == 0), None),
            'lastSample': tr['samples'][-1] if tr['samples'] else None,
        }
        samples = tr['samples']
        checks = {
            'boot_curiosite_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('curiosite=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'guard_react_seen': bool(tr['react']),
            'trace_mode_' + mode: all(x['mode'] == mode for x in samples) if samples else False,
        }
        if on:
            decide = tr['decide']
            checks.update({
                'react_curious1': bool(tr['react']) and tr['react'][0].get('curious') == 1,
                'react_stop_set': bool(tr['react']) and tr['react'][0].get('stop') is not None,
                'decide_standdown': bool(decide) and decide[0]['action'] == 'standdown' and decide[0]['los'] == 0 and decide[0]['close'] == 0,
                'stopped_near_6f': any(5.0 <= s['dist'] <= 6.5 and s['goal'] == 'Curious' and s['pathing'] == 0 for s in samples),
                'never_below_5f': bool(samples) and min(s['dist'] for s in samples) >= 5.0,
                'react_ends_after_decide': bool(decide) and bool(samples) and max(s['t'] for s in samples) <= decide[0]['t'] + 2.2,
            })
        else:
            checks.update({
                'no_decide_in_off': len(tr['decide']) == 0,
                'vanilla_reaches_source': any(s['dist'] <= 1.0 and s['goal'] == 'Curious' for s in samples),
                'vanilla_passes_6f': any(s['dist'] <= 3.0 and s['goal'] == 'Curious' for s in samples),
            })
        checks['ssvsave_unchanged'] = bool(res.get('ssvsave_unchanged'))
        checks['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res.get('ssvsave_after', {}).values())
        checks['player_alive'] = 'SetupDeath: Playerr' not in read_text(ctx['log'])
        checks['zero_exceptions'] = sum(1 for l in read_text(ctx['log']).splitlines() if 'Exception' in l) == 0
        res['checks'] = checks
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finish(res, ctx, ui)
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True, choices=['ui1', 'ui2', 'noise-oos'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    a = ap.parse_args()
    if a.session == 'ui1':
        r = run_ui1()
    elif a.session == 'ui2':
        r = run_ui2()
    else:
        r = run_noise_oos(a.mode)
    ok = 'error' not in r and all(r.get('checks', {}).values())
    sys.exit(0 if ok else 2)
