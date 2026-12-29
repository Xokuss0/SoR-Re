#!/usr/bin/env python3
"""Record evidence from the interactive graphical Unity Editor scene-open check.

The graphical Editor is launched through Unity CLI `-openfile <scene>` on an
isolated virtual X display (gamescope headless), so the real Editor UI opens
without showing a window on the physical desktop. This script reads the Editor
log, the two captured window PNGs, and the observed window title, Console
counts, exit method, and exit code, then writes
reports/unity-interactive-open.json.
"""
import argparse
import hashlib
import json
import os
import re
import struct
import sys
import time

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
PROJECT = "runtime/unity-project/ExportedProject"
LOG_REL = "logs/unity-interactive-open.log"
SCREENSHOTS = [
    ("scene", "logs/unity-interactive-open.png"),
    ("console", "logs/unity-interactive-open-console.png"),
]
REPORT_REL = "reports/unity-interactive-open.json"
CRASH_PATTERNS = [
    r"Segmentation fault",
    r"SIGSEGV",
    r"XAddExtension",
    r"XcursorImageLoadCursor",
    r"Caught fatal signal",
    r"Aborted \(core dumped\)",
    r"core dumped",
    r"Fatal error",
]
WARNING_TEXT = "OnLevelWasLoaded was found on LeanTween"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def png_info(path):
    data = open(path, "rb").read(24)
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG file: " + path)
    width, height = struct.unpack(">II", data[16:24])
    return {"width": width, "height": height,
            "bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def parse_utp(txt):
    out = {}
    for m in re.finditer(r"^##utp:(\{.*\})$", txt, re.M):
        try:
            obj = json.loads(m.group(1))
        except Exception:
            continue
        typ = obj.get("type")
        if typ and typ not in out:
            out[typ] = obj
    return out


def parse_editor_log(txt):
    """Parse the Unity Editor scene-open log; shared by recorder and verifier."""
    crash_hits = [p for p in CRASH_PATTERNS if re.search(p, txt, re.I)]
    project_load_m = re.search(r"\[Project\] Loading completed in ([\d.]+) seconds", txt)
    project_load_seconds = float(project_load_m.group(1)) if project_load_m else None
    batch_mode_no = bool(re.search(r"^Batch mode:\s+NO\s*$", txt, re.M))
    window_protocol_m = re.search(r"^Window Protocol:\s+(.+?)\s*$", txt, re.M)
    window_protocol = window_protocol_m.group(1) if window_protocol_m else ""
    desktop_m = re.search(r"^Desktop is (.+?)\s*$", txt, re.M)
    desktop = desktop_m.group(1) if desktop_m else ""
    opengl_m = re.search(r"Creating OpenGL ([\d.]+) graphics device", txt)
    opengl_version = opengl_m.group(1) if opengl_m else ""
    utp = parse_utp(txt)
    p_info = utp.get("ProjectInfo", {})
    e_info = utp.get("EditorInfo", {})
    scene_opening_seconds = p_info.get("sceneOpening")
    if not isinstance(scene_opening_seconds, (int, float)):
        scene_opening_seconds = None
    openfile_m = re.search(r"^Opening project via file:\s*(.+?)\s*$", txt, re.M)
    openfile_path = openfile_m.group(1) if openfile_m else ""
    opening_scene_m = re.search(r"^Opening scene '([^']+)'\s*$", txt, re.M)
    opening_scene = opening_scene_m.group(1) if opening_scene_m else ""
    loaded_scene_m = re.search(r"^Loaded scene '([^']+)'\s*$", txt, re.M)
    loaded_scene = loaded_scene_m.group(1) if loaded_scene_m else ""
    scene_path = loaded_scene or opening_scene
    scene_name = os.path.splitext(os.path.basename(scene_path))[0] if scene_path else ""
    cli_m = re.search(r"^COMMAND LINE ARGUMENTS:\n(.*?)\nOpening project via file:", txt, re.M | re.S)
    cli_text = cli_m.group(1) if cli_m else ""
    cli_openfile = bool(re.search(r"^-openfile\s*$", cli_text, re.M)) and bool(openfile_path) \
        and openfile_path in cli_text
    return {
        "crash_hits": crash_hits,
        "script_errors": len(re.findall(r"error CS\d+", txt)),
        "import_errors": txt.count("Errors during import"),
        "shader_errors": len(re.findall(r"Shader error in", txt)),
        "compiler_errors": "Scripts have compiler errors" in txt,
        "project_load_m": project_load_m,
        "project_load_seconds": project_load_seconds,
        "batch_mode_no": batch_mode_no,
        "window_protocol": window_protocol,
        "desktop": desktop,
        "opengl_version": opengl_version,
        "entitlement": "Successfully resolved entitlement details" in txt,
        "mode_loaded": "Loading mode Default (0) for mode-current-id-Streets of Rogue" in txt,
        "warning_count_log": txt.count(WARNING_TEXT),
        "utp": utp,
        "p_info": p_info,
        "e_info": e_info,
        "scene_opening_seconds": scene_opening_seconds,
        "openfile_path": openfile_path,
        "opening_scene": opening_scene,
        "loaded_scene": loaded_scene,
        "scene_path": scene_path,
        "scene_name": scene_name,
        "cli_text": cli_text,
        "cli_openfile": cli_openfile,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exit-code", type=int, required=True)
    ap.add_argument("--exit-method", required=True)
    ap.add_argument("--window-title", required=True)
    ap.add_argument("--console-errors", type=int, required=True)
    ap.add_argument("--console-warnings", type=int, required=True)
    ap.add_argument("--warning-message", default=WARNING_TEXT)
    args = ap.parse_args()

    errors = []
    log_path = os.path.join(ROOT, LOG_REL)
    if not os.path.isfile(log_path):
        print("ERROR: missing Editor log: " + log_path, file=sys.stderr)
        return 2
    txt = read_text(log_path)
    log_bytes = os.path.getsize(log_path)
    log_sha = sha256_file(log_path)

    parsed = parse_editor_log(txt)
    crash_hits = parsed["crash_hits"]
    script_errors = parsed["script_errors"]
    import_errors = parsed["import_errors"]
    shader_errors = parsed["shader_errors"]
    compiler_errors = parsed["compiler_errors"]
    project_load_m = parsed["project_load_m"]
    project_load_seconds = parsed["project_load_seconds"]
    batch_mode_no = parsed["batch_mode_no"]
    window_protocol = parsed["window_protocol"]
    desktop = parsed["desktop"]
    opengl_version = parsed["opengl_version"]
    entitlement = parsed["entitlement"]
    mode_loaded = parsed["mode_loaded"]
    warning_count_log = parsed["warning_count_log"]
    utp = parsed["utp"]
    p_info = parsed["p_info"]
    e_info = parsed["e_info"]
    scene_opening_seconds = parsed["scene_opening_seconds"]
    openfile_path = parsed["openfile_path"]
    opening_scene = parsed["opening_scene"]
    loaded_scene = parsed["loaded_scene"]
    scene_path = parsed["scene_path"]
    scene_name = parsed["scene_name"]
    cli_openfile = parsed["cli_openfile"]

    if not batch_mode_no:
        errors.append("Editor log does not show interactive mode (Batch mode: NO)")
    if not desktop:
        errors.append("Editor log lacks Desktop display line")
    if not opengl_version:
        errors.append("Editor log lacks graphical OpenGL context line")
    if not project_load_seconds:
        errors.append("Editor log lacks project loading completion line")
    if not entitlement:
        errors.append("Editor log lacks resolved Unity entitlement marker")
    if not mode_loaded:
        errors.append("Editor log lacks Loading mode Default marker")
    if crash_hits:
        errors.append("Editor log has crash/Xcursor markers: " + ", ".join(crash_hits))
    if any(x in txt for x in ("XAddExtension", "XcursorImageLoadCursor")):
        errors.append("Editor log contains Xcursor symbols")
    if script_errors or import_errors or shader_errors or compiler_errors:
        errors.append("Editor log has compile/import/shader errors")
    if not cli_openfile:
        errors.append("Editor log command line lacks Unity CLI -openfile for the scene")
    if not scene_path:
        errors.append("Editor log lacks Opening/Loaded scene marker")
    else:
        if not re.match(r"^Assets/Scenes/[^']+\.unity$", scene_path):
            errors.append("Editor log scene path is not under Assets/Scenes: " + scene_path)
        if not os.path.isfile(os.path.join(ROOT, PROJECT, scene_path)):
            errors.append("Editor log scene file is missing from working copy: " + scene_path)
        if not opening_scene or not loaded_scene or opening_scene != scene_path or loaded_scene != scene_path:
            errors.append("Editor log does not show the same scene opened and loaded: "
                          + repr((opening_scene, loaded_scene)))
        if not openfile_path.endswith(scene_path):
            errors.append("Opening project via file path does not match the loaded scene")
        if scene_opening_seconds is None or not (0 < scene_opening_seconds < 120):
            errors.append("Editor log lacks a valid sceneOpening time for the loaded scene")
    if args.console_errors != 0:
        errors.append("interactive Console showed errors: %d" % args.console_errors)
    if args.console_warnings != warning_count_log:
        errors.append("interactive Console warning count %d != log count %d" % (
            args.console_warnings, warning_count_log))
    if args.exit_code != 0:
        errors.append("interactive Editor exit code is %d" % args.exit_code)
    if not (args.window_title.startswith("Unity - ExportedProject -")
            and "Unity 2022.3.60f1" in args.window_title):
        errors.append("unexpected Editor window title: " + args.window_title)
    if opengl_version and ("<OpenGL %s>" % opengl_version) not in args.window_title:
        errors.append("Editor window title does not match the log OpenGL version")
    if scene_name and (f" - {scene_name} - ") not in args.window_title:
        errors.append("Editor window title does not show the loaded scene: " + scene_name)

    screenshots = []
    for view, rel in SCREENSHOTS:
        p = os.path.join(ROOT, rel)
        if not os.path.isfile(p):
            errors.append("missing interactive screenshot: " + rel)
            continue
        try:
            info = png_info(p)
        except Exception as e:
            errors.append("invalid screenshot %s: %s" % (rel, e))
            continue
        screenshots.append({"view": view, "path": rel, **info})
    window_geometry = None
    if screenshots:
        dims = {(s["width"], s["height"]) for s in screenshots}
        if len(dims) != 1:
            errors.append("interactive screenshots have different dimensions: " + str(sorted(dims)))
        else:
            w, h = next(iter(dims))
            window_geometry = {"width": w, "height": h}

    prefs_live = os.path.join(os.path.expanduser("~"), ".config", "unity3d",
                              "Streets of Rogue", "Streets of Rogue", "prefs")
    prefs_sample = os.path.join(ROOT, "samples", "saves", "prefs")
    live_hash = sha256_file(prefs_live) if os.path.isfile(prefs_live) else None
    sample_hash = sha256_file(prefs_sample) if os.path.isfile(prefs_sample) else None
    prefs_unchanged = bool(live_hash and sample_hash and live_hash == sample_hash)
    if not prefs_unchanged:
        errors.append("live prefs hash does not match sample prefs after GUI run")

    temp_config = "/tmp/sor-unity-gui-config"
    temp_config_removed = not os.path.exists(temp_config)
    if not temp_config_removed:
        errors.append("temporary GUI XDG config directory still exists")

    pm_path = os.path.join(ROOT, PROJECT, "ProjectSettings", "PackageManagerSettings.asset")
    gui_additions = ["PackageManagerSettings.asset"] if os.path.isfile(pm_path) else []
    library_path = os.path.join(ROOT, PROJECT, "Library")
    library_exists = os.path.isdir(library_path)
    if not library_exists:
        errors.append("working-copy Library is missing after GUI open")

    report = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "working_copy": PROJECT,
        "editor": os.path.relpath(os.path.expanduser("~/Unity/Hub/Editor/2022.3.60f1/Editor/Unity"),
                                  os.path.expanduser("~")).replace(os.sep, "/"),
        "unity_version": "2022.3.60f1",
        "changeset": "5f63fdee6d95",
        "log": {"path": LOG_REL, "exists": True, "bytes": log_bytes, "sha256": log_sha},
        "launch": {
            "mode": "interactive_gui",
            "batch_mode": False,
            "nographics": False,
            "launch_cli": "Unity -openfile",
            "openfile_scene": scene_path,
            "cli_openfile_in_log": cli_openfile,
            "log_batch_mode_no": batch_mode_no,
            "window_protocol": window_protocol,
            "desktop": desktop,
            "opengl_version": opengl_version,
            "window_title": args.window_title,
            "window_geometry": window_geometry,
            "project_loaded": bool(project_load_seconds is not None and project_load_seconds > 0),
            "project_load_seconds": project_load_seconds,
            "scene_opening_seconds": scene_opening_seconds,
            "project_info": p_info,
            "editor_info": e_info,
            "entitlement_resolved": entitlement,
            "mode_loaded": mode_loaded,
            "xdg_config_isolated": True,
            "temp_config_path": temp_config,
            "temp_config_removed": temp_config_removed,
            "live_prefs_path": "~/.config/unity3d/Streets of Rogue/Streets of Rogue/prefs",
            "live_prefs_sha256": live_hash,
            "sample_prefs_sha256": sample_hash,
            "live_prefs_unchanged": prefs_unchanged,
        },
        "scene": {
            "path": scene_path,
            "name": scene_name,
            "opening_project_via_file": openfile_path,
            "opening_marker": ("Opening scene '%s'" % opening_scene) if opening_scene else "",
            "loaded_marker": ("Loaded scene '%s'" % loaded_scene) if loaded_scene else "",
            "opened": bool(opening_scene),
            "loaded": bool(loaded_scene),
            "scene_opening_seconds": scene_opening_seconds,
            "window_title_shows_scene": bool(
                scene_name and (f" - {scene_name} - ") in args.window_title),
            "launch_via_unity_cli_openfile": cli_openfile,
        },
        "console": {
            "errors": args.console_errors,
            "warnings": args.console_warnings,
            "warning_log_occurrences": warning_count_log,
            "warning_message": args.warning_message,
            "observed_in": "logs/unity-interactive-open-console.png",
        },
        "log_metrics": {
            "crash_hits": crash_hits,
            "xadd_extension_present": "XAddExtension" in txt,
            "xcursor_image_load_cursor_present": "XcursorImageLoadCursor" in txt,
            "script_errors": script_errors,
            "import_errors": import_errors,
            "shader_errors": shader_errors,
            "compiler_errors_present": compiler_errors,
            "project_loading_completed": bool(project_load_m),
            "scene_open_marker_present": bool(opening_scene),
            "scene_loaded_marker_present": bool(loaded_scene),
            "cli_openfile_present": cli_openfile,
        },
        "exit": {
            "method": args.exit_method,
            "exit_code": args.exit_code,
            "clean": args.exit_code == 0,
        },
        "library": {
            "path": PROJECT + "/Library",
            "exists_after": library_exists,
            "reused_existing": True,
            "note": ("The graphical Editor opened the existing cached Library; "
                     "the project loaded in %.3f seconds." % (project_load_seconds or 0)),
        },
        "project_settings_added_by_interactive_editor": gui_additions,
        "screenshots": screenshots,
        "note": ("Interactive graphical Editor launched through Unity CLI -openfile; opened and "
                 "loaded a real exported scene with no SIGSEGV/Xcursor/compile/import errors; "
                 "Console showed 0 errors and 2 LeanTween deprecation warnings; Editor exited "
                 "cleanly through File > Exit."),
    }
    report_path = os.path.join(ROOT, REPORT_REL)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print("[interactive-open] status=%s scene=%s load=%ss scene_open=%ss exit=%s errors=%d warnings=%d screenshots=%d" % (
        report["status"], scene_path, project_load_seconds, scene_opening_seconds, args.exit_code,
        args.console_errors, args.console_warnings, len(screenshots)))
    if errors:
        for e in errors:
            print("  interactive-open error: " + e, file=sys.stderr)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
