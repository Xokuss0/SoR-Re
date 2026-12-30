#!/usr/bin/env python3
"""Run fresh Unity 2022.3.60f1 validation, build a Linux player, and launch it.

This script works only on the repaired working copy
(runtime/unity-project/ExportedProject), never on the original game install,
the live save directory, or the original AssetRipper export. It:

  1. removes the Unity Library cache (fresh import by default) and runs
     -executeMethod UnityProjectValidation.Run in batchmode, which opens the
     project, loads every scene and prefab, scans references and materials,
     and writes reports/unity-project-validation.json with per-scene and
     per-prefab counts (missing scripts, missing references, shader/material
     errors); the runner adds log metrics and consistency checks,
  2. runs -executeMethod UnityBuildLinux.Build to build a Linux standalone
     player under runtime/unity-project/linux-build (final profile, clean:
     no OfflinePerf probe or Updater wrappers), under
     runtime/unity-project/linux-build-measure (--build-profile measurement:
     requires complete_unity_project.py --measurement first) or under
     runtime/unity-project/linux-build-cam (--build-profile cam: requires
     complete_unity_project.py --cam first; OfflineCam spectator, not shipped),
     then verifies the
     executable, Data folder, CharacterPack.dat copy, the 37 bundled
     IntegratedWorkshopContent files against scripts/integrated_workshop_content/
     manifest.json, the expected probe symbols in Assembly-CSharp.dll, and
     writes reports/unity-linux-build.json (or unity-linux-build-measure.json /
     unity-linux-build-cam.json),
  3. launches the built player with isolated HOME/XDG directories, captures
     logs/unity-linux-launch.log, waits for the MainGame boot markers and the
     main menu to settle, verifies the IntegratedWorkshopContent install log
     line and installed files in the isolated HOME, terminates it, and writes
     reports/unity-linux-launch.json.
"""
import argparse
import collections
import glob
import gzip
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import unity_editor_launcher as uel
import stage_unity_project as sup

ROOT = os.path.abspath(os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE")))
WORK = os.path.join(ROOT, "runtime", "unity-project", "ExportedProject")
BUILD_ROOT = os.path.join(ROOT, "runtime", "unity-project", "linux-build")
BUILD_EXE = os.path.join(BUILD_ROOT, "StreetsOfRogueLinux.x86_64")
REPORTS = os.path.join(ROOT, "reports")
LOGS = os.path.join(ROOT, "logs")
EDITOR_VERSION = "2022.3.60f1"
EDITOR_CHANGESET = "5f63fdee6d95"
EXPECTED_CHARACTER_PACK = {
    "bytes": 390260,
    "sha256": "02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec",
}
INTEGRATED_WORKSHOP_MANIFEST = os.path.join(ROOT, "scripts", "integrated_workshop_content", "manifest.json")
REMOVED_UNUSED_NATIVE_PLUGINS = {
    "libEOSSDK-Linux-Shipping.so",
    "libEOSSDK-LinuxArm64-Shipping.so",
}
INTEGRATED_WORKSHOP_CONTENT = "IntegratedWorkshopContent"
INTEGRATED_WORKSHOP_DESTINATIONS = {
    "chunk_pack": "ChunkPackDownloads",
    "character": os.path.join("CloudData", "Characters"),
}
INTEGRATED_WORKSHOP_READY_RE = re.compile(
    r"^\[IntegratedWorkshopContent\] Bundled Workshop content ready: "
    r"chunk packs copied=(\d+), characters copied=(\d+)$", re.M)
VALIDATION_REPORT = os.path.join(REPORTS, "unity-project-validation.json")
VALIDATION_LOG = os.path.join(LOGS, "unity-project-validation.log")
BUILD_REPORT = os.path.join(REPORTS, "unity-linux-build.json")
BUILD_LOG = os.path.join(LOGS, "unity-linux-build.log")
LAUNCH_REPORT = os.path.join(REPORTS, "unity-linux-launch.json")
LAUNCH_LOG = os.path.join(LOGS, "unity-linux-launch.log")

def configure_build_profile(profile):
    """Select final (clean), measurement (OfflinePerf + wrappers) or cam (OfflineCam spectator) build/output paths."""
    global BUILD_ROOT, BUILD_EXE, BUILD_REPORT, BUILD_LOG, LAUNCH_REPORT, LAUNCH_LOG
    base = os.path.join(ROOT, "runtime", "unity-project")
    if profile == "measurement":
        BUILD_ROOT = os.path.join(base, "linux-build-measure")
        BUILD_EXE = os.path.join(BUILD_ROOT, "StreetsOfRogueLinux.x86_64")
        BUILD_REPORT = os.path.join(REPORTS, "unity-linux-build-measure.json")
        BUILD_LOG = os.path.join(LOGS, "unity-linux-build-measure.log")
        LAUNCH_REPORT = os.path.join(REPORTS, "unity-linux-launch-measure.json")
        LAUNCH_LOG = os.path.join(LOGS, "unity-linux-launch-measure.log")
    elif profile == "cam":
        BUILD_ROOT = os.path.join(base, "linux-build-cam")
        BUILD_EXE = os.path.join(BUILD_ROOT, "StreetsOfRogueLinux.x86_64")
        BUILD_REPORT = os.path.join(REPORTS, "unity-linux-build-cam.json")
        BUILD_LOG = os.path.join(LOGS, "unity-linux-build-cam.log")
        LAUNCH_REPORT = os.path.join(REPORTS, "unity-linux-launch-cam.json")
        LAUNCH_LOG = os.path.join(LOGS, "unity-linux-launch-cam.log")
    else:
        BUILD_ROOT = os.path.join(base, "linux-build")
        BUILD_EXE = os.path.join(BUILD_ROOT, "StreetsOfRogueLinux.x86_64")
        BUILD_REPORT = os.path.join(REPORTS, "unity-linux-build.json")
        BUILD_LOG = os.path.join(LOGS, "unity-linux-build.log")
        LAUNCH_REPORT = os.path.join(REPORTS, "unity-linux-launch.json")
        LAUNCH_LOG = os.path.join(LOGS, "unity-linux-launch.log")

SHADER_ERROR_LINE = re.compile(r"^Shader error in '([^']+)'", re.M)
SHADER_WARNING_LINE = re.compile(r"^Shader warning in '([^']+)'", re.M)
MISSING_SCRIPT_LINE = re.compile(r"missing script|referenced script.*missing", re.I)
CRASH_PATTERNS = [
    "StackOverflowException",
    "Unhandled exception",
    "Fatal error",
    "Crash!!!",
    "Caught fatal signal",
    "Segmentation fault",
    "Aborted",
]
EXCEPTION_LINE = re.compile(r"^(?:\w+\.)*(\w*Exception): (.*)$", re.M)
BENIGN_PLAYER_PATTERNS = [
    "SteamAPI_Init() failed",
    "SteamAPI_Shutdown",
    "on this GPU (none of subshaders/fallbacks are suitable)",
    "Error opening a HTTP REST server port",
    "FMOD failed to initialize",
    "No audio device",
    "Steamworks.NET",
    "steam_init_blocked",
    "dlopen failed trying to load",
    "Sys_LoadModule failed to load",
    "steamclient.so",
    "Unable to preload",
    "Failed Allocations. Bucket layout:",
    "Failed count:",
    # Fresh isolated HOME has no GameUnlocks.dat yet; Unlocks.LoadUnlockData logs this
    # then loads the backup path/default unlocks and creates the file.
    "Failed to Load GameUnlocks (File Not Found), Trying Backup",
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


def read_json(path, default=None):
    if not os.path.isfile(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


def find_editor(explicit=None):
    candidates = []
    if explicit:
        candidates.append(explicit)
    env_editor = os.environ.get("UNITY_EDITOR")
    if env_editor:
        candidates.append(env_editor)
    candidates.append(os.path.join(os.path.expanduser("~"), "Unity", "Hub", "Editor",
                                   EDITOR_VERSION, "Editor", "Unity"))
    candidates.extend(sorted(glob.glob(os.path.expanduser("~/Unity/Hub/Editor/*/Editor/Unity"))))
    for p in candidates:
        if p and os.path.isfile(p) and os.access(p, os.X_OK):
            return os.path.abspath(p)
    raise RuntimeError("Unity Editor 2022.3.60f1 executable not found; set UNITY_EDITOR")


kill_group = uel.kill_group
remove_temp_tree = uel.remove_temp_tree


def run_unity(editor, method, extra_args, log_path, timeout):
    # Do not pass -nographics here: Unity 2022.3.60f1 on Linux segfaults in
    # XcursorImageLoadCursor (XAddExtension) during PlayerSettings cursor
    # initialization for a project with a custom default cursor when run with
    # -batchmode -nographics (Unity issue UUM-142569). Running batchmode with a
    # display connected avoids that crash; no Editor window is opened.
    return uel.run_editor(editor, WORK, log_path, timeout, method=method,
                          extra_args=extra_args, nographics=False)


def parse_editor_log(log_path):
    if not os.path.isfile(log_path):
        return {"exists": False, "errors": ["log file was not created"]}
    txt = read_text(log_path)
    lines = txt.splitlines()
    warnings = collections.Counter(re.findall(r"warning (CS\d+)", txt))
    shader_error_lines = [ln.strip() for ln in lines if ln.startswith("Shader error in")]
    shader_warning_lines = [ln.strip() for ln in lines if ln.startswith("Shader warning in")]
    missing_script_lines = [ln.strip() for ln in lines if MISSING_SCRIPT_LINE.search(ln)]
    exception_lines = [ln.strip() for ln in lines
                       if re.search(r"\b\w+Exception\b", ln) and "error CS" not in ln]
    error_lines = [ln.strip() for ln in lines if re.match(r"^(Error|ERROR):", ln.strip())]
    return {
        "exists": True,
        "log_bytes": os.path.getsize(log_path),
        "log_sha256": sha256_file(log_path),
        "script_errors": len(re.findall(r"error CS\d+", txt)),
        "import_errors": len(re.findall(r"^Errors during import", txt, re.M)),
        "warnings": sum(warnings.values()),
        "warning_codes": dict(sorted(warnings.items())),
        "shader_errors": len(shader_error_lines),
        "shader_error_names": sorted(set(SHADER_ERROR_LINE.findall(txt))),
        "shader_error_lines": shader_error_lines[:40],
        "shader_warnings": len(shader_warning_lines),
        "shader_warning_names": sorted(set(SHADER_WARNING_LINE.findall(txt))),
        "shader_warning_lines": shader_warning_lines[:20],
        "missing_script_log_lines": missing_script_lines[:20],
        "missing_script_log_count": len(missing_script_lines),
        "legacy_edit_mode_destroy_errors": txt.count("Destroy may not be called from edit mode"),
        "legacy_edit_mode_dontdestroy_errors": txt.count("The following game object is invoking the DontDestroyOnLoad"),
        "legacy_edit_mode_error_count": (txt.count("Destroy may not be called from edit mode")
                                         + txt.count("The following game object is invoking the DontDestroyOnLoad")),
        "exception_lines": exception_lines[:20],
        "exception_line_count": len(exception_lines),
        "error_line_count": len(error_lines),
        "error_line_samples": error_lines[:20],
        "tundra_build_success": "Tundra build success" in txt,
        "batchmode_clean_exit": "Exiting batchmode successfully now!" in txt,
        "errors": [],
    }


def original_export_check():
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import stage_unity_project as sup
    state = sup.export_state()
    ok = sup.expected_export_ok(state)
    manifest = os.path.join(ROOT, "analysis", "original-export.sha256")
    manifest_sha = sup.sha256_file(manifest) if os.path.isfile(manifest) else None
    if manifest_sha and manifest_sha != sup.baseline_export_sha():
        ok = False
    return {
        "status": "passed" if ok else "failed",
        "path": rel(sup.ORIG_EXPORT),
        **state,
        "manifest": rel(manifest) if os.path.isfile(manifest) else None,
        "manifest_sha256": manifest_sha,
        "expected": sup.EXPECTED_EXPORT,
    }


def repairs_check():
    path = os.path.join(ROOT, "reports", "unity-repairs.json")
    data = read_json(path, {})
    return {
        "report": rel(path) if os.path.isfile(path) else None,
        "sha256": sha256_file(path) if os.path.isfile(path) else None,
        "status": data.get("status"),
        "project_settings_files": data.get("project_settings", {}).get("file_count"),
        "dummy_shaders_after": data.get("shaders", {}).get("dummy_shaders_after"),
        "missing_scripts_after": data.get("missing_scripts", {}).get("after"),
        "unresolved_guid_references_after": data.get("missing_scripts", {}).get("unresolved_guid_references_after"),
        "editor_scripts": data.get("editor_scripts", {}).get("count"),
    }


def integrated_workshop_manifest():
    info = {
        "path": rel(INTEGRATED_WORKSHOP_MANIFEST),
        "exists": os.path.isfile(INTEGRATED_WORKSHOP_MANIFEST),
        "entries": [],
        "entries_count": 0,
        "chunk_packs": 0,
        "characters": 0,
        "bytes": 0,
        "declared_chunk_packs": None,
        "declared_characters": None,
        "errors": [],
    }
    errors = info["errors"]
    if not info["exists"]:
        errors.append("IntegratedWorkshopContent manifest missing: " + info["path"])
        return info, errors
    data = read_json(INTEGRATED_WORKSHOP_MANIFEST, None)
    if not isinstance(data, dict):
        errors.append("IntegratedWorkshopContent manifest is not valid JSON: " + info["path"])
        return info, errors
    entries = data.get("entries")
    if not isinstance(entries, list):
        errors.append("IntegratedWorkshopContent manifest has no entries list")
        entries = []
    info["entries"] = [e for e in entries if isinstance(e, dict)]
    counts = collections.Counter(e.get("kind") for e in info["entries"])
    info["entries_count"] = len(entries)
    info["chunk_packs"] = counts.get("chunk_pack", 0)
    info["characters"] = counts.get("character", 0)
    info["bytes"] = sum(int(e.get("bytes", 0)) for e in info["entries"])
    info["declared_chunk_packs"] = data.get("chunk_packs")
    info["declared_characters"] = data.get("characters")
    if not info["entries"]:
        errors.append("IntegratedWorkshopContent manifest has no entries")
    elif len(info["entries"]) != len(entries):
        errors.append("IntegratedWorkshopContent manifest contains non-object entries")
    if info["chunk_packs"] + info["characters"] != len(info["entries"]):
        errors.append("IntegratedWorkshopContent manifest has unsupported entry kinds")
    if (info["declared_chunk_packs"] != info["chunk_packs"]
            or info["declared_characters"] != info["characters"]):
        errors.append(
            "IntegratedWorkshopContent manifest counts mismatch: declared %r/%r, entries %d/%d" % (
                info["declared_chunk_packs"], info["declared_characters"],
                info["chunk_packs"], info["characters"]))
    return info, errors


def integrated_workshop_manifest_summary(info):
    return {k: v for k, v in info.items() if k != "entries"}


def check_integrated_workshop_streaming(assets_root):
    manifest, errors = integrated_workshop_manifest()
    entries = manifest["entries"]
    root = os.path.join(assets_root, INTEGRATED_WORKSHOP_CONTENT)
    expected_paths = set()
    files = []
    matched = 0
    total_original = 0
    total_compressed = 0
    for item in entries:
        category = item.get("category", "")
        folder = item.get("folder", "")
        filename = item.get("filename", "")
        rel_path = "/".join((category, folder, filename + ".gz"))
        path = os.path.join(root, category, folder, filename + ".gz")
        expected_paths.add(os.path.abspath(path))
        present = os.path.isfile(path)
        compressed_size = os.path.getsize(path) if present else 0
        compressed_digest = sha256_file(path) if present else None
        size = 0
        digest = None
        decompress_ok = False
        if present:
            try:
                with open(path, "rb") as f:
                    raw = gzip.decompress(f.read())
                decompress_ok = True
                size = len(raw)
                digest = hashlib.sha256(raw).hexdigest()
            except Exception as exc:
                errors.append("IntegratedWorkshopContent gzip invalid in " + rel(assets_root) + ": " + rel_path + ": " + str(exc))
        ok = (present and decompress_ok and size == item.get("bytes") and digest == item.get("sha256"))
        if not present:
            errors.append("IntegratedWorkshopContent file missing from " + rel(assets_root) + ": " + rel_path)
        elif decompress_ok and not ok:
            errors.append("IntegratedWorkshopContent file bytes/hash mismatch in " + rel(assets_root) + ": " + rel_path)
        if ok:
            matched += 1
        total_original += item.get("bytes", 0)
        total_compressed += compressed_size
        files.append({
            "path": rel(path),
            "present": present,
            "compressed": True,
            "bytes": compressed_size,
            "original_bytes": size,
            "sha256": compressed_digest,
            "original_sha256": digest,
            "matches_manifest": ok,
        })
    unexpected = []
    if os.path.isdir(root):
        for dirpath, _, filenames in os.walk(root):
            for name in filenames:
                if not (name.endswith(".dat") or name.endswith(".dat.gz")):
                    continue
                full = os.path.abspath(os.path.join(dirpath, name))
                if full not in expected_paths:
                    unexpected.append(rel(full))
    if unexpected:
        errors.append("IntegratedWorkshopContent has unexpected .dat/.dat.gz files in " + rel(assets_root)
                      + ": " + ", ".join(sorted(unexpected)))
    return {
        "root": rel(root),
        "expected_entries": len(entries),
        "verified_entries": matched,
        "original_bytes": total_original,
        "compressed_bytes": total_compressed,
        "unexpected_dat_files": sorted(unexpected),
        "matches_manifest": not errors and matched == len(entries) and len(entries) > 0,
        "files": files,
        "errors": errors,
    }, errors


def check_installed_integrated_workshop(temp_home):
    manifest, errors = integrated_workshop_manifest()
    entries = manifest["entries"]
    data_root = os.path.join(temp_home, ".local", "share", "StreetsOfRogue-Rebuild")
    expected_paths = set()
    tracked_dirs = set()
    files = []
    matched = 0
    for item in entries:
        kind = item.get("kind")
        destination = INTEGRATED_WORKSHOP_DESTINATIONS.get(kind)
        folder = item.get("folder", "")
        filename = item.get("filename", "")
        if not destination:
            errors.append("IntegratedWorkshopContent manifest has unknown kind: %r" % (kind,))
            continue
        tracked_dirs.add(os.path.join(data_root, destination))
        path = os.path.join(data_root, destination, folder, filename)
        expected_paths.add(os.path.abspath(path))
        present = os.path.isfile(path)
        size = os.path.getsize(path) if present else 0
        digest = sha256_file(path) if present else None
        ok = (present and size == item.get("bytes") and digest == item.get("sha256"))
        rel_path = os.path.join(destination, folder, filename).replace(os.sep, "/")
        if not present:
            errors.append("IntegratedWorkshopContent was not installed in isolated HOME: " + rel_path)
        elif not ok:
            errors.append("IntegratedWorkshopContent installed file bytes/hash mismatch in isolated HOME: " + rel_path)
        if ok:
            matched += 1
        files.append({
            "path": rel_path,
            "present": present,
            "bytes": size,
            "sha256": digest,
            "matches_manifest": ok,
        })
    unexpected = []
    for target_dir in sorted(tracked_dirs):
        if not os.path.isdir(target_dir):
            continue
        for dirpath, _, filenames in os.walk(target_dir):
            for name in filenames:
                full = os.path.abspath(os.path.join(dirpath, name))
                if full in expected_paths:
                    continue
                if name.endswith(".dat") or name.endswith(".tmp"):
                    unexpected.append(os.path.relpath(full, data_root).replace(os.sep, "/"))
    if unexpected:
        errors.append("IntegratedWorkshopContent has unexpected files in isolated HOME: "
                      + ", ".join(sorted(unexpected)))
    return {
        "isolated_home_data_root": ".local/share/StreetsOfRogue-Rebuild",
        "expected_entries": len(entries),
        "verified_entries": matched,
        "unexpected_files": sorted(unexpected),
        "expected_chunk_packs": manifest["chunk_packs"],
        "expected_characters": manifest["characters"],
        "manifest": integrated_workshop_manifest_summary(manifest),
        "files": files,
        "errors": errors,
    }, errors


def validation_phase(editor, args):
    run_errors = []
    report_path = os.path.abspath(getattr(args, "validation_report", None) or VALIDATION_REPORT)
    log_path = os.path.abspath(getattr(args, "validation_log", None) or VALIDATION_LOG)
    if os.path.isfile(report_path):
        os.remove(report_path)
    library_dir = os.path.join(WORK, "Library")
    library_existed = os.path.isdir(library_dir)
    library_removed = False
    if args.fresh:
        if library_existed:
            shutil.rmtree(library_dir)
            library_removed = True
        temp_dir = os.path.join(WORK, "Temp")
        if os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir)
    run = run_unity(editor, "UnityProjectValidation.Run",
                    ["-sorProjectRoot", WORK, "-sorReport", report_path],
                    log_path, args.timeout_validate)
    metrics = parse_editor_log(log_path)
    if run["timed_out"]:
        run_errors.append("validation Unity run timed out")
    if run["exit_code"] != 0:
        run_errors.append(f"validation Unity exit code {run['exit_code']}")
    if not metrics.get("exists"):
        run_errors.append("validation log not created")
    else:
        if metrics["script_errors"] != 0:
            run_errors.append(f"validation log has {metrics['script_errors']} script errors")
        if metrics["import_errors"] != 0:
            run_errors.append(f"validation log has {metrics['import_errors']} import errors")
        if metrics["shader_errors"] != 0:
            run_errors.append(f"validation log has {metrics['shader_errors']} shader errors")
        if not metrics["batchmode_clean_exit"]:
            run_errors.append("validation log lacks clean batchmode exit marker")

    report = read_json(report_path)
    if report is None:
        run_errors.append("editor validation report was not written")
        report = {
            "status": "failed",
            "scenes_total": 0, "scenes_loaded": 0, "scenes_failed": 0,
            "prefabs_total": 0, "prefabs_loaded": 0, "prefabs_failed": 0,
            "missing_scripts_total": None,
            "missing_asset_references_total": None,
            "unassigned_material_slots_total": None,
            "shader_errors_on_objects_total": None,
            "material_assets_with_errors": None,
            "shader_assets_with_errors": None,
            "scenes": [], "prefabs": [], "global_errors": ["editor validation report missing"],
        }
    else:
        if report.get("status") != "passed":
            run_errors.append("editor validation report status is " + str(report.get("status")))
        scene_files = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(WORK, "Assets"))
                       for f in fs if f.endswith(".unity")]
        prefab_files = [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(WORK, "Assets"))
                        for f in fs if f.endswith(".prefab")]
        if report.get("scenes_total") != len(scene_files):
            run_errors.append(f"report scenes_total {report.get('scenes_total')} != {len(scene_files)} on disk")
        if report.get("prefabs_total") != len(prefab_files):
            run_errors.append(f"report prefabs_total {report.get('prefabs_total')} != {len(prefab_files)} on disk")
        for key in ("missing_scripts_total", "missing_asset_references_total",
                    "shader_errors_on_objects_total",
                    "material_assets_with_errors", "shader_assets_with_errors",
                    "missing_script_file_id_zero_total", "captured_unexplained_error_logs"):
            if report.get(key) != 0:
                run_errors.append(f"editor validation count {key}={report.get(key)}")
        if report.get("scenes_failed", 1) != 0 or report.get("prefabs_failed", 1) != 0:
            run_errors.append("editor validation failed to load scenes/prefabs")
        if report.get("standalone_scripting_backend") != 0:
            run_errors.append("Unity Standalone scripting backend is %r, expected 0 (Mono2x)" %
                              (report.get("standalone_scripting_backend"),))
        if report.get("standalone_api_compatibility_level") != 6:
            run_errors.append("Unity Standalone API compatibility is %r, expected 6 (NET_Standard/.NET Standard 2.1)" %
                              (report.get("standalone_api_compatibility_level"),))

    orig = original_export_check()
    if orig["status"] != "passed":
        run_errors.append("original AssetRipper export changed or manifest mismatch")
    repairs = repairs_check()
    if repairs.get("status") != "passed":
        run_errors.append("reports/unity-repairs.json is not passed")

    report["run"] = {
        "editor": os.path.relpath(editor, os.path.expanduser("~")).replace(os.sep, "/"),
        "unity_version": EDITOR_VERSION,
        "changeset": EDITOR_CHANGESET,
        "project_path": rel(WORK),
        "fresh_import": bool(args.fresh),
        "library_existed_before": library_existed,
        "library_removed_before_validation": library_removed,
        "exit_code": run["exit_code"],
        "elapsed_sec": run["elapsed_sec"],
        "timed_out": run["timed_out"],
        "xdg_config_isolated": run.get("xdg_config_isolated"),
        "xdg_config_cleanup_ok": run.get("xdg_config_cleanup_ok"),
        "log": rel(log_path),
        "log_metrics": metrics,
    }
    report["original_export"] = orig
    report["repairs"] = repairs
    report["run_errors"] = run_errors
    report["status"] = "passed" if (report.get("status") == "passed" and not run_errors) else "failed"
    write_json(report_path, report)
    print(f"[validation] status={report['status']} exit={run['exit_code']} elapsed={run['elapsed_sec']}s "
          f"standalone_backend={report.get('standalone_scripting_backend')} "
          f"standalone_api={report.get('standalone_api_compatibility_level')} "
          f"scenes={report.get('scenes_loaded')}/{report.get('scenes_total')} "
          f"prefabs={report.get('prefabs_loaded')}/{report.get('prefabs_total')} "
          f"missing_scripts={report.get('missing_scripts_total')} "
          f"missing_refs={report.get('missing_asset_references_total')} "
          f"unassigned_material_slots={report.get('unassigned_material_slots_total')} "
          f"shader_obj_errors={report.get('shader_errors_on_objects_total')} "
          f"material_errors={report.get('material_assets_with_errors')} "
          f"shader_errors={report.get('shader_assets_with_errors')} "
          f"captured_explained={report.get('captured_explained_error_logs')} "
          f"captured_unexplained={report.get('captured_unexplained_error_logs')}")
    if run_errors:
        for e in run_errors:
            print("  validation error: " + e, file=sys.stderr)
    return report


def linux_support_info(editor):
    editor_dir = os.path.dirname(editor)
    data_dir = os.path.join(editor_dir, "Data")
    support = os.path.join(data_dir, "PlaybackEngines", "LinuxStandaloneSupport")
    variations_dir = os.path.join(support, "Variations")
    variations = sorted(os.listdir(variations_dir)) if os.path.isdir(variations_dir) else []
    home = os.path.expanduser("~")
    path_display = support
    if support.startswith(home + os.sep):
        path_display = "~/" + os.path.relpath(support, home)
    return {
        "present": os.path.isdir(support),
        "path": path_display,
        "variations": variations,
        "mono_nondevelopment_player_variation": "linux64_player_nondevelopment_mono" in variations,
        "development_player_variation": "linux64_player_development_mono" in variations,
        "modules_asset_present": os.path.isfile(os.path.join(support, "modules.asset")),
        "missing_module": None if os.path.isdir(support) else "LinuxStandaloneSupport",
    }


def tree_stats(path):
    count = 0
    total = 0
    for dp, _, fs in os.walk(path):
        for f in fs:
            p = os.path.join(dp, f)
            count += 1
            try:
                total += os.path.getsize(p)
            except OSError:
                pass
    return {"files": count, "bytes": total}


def strip_mono_debug_binaries(build_root, data_dir, profile="final"):
    """Strip debug symbols from the Mono runtime shared libraries in the build.

    Unity's Linux Mono variation ships libmono-native.so with full .debug_*
    sections (2,303,896 bytes -> 780,248 bytes after --strip-unneeded).  The
    original game's Plugins (libRakNet.so, libsteam_api.so) are left untouched
    so the original native plugin bytes/hashes stay verifiable.  Running the
    function again is a no-op once the libraries are stripped.
    """
    report_name = "unity-linux-binary-strip.json" if profile == "final" else "unity-linux-binary-strip-%s.json" % profile
    report_path = os.path.join(REPORTS, report_name)
    strip = shutil.which("strip")
    result = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "passed",
        "tool": strip,
        "scope": "MonoBleedingEdge shared libraries only; original game Plugins untouched",
        "files_checked": [],
        "files_stripped": [],
        "bytes_saved_this_run": 0,
        "changed_this_run": False,
        "errors": [],
        "report": rel(report_path),
    }
    if not strip:
        result["status"] = "failed"
        result["errors"].append("strip tool not found in PATH")
        write_json(report_path, result)
        return result
    mono_dir = os.path.join(data_dir, "MonoBleedingEdge") if data_dir else ""
    if not mono_dir or not os.path.isdir(mono_dir):
        result["status"] = "failed"
        result["errors"].append("MonoBleedingEdge directory missing: " + str(mono_dir))
        write_json(report_path, result)
        return result
    candidates = []
    for dp, _, fs in os.walk(mono_dir):
        for f in sorted(fs):
            if f.endswith(".so"):
                candidates.append(os.path.join(dp, f))
    for path in sorted(candidates):
        relp = rel(path)
        try:
            with open(path, "rb") as f:
                magic = f.read(4)
            if magic != b"\x7fELF":
                continue
            before_bytes = os.path.getsize(path)
            before_sha = sha256_file(path)
            # Strip a temporary copy first and only replace the build file when it saves bytes.
            # libmonobdwgc-2.0.so is already stripped by Unity: strip rewrites it without any size
            # gain, so the build keeps the factory bytes (verified healthy in reports).
            tmp_path = path + ".strip-tmp"
            shutil.copy2(path, tmp_path)
            try:
                proc = subprocess.run([strip, "--strip-unneeded", tmp_path], capture_output=True, text=True)
                tmp_bytes = os.path.getsize(tmp_path)
                saved = before_bytes - tmp_bytes
                if proc.returncode == 0 and saved > 0:
                    os.replace(tmp_path, path)
                    after_bytes = tmp_bytes
                    after_sha = sha256_file(path)
                    changed = True
                    skip_reason = None
                else:
                    after_bytes = before_bytes
                    after_sha = before_sha
                    changed = False
                    skip_reason = "no_size_gain" if proc.returncode == 0 else None
            finally:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            entry = {
                "path": relp,
                "before_bytes": before_bytes,
                "after_bytes": after_bytes,
                "bytes_saved": saved if proc.returncode == 0 else 0,
                "changed": changed,
            }
            if skip_reason:
                entry["skip_reason"] = skip_reason
            result["files_checked"].append({
                "path": relp, "before_bytes": before_bytes, "after_bytes": after_bytes,
                "before_sha256": before_sha, "after_sha256": after_sha,
            })
            if proc.returncode != 0:
                result["errors"].append("strip failed on %s (rc=%d): %s" % (
                    relp, proc.returncode, (proc.stderr or proc.stdout or "").strip()[:200]))
            if entry["changed"]:
                entry["before_sha256"] = before_sha
                entry["after_sha256"] = after_sha
                result["files_stripped"].append(entry)
                result["bytes_saved_this_run"] += entry["bytes_saved"]
                result["changed_this_run"] = True
        except Exception as exc:
            result["errors"].append("%s: %s" % (relp, exc))
    if result["errors"]:
        result["status"] = "failed"
    write_json(report_path, result)
    return result


def profile_source_errors(profile):
    """Return source/profile consistency errors plus probe/wrapper flags."""
    perf_cs = os.path.join(WORK, "Assets", "Scripts", "Assembly-CSharp", "OfflinePerf.cs")
    cam_cs = os.path.join(WORK, "Assets", "Scripts", "Assembly-CSharp", "OfflineCam.cs")
    updater_cs = os.path.join(WORK, "Assets", "Scripts", "Assembly-CSharp", "Updater.cs")
    updater_txt = read_text(updater_cs) if os.path.isfile(updater_cs) else ""
    source_has_probe = os.path.isfile(perf_cs)
    source_has_cam = os.path.isfile(cam_cs)
    source_has_wrappers = "OfflinePerf.Begin()" in updater_txt
    errors = []
    if profile == "measurement":
        if not source_has_probe or not source_has_wrappers:
            errors.append("measurement profile requires OfflinePerf.cs and instrumented Updater.cs; run complete_unity_project.py --measurement first")
        if source_has_cam:
            errors.append("measurement profile requires clean sources without OfflineCam.cs; run complete_unity_project.py --measurement first")
    elif profile == "cam":
        if source_has_probe or "OfflinePerf" in updater_txt:
            errors.append("cam profile requires clean Updater.cs without OfflinePerf; run complete_unity_project.py --cam first")
        if not source_has_cam:
            errors.append("cam profile requires OfflineCam.cs; run complete_unity_project.py --cam first")
    else:
        if source_has_probe or "OfflinePerf" in updater_txt:
            errors.append("final profile requires clean sources without OfflinePerf; run complete_unity_project.py without --measurement first")
        if source_has_cam:
            errors.append("final profile requires clean sources without OfflineCam.cs; run complete_unity_project.py first")
    return errors, source_has_probe, source_has_wrappers


def build_phase(editor, args, validation):
    errors = []
    log_path = BUILD_LOG
    report_path = BUILD_REPORT
    support = linux_support_info(editor)
    profile = getattr(args, "build_profile", "final")
    errors, source_has_probe, source_has_wrappers = profile_source_errors(profile)
    if errors:
        # Validate before touching any existing build, report or Library cache.
        report = {
            "status": "failed", "errors": errors, "linux_support": support,
            "build_profile": profile, "run": None, "verified_output": None,
            "output_path": BUILD_EXE,
        }
        report["run_errors"] = errors
        print("[build] failed: source tree does not match build profile " + profile
              + " (nothing deleted; existing build/report preserved)")
        for e in errors:
            print("  build error: " + e, file=sys.stderr)
        return report
    if not support["present"]:
        errors.append("Linux standalone build support missing: " + str(support["path"]))
        report = {
            "status": "failed", "errors": errors, "linux_support": support,
            "build_profile": profile, "run": None, "verified_output": None,
            "output_path": BUILD_EXE,
        }
        report["run_errors"] = errors
        print("[build] failed: Linux standalone build support is missing: " + str(support["path"])
              + " (nothing deleted; existing build/report preserved)")
        return report
    # Destructive steps start only after the profile/support guards pass.
    if os.path.isfile(report_path):
        os.remove(report_path)
    removed_previous = False
    if os.path.isdir(BUILD_ROOT):
        shutil.rmtree(BUILD_ROOT)
        removed_previous = True
    # Unity 2022.3.60f1 on this host segfaults at GfxDevice init when a second
    # batchmode launch reuses a Library cache created by a previous launch.
    # Every successful run in this workspace started from a fresh Library, so
    # the build run also starts with a clean cache when --fresh is active.
    library_dir = os.path.join(WORK, "Library")
    build_library_existed = os.path.isdir(library_dir)
    build_library_removed = False
    if args.fresh:
        if build_library_existed:
            shutil.rmtree(library_dir)
            build_library_removed = True
        temp_dir = os.path.join(WORK, "Temp")
        if os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir)
    if validation.get("status") != "passed":
        print("[build] warning: validation status is " + str(validation.get("status")) + "; building anyway")
    run = run_unity(editor, "UnityBuildLinux.Build",
                    ["-sorBuildPath", BUILD_EXE, "-sorReport", report_path],
                    log_path, args.timeout_build)
    metrics = parse_editor_log(log_path)
    report = read_json(report_path)
    if run["timed_out"]:
        errors.append("build Unity run timed out")
    if run["exit_code"] != 0:
        errors.append(f"build Unity exit code {run['exit_code']}")
    if not metrics.get("exists"):
        errors.append("build log not created")
    else:
        if metrics["script_errors"] != 0:
            errors.append(f"build log has {metrics['script_errors']} script errors")
        if metrics["import_errors"] != 0:
            errors.append(f"build log has {metrics['import_errors']} import errors")
        if metrics["shader_errors"] != 0:
            errors.append(f"build log has {metrics['shader_errors']} shader errors")
        if not metrics["batchmode_clean_exit"]:
            errors.append("build log lacks clean batchmode exit marker")
    if report is None:
        errors.append("editor build report was not written")
        report = {
            "status": "failed", "build_result": None, "total_errors": None,
            "total_warnings": None, "total_size_bytes": None, "total_time_sec": None,
            "output_path": BUILD_EXE, "scenes": [], "errors": ["editor build report missing"],
        }
    elif report.get("status") != "passed":
        errors.append("editor build report status is " + str(report.get("status")))

    exe_ok = os.path.isfile(BUILD_EXE)
    exe_bytes = os.path.getsize(BUILD_EXE) if exe_ok else 0
    exe_sha = sha256_file(BUILD_EXE) if exe_ok else None
    exe_elf = False
    if exe_ok:
        with open(BUILD_EXE, "rb") as f:
            exe_elf = f.read(4) == b"\x7fELF"
    if BUILD_EXE.endswith(".x86_64"):
        data_dir = BUILD_EXE[:-len(".x86_64")] + "_Data"
    else:
        data_dir = BUILD_EXE + "_Data"
    if not os.path.isdir(data_dir) and os.path.isdir(BUILD_EXE + "_Data"):
        data_dir = BUILD_EXE + "_Data"
    managed_dir = os.path.join(data_dir, "Managed")
    # The decompiled Rewired_Core source drops IL .override metadata on several
    # obfuscated internal virtual methods (for example Keyboard's controller
    # update). That breaks the Unity-input fallback used on this Linux build.
    # Use the original runtime DLLs from the game install in the built player.
    runtime_rewired_dlls = []
    for name in ("Rewired_Core.dll", "Rewired_Linux.dll"):
        src = os.path.join(ROOT, "runtime", "deps", name)
        dst = os.path.join(managed_dir, name)
        if not os.path.isfile(src):
            errors.append("original runtime DLL missing for build: runtime/deps/" + name)
            continue
        shutil.copy2(src, dst)
        runtime_rewired_dlls.append({
            "name": name,
            "source": rel(src),
            "bytes": os.path.getsize(dst),
            "sha256": sha256_file(dst),
        })
    managed_assemblies = {}
    for name in ("Assembly-CSharp.dll", "Assembly-CSharp-firstpass.dll", "Mirror.dll"):
        p = os.path.join(managed_dir, name)
        if os.path.isfile(p):
            managed_assemblies[name] = {"bytes": os.path.getsize(p), "sha256": sha256_file(p)}
    assembly_cs_path = os.path.join(managed_dir, "Assembly-CSharp.dll")
    probe_symbols = []
    cam_symbol = False
    if os.path.isfile(assembly_cs_path):
        asm_bytes = open(assembly_cs_path, "rb").read()
        probe_symbols = [sym for sym in ("OfflinePerf", "OfflinePerfProbe")
                         if sym.encode("ascii") in asm_bytes]
        cam_symbol = b"OfflineCam" in asm_bytes
    probe_expected = profile == "measurement"
    cam_expected = profile == "cam"
    instrumentation = {
        "profile": profile,
        "probe_expected": probe_expected,
        "probe_symbols_found": probe_symbols,
        "probe_present": bool(probe_symbols),
        "cam_expected": cam_expected,
        "cam_symbol_found": cam_symbol,
        "source_has_probe_file": source_has_probe,
        "source_has_wrappers": source_has_wrappers,
        "source_has_cam_file": os.path.isfile(os.path.join(WORK, "Assets", "Scripts", "Assembly-CSharp", "OfflineCam.cs")),
    }
    if bool(probe_symbols) != probe_expected:
        errors.append("build instrumentation mismatch for profile %s: probe symbols=%r expected=%s" % (
            profile, probe_symbols, probe_expected))
    if cam_symbol != cam_expected:
        errors.append("build instrumentation mismatch for profile %s: OfflineCam symbol=%s expected=%s" % (
            profile, cam_symbol, cam_expected))
    game_names = sup.game_assembly_names()
    source_names = ["Assembly-CSharp", "Assembly-CSharp-firstpass"] + game_names
    source_compiled_assemblies = {}
    missing_source_assemblies = []
    for asm in source_names:
        p = os.path.join(managed_dir, asm + ".dll")
        if os.path.isfile(p):
            source_compiled_assemblies[asm + ".dll"] = {
                "bytes": os.path.getsize(p), "sha256": sha256_file(p)}
        else:
            missing_source_assemblies.append(asm + ".dll")
    if missing_source_assemblies:
        errors.append("built Data/Managed is missing source-compiled assemblies: "
                      + ", ".join(missing_source_assemblies))
    original_managed_dir = os.path.join(sup.GAME, "StreetsOfRogueLinux_Data", "Managed")
    original_managed_names = {n for n in os.listdir(original_managed_dir) if n.endswith(".dll")}
    built_managed_names = {n for n in os.listdir(managed_dir) if n.endswith(".dll")}
    extra_managed = sorted(built_managed_names - original_managed_names)
    missing_managed = sorted(original_managed_names - built_managed_names)
    non_source_mismatches = []
    for name in sorted(built_managed_names & original_managed_names):
        if name in source_compiled_assemblies:
            continue
        if sha256_file(os.path.join(managed_dir, name)) != sha256_file(os.path.join(original_managed_dir, name)):
            non_source_mismatches.append(name)
    if extra_managed:
        errors.append("built Data/Managed has extra non-original DLLs: " + ", ".join(extra_managed))
    if missing_managed:
        errors.append("built Data/Managed is missing original DLLs: " + ", ".join(missing_managed))
    if non_source_mismatches:
        errors.append("built non-source Managed DLLs differ from original game: "
                      + ", ".join(non_source_mismatches))
    plugins_project_dir = os.path.join(WORK, "Assets", "Plugins")
    game_set = set(game_names)
    project_plugin_dlls = sorted(n for n in os.listdir(plugins_project_dir) if n.endswith(".dll"))
    game_dlls_in_project = sorted(n for n in project_plugin_dlls if n[:-4] in game_set)
    if game_dlls_in_project:
        errors.append("game DLLs remain in Assets/Plugins before source-only build: "
                      + ", ".join(game_dlls_in_project))
    if "System.Runtime.CompilerServices.Unsafe.dll" in project_plugin_dlls:
        errors.append("AssetRipper dummy DLL remains in Assets/Plugins: System.Runtime.CompilerServices.Unsafe.dll")
    deployed_native = []
    plugins_build_dir = os.path.join(data_dir, "Plugins")
    removed_eos_in_build = []
    removed_eos_in_project = []
    for scan_root, bucket in ((plugins_build_dir, removed_eos_in_build), (plugins_project_dir, removed_eos_in_project)):
        if os.path.isdir(scan_root):
            for dp, _, fs in os.walk(scan_root):
                for name in fs:
                    if name in REMOVED_UNUSED_NATIVE_PLUGINS:
                        bucket.append(rel(os.path.join(dp, name)))
    if removed_eos_in_build:
        errors.append("removed unused EOS native plugin present in built Data/Plugins: "
                      + ", ".join(sorted(removed_eos_in_build)))
    if removed_eos_in_project:
        errors.append("removed unused EOS native plugin present in Assets/Plugins before build: "
                      + ", ".join(sorted(removed_eos_in_project)))
    for spec in sup.NATIVE_SPECS:
        if spec["name"] in REMOVED_UNUSED_NATIVE_PLUGINS:
            continue
        matches = []
        if os.path.isdir(plugins_build_dir):
            for dp, _, fs in os.walk(plugins_build_dir):
                if spec["name"] in fs:
                    matches.append(os.path.join(dp, spec["name"]))
        p = matches[0] if matches else None
        ok = (p is not None and os.path.getsize(p) == spec["bytes"]
              and sha256_file(p) == spec["sha256"])
        if not ok:
            errors.append("built Data/Plugins native plugin missing/mismatch: " + spec["name"])
        deployed_native.append({
            "name": spec["name"],
            "arch": spec["arch"],
            "path": rel(p) if p else None,
            "bytes": os.path.getsize(p) if p else 0,
            "sha256": sha256_file(p) if p else None,
            "expected_bytes": spec["bytes"],
            "expected_sha256": spec["sha256"],
            "present": p is not None,
            "matches_expected": ok,
        })
    char_pack = os.path.join(BUILD_ROOT, "Character Pack", "CharacterPack.dat")
    char_ok = os.path.isfile(char_pack)
    char_bytes = os.path.getsize(char_pack) if char_ok else 0
    char_sha = sha256_file(char_pack) if char_ok else None
    streaming_char_pack = os.path.join(data_dir, "StreamingAssets", "Character Pack", "CharacterPack.dat")
    streaming_char_ok = os.path.isfile(streaming_char_pack)
    streaming_char_bytes = os.path.getsize(streaming_char_pack) if streaming_char_ok else 0
    streaming_char_sha = sha256_file(streaming_char_pack) if streaming_char_ok else None
    offline_ai_txt = os.path.join(data_dir, "StreamingAssets", "OfflineAI", "repliques.txt")
    offline_ai_txt_src = os.path.join(WORK, "Assets", "StreamingAssets", "OfflineAI", "repliques.txt")
    offline_ai_txt_ok = os.path.isfile(offline_ai_txt)
    offline_ai_txt_bytes = os.path.getsize(offline_ai_txt) if offline_ai_txt_ok else 0
    offline_ai_txt_sha = sha256_file(offline_ai_txt) if offline_ai_txt_ok else None
    offline_ai_txt_src_sha = sha256_file(offline_ai_txt_src) if os.path.isfile(offline_ai_txt_src) else None
    offline_ai_txt_matches = offline_ai_txt_ok and offline_ai_txt_src_sha is not None and offline_ai_txt_sha == offline_ai_txt_src_sha
    data_exists = os.path.isdir(data_dir)
    if not exe_ok:
        errors.append("built executable missing: " + rel(BUILD_EXE))
    if exe_ok and not exe_elf:
        errors.append("built executable is not an ELF binary")
    if not data_exists:
        errors.append("built Data directory missing: " + rel(data_dir))
    if not managed_assemblies.get("Assembly-CSharp.dll"):
        errors.append("built Data/Managed/Assembly-CSharp.dll missing")
    if not char_ok:
        errors.append("CharacterPack.dat post-build copy missing from build output")
    elif char_bytes != EXPECTED_CHARACTER_PACK["bytes"] or char_sha != EXPECTED_CHARACTER_PACK["sha256"]:
        errors.append("CharacterPack.dat post-build copy bytes/hash mismatch")
    if not streaming_char_ok:
        errors.append("CharacterPack.dat StreamingAssets copy missing from build output")
    elif streaming_char_bytes != EXPECTED_CHARACTER_PACK["bytes"] or streaming_char_sha != EXPECTED_CHARACTER_PACK["sha256"]:
        errors.append("CharacterPack.dat StreamingAssets copy bytes/hash mismatch")
    if not offline_ai_txt_ok:
        errors.append("StreamingAssets/OfflineAI/repliques.txt missing from build output")
    elif not offline_ai_txt_matches:
        errors.append("StreamingAssets/OfflineAI/repliques.txt bytes/hash mismatch with working copy")
    integrated_project, integrated_project_errors = check_integrated_workshop_streaming(
        os.path.join(WORK, "Assets", "StreamingAssets"))
    integrated_build, integrated_build_errors = check_integrated_workshop_streaming(
        os.path.join(data_dir, "StreamingAssets"))
    errors.extend(integrated_project_errors)
    errors.extend(integrated_build_errors)
    binary_strip = strip_mono_debug_binaries(BUILD_ROOT, data_dir, profile)
    errors.extend("binary strip: " + e for e in binary_strip.get("errors", []))
    output_stats = tree_stats(BUILD_ROOT) if os.path.isdir(BUILD_ROOT) else {"files": 0, "bytes": 0}
    if report.get("output_path") and os.path.abspath(report.get("output_path")) != os.path.abspath(BUILD_EXE):
        errors.append("build report output_path mismatch")
    total_build_errors = report.get("total_errors") or 0
    legacy_build_errors = metrics.get("legacy_edit_mode_error_count", 0) if metrics.get("exists") else 0
    unexplained_build_errors = total_build_errors - legacy_build_errors
    if unexplained_build_errors > 0:
        errors.append(f"build report total_errors={total_build_errors} with only "
                      f"{legacy_build_errors} explained legacy edit-mode script errors")
    if report.get("build_result") != "Succeeded":
        errors.append("build report result is " + str(report.get("build_result")))
    if report.get("standalone_scripting_backend") != 0:
        errors.append("build Standalone scripting backend is %r, expected 0 (Mono2x)" %
                      (report.get("standalone_scripting_backend"),))
    if report.get("standalone_api_compatibility_level") != 6:
        errors.append("build Standalone API compatibility is %r, expected 6 (NET_Standard/.NET Standard 2.1)" %
                      (report.get("standalone_api_compatibility_level"),))
    verified = {
        "executable_path": rel(BUILD_EXE),
        "executable_exists": exe_ok,
        "executable_bytes": exe_bytes,
        "executable_sha256": exe_sha,
        "executable_is_elf": exe_elf,
        "data_directory": rel(data_dir),
        "data_directory_exists": data_exists,
        "managed_assemblies": managed_assemblies,
        "managed_assemblies_total": len(built_managed_names),
        "original_managed_assemblies_total": len(original_managed_names),
        "extra_managed_assemblies": extra_managed,
        "missing_managed_assemblies": missing_managed,
        "non_source_managed_mismatches": non_source_mismatches,
        "non_source_managed_match_original": not non_source_mismatches,
        "source_compiled_assemblies": source_compiled_assemblies,
        "source_compiled_assemblies_count": len(source_compiled_assemblies),
        "source_compiled_assemblies_expected": len(source_names),
        "runtime_rewired_dlls": runtime_rewired_dlls,
        "source_only_project": {
            "project_plugin_dlls_total": len(project_plugin_dlls),
            "game_dlls_in_project": game_dlls_in_project,
            "game_source_root": sup.GAME_SOURCE_ROOT,
        },
        "native_plugins_deployed": deployed_native,
        "native_plugins_deployed_count": sum(1 for x in deployed_native if x["matches_expected"]),
        "removed_unused_native_plugins_in_build": sorted(removed_eos_in_build),
        "removed_unused_native_plugins_in_project": sorted(removed_eos_in_project),
        "character_pack_path": rel(char_pack),
        "character_pack_exists": char_ok,
        "character_pack_bytes": char_bytes,
        "character_pack_sha256": char_sha,
        "character_pack_matches_expected": (char_bytes == EXPECTED_CHARACTER_PACK["bytes"]
                                            and char_sha == EXPECTED_CHARACTER_PACK["sha256"]),
        "streaming_assets_character_pack_path": rel(streaming_char_pack),
        "streaming_assets_character_pack_exists": streaming_char_ok,
        "streaming_assets_character_pack_bytes": streaming_char_bytes,
        "streaming_assets_character_pack_sha256": streaming_char_sha,
        "streaming_assets_offline_ai_text_path": rel(offline_ai_txt),
        "streaming_assets_offline_ai_text_exists": offline_ai_txt_ok,
        "streaming_assets_offline_ai_text_bytes": offline_ai_txt_bytes,
        "streaming_assets_offline_ai_text_sha256": offline_ai_txt_sha,
        "streaming_assets_offline_ai_text_matches_working_copy": offline_ai_txt_matches,
        "integrated_workshop_content": {
            "manifest": rel(INTEGRATED_WORKSHOP_MANIFEST),
            "project_streaming_assets": integrated_project,
            "build_streaming_assets": integrated_build,
            "matches_manifest": not integrated_project_errors and not integrated_build_errors,
        },
        "build_tree": output_stats,
        "binary_strip": binary_strip,
    }
    report["error_classification"] = {
        "build_report_total_errors": total_build_errors,
        "legacy_edit_mode_script_errors_in_log": legacy_build_errors,
        "legacy_edit_mode_destroy_errors": metrics.get("legacy_edit_mode_destroy_errors"),
        "legacy_edit_mode_dontdestroy_errors": metrics.get("legacy_edit_mode_dontdestroy_errors"),
        "unexplained_build_errors": max(0, unexplained_build_errors),
        "note": ("BuildReport totalErrors counts the legacy edit-mode script side effects "
                 "also seen in validation: BWF manager OnEnable calls DontDestroyOnLoad and "
                 "tk2dSprite.OnDestroy calls Destroy while scenes are built in edit mode. "
                 "BuildResult is Succeeded and the build log has 0 script, import and shader errors."),
    }
    report["linux_support"] = support
    report["build_profile"] = profile
    report["instrumentation"] = instrumentation
    report["run"] = {
        "editor": os.path.relpath(editor, os.path.expanduser("~")).replace(os.sep, "/"),
        "unity_version": EDITOR_VERSION,
        "changeset": EDITOR_CHANGESET,
        "project_path": rel(WORK),
        "previous_output_removed": removed_previous,
        "fresh_import": bool(args.fresh),
        "library_existed_before": build_library_existed,
        "library_removed_before_build": build_library_removed,
        "exit_code": run["exit_code"],
        "elapsed_sec": run["elapsed_sec"],
        "timed_out": run["timed_out"],
        "xdg_config_isolated": run.get("xdg_config_isolated"),
        "xdg_config_cleanup_ok": run.get("xdg_config_cleanup_ok"),
        "log": rel(log_path),
        "log_metrics": metrics,
    }
    report["verified_output"] = verified
    report["run_errors"] = errors
    report["status"] = "passed" if (not errors and report.get("status") == "passed") else "failed"
    write_json(report_path, report)
    print(f"[build] status={report['status']} exit={run['exit_code']} elapsed={run['elapsed_sec']}s "
          f"result={report.get('build_result')} "
          f"standalone_backend={report.get('standalone_scripting_backend')} "
          f"standalone_api={report.get('standalone_api_compatibility_level')} "
          f"errors={report.get('total_errors')} "
          f"warnings={report.get('total_warnings')} size={report.get('total_size_bytes')} "
          f"exe={exe_bytes}B shader_errors={metrics.get('shader_errors')}")
    if errors:
        for e in errors:
            print("  build error: " + e, file=sys.stderr)
    return report


def log_error_analysis(txt):
    lines = txt.splitlines()
    crash = []
    exception_blocks = EXCEPTION_LINE.findall(txt)
    galaxy_exceptions = sum(1 for etype, msg in exception_blocks
                            if etype == "DllNotFoundException" and msg.startswith("GalaxyCSharpGlue"))
    other_exceptions = [f"{etype}: {msg}" for etype, msg in exception_blocks
                        if not (etype == "DllNotFoundException" and msg.startswith("GalaxyCSharpGlue"))]
    error_lines = []
    benign = []
    unexpected = []
    for ln in lines:
        s = ln.strip()
        if any(p in ln for p in CRASH_PATTERNS):
            crash.append(s)
        is_error = (re.match(r"^(ERROR|Error|error):", s) is not None
                    or "failed" in ln.lower()
                    or "exception" in ln.lower()
                    or ("missing" in ln.lower() and "script" in ln.lower()))
        if not is_error and any(p in ln for p in ("Steamworks.NET", "SteamAPI_Init() failed")):
            is_error = "SteamAPI_Init() failed" in ln
        if is_error:
            error_lines.append(s)
            if any(p in ln for p in BENIGN_PLAYER_PATTERNS):
                benign.append(s)
            else:
                unexpected.append(s)
    fallback_failures = [ln.strip() for ln in lines if "Fallback handler could not load library" in ln]
    forbidden_refs = [ln.strip() for ln in lines
                      if "GalaxyCSharpGlue" in ln or "LightFX" in ln
                      or ln.strip() == "Using Galaxy"]
    return {
        "galaxy_dllnotfound_exception_count": galaxy_exceptions,
        "other_exception_count": len(other_exceptions),
        "other_exception_lines": other_exceptions[:40],
        "fallback_library_failure_count": len(fallback_failures),
        "fallback_library_failure_lines": fallback_failures[:20],
        "forbidden_galaxy_lightfx_count": len(forbidden_refs),
        "forbidden_galaxy_lightfx_lines": forbidden_refs[:20],
        "crash_marker_lines": crash[:30],
        "crash_marker_count": len(crash),
        "error_lines_count": len(error_lines),
        "error_lines": error_lines[:60],
        "benign_error_lines": benign[:40],
        "benign_error_line_count": len(benign),
        "unexpected_error_lines": unexpected[:40],
        "unexpected_error_line_count": len(unexpected),
    }


def launch_phase(editor, args):
    errors = []
    report_path = LAUNCH_REPORT
    log_path = LAUNCH_LOG
    if os.path.isfile(log_path):
        os.remove(log_path)
    if not os.path.isfile(BUILD_EXE):
        errors.append("built player executable missing: " + rel(BUILD_EXE))
        report = {
            "status": "failed", "errors": errors, "run_errors": errors,
            "log": rel(log_path), "log_exists": False,
        }
        write_json(report_path, report)
        print("[launch] failed: built executable missing")
        return report

    temp_home = tempfile.mkdtemp(prefix="sor-unity-player-")
    env = os.environ.copy()
    # Keep DISPLAY/WAYLAND_DISPLAY: the Linux player can crash during backend
    # selection when started with -batchmode -nographics without any display
    # (UUM-156559). Batchmode+nographics still opens no window. Only the
    # HOME/XDG user-data paths are redirected so live saves and prefs are
    # never touched.
    for key in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"):
        env.pop(key, None)
    env["HOME"] = temp_home
    env["XDG_CONFIG_HOME"] = os.path.join(temp_home, ".config")
    env["XDG_DATA_HOME"] = os.path.join(temp_home, ".local", "share")
    env["XDG_CACHE_HOME"] = os.path.join(temp_home, ".cache")
    env["XDG_STATE_HOME"] = os.path.join(temp_home, ".local", "state")
    cmd = [BUILD_EXE, "-batchmode", "-nographics", "-logFile", log_path]
    t0 = time.time()
    stop_reason = None
    timed_out = False
    proc = None
    isolated_home_artifacts = []
    installed_workshop = None
    installed_workshop_errors = []
    markers_seen_at = None
    try:
        proc = subprocess.Popen(cmd, cwd=BUILD_ROOT, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        deadline = t0 + args.timeout_launch
        markers_ready = False
        first_ready_at = None
        while time.time() < deadline:
            txt = read_text(log_path) if os.path.isfile(log_path) else ""
            scene_loaded = "------- LOADED SCENE -------" in txt
            settings_line = "LOADSETTINGS2:" in txt or "LOADTECHSETTINGS2:" in txt
            boot_markers = ("Instantiate GameResources" in txt and
                            ("Instantiate AudioHandler" in txt or "Instantiate ChunkLoad" in txt))
            focus = "Window Gain Focus" in txt
            ready = scene_loaded and settings_line and boot_markers
            if ready:
                if first_ready_at is None:
                    first_ready_at = time.time()
                    markers_seen_at = round(first_ready_at - t0, 2)
                if focus or (time.time() - first_ready_at) >= 2.0:
                    if (time.time() - first_ready_at) >= args.launch_settle:
                        markers_ready = True
                        break
            if proc.poll() is not None:
                stop_reason = "exited_before_runner_terminate"
                break
            time.sleep(0.25)
        if proc.poll() is None and stop_reason is None:
            if markers_ready:
                stop_reason = "boot_markers_seen_and_settled"
            else:
                stop_reason = "timeout_waiting_for_boot_markers"
                timed_out = True
        terminated_by_runner = False
        if proc.poll() is None:
            terminated_by_runner = True
            kill_group(proc, signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                kill_group(proc, signal.SIGKILL)
                proc.wait()
        rc = proc.poll()
        elapsed = round(time.time() - t0, 2)
    finally:
        if proc is not None:
            kill_group(proc, signal.SIGTERM)
        # Capture isolated HOME artifacts before removing the temporary tree.
        if os.path.isdir(temp_home):
            installed_workshop, installed_workshop_errors = check_installed_integrated_workshop(temp_home)
            for dp, _, fs in os.walk(temp_home):
                for f in sorted(fs):
                    p = os.path.join(dp, f)
                    try:
                        isolated_home_artifacts.append({
                            "path": os.path.relpath(p, temp_home).replace(os.sep, "/"),
                            "bytes": os.path.getsize(p),
                        })
                    except OSError:
                        pass
            shutil.rmtree(temp_home, ignore_errors=True)

    log_exists = os.path.isfile(log_path)
    txt = read_text(log_path) if log_exists else ""
    analysis = log_error_analysis(txt) if log_exists else log_error_analysis("")
    integrated_ready_matches = INTEGRATED_WORKSHOP_READY_RE.findall(txt)
    integrated_ready_counts = None
    if integrated_ready_matches:
        integrated_ready_counts = {
            "chunk_packs_copied": int(integrated_ready_matches[-1][0]),
            "characters_copied": int(integrated_ready_matches[-1][1]),
        }
    integrated_ready_line = [ln.strip() for ln in txt.splitlines() if "IntegratedWorkshopContent" in ln][:4]
    boot = {
        "thread_log_initialized": "ThreadLog initialized" in txt,
        "scene_loaded_marker": "------- LOADED SCENE -------" in txt,
        "scene_loaded_marker_count": txt.count("------- LOADED SCENE -------"),
        "version_line_v99i": bool(re.search(r"^v99i$", txt, re.M)),
        "game_resources_instantiated": "Instantiate GameResources" in txt,
        "chunkload_instantiated": "Instantiate ChunkLoad" in txt,
        "audio_handler_instantiated": "Instantiate AudioHandler" in txt,
        "load_tech_settings_line": [ln.strip() for ln in txt.splitlines() if "LOADTECHSETTINGS2:" in ln][:3],
        "load_settings_line": [ln.strip() for ln in txt.splitlines() if "LOADSETTINGS2:" in ln][:3],
        "steam_init_blocked": "SteamAPI_Init() failed" in txt,
        "using_galaxy_line": [ln.strip() for ln in txt.splitlines() if ln.strip() == "Using Galaxy"][:2],
        "using_steam_line": [ln.strip() for ln in txt.splitlines() if ln.strip() == "Using Steam"][:2],
        "offline_steam_disabled_lines": [ln.strip() for ln in txt.splitlines() if "[Offline] Steam backend disabled" in ln][:2],
        "offline_save_lines": [ln.strip() for ln in txt.splitlines() if "[OfflineSave]" in ln][:30],
        "offline_legacy_source_line": [ln.strip() for ln in txt.splitlines() if "Steam save folder (read-only" in ln][:2],
        "offline_p2p_lines": [ln.strip() for ln in txt.splitlines() if "[P2P]" in ln][:10],
        "character_pack_dlc_lines": [ln.strip() for ln in txt.splitlines() if "Character Pack DLC" in ln][:4],
        "integrated_workshop_content_lines": integrated_ready_line,
        "native_plugins_preloaded": [
            ln.strip().split("'")[1] for ln in txt.splitlines()
            if ln.strip().startswith("Preloaded '") and ln.count("'") >= 2
        ],
        "window_gain_focus": "Window Gain Focus" in txt,
        "main_menu_evidence": (
            "GameController.Awake boot markers in first build scene MainGame "
            "(Assets/Scenes/MainGame.unity) and LOADSETTINGS2/LOADTECHSETTINGS2 line; process stayed alive until runner terminate"
        ),
    }
    if not log_exists:
        errors.append("player log was not created")
    if not boot["scene_loaded_marker"]:
        errors.append("player log lacks '------- LOADED SCENE -------' marker")
    if not boot["game_resources_instantiated"]:
        errors.append("player log lacks 'Instantiate GameResources' marker")
    if not boot["load_settings_line"] and not boot["load_tech_settings_line"]:
        errors.append("player log lacks LOADSETTINGS2/LOADTECHSETTINGS2 marker")
    if not boot["offline_steam_disabled_lines"]:
        errors.append("player log lacks offline Steam-disabled marker")
    if not any("[OfflineSave] New save root: " in ln for ln in boot["offline_save_lines"]):
        errors.append("player log lacks OfflineSave new save root marker")
    if "SteamAPI_Init() failed" in txt:
        errors.append("player log shows a SteamAPI_Init call (Steam must not be called by default)")
    if analysis["other_exception_count"] != 0:
        errors.append(f"player log has {analysis['other_exception_count']} exceptions")
    if analysis["fallback_library_failure_count"] != 0:
        errors.append(f"player log has {analysis['fallback_library_failure_count']} missing-library fallback failures")
    if analysis["forbidden_galaxy_lightfx_count"] != 0:
        errors.append(f"player log references Galaxy/LightFX {analysis['forbidden_galaxy_lightfx_count']} times")
    if analysis["crash_marker_count"] != 0:
        errors.append(f"player log has {analysis['crash_marker_count']} crash markers")
    if stop_reason != "boot_markers_seen_and_settled":
        errors.append("player did not stay alive through boot markers: " + str(stop_reason))
    if timed_out:
        errors.append("player launch timed out waiting for boot markers")
    integrated_errors = []
    if installed_workshop is None:
        integrated_errors.append("IntegratedWorkshopContent install was not checked in isolated HOME")
        installed_workshop = {
            "isolated_home_data_root": ".local/share/StreetsOfRogue-Rebuild",
            "expected_entries": 0,
            "verified_entries": 0,
            "files": [],
            "errors": ["temporary isolated HOME was not available"],
        }
    else:
        integrated_errors.extend(installed_workshop_errors)
    if not integrated_ready_matches:
        integrated_errors.append("player log lacks IntegratedWorkshopContent ready line")
    elif (integrated_ready_counts["chunk_packs_copied"] != installed_workshop.get("expected_chunk_packs")
          or integrated_ready_counts["characters_copied"] != installed_workshop.get("expected_characters")):
        integrated_errors.append("IntegratedWorkshopContent ready line counts mismatch: %r" % (integrated_ready_counts,))
    errors.extend(integrated_errors)

    baseline_rel = "logs/original-player-vanilla-baseline.log"
    baseline_path = os.path.join(ROOT, *baseline_rel.split("/"))
    baseline_info = None
    if os.path.isfile(baseline_path):
        btxt = read_text(baseline_path)
        baseline_info = {
            "log": baseline_rel,
            "log_sha256": sha256_file(baseline_path),
            "log_bytes": os.path.getsize(baseline_path),
            "galaxy_dllnotfound_exception_count": sum(
                1 for t, m in EXCEPTION_LINE.findall(btxt)
                if t == "DllNotFoundException" and m.startswith("GalaxyCSharpGlue")),
            "scene_loaded_marker": "------- LOADED SCENE -------" in btxt,
            "using_galaxy": "Using Galaxy" in btxt,
            "character_pack_dlc": [ln.strip() for ln in btxt.splitlines() if "Character Pack DLC" in ln][:2],
            "note": "Vanilla launch of the existing original-game copy under runtime/bepinex-validation/game with the same isolated-HOME method; not the original game directory.",
        }
    report = {
        "status": "passed" if not errors else "failed",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "build_profile": getattr(args, "build_profile", "final"),
        "executable": rel(BUILD_EXE),
        "executable_sha256": sha256_file(BUILD_EXE),
        "argv": cmd,
        "cwd": rel(BUILD_ROOT),
        "isolation": {
            "home_mode": "temporary directory, removed after run",
            "xdg_vars": ["XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME"],
            "display_env_present": {"DISPLAY": bool(env.get("DISPLAY")), "WAYLAND_DISPLAY": bool(env.get("WAYLAND_DISPLAY"))},
            "display_env_note": "kept for Unity backend selection; -batchmode -nographics opens no window",
            "live_save_dir_touched": False,
            "temp_home_files": isolated_home_artifacts[:200],
            "temp_home_file_count": len(isolated_home_artifacts),
        },
        "run": {
            "elapsed_sec": elapsed,
            "exit_code": rc,
            "terminated_by_runner": terminated_by_runner,
            "stop_reason": stop_reason,
            "markers_seen_at_sec": markers_seen_at,
            "timed_out": timed_out,
            "timeout_sec": args.timeout_launch,
            "settle_sec": args.launch_settle,
        },
        "log": rel(log_path),
        "log_exists": log_exists,
        "log_bytes": os.path.getsize(log_path) if log_exists else 0,
        "log_sha256": sha256_file(log_path) if log_exists else None,
        "log_line_count": len(txt.splitlines()) if log_exists else 0,
        "boot_markers": boot,
        "integrated_workshop_content": {
            "log_lines": integrated_ready_line,
            "log_ready_counts": integrated_ready_counts,
            "installed_in_isolated_home": installed_workshop,
            "errors": integrated_errors,
        },
        "error_analysis": analysis,
        "known_pre_existing_exception": {
            "type": "DllNotFoundException",
            "message": "GalaxyCSharpGlue assembly:<unknown assembly> type:<unknown type> member:(null)",
            "count": analysis["galaxy_dllnotfound_exception_count"],
            "fatal": False,
            "reason": ("Shipped GameController scene data sets usingGalaxy=1 while the Linux build ships "
                       "no GalaxyCSharpGlue native library (GOG does not provide its SDK for Linux), so the "
                       "original-game copy baseline logs pre-existing DllNotFoundException spam. The rebuilt "
                       "source disables Galaxy on LinuxPlayer in GameController and skips Dell Windows-only "
                       "LightFX in AlienFX on LinuxPlayer, so this launch spawns no GalaxyManager, never "
                       "attempts those missing native libraries, logs 0 exceptions and 0 fallback-library "
                       "failures, and still reaches the MainGame boot/main menu markers."),
            "original_game_copy_baseline": baseline_info,
        },
        "errors": errors,
    }
    write_json(report_path, report)
    print(f"[launch] status={report['status']} stop={stop_reason} elapsed={elapsed}s "
          f"markers_at={markers_seen_at}s entry={log_exists} "
          f"other_exceptions={analysis['other_exception_count']} "
          f"galaxy_exceptions={analysis['galaxy_dllnotfound_exception_count']} "
          f"crash_markers={analysis['crash_marker_count']} "
          f"unexpected_errors={analysis['unexpected_error_line_count']}")
    if errors:
        for e in errors:
            print("  launch error: " + e, file=sys.stderr)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--editor", help="Unity Editor executable")
    ap.add_argument("--fresh", dest="fresh", action="store_true", default=True,
                    help="remove the Library cache before validation (default)")
    ap.add_argument("--no-fresh", dest="fresh", action="store_false",
                    help="keep the existing Library cache before validation")
    ap.add_argument("--skip-validation", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-launch", action="store_true")
    ap.add_argument("--timeout-validate", type=int, default=1800)
    ap.add_argument("--timeout-build", type=int, default=1800)
    ap.add_argument("--timeout-launch", type=int, default=60)
    ap.add_argument("--launch-settle", type=float, default=4.0)
    ap.add_argument("--validation-report", default=VALIDATION_REPORT,
                    help="validation JSON report path (allows cached-only evidence)")
    ap.add_argument("--validation-log", default=VALIDATION_LOG,
                    help="validation Editor log path (allows cached-only evidence)")
    ap.add_argument("--build-profile", choices=("final", "measurement", "cam"), default="final",
                    help="final builds clean into linux-build; measurement builds OfflinePerf+wrappers into linux-build-measure; cam builds the OfflineCam spectator into linux-build-cam")
    args = ap.parse_args()
    configure_build_profile(args.build_profile)

    if not os.path.isdir(WORK):
        print("ERROR: working copy missing: " + WORK, file=sys.stderr)
        return 2
    try:
        editor = find_editor(args.editor)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        return 2
    print("editor=" + editor)
    print("build_profile=" + args.build_profile + " output=" + rel(BUILD_EXE))
    if not args.skip_build:
        pre_errors, _, _ = profile_source_errors(args.build_profile)
        if pre_errors:
            print("[build] failed: source tree does not match build profile "
                  + args.build_profile + " (nothing deleted; existing build/report preserved)")
            for e in pre_errors:
                print("  build error: " + e, file=sys.stderr)
            print("overall_status=failed")
            return 1
    validation = read_json(VALIDATION_REPORT, {})
    build = read_json(BUILD_REPORT, {})
    launch = read_json(LAUNCH_REPORT, {})
    if not args.skip_validation:
        validation = validation_phase(editor, args)
    if not args.skip_build:
        build = build_phase(editor, args, validation)
    if not args.skip_launch:
        if build.get("status") != "passed":
            print("[launch] skipped: build failed" if not args.skip_build else "[launch] skipped: build report is not passed")
        elif os.path.isfile(BUILD_EXE):
            launch = launch_phase(editor, args)
        else:
            print("[launch] skipped: built executable missing")
            launch = {"status": "failed", "errors": ["built executable missing"]}
            write_json(LAUNCH_REPORT, launch)
    ok = (validation.get("status") == "passed" if not args.skip_validation else True) and \
         (build.get("status") == "passed" if not args.skip_build else True) and \
         (launch.get("status") == "passed" if not args.skip_launch else True)
    print("overall_status=" + ("passed" if ok else "failed"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
