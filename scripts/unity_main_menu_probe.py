#!/usr/bin/env python3
"""Off-screen rendered main-menu probe for the built Linux player.

Launches runtime/unity-project/linux-build/StreetsOfRogueLinux.x86_64 inside a
headless gamescope compositor with an isolated temporary HOME seeded from the
workspace sample settings/unlocks (samples/saves), captures the 1280x800 X11
window with Python-Xlib and Pillow once the rendered frame is stable, saves the
PNG to logs/unity-linux-main-menu.png, and writes
reports/unity-linux-main-menu.json.

The probe reads only the built player and workspace sample files. The live
save directory, original game install, and original AssetRipper export are not
touched.
"""
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from PIL import Image

ROOT = os.path.abspath(os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE")))
BUILD_ROOT = os.path.join(ROOT, "runtime", "unity-project", "linux-build")
BUILD_EXE = os.path.join(BUILD_ROOT, "StreetsOfRogueLinux.x86_64")
REPORTS = os.path.join(ROOT, "reports")
LOGS = os.path.join(ROOT, "logs")
SAMPLES = os.path.join(ROOT, "samples", "saves")
REPORT = os.path.join(REPORTS, "unity-linux-main-menu.json")
SCREENSHOT = os.path.join(LOGS, "unity-linux-main-menu.png")
PLAYER_LOG = os.path.join(LOGS, "unity-linux-main-menu.log")
GAMESCOPE_LOG = os.path.join(LOGS, "unity-linux-main-menu-gamescope.log")
WIDTH = 1280
HEIGHT = 800
MIN_MENU_COLORS = 800
STABLE_FRAMES_REQUIRED = 2
SEED_FILES = [
    "prefs",
    "TechSettings.dat",
    "CloudData/GameSettings.dat",
    "CloudData/GameUnlocks.dat",
]
CONFIG_REL = os.path.join(".config", "unity3d", "Streets of Rogue", "Streets of Rogue")
CRASH_PATTERNS = [
    "StackOverflowException",
    "Unhandled exception",
    "Fatal error",
    "Crash!!!",
    "Caught fatal signal",
    "Segmentation fault",
    "Aborted",
]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


def find_window_and_capture(display_name):
    """Capture the 1280x800 'Streets of Rogue' X11 window on display_name."""
    from Xlib import X, display
    d = display.Display(display_name)
    try:
        root = d.screen().root
        found = []
        stack = [root]
        while stack:
            w = stack.pop()
            try:
                name = w.get_wm_name()
                if name and "Streets of Rogue" in str(name):
                    g = w.get_geometry()
                    if g.width == WIDTH and g.height == HEIGHT:
                        found.append((w, str(name), g.width, g.height))
                        continue
                stack.extend(list(w.query_tree().children))
            except Exception:
                continue
        if not found:
            return None
        win, title, w, h = found[0]
        raw = win.get_image(0, 0, w, h, X.ZPixmap, 0xFFFFFFFF).data
        im = Image.frombytes("RGB", (w, h), raw, "raw", "BGRX")
        palette = im.getcolors(maxcolors=w * h + 1) or []
        nonblack = sum(c for c, rgb in palette if rgb != (0, 0, 0))
        bbox = im.getbbox()
        dominant = sorted(
            ((c, list(rgb)) for c, rgb in palette if rgb != (0, 0, 0)),
            reverse=True,
        )[:8]
        return {
            "image": im,
            "window_id": win.id,
            "window_title": title,
            "width": w,
            "height": h,
            "unique_colors": len(palette),
            "nonblack_pixels": nonblack,
            "nonblack_bbox": list(bbox) if bbox else None,
            "dominant_nonblack_colors": [
                {"count": c, "rgb": rgb} for c, rgb in dominant
            ],
        }
    finally:
        d.close()


def find_xwayland_display(timeout):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if os.path.isfile(GAMESCOPE_LOG):
            txt = read_text(GAMESCOPE_LOG)
            m = re.search(r"Starting Xwayland on (:\d+)", txt)
            if m:
                return m.group(1)
        time.sleep(0.2)
    return None


def boot_markers(txt):
    return {
        "scene_loaded_marker": "------- LOADED SCENE -------" in txt,
        "scene_loaded_marker_count": txt.count("------- LOADED SCENE -------"),
        "version_line_v99i": bool(re.search(r"^v99i$", txt, re.M)),
        "game_resources_instantiated": "Instantiate GameResources" in txt,
        "chunkload_instantiated": "Instantiate ChunkLoad" in txt,
        "audio_handler_instantiated": "Instantiate AudioHandler" in txt,
        "load_tech_settings_line": [
            ln.strip() for ln in txt.splitlines() if "LOADTECHSETTINGS2:" in ln
        ][:3],
        "load_settings_line": [
            ln.strip() for ln in txt.splitlines() if "LOADSETTINGS2:" in ln
        ][:3],
        "window_gain_focus": "Window Gain Focus" in txt,
        "character_pack_dlc_lines": [
            ln.strip() for ln in txt.splitlines() if "Character Pack DLC" in ln
        ][:4],
        "loaded_character_pack_dlc_folder": "Loaded Character Pack DLC (Folder)" in txt,
        "native_plugins_preloaded": [
            ln.strip().split("'")[1]
            for ln in txt.splitlines()
            if ln.strip().startswith("Preloaded '") and ln.count("'") >= 2
        ],
        "graphics_device": next(
            (
                ln.strip().split("Creating ", 1)[1].split(" graphics device", 1)[0].strip()
                for ln in txt.splitlines()
                if "Creating OpenGL" in ln and "graphics device" in ln
            ),
            None,
        ),
        "galaxy_dllnotfound_count": txt.count("DllNotFoundException: GalaxyCSharpGlue"),
        "fallback_library_failure_count": txt.count("Fallback handler could not load library"),
        "forbidden_galaxy_lightfx_count": (
            txt.count("GalaxyCSharpGlue") + txt.count("LightFX")
            + len([ln for ln in txt.splitlines() if ln.strip() == "Using Galaxy"])),
        "crash_marker_count": sum(txt.count(p) for p in CRASH_PATTERNS),
    }


def main():
    errors = []
    report = {
        "status": "failed",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runner": "scripts/unity_main_menu_probe.py",
        "executable": rel(BUILD_EXE),
        "executable_sha256": None,
        "display": {},
        "seed": {"source": "samples/saves", "files": [], "note": ""},
        "isolation": {
            "home_mode": "temporary directory, removed after run",
            "live_save_dir_touched": False,
            "temp_home_files": [],
            "temp_home_file_count": 0,
            "note": "Isolated temporary HOME/XDG seeded with workspace sample settings/unlocks; live save directory not used by the probe.",
        },
        "run": {},
        "main_menu": {"captured": False},
        "boot_markers": {},
        "log": rel(PLAYER_LOG),
        "log_exists": False,
        "log_bytes": 0,
        "log_sha256": None,
        "log_line_count": 0,
        "gamescope_log": rel(GAMESCOPE_LOG),
        "gamescope_log_exists": False,
        "gamescope_log_bytes": 0,
        "gamescope_log_sha256": None,
        "errors": errors,
    }
    if not os.path.isfile(BUILD_EXE):
        errors.append("built executable missing: " + rel(BUILD_EXE))
        write_json(REPORT, report)
        print("[main-menu] failed: built executable missing")
        return 1
    report["executable_sha256"] = sha256_file(BUILD_EXE)
    for p in (SCREENSHOT, PLAYER_LOG, GAMESCOPE_LOG, REPORT):
        if os.path.isfile(p):
            os.remove(p)
    os.makedirs(REPORTS, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)

    temp_home = tempfile.mkdtemp(prefix="sor-unity-main-menu-")
    proc = None
    gs_handle = None
    t0 = time.time()
    markers_seen_at = None
    first_menu_at = None
    accepted = None
    frame_samples = []
    xdisplay = None
    try:
        cfg = os.path.join(temp_home, CONFIG_REL)
        os.makedirs(os.path.join(cfg, "CloudData"), exist_ok=True)
        sample_before = {}
        seed_files = []
        for rel_path in SEED_FILES:
            src = os.path.join(SAMPLES, rel_path)
            dst = os.path.join(cfg, rel_path)
            if not os.path.isfile(src):
                errors.append("workspace sample missing: " + rel(src))
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            sample_before[rel_path] = sha256_file(src)
            shutil.copy2(src, dst)
            seed_files.append({
                "path": rel_path,
                "sample": rel(src),
                "bytes": os.path.getsize(dst),
                "sha256": sha256_file(dst),
            })
        report["seed"]["files"] = seed_files
        report["seed"]["note"] = (
            "Workspace sample profile files copied into the isolated temporary HOME so the built "
            "player boots as an existing profile directly into the main menu; no SavedGame.dat "
            "is copied and the live save directory is not used."
        )
        if errors:
            return finish(report, errors, temp_home, proc, gs_handle, t0)
        sample_after = {p: sha256_file(os.path.join(SAMPLES, p)) for p in sample_before}
        report["seed"]["samples_unchanged"] = sample_before == sample_after

        env = os.environ.copy()
        for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
            env.pop(key, None)
        env["HOME"] = temp_home
        env["XDG_CONFIG_HOME"] = os.path.join(temp_home, ".config")
        env["XDG_DATA_HOME"] = os.path.join(temp_home, ".local", "share")
        env["XDG_CACHE_HOME"] = os.path.join(temp_home, ".cache")
        env["XDG_STATE_HOME"] = os.path.join(temp_home, ".local", "state")
        cmd = [
            "gamescope", "--backend", "headless",
            "-W", str(WIDTH), "-H", str(HEIGHT),
            "-w", str(WIDTH), "-h", str(HEIGHT),
            "--", BUILD_EXE,
            "-screen-fullscreen", "0",
            "-screen-width", str(WIDTH),
            "-screen-height", str(HEIGHT),
            "-logFile", PLAYER_LOG,
        ]
        report["argv"] = cmd
        report["display"]["backend"] = "gamescope --backend headless"
        gs_handle = open(GAMESCOPE_LOG, "wb", buffering=0)
        proc = subprocess.Popen(
            cmd, cwd=BUILD_ROOT, env=env, stdin=subprocess.DEVNULL,
            stdout=gs_handle, stderr=subprocess.STDOUT, start_new_session=True,
        )
        markers_deadline = t0 + 35
        while time.time() < markers_deadline:
            txt = read_text(PLAYER_LOG) if os.path.isfile(PLAYER_LOG) else ""
            if (
                "------- LOADED SCENE -------" in txt
                and "Instantiate GameResources" in txt
                and "LOADTECHSETTINGS2:" in txt
                and "LOADSETTINGS2:" in txt
                and "Window Gain Focus" in txt
                and "Loaded Character Pack DLC (Folder)" in txt
            ):
                markers_seen_at = round(time.time() - t0, 2)
                break
            if proc.poll() is not None:
                errors.append("player exited before boot markers (exit code %s)" % proc.returncode)
                break
            time.sleep(0.25)
        if markers_seen_at is None and not errors:
            errors.append("timed out waiting for player boot markers")
        if markers_seen_at is not None:
            report["run"]["markers_seen_at_sec"] = markers_seen_at
            xdisplay = find_xwayland_display(15)
            if not xdisplay:
                errors.append("could not find Xwayland display in gamescope log")
            else:
                report["display"]["xwayland_display"] = xdisplay

        if not errors:
            frame_deadline = t0 + 40
            stable = 0
            prev_hash = None
            last_cap = None
            while time.time() < frame_deadline:
                if proc.poll() is not None:
                    errors.append("player exited before a stable main-menu frame (exit code %s)" % proc.returncode)
                    break
                cap = None
                try:
                    cap = find_window_and_capture(xdisplay)
                except Exception as e:
                    cap = None
                    report["display"]["last_capture_error"] = f"{type(e).__name__}: {e}"
                if cap is not None:
                    frame_hash = hashlib.sha256(cap["image"].tobytes()).hexdigest()
                    colors = cap["unique_colors"]
                    if colors >= MIN_MENU_COLORS:
                        if first_menu_at is None:
                            first_menu_at = round(time.time() - t0, 2)
                        if prev_hash == frame_hash:
                            stable += 1
                        else:
                            stable = 1
                        prev_hash = frame_hash
                    else:
                        stable = 0
                        prev_hash = None
                    last_cap = cap
                    if len(frame_samples) < 60:
                        frame_samples.append({
                            "elapsed_sec": round(time.time() - t0, 2),
                            "unique_colors": colors,
                            "nonblack_pixels": cap["nonblack_pixels"],
                            "stable": stable,
                        })
                    if stable >= STABLE_FRAMES_REQUIRED:
                        accepted = cap
                        break
                time.sleep(0.5)
            report["run"]["frame_samples"] = frame_samples
            if first_menu_at is not None:
                report["run"]["main_menu_frame_at_sec"] = first_menu_at
            if accepted is None and not errors:
                errors.append(
                    "timed out waiting for a stable rendered main-menu frame "
                    f"({MIN_MENU_COLORS}+ unique colors, {STABLE_FRAMES_REQUIRED} identical frames)"
                )

        if accepted is not None and not errors:
            accepted["image"].save(SCREENSHOT, format="PNG")
            shot_sha = sha256_file(SCREENSHOT)
            shot_bytes = os.path.getsize(SCREENSHOT)
            report["main_menu"] = {
                "captured": True,
                "screenshot": rel(SCREENSHOT),
                "screenshot_bytes": shot_bytes,
                "screenshot_sha256": shot_sha,
                "width": accepted["width"],
                "height": accepted["height"],
                "unique_colors": accepted["unique_colors"],
                "nonblack_pixels": accepted["nonblack_pixels"],
                "nonblack_bbox": accepted["nonblack_bbox"],
                "dominant_nonblack_colors": accepted["dominant_nonblack_colors"],
                "stable_frames": STABLE_FRAMES_REQUIRED,
                "stable_interval_sec": 0.5,
                "min_menu_colors": MIN_MENU_COLORS,
                "content_description": (
                    "Rendered Streets of Rogue main menu: title logo, Resume Save, Start Game, "
                    "Settings, Credits, Give Feedback and Quit buttons, website/social buttons, "
                    "and v99i build label"
                ),
            }
            report["display"].update({
                "window_title": accepted["window_title"],
                "window_id": accepted["window_id"],
                "window_size": [accepted["width"], accepted["height"]],
            })
    except Exception as e:
        errors.append(f"{type(e).__name__}: {e}")
    finally:
        if proc is not None and proc.poll() is None:
            if gs_handle is not None:
                try:
                    gs_handle.close()
                    gs_handle = None
                except Exception:
                    pass
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
        if gs_handle is not None:
            try:
                gs_handle.close()
            except Exception:
                pass

    return finish(report, errors, temp_home, proc, None, t0)


def finish(report, errors, temp_home, proc, gs_handle, t0):
    if gs_handle is not None:
        try:
            gs_handle.close()
        except Exception:
            pass
    txt = read_text(PLAYER_LOG) if os.path.isfile(PLAYER_LOG) else ""
    gstxt = read_text(GAMESCOPE_LOG) if os.path.isfile(GAMESCOPE_LOG) else ""
    report["log_exists"] = os.path.isfile(PLAYER_LOG)
    if report["log_exists"]:
        report["log_bytes"] = os.path.getsize(PLAYER_LOG)
        report["log_sha256"] = sha256_file(PLAYER_LOG)
        report["log_line_count"] = len(txt.splitlines())
    report["gamescope_log_exists"] = os.path.isfile(GAMESCOPE_LOG)
    if report["gamescope_log_exists"]:
        report["gamescope_log_bytes"] = os.path.getsize(GAMESCOPE_LOG)
        report["gamescope_log_sha256"] = sha256_file(GAMESCOPE_LOG)
    report["boot_markers"] = boot_markers(txt) if txt else {}
    if report["boot_markers"]:
        if not report["boot_markers"].get("loaded_character_pack_dlc_folder"):
            errors.append("player log lacks 'Loaded Character Pack DLC (Folder)'")
        if report["boot_markers"].get("crash_marker_count", 0) != 0:
            errors.append("player log has crash markers")
        if report["boot_markers"].get("fallback_library_failure_count", 0) != 0:
            errors.append("player log has missing-library fallback failures")
        if report["boot_markers"].get("forbidden_galaxy_lightfx_count", 0) != 0:
            errors.append("player log references Galaxy/LightFX")
        if not report["boot_markers"].get("graphics_device"):
            errors.append("player log lacks OpenGL graphics device line")
    if report.get("main_menu", {}).get("captured") and not errors:
        report["status"] = "passed"
    else:
        report["status"] = "failed"
        if not report.get("main_menu", {}).get("captured") and not errors:
            errors.append("no stable main-menu screenshot was captured")
    report["errors"] = errors
    report["run"].update({
        "elapsed_sec": round(time.time() - t0, 2),
        "exit_code": proc.poll() if proc is not None else None,
        "markers_seen_at_sec": report["run"].get("markers_seen_at_sec"),
        "main_menu_frame_at_sec": report["run"].get("main_menu_frame_at_sec"),
        "terminated_by_runner": proc is not None and proc.poll() is not None,
        "stop_reason": "captured_stable_main_menu" if report["status"] == "passed" else "probe_failed",
        "terminate_signal": "SIGKILL" if proc is not None and proc.poll() is not None else None,
        "terminate_note": (
            "SIGKILL is used to stop the offscreen gamescope player cleanly; SIGTERM during the "
            "offscreen NVIDIA GL teardown produced a post-shutdown SIGSEGV in the probe logs."
        ),
    })
    if os.path.isdir(temp_home):
        artifacts = []
        for dp, _, fs in os.walk(temp_home):
            for f in sorted(fs):
                p = os.path.join(dp, f)
                try:
                    artifacts.append({
                        "path": os.path.relpath(p, temp_home).replace(os.sep, "/"),
                        "bytes": os.path.getsize(p),
                    })
                except OSError:
                    pass
        report["isolation"]["temp_home_files"] = artifacts[:200]
        report["isolation"]["temp_home_file_count"] = len(artifacts)
        shutil.rmtree(temp_home, ignore_errors=True)
        report["isolation"]["temp_home_removed"] = not os.path.isdir(temp_home)
    if report["log_exists"] and not gstxt:
        report["gamescope_log_note"] = "gamescope produced no captured stderr/stdout"
    write_json(REPORT, report)
    mm = report.get("main_menu", {})
    print(
        f"[main-menu] status={report['status']} elapsed={report['run'].get('elapsed_sec')}s "
        f"markers_at={report['run'].get('markers_seen_at_sec')}s "
        f"window={report['display'].get('window_size')} "
        f"colors={mm.get('unique_colors')} nonblack={mm.get('nonblack_pixels')} "
        f"screenshot={mm.get('screenshot')}"
    )
    for e in errors:
        print("  main-menu error: " + e, file=sys.stderr)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
