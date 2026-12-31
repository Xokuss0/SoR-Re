#!/usr/bin/env python3
"""Reproducible 60 s benchmark scene for the rebuilt Streets of Rogue client.

Self-contained harness (no /tmp helpers): it seeds an isolated HOME from
samples/saves, starts the measurement build under gamescope headless
(1280x800), clicks RESUME SAVE, waits for the OfflinePerf probe marker, sends
the same scripted keyboard/mouse inputs for the measurement window, and parses
the JSON result written by the probe.

Requires the separate measurement build (OfflinePerf probe + Updater wrappers)
in runtime/unity-project/linux-build-measure, built with:
  python3 scripts/complete_unity_project.py --measurement
  python3 scripts/unity_validate_and_build.py --skip-validation --build-profile measurement
Do not point this script at the clean final build in runtime/unity-project/linux-build:
that build intentionally has no probe and writes no perf JSON.

Optional environment pass-through: --hotpath sets SOR_HOTPATH (default: value
already in the environment, otherwise the build's own default mask 15).
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SAMPLES = os.path.join(ROOT, "samples", "saves")
MEASURE = os.path.join(ROOT, "runtime/unity-project/linux-build-measure")
W, H = 1280, 800


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def wait_log(path, needle, timeout):
    end = time.time() + timeout
    while time.time() < end:
        if needle in read_text(path):
            return True
        time.sleep(0.15)
    return False


def seed_home(home):
    if os.path.isdir(home):
        shutil.rmtree(home)
    cfg = os.path.join(home, ".config/unity3d/Streets of Rogue/Streets of Rogue")
    os.makedirs(os.path.dirname(cfg), exist_ok=True)
    shutil.copytree(SAMPLES, cfg)
    os.makedirs(os.path.join(home, ".local/share"), exist_ok=True)
    xdg = os.path.join(home, "xdg")
    os.makedirs(xdg, mode=0o700, exist_ok=True)
    os.chmod(xdg, 0o700)


NULL_ASOUNDRC = """# Null PCM output for headless benchmark runs (no sound device in the isolated HOME).
pcm.!default {
    type null
}
ctl.!default {
    type null
}
"""


def set_pref(home, key, value):
    """Set one key in the seeded HOME's Unity PlayerPrefs XML file (test only).

    Used to A/B the OfflineOptions settings (sor.options.*) without a rebuild.
    """
    cfg = os.path.join(home, ".config/unity3d/unknown/unknown/prefs")
    os.makedirs(os.path.dirname(cfg), exist_ok=True)
    if not os.path.exists(cfg):
        seed = os.path.join(home, ".config/unity3d/Streets of Rogue/Streets of Rogue/prefs")
        shutil.copyfile(seed, cfg)
    with open(cfg, encoding="utf-8") as f:
        text = f.read()
    try:
        ivalue = int(value)
        ptype = "int"
    except ValueError:
        try:
            fvalue = float(value)
            ivalue = value
            ptype = "float"
        except ValueError:
            ivalue = value
            ptype = "string"
    entry = '\t<pref name="%s" type="%s">%s</pref>\n' % (key, ptype, ivalue)
    pat = re.compile(r'\t<pref name="%s" type="[^"]+">[^<]*</pref>\n' % re.escape(key))
    if pat.search(text):
        text = pat.sub(entry, text, count=1)
    else:
        text = text.replace("</unity_prefs>", entry + "</unity_prefs>")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(text)


def write_null_audio(home):
    """Point the isolated HOME's ALSA default PCM/CTL to the null device so FMOD opens an output
    device instead of logging 'Error initializing output device' (bench only; the normal game
    keeps the real audio stack of the user)."""
    path = os.path.join(home, ".asoundrc")
    with open(path, "w") as f:
        f.write(NULL_ASOUNDRC)
    return path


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


def launch(home, build_dir, log, gslog, extra_env, cmd_prefix=None):
    for p in (log, gslog):
        if os.path.exists(p):
            os.remove(p)
    env = os.environ.copy()
    for k in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME",
              "DISPLAY", "WAYLAND_DISPLAY"):
        env.pop(k, None)
    env["HOME"] = home
    env["XDG_CONFIG_HOME"] = os.path.join(home, ".config")
    env["XDG_DATA_HOME"] = os.path.join(home, ".local/share")
    env["XDG_CACHE_HOME"] = os.path.join(home, ".cache")
    env["XDG_STATE_HOME"] = os.path.join(home, ".local/state")
    env["XDG_RUNTIME_DIR"] = os.path.join(home, "xdg")
    env["SOR_MIGRATION_CHOICE"] = "accept"
    env.update(extra_env)
    cmd = list(cmd_prefix or []) + ["gamescope", "--backend", "headless", "-W", str(W), "-H", str(H),
           "-w", str(W), "-h", str(H), "--",
           os.path.join(build_dir, "StreetsOfRogueLinux.x86_64"),
           "-screen-fullscreen", "0", "-screen-width", str(W),
           "-screen-height", str(H), "-logFile", log]
    gsf = open(gslog, "wb", buffering=0)
    proc = subprocess.Popen(cmd, cwd=build_dir, env=env, stdin=subprocess.DEVNULL,
                            stdout=gsf, stderr=subprocess.STDOUT, start_new_session=True)
    xdisp = None
    end = time.time() + 20
    while time.time() < end:
        m = re.search(r"Starting Xwayland on (:\d+)", read_text(gslog))
        if m:
            xdisp = m.group(1)
            break
        if proc.poll() is not None:
            break
        time.sleep(0.2)
    if not xdisp:
        stop(proc, gsf)
        raise RuntimeError("no Xwayland display in gamescope log")
    return {"proc": proc, "gsf": gsf, "log": log, "gslog": gslog, "xdisp": xdisp, "home": home}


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
                        if nm and "Streets of Rogue" in str(nm):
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
            raise RuntimeError("window Streets of Rogue 1280x800 not found")
        try:
            self.win.set_input_focus(self.X.RevertToParent, self.X.CurrentTime)
        except Exception:
            pass
        self.d.sync()

    def click(self, x, y, pause=0.35):
        xt = self.xtest
        X = self.X
        xt.fake_input(self.d, X.MotionNotify, x=x, y=y)
        self.d.sync()
        time.sleep(0.12)
        xt.fake_input(self.d, X.ButtonPress, 1)
        self.d.sync()
        time.sleep(0.08)
        xt.fake_input(self.d, X.ButtonRelease, 1)
        self.d.sync()
        time.sleep(pause)

    def close(self):
        try:
            self.d.close()
        except Exception:
            pass


def scripted_input(ui, seconds, log):
    """Deterministic safe movement inside the starting room (no attacks/kills).

    Uses XTest directly (no xdotool process per event) so equal opposite moves
    stay centered. Mouse sweeps exercise aim/interaction highlighting.
    """
    from Xlib import X, XK
    xtest = ui.xtest
    D = ui.d
    keys = {k: D.keysym_to_keycode(XK.string_to_keysym(k)) for k in ("w", "a", "s", "d")}
    t0 = time.monotonic()
    cycle = 1.15
    events = []
    n = int(seconds / cycle)
    mouse_pts = [(620, 390), (700, 420), (660, 460), (590, 410)]
    for c in range(n):
        b = c * cycle
        events.extend([
            (b + 0.00, "kd", "w"), (b + 0.225, "ku", "w"),
            (b + 0.26, "move", mouse_pts[c % 4]),
            (b + 0.29, "kd", "d"), (b + 0.50, "ku", "d"),
            (b + 0.54, "move", mouse_pts[(c + 1) % 4]),
            (b + 0.58, "kd", "s"), (b + 0.79, "ku", "s"),
            (b + 0.83, "move", mouse_pts[(c + 2) % 4]),
            (b + 0.87, "kd", "a"), (b + 1.105, "ku", "a"),
            (b + 1.12, "move", mouse_pts[(c + 3) % 4]),
        ])
    events.sort()
    active = set()
    log.write("script_start %.3f events=%d\n" % (t0, len(events)))
    log.flush()
    for at, kind, arg in events:
        target = t0 + at
        wait = target - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        if time.monotonic() - t0 >= seconds:
            break
        if kind == "kd":
            xtest.fake_input(D, X.KeyPress, keys[arg])
            active.add(arg)
        elif kind == "ku":
            xtest.fake_input(D, X.KeyRelease, keys[arg])
            active.discard(arg)
        elif kind == "move":
            xtest.fake_input(D, X.MotionNotify, x=arg[0], y=arg[1])
        D.sync()
    for k in list(active):
        xtest.fake_input(D, X.KeyRelease, keys[k])
    D.sync()
    log.write("script_end %.3f elapsed=%.3f\n" % (time.monotonic(), time.monotonic() - t0))
    log.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="")
    ap.add_argument("--build", default="measurement")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--settle", type=float, default=3.0)
    ap.add_argument("--menu-wait", type=float, default=0.0,
                    help="extra delay before clicking RESUME SAVE (menu is detected from the log)")
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "reports", "perf-runs"))
    ap.add_argument("--build-dir", default=MEASURE)
    ap.add_argument("--hotpath", default=None,
                    help="value for SOR_HOTPATH (e.g. 0 for reference, 15 for all hot-path patches)")
    ap.add_argument("--alloc", action="store_true", help="set SOR_BENCH_ALLOC=1")
    ap.add_argument("--alt-seconds", type=float, default=0.0,
                    help="measurement build: alternate hot-path masks every N seconds inside one run")
    ap.add_argument("--alt-sequence", default="0,15,15,0",
                    help="comma-separated masks for the alternating blocks (default ABBA 0,15,15,0)")
    ap.add_argument("--keep-home", action="store_true")
    ap.add_argument("--pref", action="append", default=[],
                    help="KEY=VALUE written into the seeded PlayerPrefs before launch (repeatable)")
    ap.add_argument("--env", action="append", default=[],
                    help="KEY=VALUE added to the game environment (repeatable)")
    ap.add_argument("--sched", default="",
                    help="optional scheduler prefix for gamescope/game: nice:N (nice -n N) or rt:PRIO (chrt -f PRIO)")
    ap.add_argument("--cpus", default="", help="optional taskset CPU list for gamescope/game, e.g. 4-7")
    args = ap.parse_args()
    args.out_dir = os.path.abspath(args.out_dir)
    args.build_dir = os.path.abspath(args.build_dir)
    os.makedirs(args.out_dir, exist_ok=True)
    name = args.name
    home = os.path.join("/tmp", "sor-bench-run-" + name)
    log_path = os.path.join(args.out_dir, name + ".game.log")
    gslog_path = os.path.join(args.out_dir, name + ".gamescope.log")
    script_log_path = os.path.join(args.out_dir, name + ".script.log")
    result_path = os.path.abspath(args.out)
    for p in (result_path, result_path + ".tmp", log_path, gslog_path):
        if os.path.exists(p):
            os.remove(p)
    os.makedirs(os.path.dirname(result_path), exist_ok=True)
    seed_home(home)
    prefs = {}
    for item in args.pref:
        key, sep, value = item.partition("=")
        if not sep:
            raise SystemExit("invalid --pref (use KEY=VALUE): " + item)
        set_pref(home, key, value)
        prefs[key] = value
    null_audio_rc = write_null_audio(home)
    extra_env = {
        "SOR_BENCH_OUT": result_path,
        "SOR_BENCH_SECONDS": str(args.seconds),
        "SOR_BENCH_SETTLE": str(args.settle),
        "SOR_BENCH_LABEL": args.label or name,
        "SOR_BENCH_BUILD": args.build,
    }
    if args.alloc:
        extra_env["SOR_BENCH_ALLOC"] = "1"
    if args.hotpath is not None:
        extra_env["SOR_HOTPATH"] = str(args.hotpath)
    env_extra = {}
    for item in args.env:
        key, sep, value = item.partition("=")
        if not sep:
            raise SystemExit("invalid --env (use KEY=VALUE): " + item)
        extra_env[key] = value
        env_extra[key] = value
    if args.alt_seconds > 0:
        extra_env["SOR_BENCH_ALT_SECONDS"] = str(args.alt_seconds)
        extra_env["SOR_BENCH_ALT_SEQUENCE"] = args.alt_sequence
    cmd_prefix = []
    if args.sched:
        kind, _, val = args.sched.partition(":")
        if kind == "nice" and val:
            cmd_prefix = ["nice", "-n", val]
        elif kind == "rt" and val:
            cmd_prefix = ["chrt", "-f", val]
        else:
            raise SystemExit("invalid --sched (use nice:N or rt:PRIO): " + args.sched)
    if args.cpus:
        cmd_prefix = ["taskset", "-c", args.cpus] + cmd_prefix
    ctx = launch(home, args.build_dir, log_path, gslog_path, extra_env, cmd_prefix=cmd_prefix)
    ui = None
    try:
        if not wait_log(log_path, "Window Gain Focus", 40):
            raise RuntimeError("main menu marker missing")
        time.sleep(4.5 + args.menu_wait)
        ui = Ui(ctx["xdisp"])
        time.sleep(1.0)
        ui.click(640, 414)  # RESUME SAVE
        t_click = time.time()
        if not wait_log(log_path, "[PerfProbe] START", 14):
            ui.click(640, 414)
            if not wait_log(log_path, "[PerfProbe] START", 40):
                raise RuntimeError("probe START not found in " + log_path)
        t_start = time.time()
        with open(script_log_path, "w") as slog:
            scripted_input(ui, args.seconds, slog)
        if not wait_log(log_path, "[PerfProbe] DONE", 25):
            raise RuntimeError("probe DONE not found in " + log_path)
        end = time.time() + 10
        data = None
        while time.time() < end:
            try:
                with open(result_path, encoding="utf-8") as f:
                    data = json.load(f)
                break
            except Exception:
                time.sleep(0.2)
        if data is None:
            raise RuntimeError("probe result not readable: " + result_path)
        data["driver"] = {
            "name": name,
            "home": home,
            "log": log_path,
            "scriptLog": script_log_path,
            "clickToProbeStartSec": round(t_start - t_click, 3),
            "menuWaitSec": 4.5 + args.menu_wait,
            "buildDir": os.path.relpath(args.build_dir, ROOT),
            "hotpath": extra_env.get("SOR_HOTPATH", os.environ.get("SOR_HOTPATH")),
            "sched": args.sched or None,
            "cpus": args.cpus or None,
            "env": {k: extra_env[k] for k in ("SOR_BENCH_SECONDS", "SOR_BENCH_SETTLE", "SOR_BENCH_LABEL", "SOR_BENCH_BUILD")},
            "nullAudioRc": null_audio_rc,
            "prefs": prefs,
            "envExtra": env_extra,
        }
        if args.alloc:
            data["driver"]["env"]["SOR_BENCH_ALLOC"] = "1"
        if args.alt_seconds > 0:
            data["driver"]["env"]["SOR_BENCH_ALT_SECONDS"] = str(args.alt_seconds)
            data["driver"]["env"]["SOR_BENCH_ALT_SEQUENCE"] = args.alt_sequence
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        out_summary = {k: data.get(k) for k in ("frames", "fpsAvg", "fps1Low", "frameMsAvg", "frameMsP99",
                                                "frameMsWorst", "gcAllocBytesPerFrame", "gcPauseCount",
                                                "gcPauseMsTotal", "sceneStable")}
        if data.get("alternateBlocks"):
            out_summary["alternateBlocks"] = len(data["alternateBlocks"])
        print(json.dumps(out_summary, ensure_ascii=False))
    finally:
        if ui:
            ui.close()
        stop(ctx["proc"], ctx["gsf"])
        time.sleep(0.3)
        if not args.keep_home:
            shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
