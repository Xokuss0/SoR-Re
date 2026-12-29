#!/usr/bin/env python3
import hashlib, os, re, shutil, signal, subprocess, time
from PIL import Image

ROOT = '/home/dadounipattate/SoR-RE'
SRC_BUILD = os.path.join(ROOT, 'runtime/unity-project/linux-build')
SAMPLES = os.path.join(ROOT, 'samples/saves')
WORK = '/tmp/sor-p2p-step1'
W, H = 1280, 800

def sha_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()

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

def launch(build_dir, home, name, extra_env=None):
    log = os.path.join(WORK, name + '.game.log')
    gslog = os.path.join(WORK, name + '.gamescope.log')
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

class Ui:
    def __init__(self, xdisp):
        from Xlib import display, X, XK
        from Xlib.ext import xtest
        self.X = X; self.XK = XK; self.xtest = xtest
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

    def click(self, x, y, pause=0.35):
        xt = self.xtest; X = self.X
        xt.fake_input(self.d, X.MotionNotify, x=x, y=y)
        self.d.sync(); time.sleep(0.12)
        xt.fake_input(self.d, X.ButtonPress, 1)
        self.d.sync(); time.sleep(0.08)
        xt.fake_input(self.d, X.ButtonRelease, 1)
        self.d.sync(); time.sleep(pause)

    def key(self, name, pause=0.4, mods=()):
        xt = self.xtest; X = self.X
        mod_codes = [self.d.keysym_to_keycode(self.XK.string_to_keysym(m)) for m in mods]
        for mc in mod_codes:
            xt.fake_input(self.d, X.KeyPress, mc)
        kc = self.d.keysym_to_keycode(self.XK.string_to_keysym(name))
        xt.fake_input(self.d, X.KeyPress, kc)
        self.d.sync(); time.sleep(0.06)
        xt.fake_input(self.d, X.KeyRelease, kc)
        for mc in reversed(mod_codes):
            xt.fake_input(self.d, X.KeyRelease, mc)
        self.d.sync(); time.sleep(pause)

    def type_text(self, text, pause=0.05):
        for ch in text:
            if ch.isalnum():
                if ch.isupper():
                    self.key(ch.lower(), pause=pause, mods=('Shift_L',))
                else:
                    self.key(ch, pause=pause)
            else:
                name = {' ': 'space', '.': 'period', ':': 'colon', '-': 'minus'}.get(ch)
                if name is not None:
                    self.key(name, pause=pause)

    def set_field(self, x, y, text):
        self.click(x, y, pause=0.25)
        self.key('a', pause=0.1, mods=('Control_L',))
        self.key('BackSpace', pause=0.1)
        self.type_text(text)
        time.sleep(0.2)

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
