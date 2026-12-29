#!/usr/bin/env python3
"""Stage the Unity project copy offline and run a batchmode Editor compile.

It never writes to the original game install, the live save directory, or the
original AssetRipper export. It:
  1. calls scripts/stage_unity_project.py, which recreates
     runtime/unity-project/ExportedProject from the untouched export, converts the 24 game DLLs to source
     assemblies under Assets/GameAssemblies, stages validated ILSpy source (with
     C# 10 file-scoped namespaces converted to C# 9 blocks), native Linux .so
     plugins with deterministic metas, the Character Pack marker and Editor
     post-build helper, and repairs WAV headers and the default cursor import
     meta; writes reports/unity-staging.json,
  2. compiles/imports the project with Unity Editor 2022.3.60f1 in batchmode,
  3. re-measures the staged working copy after the compile and writes
     logs/unity-last-compile.log and reports/unity-first-compile.json.
"""
import argparse
import collections
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_unity_project as sup
import unity_editor_launcher as uel

ROOT = sup.ROOT
ORIG_EXPORT = sup.ORIG_EXPORT
WORK_PROJECT = sup.WORK_PROJECT
DEFAULT_LOG = os.path.join(ROOT, "logs", "unity-last-compile.log")
DEFAULT_REPORT = os.path.join(ROOT, "reports", "unity-first-compile.json")
DEFAULT_STAGING_REPORT = sup.DEFAULT_REPORT
EDITOR_VERSION = "2022.3.60f1"
EDITOR_CHANGESET = "5f63fdee6d95"
GAME_ASSEMBLIES = sup.game_assembly_names()
COMPILED_ASSEMBLIES = {
    "Assembly-CSharp.dll": 100000,
    "Assembly-CSharp-firstpass.dll": 100000,
    "Assembly-CSharp-Editor.dll": 1000,
    **{asm + ".dll": 1000 for asm in GAME_ASSEMBLIES},
}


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


def compile_project(editor, log_path, timeout):
    # Match scripts/unity_validate_and_build.py: display batchmode (no
    # -nographics, UUM-142569) with isolated XDG_CONFIG_HOME.
    return uel.run_editor(editor, WORK_PROJECT, log_path, timeout,
                          method=None, extra_args=None, nographics=False)


def parse_log(log_path):
    if not os.path.isfile(log_path):
        return {"exists": False, "metrics": {}, "errors": ["compile log not created"]}
    txt = sup.read_text(log_path)
    warnings = collections.Counter(re.findall(r"warning (CS\d+)", txt))
    metrics = {
        "log_bytes": os.path.getsize(log_path),
        "log_sha256": sup.sha256_file(log_path),
        "import_starts": len(re.findall(r"^Start importing", txt, re.M)),
        "script_errors": len(re.findall(r"error CS\d+", txt)),
        "import_errors": len(re.findall(r"^Errors during import", txt, re.M)),
        "warnings": sum(warnings.values()),
        "warning_codes": dict(sorted(warnings.items())),
        "tundra_build_success": "Tundra build success" in txt,
        "batchmode_clean_exit": ("Batchmode quit successfully invoked" in txt
                                 and "Exiting batchmode successfully now!" in txt),
        "entitlement_resolved": "Successfully resolved entitlement details" in txt,
        "personal_entitlement": ("Serial number assigned to:" in txt and "UnityPers" in txt
                                 and "Pro License: NO" in txt),
        "compiler_errors_present": "Scripts have compiler errors" in txt,
    }
    return {"exists": True, "metrics": metrics, "errors": []}


def summarize_staging(staging_report):
    src = staging_report.get("validated_source", {})
    assemblies = src.get("assemblies", {})
    gs = staging_report.get("game_source_assemblies", {})
    refs = staging_report.get("monoscript_references", {})
    native = staging_report.get("native_plugins", {})
    char = staging_report.get("character_pack", {})
    wav = staging_report.get("wav_headers", {})
    cursor = staging_report.get("cursor_meta", {})
    gaps = staging_report.get("unresolved_offline_gaps", {})
    return {
        "game_source_assemblies_staged": gs.get("count"),
        "game_source_files": gs.get("total_files"),
        "game_source_namespace_conversions": gs.get("total_namespace_conversions"),
        "game_source_csc_rsp_assemblies": len(gs.get("csc_rsp_assemblies", [])),
        "game_source_compatibility_fixes": len(gs.get("compatibility_fixes", [])),
        "game_dlls_remaining": gs.get("game_dlls_remaining"),
        "support_dlls_unchanged": gs.get("support_dlls_unchanged"),
        "monoscript_ref_mappings": refs.get("unique_mappings"),
        "monoscript_refs_present": refs.get("present_references"),
        "monoscript_old_dll_refs_remaining": refs.get("old_game_dll_references_remaining"),
        "validated_source_files": src.get("total_staged_files"),
        "script_namespace_conversions": sum(
            v.get("file_scoped_namespaces_converted", 0) for v in assemblies.values()),
        "preserved_cs_meta_files": sum(
            v.get("preserved_cs_meta_files", 0) for v in assemblies.values()),
        "native_plugins_staged": native.get("count"),
        "native_plugin_metas": native.get("meta_count"),
        "native_plugin_bytes": native.get("total_bytes"),
        "character_pack_markers": len(char.get("targets", [])),
        "character_pack_sha256": char.get("sha256"),
        "wav_zero_headers_work": wav.get("zero_headers_work"),
        "cursor_compression_work": cursor.get("compression_work"),
        "dummy_shaders": gaps.get("dummy_shaders"),
        "missing_script_reference_files": gaps.get("missing_script_reference_files"),
        "missing_script_references": gaps.get("missing_script_references"),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log-file", default=DEFAULT_LOG, help="Unity compile log path")
    ap.add_argument("--report", default=DEFAULT_REPORT, help="JSON report path")
    ap.add_argument("--staging-report", default=DEFAULT_STAGING_REPORT,
                    help="staging JSON report path")
    ap.add_argument("--editor", help="Unity Editor executable")
    ap.add_argument("--timeout", type=int, default=600, help="Unity timeout in seconds")
    args = ap.parse_args()

    log_path = os.path.abspath(args.log_file)
    report_path = os.path.abspath(args.report)
    staging_report_path = os.path.abspath(args.staging_report)
    errors = []
    if not os.path.isdir(ORIG_EXPORT):
        print("ERROR: missing original AssetRipper export: " + ORIG_EXPORT, file=sys.stderr)
        return 2

    print("staging working copy offline")
    staging_status, staging_report, staging_path = sup.stage_offline(
        report_path=staging_report_path)
    if staging_status != "passed":
        errors.append("offline staging failed: " + "; ".join(staging_report.get("errors", [])[:5]))

    orig_state = sup.export_state()
    if not sup.expected_export_ok(orig_state):
        errors.append(f"original export state mismatch: {orig_state}")
    report_orig = staging_report.get("original_export", {})
    if any(report_orig.get(k) != v for k, v in orig_state.items()):
        errors.append("staging report original_export state mismatch")

    editor = None
    if not errors:
        try:
            editor = find_editor(args.editor)
        except Exception as e:
            errors.append(str(e))

    compile_info = {"exit_code": None, "elapsed_sec": None, "timed_out": False}
    log_info = {"exists": False, "metrics": {}, "errors": ["compile not run"]}
    if editor and not errors:
        print("running Unity compile: " + editor)
        compile_info = compile_project(editor, log_path, args.timeout)
        log_info = parse_log(log_path)
        if compile_info["exit_code"] != 0:
            errors.append(f"Unity exit code {compile_info['exit_code']}")
        if compile_info["timed_out"]:
            errors.append("Unity compile timed out")
        errors.extend(log_info["errors"])
        m = log_info["metrics"]
        if m.get("script_errors") != 0 or m.get("compiler_errors_present"):
            errors.append("compile log has script errors")
        if m.get("import_errors") != 0:
            errors.append("compile log has import errors")
        if not m.get("tundra_build_success"):
            errors.append("Tundra build success marker missing")
        if not m.get("batchmode_clean_exit"):
            errors.append("clean batchmode exit marker missing")
        if not (m.get("entitlement_resolved") and m.get("personal_entitlement")):
            errors.append("Unity Personal entitlement markers missing")
        if not (compile_info.get("xdg_config_isolated")
                and compile_info.get("xdg_config_cleanup_ok")):
            errors.append("Unity config isolation or cleanup failed")

    assemblies = {}
    editor_has_postbuild = None
    for name, min_bytes in COMPILED_ASSEMBLIES.items():
        p = os.path.join(WORK_PROJECT, "Library", "ScriptAssemblies", name)
        if os.path.isfile(p) and os.path.getsize(p) > min_bytes:
            assemblies[name] = {"path": sup.rel(p), "bytes": os.path.getsize(p),
                                "sha256": sup.sha256_file(p)}
            if name == "Assembly-CSharp-Editor.dll":
                with open(p, "rb") as f:
                    data = f.read()
                editor_has_postbuild = (b"CharacterPackPostBuild" in data
                                        and b"OnPostprocessBuild" in data)
        else:
            errors.append("missing compiled assembly: " + name)
    if editor_has_postbuild is False:
        errors.append("CharacterPackPostBuild type not found in Assembly-CSharp-Editor.dll")

    lock_path = os.path.join(WORK_PROJECT, "Packages", "packages-lock.json")
    lock_deps = 0
    if os.path.isfile(lock_path):
        try:
            with open(lock_path, encoding="utf-8") as f:
                lock_deps = len(json.load(f).get("dependencies", {}))
        except Exception:
            lock_deps = 0
    if lock_deps < 31:
        errors.append("packages-lock.json missing or incomplete")

    post_state = {}
    post_errors = []
    state_matches = False
    if os.path.isdir(WORK_PROJECT):
        try:
            post_state, post_errors = sup.measure_working_copy()
            errors.extend("post-compile staging: " + e for e in post_errors)
            keys = ("game_source_assemblies", "monoscript_references", "validated_source",
                    "native_plugins", "character_pack", "wav_headers", "cursor_meta",
                    "unresolved_offline_gaps")
            diffs = [k for k in keys if post_state.get(k) != staging_report.get(k)]
            if diffs:
                errors.append("post-compile working-copy state differs from staging report: "
                              + ", ".join(diffs))
            state_matches = not post_errors and not diffs
        except Exception as e:
            errors.append("post-compile staging measurement failed: " + str(e))

    status = "passed" if not errors else "failed"
    fixes = summarize_staging(staging_report)
    report = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": status,
        "errors": errors,
        "unity_editor": {
            "version": EDITOR_VERSION,
            "changeset": EDITOR_CHANGESET,
            "path": os.path.relpath(editor, os.path.expanduser("~")).replace(os.sep, "/") if editor else None,
        },
        "working_copy": sup.rel(WORK_PROJECT),
        "original_export": {
            "path": sup.rel(ORIG_EXPORT),
            **orig_state,
        },
        "staging": {
            "report": sup.rel(staging_path),
            "report_sha256": sup.sha256_file(staging_path) if os.path.isfile(staging_path) else None,
            "post_compile_state_matches": state_matches,
            "post_compile_errors": post_errors,
        },
        "working_copy_fixes": fixes,
        "applied_this_run": staging_report.get("applied_this_run"),
        "compile": {
            "log": sup.rel(log_path),
            "log_sha256": log_info["metrics"].get("log_sha256"),
            "log_bytes": log_info["metrics"].get("log_bytes"),
            "exit_code": compile_info.get("exit_code"),
            "elapsed_sec": compile_info.get("elapsed_sec"),
            "timed_out": compile_info.get("timed_out"),
            "xdg_config_isolated": compile_info.get("xdg_config_isolated"),
            "xdg_config_cleanup_ok": compile_info.get("xdg_config_cleanup_ok"),
            "import_starts": log_info["metrics"].get("import_starts"),
            "script_errors": log_info["metrics"].get("script_errors"),
            "import_errors": log_info["metrics"].get("import_errors"),
            "warnings": log_info["metrics"].get("warnings"),
            "warning_codes": log_info["metrics"].get("warning_codes", {}),
            "tundra_build_success": log_info["metrics"].get("tundra_build_success"),
            "batchmode_clean_exit": log_info["metrics"].get("batchmode_clean_exit"),
            "entitlement_resolved": log_info["metrics"].get("entitlement_resolved"),
            "personal_entitlement": log_info["metrics"].get("personal_entitlement"),
        },
        "compiled_assemblies": assemblies,
        "compiled_assemblies_count": len(assemblies),
        "character_pack_postbuild_type_compiled": editor_has_postbuild,
        "packages_lock": {"present": os.path.isfile(lock_path), "dependencies": lock_deps},
    }
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")

    print(f"status={status}")
    if editor:
        print(f"editor={report['unity_editor']['path']}")
    print(f"working_copy_fixes={fixes}")
    if log_info["metrics"]:
        m = log_info["metrics"]
        print(f"compile: exit={compile_info.get('exit_code')} elapsed={compile_info.get('elapsed_sec')}s "
              f"imports={m.get('import_starts')} script_errors={m.get('script_errors')} "
              f"import_errors={m.get('import_errors')} warnings={m.get('warnings')}")
    if errors:
        for e in errors:
            print("error: " + e, file=sys.stderr)
    print("wrote " + sup.rel(log_path) + " and " + sup.rel(report_path))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
