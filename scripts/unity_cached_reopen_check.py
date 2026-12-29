#!/usr/bin/env python3
"""Prove the repaired Unity working copy reopens with its cached Library.

The Linux Unity 2022.3.60f1 Editor segfaults at startup in
XAddExtension/XcursorImageLoadCursor (via PlayerSettings::InitDefaultCursors)
when it opens a cached project that resolves the custom PlayerSettings default
cursor under `-batchmode -nographics` (Unity issue UUM-142569). A fresh copy
without Library does not resolve the imported cursor on its first startup.

`scripts/complete_unity_project.py` clears defaultCursor in
ProjectSettings/ProjectSettings.asset. This script runs consecutive cached,
headless (`-batchmode -nographics`) batchmode launches of the working copy
without removing or recreating Library. To prove the same Library survives,
it records the Library directory inode and places a marker file inside Library
before the launches; both must survive every launch. Each log goes under logs/
and evidence goes in reports/unity-cached-reopen.json.
"""
import argparse
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_editor_launcher as uel
import unity_validate_and_build as uvb

ROOT = uvb.ROOT
WORK = uvb.WORK
REPORT = os.path.join(uvb.REPORTS, "unity-cached-reopen.json")
ROOT_CAUSE = (
    "Unity 2022.3.60f1 on Linux segfaults in XAddExtension/XcursorImageLoadCursor "
    "from PlayerSettings::InitDefaultCursors when a cached Library resolves the "
    "custom PlayerSettings default cursor and the Editor runs with -batchmode "
    "-nographics (UUM-142569). A fresh copy without Library does not resolve the "
    "imported cursor on its first startup."
)
FIX = (
    "complete_unity_project.py clears ProjectSettings.asset defaultCursor to "
    "{fileID: 0}. The NormalCursor Texture2D asset/meta stay in the project and "
    "GameController calls MouseCursorSet.SetupCursors() to set the game's runtime "
    "cursors from GameResources.mouseCursors."
)
ROOT_CAUSE_LOG = os.path.join(uvb.LOGS, "unity-cached-reopen-root-cause.log")
STACK_SYMBOLS = (
    "SIGSEGV",
    "XAddExtension",
    "_XcursorGetDisplayInfo",
    "XcursorImageLoadCursor",
    "Cursors::GenerateCursor",
    "Cursors::InitializeCursors",
    "PlayerSettings::InitDefaultCursors",
)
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


def launch_cached(editor, log_path, timeout):
    """Run one plain cached Editor session with -batchmode -nographics."""
    return uel.run_editor(
        editor, WORK, log_path, timeout, method=None, extra_args=None,
        nographics=True,
        note=("cached reopen check: -batchmode -nographics on existing Library; "
              "defaultCursor cleared for UUM-142569; temp XDG_CONFIG_HOME "
              "protects live game prefs"))


def parse_log(log_path):
    if not os.path.isfile(log_path):
        return {
            "exists": False,
            "bytes": None,
            "sha256": None,
            "metrics": {},
            "crash_hits": [],
            "errors": ["cached reopen log was not created"],
        }
    txt = uvb.read_text(log_path)
    crash_hits = [p for p in CRASH_PATTERNS if re.search(p, txt, re.I)]
    metrics = {
        "unity_version_line": bool(re.search(r"Unity Editor version:\s+2022\.3\.60f1\b", txt)),
        "project_loaded": ("Successfully changed project path to:" in txt
                           and WORK in txt),
        "nographics_null_device": ("Forcing GfxDevice: Null" in txt
                                   and "NullGfxDevice:" in txt),
        "tundra_build_success": "Tundra build success" in txt,
        "clean_batchmode_exit": "Exiting batchmode successfully now!" in txt,
        "entitlement_resolved": "Successfully resolved entitlement details" in txt,
        "script_errors": len(re.findall(r"error CS\d+", txt)),
        "import_errors": txt.count("Errors during import"),
        "compiler_errors_present": "Scripts have compiler errors" in txt,
    }
    return {
        "exists": True,
        "bytes": os.path.getsize(log_path),
        "sha256": uvb.sha256_file(log_path),
        "metrics": metrics,
        "crash_hits": crash_hits,
        "errors": [],
    }


def root_cause_evidence():
    """Record the preserved gdb stack log captured before the cursor fix."""
    if not os.path.isfile(ROOT_CAUSE_LOG):
        return {
            "path": uvb.rel(ROOT_CAUSE_LOG),
            "exists": False,
            "bytes": None,
            "sha256": None,
            "stack_symbols": {},
            "note": "gdb crash stack log is missing",
        }
    txt = uvb.read_text(ROOT_CAUSE_LOG)
    return {
        "path": uvb.rel(ROOT_CAUSE_LOG),
        "exists": True,
        "bytes": os.path.getsize(ROOT_CAUSE_LOG),
        "sha256": uvb.sha256_file(ROOT_CAUSE_LOG),
        "stack_symbols": {sym: sym in txt for sym in STACK_SYMBOLS},
        "note": ("gdb stack captured on the cached working copy with defaultCursor "
                 "temporarily set to the imported NormalCursor to reproduce the pre-fix crash"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--editor", help="Unity Editor executable")
    ap.add_argument("--runs", type=int, default=2, help="consecutive cached launches")
    ap.add_argument("--timeout", type=int, default=180, help="per-launch timeout in seconds")
    args = ap.parse_args()

    if args.runs < 2:
        print("ERROR: cached reopen check needs at least 2 consecutive launches", file=sys.stderr)
        return 2
    try:
        editor = uvb.find_editor(args.editor)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        return 2
    if not os.path.isdir(WORK):
        print("ERROR: working copy missing: " + WORK, file=sys.stderr)
        return 2
    library_dir = os.path.join(WORK, "Library")
    library_existed_before = os.path.isdir(library_dir)
    errors = []
    if not library_existed_before:
        errors.append("Library is missing; this check needs the cached project from validation/build")
    stat_before = os.stat(library_dir) if library_existed_before else None
    marker_path = os.path.join(library_dir, ".sor-cached-reopen-marker")
    marker_token = "sor-cached-reopen-%d-%d" % (int(time.time()), os.getpid())
    marker_created = False
    if library_existed_before:
        try:
            with open(marker_path, "w", encoding="utf-8") as f:
                f.write(marker_token + "\n")
            marker_created = True
        except Exception as e:
            errors.append("could not create Library survival marker: " + str(e))

    runs = []
    if library_existed_before:
        for i in range(1, args.runs + 1):
            log_path = os.path.join(uvb.LOGS, "unity-cached-reopen-%d.log" % i)
            launch = launch_cached(editor, log_path, args.timeout)
            parsed = parse_log(log_path)
            m = parsed["metrics"]
            run_errors = list(parsed["errors"])
            if launch["timed_out"]:
                run_errors.append("cached launch timed out")
            if launch["exit_code"] != 0:
                run_errors.append("cached launch exit code %s" % launch["exit_code"])
            if launch["xdg_config_cleanup_ok"] is not True:
                run_errors.append("temporary Editor config tree was not cleaned")
            if parsed["exists"]:
                if not m.get("unity_version_line"):
                    run_errors.append("log lacks Unity 2022.3.60f1 version line")
                if not m.get("project_loaded"):
                    run_errors.append("log lacks project loaded marker")
                if not m.get("nographics_null_device"):
                    run_errors.append("log lacks NullGfxDevice/-nographics marker")
                if not m.get("tundra_build_success"):
                    run_errors.append("log lacks Tundra build success marker")
                if not m.get("clean_batchmode_exit"):
                    run_errors.append("log lacks clean batchmode exit marker")
                if not m.get("entitlement_resolved"):
                    run_errors.append("log lacks Unity entitlement marker")
                if m.get("script_errors") != 0:
                    run_errors.append("log has %s script errors" % m.get("script_errors"))
                if m.get("import_errors") != 0:
                    run_errors.append("log has %s import errors" % m.get("import_errors"))
                if m.get("compiler_errors_present"):
                    run_errors.append("log has compiler error marker")
                if parsed["crash_hits"]:
                    run_errors.append("log has crash/Xcursor markers: " + ", ".join(parsed["crash_hits"]))
            marker_present_after_run = os.path.isfile(marker_path)
            if marker_created and not marker_present_after_run:
                run_errors.append("Library survival marker disappeared during launch")
            run = {
                "run": i,
                "status": "passed" if not run_errors else "failed",
                "errors": run_errors,
                "log": uvb.rel(log_path),
                "log_exists": parsed["exists"],
                "log_bytes": parsed["bytes"],
                "log_sha256": parsed["sha256"],
                "library_marker_present_after_run": marker_present_after_run,
                "launch": launch,
                "metrics": m,
                "crash_hits": parsed["crash_hits"],
            }
            runs.append(run)
            errors.extend("run %d: %s" % (i, e) for e in run_errors)

    library_existed_after = os.path.isdir(library_dir)
    if library_existed_before and not library_existed_after:
        errors.append("Library disappeared during cached reopen")
    stat_after = os.stat(library_dir) if library_existed_after else None
    inode_preserved = bool(stat_before and stat_after
                           and stat_before.st_ino == stat_after.st_ino
                           and stat_before.st_dev == stat_after.st_dev)
    if library_existed_before and library_existed_after and not inode_preserved:
        errors.append("Library directory inode/device changed during cached launches")
    marker_present = bool(marker_created and os.path.isfile(marker_path))
    marker_content_match = False
    if marker_present:
        try:
            marker_content_match = uvb.read_text(marker_path).strip() == marker_token
        except Exception:
            marker_content_match = False
    if marker_created and not marker_content_match:
        errors.append("Library survival marker did not survive unchanged through all cached launches")
    marker_removed = False
    if marker_created:
        try:
            if os.path.lexists(marker_path):
                os.remove(marker_path)
            marker_removed = not os.path.lexists(marker_path)
        except Exception:
            marker_removed = False
        if not marker_removed:
            errors.append("could not remove Library survival marker after check")

    all_clean = bool(runs) and all(r["status"] == "passed" for r in runs)
    root_evidence = root_cause_evidence()
    report = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "passed" if (not errors and all_clean) else "failed",
        "errors": errors,
        "working_copy": uvb.rel(WORK),
        "editor": os.path.relpath(editor, os.path.expanduser("~")).replace(os.sep, "/"),
        "unity_version": uvb.EDITOR_VERSION,
        "changeset": uvb.EDITOR_CHANGESET,
        "library": {
            "path": uvb.rel(library_dir),
            "existed_before": library_existed_before,
            "existed_after": library_existed_after,
            "removed_before_launch": False,
            "inode_before": stat_before.st_ino if stat_before else None,
            "inode_after": stat_after.st_ino if stat_after else None,
            "device_before": stat_before.st_dev if stat_before else None,
            "device_after": stat_after.st_dev if stat_after else None,
            "inode_preserved": inode_preserved,
            "marker_path": uvb.rel(marker_path),
            "marker_created": marker_created,
            "marker_present_after_runs": marker_present,
            "marker_content_matches": marker_content_match,
            "marker_removed_after_check": marker_removed,
            "note": ("The cached Library directory inode/device and an in-Library "
                     "survival marker were unchanged across every launch; Library/ "
                     "was never removed or recreated."),
        },
        "root_cause": ROOT_CAUSE,
        "fix": FIX,
        "root_cause_evidence": root_evidence,
        "run_count": len(runs),
        "all_clean_batchmode_exit": all_clean,
        "runs": runs,
    }
    uvb.write_json(REPORT, report)
    print("[cached-reopen] status=%s runs=%d library_existed=%s all_clean=%s inode_preserved=%s marker=%s" % (
        report["status"], len(runs), library_existed_before, all_clean,
        inode_preserved, marker_content_match))
    if errors:
        for e in errors:
            print("  cached-reopen error: " + e, file=sys.stderr)
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
