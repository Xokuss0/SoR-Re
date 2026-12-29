#!/usr/bin/env python3
"""Reproducible 60 s benchmark scene for the rebuilt Streets of Rogue client.

Requires the separate measurement build (OfflinePerf probe + Updater wrappers)
in runtime/unity-project/linux-build-measure, built with:
  python3 scripts/complete_unity_project.py --measurement
  python3 scripts/unity_validate_and_build.py --skip-validation --build-profile measurement
Do not point this script at the clean final build in runtime/unity-project/linux-build:
that build intentionally has no probe and writes no perf JSON.

It copies the warm-migrated sample-save home (/tmp/sor-bench-base), starts the
game under gamescope headless on DISPLAY=:1, clicks RESUME SAVE, waits for the
OfflinePerf probe marker, then sends the same scripted keyboard/mouse inputs
for the measurement window. The perf probe writes a JSON result file.

Limitation: this is the historical benchmark harness. It also imports the
ad-hoc /tmp/sor_lib.py and calls /tmp/sor_launch.sh, /tmp/sor_stop.sh and
/tmp/sor-bench-base, which were not kept in the repo. The measurement build and
its short runtime smoke are reproducible from this repo (see buildProfiles in
reports/offline-rebuild-proof.json); recreate those /tmp helpers to rerun the
full 60 s benchmark.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, "/tmp")
import sor_lib as S

ROOT = "/home/dadounipattate/SoR-RE"
BASE_HOME = "/tmp/sor-bench-base"
LAUNCH = "/tmp/sor_launch.sh"
STOP = "/tmp/sor_stop.sh"


def scripted_input(seconds, log):
    """Deterministic safe movement inside the starting room (no attacks/kills).

    Uses XTest directly (no xdotool process per event) so equal opposite moves
    stay centered. Mouse sweeps exercise aim/interaction highlighting.
    """
    from Xlib import X, XK
    from Xlib.ext import xtest
    S.init_display()
    S.find_win()
    S.focus()
    D = S.D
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


def wait_file(path, needle, timeout):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                if needle in f.read():
                    return True
        except FileNotFoundError:
            pass
        time.sleep(0.2)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="")
    ap.add_argument("--build", default="baseline")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--menu-wait", type=float, default=11.5)
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "reports", "perf-runs"))
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    home = "/tmp/sor-bench-run-" + args.name
    prefix = "/tmp/sor-run-" + args.name
    log_path = prefix + "-game.log"
    result_path = args.out
    script_log_path = os.path.join(args.out_dir, args.name + ".script.log")
    if os.path.exists(home):
        shutil.rmtree(home)
    shutil.copytree(BASE_HOME, home, symlinks=True)
    for p in (log_path, prefix + "-gs.log", result_path, result_path + ".tmp"):
        if os.path.exists(p):
            os.remove(p)
    env = {**os.environ,
           "SOR_BENCH_OUT": result_path,
           "SOR_BENCH_SECONDS": str(args.seconds),
           "SOR_BENCH_SETTLE": "3",
           "SOR_BENCH_LABEL": args.label,
           "SOR_BENCH_BUILD": args.build}
    subprocess.run([LAUNCH, home, prefix], env=env, check=True)
    try:
        time.sleep(args.menu_wait)
        S.init_display()
        S.find_win(timeout=20)
        S.click(640, 414)  # RESUME SAVE
        t_click = time.time()
        if not wait_file(log_path, "[PerfProbe] START", 45):
            S.shot(os.path.join(args.out_dir, args.name + "-no-start.png"))
            raise RuntimeError("probe START not found in " + log_path)
        t_start = time.time()
        with open(script_log_path, "w") as slog:
            scripted_input(args.seconds, slog)
        if not wait_file(result_path, "\"version\"", 20):
            S.shot(os.path.join(args.out_dir, args.name + "-no-result.png"))
            raise RuntimeError("probe result not written: " + result_path)
        if not os.path.exists(script_log_path):
            raise RuntimeError("missing script log")
        # Wait a moment for the result file to be complete.
        time.sleep(0.5)
        data = json.load(open(result_path, encoding="utf-8"))
        data["driver"] = {
            "name": args.name,
            "home": home,
            "log": os.path.join(args.out_dir, args.name + ".game.log"),
            "scriptLog": script_log_path,
            "clickToProbeStartSec": round(t_start - t_click, 3),
            "menuWaitSec": args.menu_wait,
        }
        with open(result_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        shutil.copy2(log_path, data["driver"]["log"])
        print(json.dumps({k: data.get(k) for k in ("frames", "fpsAvg", "fps1Low", "frameMsAvg", "frameMsWorst", "gcAllocBytesPerFrame", "gcPauseCount", "gcPauseMsTotal", "load")}, ensure_ascii=False))
    finally:
        subprocess.run([STOP, prefix], check=False)
        time.sleep(0.5)


if __name__ == "__main__":
    main()
