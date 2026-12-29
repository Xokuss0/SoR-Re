#!/usr/bin/env python3
"""Step 1 UI proof harness (rebuilt after desktop restart).
Sessions: 1 (toggles), 2 (persistence + classic reset), 3 (relaunch persistence), missing (absent repliques.txt).
"""
import argparse, hashlib, json, os, re, shutil, signal, subprocess, sys, time
from PIL import Image

ROOT = os.environ.get('SOR_ROOT', os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..')))
BUILD = os.path.join(ROOT, 'runtime/unity-project/linux-build')
EXE = os.path.join(BUILD, 'StreetsOfRogueLinux.x86_64')
SAMPLES = os.path.join(ROOT, 'samples/saves')
PROOF = os.environ.get('SOR_STEP1_PROOF', '/tmp/sor-step1-proof')
UI = os.path.join(PROOF, 'ui')
TEXT_SRC = os.path.join(ROOT, 'scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt')
TEXT_BUILD = os.path.join(BUILD, 'StreetsOfRogueLinux_Data/StreamingAssets/OfflineAI/repliques.txt')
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
    os.makedirs(os.path.join(home, 'xdg'), mode=0o700, exist_ok=True)
    os.chmod(os.path.join(home, 'xdg'), 0o700)

def launch(home, name, extra_env=None, build_dir=BUILD):
    log = os.path.join(UI, name + '.game.log')
    gslog = os.path.join(UI, name + '.gamescope.log')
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
    # find Xwayland display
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
        raise RuntimeError('no Xwayland display in gamescope log')
    return {'proc': proc, 'gsf': gsf, 'log': log, 'gslog': gslog, 'xdisp': xdisp, 'home': home}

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
        self.d.sync()
        time.sleep(0.12)
        xt.fake_input(self.d, X.ButtonPress, 1)
        self.d.sync()
        time.sleep(0.08)
        xt.fake_input(self.d, X.ButtonRelease, 1)
        self.d.sync()
        time.sleep(pause)

    def key(self, name, pause=0.5):
        xt = self.xtest; X = self.X
        kc = self.d.keysym_to_keycode(self.XK.string_to_keysym(name))
        xt.fake_input(self.d, X.KeyPress, kc)
        self.d.sync()
        time.sleep(0.08)
        xt.fake_input(self.d, X.KeyRelease, kc)
        self.d.sync()
        time.sleep(pause)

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

def boot_to_level(log, ui=None):
    if not wait_log(log, 'Window Gain Focus', 40):
        raise RuntimeError('main menu marker missing')
    time.sleep(4.5)
    if ui is not None:
        time.sleep(1.0)

def resume_to_level(ui, log, name):
    ui.click(640, 414, pause=0.5)
    if not wait_log(log, 'FADE11', 14):
        ui.click(640, 414, pause=0.5)
        if not wait_log(log, 'FADE11', 30):
            raise RuntimeError('FADE11 missing in ' + name)
    time.sleep(4.0)

def open_ia(ui, log):
    ui.key('F1')
    time.sleep(0.4)
    n0 = read_text(log).count('[OfflineAI] prefs')
    ui.click(577, 212)
    time.sleep(0.4)

def prefs_parse(home):
    p = os.path.join(home, '.config/unity3d/unknown/unknown/prefs')
    txt = read_text(p)
    out = {}
    for m in re.finditer(r'<pref name="([^"]+)" type="([^"]+)">([^<]*)</pref>', txt):
        out[m.group(1)] = {'type': m.group(2), 'value': m.group(3)}
    return out, (sha_file(p) if os.path.isfile(p) else None)

def sor_prefs(home):
    allp, sha = prefs_parse(home)
    return {k: v['value'] for k, v in allp.items() if k.startswith('sor.')}, sha

# Boot line keys (canonical + legacy mirrors) and log keys of the IA page rows, in row order.
FEATURE_LOG_KEYS = ['curiosite', 'laisserpasser', 'errands', 'temoignage', 'salutations', 'chatter', 'ambiance']
MIRROR_KEYS = ['curiosity', 'yield', 'gangAlert', 'greetings', 'ambient']
BOOT_ALL_OFF = ['classic=1', 'curiosity=0', 'yield=0', 'laisserpasser=0', 'errands=0', 'gangAlert=0', 'greetings=0',
                'chatter=0', 'ambient=0', 'curiosite=0', 'temoignage=0', 'salutations=0', 'ambiance=0']
BOOT_ALL_ON = ['classic=0', 'curiosity=1', 'yield=1', 'laisserpasser=1', 'errands=1', 'gangAlert=1', 'greetings=1',
               'chatter=1', 'ambient=1', 'curiosite=1', 'temoignage=1', 'salutations=1', 'ambiance=1']

def boot_tokens(line, tokens):
    parts = (' ' + (line or '') + ' ').split()
    return all(t in parts for t in tokens)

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
                out[rel] = {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
                            'contains_sor_ai': b'sor.ai' in data}
    return out

def ai_lines(txt):
    return [ln.strip() for ln in txt.splitlines() if '[OfflineAI]' in ln or '[OfflineOptions]' in ln]

def finish(name, res, ui=None, ctx=None):
    if ctx:
        ctx['txt'] = read_text(ctx['log'])
        ctx['ai_lines'] = ai_lines(ctx['txt'])
        res['exception_lines'] = [ln.strip() for ln in ctx['txt'].splitlines() if 'Exception' in ln][:10]
        res['exception_count'] = sum(1 for ln in ctx['txt'].splitlines() if 'Exception' in ln)
        res['log'] = ctx['log']; res['log_bytes'] = os.path.getsize(ctx['log']); res['log_sha256'] = sha_file(ctx['log'])
        res['gamescope_log'] = ctx['gslog']
        res['prefs'], res['prefs_sha256'] = sor_prefs(ctx['home'])
        res['ssvsave'] = ssvsave_snapshot(ctx['home'])
    if ui:
        ui.close()
    if ctx:
        stop(ctx['proc'], ctx['gsf'])
    out = os.path.join(PROOF, 'ui', name + '.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print('RESULT ' + name + ' ' + json.dumps({k: res[k] for k in res if k not in ('ai_lines', 'ssvsave', 'prefs', 'txt')}, ensure_ascii=False))

def session1():
    home = os.path.join(PROOF, 'home-main')
    seed_home(home)
    res = {'session': '1-toggles'}
    ctx = launch(home, 's1')
    ui = None
    try:
        boot_to_level(ctx['log'])
        ui = Ui(ctx['xdisp'])
        time.sleep(1.0)
        res['shots'] = {}
        res['shots']['01-main-menu'] = ui.shot(os.path.join(UI, '01-main-menu.png'))
        ui.click(640, 414, pause=0.5)
        if not wait_log(ctx['log'], 'FADE11', 45):
            raise RuntimeError('FADE11 missing in s1')
        time.sleep(4.0)
        res['ssvsave_before_f1'] = ssvsave_snapshot(home)
        res['shots']['02-level7'] = ui.shot(os.path.join(UI, '02-level7.png'))
        ui.key('F1'); time.sleep(0.7)
        res['shots']['03-f1-affichage'] = ui.shot(os.path.join(UI, '03-f1-affichage.png'))
        ui.click(577, 212); time.sleep(0.5)
        res['shots']['04-ia-defaults'] = ui.shot(os.path.join(UI, '04-ia-defaults.png'))
        n = len(read_text(ctx['log']).splitlines())
        ui.click(868, 528); time.sleep(0.5)
        res['shots']['05-ia-classic-off'] = ui.shot(os.path.join(UI, '05-ia-classic-off.png'))
        keys = FEATURE_LOG_KEYS
        ys = [248, 288, 328, 368, 408, 448, 488]
        for k, y in zip(keys, ys):
            ui.click(868, y); time.sleep(0.35)
        time.sleep(0.5)
        res['shots']['06-ia-all-on'] = ui.shot(os.path.join(UI, '06-ia-all-on.png'))
        res['prefs_after_ai_all_on'] = sor_prefs(home)[0]
        ui.click(735, 212); time.sleep(0.5)
        res['shots']['07-ambiance-all-on'] = ui.shot(os.path.join(UI, '07-ambiance-all-on.png'))
        ui.click(868, 288); time.sleep(0.5)
        res['shots']['08-ambiance-chatter-off'] = ui.shot(os.path.join(UI, '08-ambiance-chatter-off.png'))
        res['prefs_after_chatter_off'] = sor_prefs(home)[0]
        ui.click(868, 288); time.sleep(0.4)
        ui.click(439, 451); time.sleep(0.6)
        res['shots']['09-ambiance-reloaded'] = ui.shot(os.path.join(UI, '09-ambiance-reloaded.png'))
        res['prefs_after_reload'] = sor_prefs(home)[0]
        res['ssvsave_after_f1'] = ssvsave_snapshot(home)
        txt = read_text(ctx['log'])
        res['boot_prefs_line'] = next((ln.strip() for ln in txt.splitlines() if '[OfflineAI] prefs' in ln), None)
        res['checks'] = {
            'boot_defaults_classic_1': boot_tokens(res['boot_prefs_line'], BOOT_ALL_OFF),
            'classic_off_logged': '[OfflineOptions] ai.classic=0' in txt,
            'all_feature_on_logged': all(('[OfflineOptions] sor.ai.' + k + '=1') in txt for k in keys),
            'mirrors_written': all(res['prefs_after_ai_all_on'].get('sor.ai.' + k) == '1' for k in keys + MIRROR_KEYS),
            'chatter_off_logged': '[OfflineOptions] sor.ai.chatter=0' in txt,
            'chatter_on_again_logged': txt.count('[OfflineOptions] sor.ai.chatter=1') >= 1,
            'texts_loaded_40_16': '[OfflineAI] textes: 40 repliques, 16 categories' in txt,
            'texts_reloaded_logged': '[OfflineOptions] textes recharges' in txt,
            'fade11': 'FADE11' in txt,
        }
        res['ssvsave_unchanged'] = res['ssvsave_before_f1'] == res['ssvsave_after_f1']
        res['ssvsave_contains_sor_ai'] = any(v['contains_sor_ai'] for v in res['ssvsave_after_f1'].values())
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finish('s1-toggles', res, ui, ctx)
    return res

def session2():
    home = os.path.join(PROOF, 'home-main')
    res = {'session': '2-persist-reset'}
    ctx = launch(home, 's2')
    ui = None
    try:
        boot_to_level(ctx['log'])
        txt0 = read_text(ctx['log'])
        res['boot_prefs_line'] = next((ln.strip() for ln in txt0.splitlines() if '[OfflineAI] prefs' in ln), None)
        res['prefs_at_boot'] = sor_prefs(home)[0]
        ui = Ui(ctx['xdisp'])
        resume_to_level(ui, ctx['log'], 's2')
        ui.key('F1'); time.sleep(0.6)
        ui.click(577, 212); time.sleep(0.5)
        res['shots'] = {}
        res['shots']['10-persist-boot-ia'] = ui.shot(os.path.join(UI, '10-persist-boot-ia.png'))
        ui.click(439, 587); time.sleep(0.7)
        res['shots']['11-classic-reset'] = ui.shot(os.path.join(UI, '11-classic-reset.png'))
        res['prefs_after_reset'] = sor_prefs(home)[0]
        txt = read_text(ctx['log'])
        res['checks'] = {
            'boot_has_classic_0_all_on': boot_tokens(res['boot_prefs_line'], BOOT_ALL_ON),
            'classic_button_logged': '[OfflineOptions] ai.classic=1 (tous les interrupteurs IA a 0)' in txt,
            'fade11': 'FADE11' in txt,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finish('s2-persist-reset', res, ui, ctx)
    return res

def session3():
    home = os.path.join(PROOF, 'home-main')
    res = {'session': '3-relaunch-after-reset'}
    ctx = launch(home, 's3')
    ui = None
    try:
        boot_to_level(ctx['log'])
        txt0 = read_text(ctx['log'])
        res['boot_prefs_line'] = next((ln.strip() for ln in txt0.splitlines() if '[OfflineAI] prefs' in ln), None)
        res['prefs_at_boot'] = sor_prefs(home)[0]
        ui = Ui(ctx['xdisp'])
        resume_to_level(ui, ctx['log'], 's3')
        ui.key('F1'); time.sleep(0.6)
        ui.click(577, 212); time.sleep(0.5)
        res['shots'] = {}
        res['shots']['12-persist-relaunch-classic'] = ui.shot(os.path.join(UI, '12-persist-relaunch-classic.png'))
        txt = read_text(ctx['log'])
        res['checks'] = {
            'boot_has_classic_1_all_off': boot_tokens(res['boot_prefs_line'], BOOT_ALL_OFF),
            'fade11': 'FADE11' in txt,
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finish('s3-relaunch-after-reset', res, ui, ctx)
    return res

def session_missing():
    home = os.path.join(PROOF, 'home-missing')
    seed_home(home)
    res = {'session': 'missing-texts'}
    backup = os.path.join(PROOF, 'repliques.txt.backup')
    sha_before = sha_file(TEXT_BUILD)
    shutil.copy2(TEXT_BUILD, backup)
    os.remove(TEXT_BUILD)
    ctx = None
    ui = None
    try:
        ctx = launch(home, 'missing')
        boot_to_level(ctx['log'])
        ui = Ui(ctx['xdisp'])
        resume_to_level(ui, ctx['log'], 'missing')
        ui.key('F1'); time.sleep(0.6)
        ui.click(735, 212); time.sleep(0.5)
        res['shots'] = {}
        res['shots']['13-missing-text-file'] = ui.shot(os.path.join(UI, '13-missing-text-file.png'))
        txt = read_text(ctx['log'])
        res['absent_text_lines'] = [ln.strip() for ln in txt.splitlines() if '[OfflineAI] textes:' in ln]
        res['checks'] = {
            'absent_logged': '[OfflineAI] textes: fichier absent (StreamingAssets/OfflineAI/repliques.txt): aucun texte' in txt,
            'fade11': 'FADE11' in txt,
        }
        res['text_file_sha_before'] = sha_before
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    finally:
        if os.path.isfile(backup):
            shutil.copy2(backup, TEXT_BUILD)
        res['restored_sha256'] = sha_file(TEXT_BUILD) if os.path.isfile(TEXT_BUILD) else None
        res['restored_ok'] = res['restored_sha256'] == sha_before
    res.setdefault('checks', {})['text_file_restored'] = res.get('restored_ok') is True
    finish('missing-texts', res, ui, ctx)
    return res

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True)
    a = ap.parse_args()
    fn = {'1': session1, '2': session2, '3': session3, 'missing': session_missing}[a.session]
    r = fn()
    sys.exit(0 if ('error' not in r and all(r.get('checks', {}).values())) else 2)
