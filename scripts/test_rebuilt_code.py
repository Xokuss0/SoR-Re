#!/usr/bin/env python3
"""Test rebuilt managed assemblies in a workspace copy of the game.

This is the integration step after build_check.py. It never writes to the
original game install or the live save directory. It:
  1. copies runtime/bepinex-validation/game to runtime/rebuilt-code-test/game,
  2. checks that the copy matches the original Managed directory and runs a
     plain baseline launch,
  3. replaces the 26 game assemblies with the DLLs built by build_check.py,
  4. runs a plain rebuilt launch and compares missing-script warnings,
  5. runs the BepInEx observe and save validations on the rebuilt assemblies,
  6. verifies the original game manifest is unchanged,
  7. measures the AssetRipper Unity project gaps (shaders, plugins, scripts,
     missing script references, Character Pack, ProjectSettings, packages),
  8. writes reports/rebuilt-code-runtime-test.json,
     logs/rebuilt-code-runtime-test.log, and raw test logs under
     runtime/rebuilt-code-test/logs/.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone

ROOT = os.path.abspath(os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE")))
GAME = os.path.abspath(os.environ.get(
    "SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue")))
LIVE = os.path.expanduser("~/.config/unity3d/Streets of Rogue/Streets of Rogue")
BASE = os.path.join(ROOT, "runtime", "bepinex-validation")
BASE_GAME = os.path.join(BASE, "game")
BUILD_TREE = os.path.join(ROOT, "runtime", "build-check-src")
TEST = os.path.join(ROOT, "runtime", "rebuilt-code-test")
TEST_GAME = os.path.join(TEST, "game")
TEST_LOGS = os.path.join(TEST, "logs")
SAMPLES = os.path.join(ROOT, "samples", "saves")
AR_PROJECT = os.path.join(ROOT, "reconstructed", "assetripper_unityproject", "ExportedProject")
AR_ASSETS = os.path.join(AR_PROJECT, "Assets")
REPORT = os.path.join(ROOT, "reports", "rebuilt-code-runtime-test.json")
SUMMARY_LOG = os.path.join(ROOT, "logs", "rebuilt-code-runtime-test.log")
GAME_MANIFEST = os.path.join(ROOT, "analysis", "hashes-before-game.sha256")
PLAIN_TIMEOUT = 8
FAILURE_EVENTS = ("timeout", "action_error", "update_error", "path_guard_failed", "plugin_awake_error")
PREF_EDITS = [("Screenmanager Fullscreen mode", 3), ("Screenmanager Resolution Width", 960),
              ("Screenmanager Resolution Height", 540), ("Screenmanager Resolution Use Native", 0)]
MISSING_PROJECT_SETTINGS = ["PackageManagerSettings.asset", "MemorySettings.asset",
                            "PresetManager.asset", "VersionControlSettings.asset"]


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_meta(path):
    return {"bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def reset_xdg(role):
    """Reset an isolated XDG root from samples/saves and apply the validation prefs."""
    xdg = os.path.join(TEST, "xdg-" + role)
    root = os.path.join(xdg, "unity3d", "Streets of Rogue", "Streets of Rogue")
    if os.path.exists(xdg):
        shutil.rmtree(xdg)
    os.makedirs(root, exist_ok=True)
    shutil.copytree(SAMPLES, root, dirs_exist_ok=True)
    prefs = os.path.join(root, "prefs")
    txt = read_text(prefs)
    for name, val in PREF_EDITS:
        pat = re.compile(r'(<pref name="' + re.escape(name) + r'" type="int">)[^<]*(</pref>)')
        txt, n = pat.subn(lambda m: m.group(1) + str(val) + m.group(2), txt)
        if n != 1:
            raise RuntimeError(f"prefs pattern failed for {name}")
    with open(prefs, "w", encoding="utf-8") as f:
        f.write(txt)
    return xdg


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items()
           if not any(t in k.upper() for t in ("DOORSTOP", "BEPINEX", "SOR_VALIDATION"))}
    if extra:
        env.update(extra)
    return env


def manifest_check(manifest_rel, game_dir):
    expected = {}
    with open(os.path.join(ROOT, manifest_rel), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if line:
                digest, name = line.split("  ", 1)
                expected[name] = digest
    missing, mismatched = [], []
    for name, digest in expected.items():
        p = os.path.join(game_dir, name)
        if not os.path.isfile(p):
            missing.append(name)
        elif sha256_file(p) != digest:
            mismatched.append(name)
    return {"manifest": manifest_rel, "files_checked": len(expected),
            "missing": missing, "mismatched": mismatched,
            "unchanged": not missing and not mismatched}


def live_save_check():
    """Compare the 14 live save files against the workspace sample copies."""
    src_dir = SAMPLES
    rel_files = sorted(
        os.path.relpath(os.path.join(dp, n), src_dir).replace(os.sep, "/")
        for dp, _, fs in os.walk(src_dir) for n in fs
        if os.path.isfile(os.path.join(dp, n))
    )
    missing, mismatched = [], []
    for relp in rel_files:
        sp = os.path.join(src_dir, relp)
        lp = os.path.join(LIVE, relp)
        if not os.path.isfile(lp):
            missing.append(relp)
        elif sha256_file(lp) != sha256_file(sp):
            mismatched.append(relp)
    return {
        "live_save_dir": LIVE,
        "files_checked": len(rel_files),
        "missing": missing,
        "mismatched": mismatched,
        "unchanged": not missing and not mismatched,
    }


def event_data(events, name):
    for ev in events:
        if ev.get("event") == name:
            return ev.get("data") or {}
    return {}


def event_count(events, name):
    return sum(1 for ev in events if ev.get("event") == name)


def parse_jsonl(path):
    events = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(json.loads(line))
    return events


def parse_plain_log(path):
    txt = read_text(path)
    missing = re.findall(r"The referenced script on this Behaviour \(Game Object '([^']+)'\) is missing!", txt)
    exc = Counter(re.findall(r"(?m)^(?:[A-Za-z_][\w]*\.)*([A-Za-z_][\w]*Exception):", txt))
    return {
        "stdout": rel(path),
        "scene_loaded": "------- LOADED SCENE -------" in txt,
        "mono_reload_seen": "Begin MonoManager ReloadAssembly" in txt,
        "missing_script_warnings": len(missing),
        "missing_script_objects": sorted(missing),
        "exception_types": dict(sorted(exc.items())),
        "fatal_markers": [m for m in ("Stack overflow", "Segmentation fault", "Fatal signal", "Aborted")
                          if m.lower() in txt.lower()],
    }


def run_plain(label, use_rebuilt):
    xdg = reset_xdg(label)
    out = os.path.join(TEST_LOGS, f"{label}.stdout")
    cmd = ["./StreetsOfRogueLinux.x86_64", "-batchmode", "-nographics"]
    timed_out = False
    rc = None
    t0 = time.time()
    with open(out, "wb") as f:
        try:
            p = subprocess.run(cmd, cwd=TEST_GAME, env=clean_env({"XDG_CONFIG_HOME": xdg}),
                               stdout=f, stderr=subprocess.STDOUT, timeout=PLAIN_TIMEOUT)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    res = parse_plain_log(out)
    res.update({
        "command": " ".join(cmd),
        "use_rebuilt": use_rebuilt,
        "timed_out": timed_out,
        "exit_code": rc,
        "seconds": round(time.time() - t0, 1),
    })
    res["ok"] = res["scene_loaded"] and not res["fatal_markers"]
    return res


def run_bepinex(role, val_timeout, timeout_sec, required_events):
    xdg = reset_xdg(role)
    for ext in ("jsonl", "gamelog", "stdout", "bepinex.log"):
        p = os.path.join(TEST_LOGS, f"{role}.{ext}")
        if os.path.exists(p):
            os.remove(p)
    log_jsonl = os.path.join(TEST_LOGS, f"{role}.jsonl")
    gamelog = os.path.join(TEST_LOGS, f"{role}.gamelog")
    stdout = os.path.join(TEST_LOGS, f"{role}.stdout")
    env = clean_env({
        "XDG_CONFIG_HOME": xdg,
        "SOR_VALIDATION_MODE": role,
        "SOR_VALIDATION_ROLE": role,
        "SOR_VALIDATION_EXPECT_ROOT": xdg,
        "SOR_VALIDATION_LOG": log_jsonl,
        "SOR_VALIDATION_GAMELOG": gamelog,
        "SOR_VALIDATION_TIMEOUT": str(val_timeout),
    })
    cmd = ["./run_bepinex.sh", "./StreetsOfRogueLinux.x86_64", "-batchmode", "-nographics"]
    t0 = time.time()
    timed_out = False
    rc = None
    with open(stdout, "wb") as f:
        try:
            p = subprocess.run(cmd, cwd=TEST_GAME, env=env, stdout=f, stderr=subprocess.STDOUT,
                               timeout=timeout_sec)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    bep = os.path.join(TEST_GAME, "BepInEx", "LogOutput.log")
    bep_dst = os.path.join(TEST_LOGS, f"{role}.bepinex.log")
    if os.path.isfile(bep):
        shutil.copyfile(bep, bep_dst)
    events = parse_jsonl(log_jsonl)
    names = [e.get("event") for e in events]
    pa = event_data(events, "patches_applied")
    applied = pa.get("applied") or []
    failed = pa.get("failed") or []
    present = [n for n in required_events if n in names]
    missing = [n for n in required_events if n not in names]
    bad_events = [n for n in FAILURE_EVENTS if n in names]
    bep_txt = read_text(bep_dst) if os.path.isfile(bep_dst) else ""
    bep_errors = [line for line in bep_txt.splitlines()
                  if re.search(r"\b(error|exception|failed?)\b", line, re.I)]
    res = {
        "command": " ".join(cmd),
        "exit_code": rc,
        "timed_out": timed_out,
        "seconds": round(time.time() - t0, 1),
        "event_count": len(events),
        "events": names,
        "patches_applied": len(applied),
        "patches_failed": len(failed),
        "patches_failed_names": failed,
        "required_events_present": present,
        "missing_events": missing,
        "failure_events": bad_events,
        "bepinex_log_error_lines": len(bep_errors),
        "logs": {ext: rel(os.path.join(TEST_LOGS, f"{role}.{ext}"))
                 for ext in ("jsonl", "gamelog", "stdout", "bepinex.log")
                 if os.path.isfile(os.path.join(TEST_LOGS, f"{role}.{ext}"))},
    }
    if role == "observe":
        for ev_name in ("menu_ready", "final_snapshot"):
            d = event_data(events, ev_name)
            res[ev_name] = {k: d.get(k) for k in ("scene", "gameLogErrors", "gameLogExceptions")}
    elif role == "save":
        load2 = event_data(events, "savegame_load2_returned")
        res["savegame_load2_returned"] = {k: load2.get(k) for k in ("secondTry", "foundFile", "loadedGame")}
        ll = event_data(events, "level_loaded")
        res["level_loaded"] = {k: ll.get(k) for k in ("scene", "loadComplete", "gameLogErrors", "gameLogExceptions")}
        rt = event_data(events, "worlddata_roundtrip")
        res["worlddata_roundtrip"] = {k: rt.get(k) for k in ("keyRestored", "savedFile")}
        fs = event_data(events, "final_snapshot")
        res["final_snapshot"] = {k: fs.get(k) for k in ("scene", "loadComplete", "gameLogErrors", "gameLogExceptions")}
    res["ok"] = (
        not timed_out and rc == 0 and len(applied) == 44 and not failed
        and not missing and not bad_events and not bep_errors
    )
    if role == "save":
        res["ok"] = res["ok"] and bool(res["savegame_load2_returned"].get("foundFile")) \
            and bool(res["savegame_load2_returned"].get("loadedGame")) \
            and bool(res["level_loaded"].get("loadComplete")) \
            and bool(res["worlddata_roundtrip"].get("keyRestored"))
    return res


def project_gaps():
    """Derive current AssetRipper project gaps from files on disk."""
    version_file = os.path.join(AR_PROJECT, "ProjectSettings", "ProjectVersion.txt")
    version = None
    if os.path.isfile(version_file):
        m = re.search(r"m_EditorVersion:\s*(\S+)", read_text(version_file))
        if m:
            version = m.group(1)
    editor_paths = []
    for cmd in ("unity-editor", "Unity", "unityhub", "unity-hub"):
        p = shutil.which(cmd)
        if p:
            editor_paths.append(p)
    for pattern in ("~/Unity/Hub/Editor/*/Editor/Unity", "~/Unity/Editor/Unity",
                    "/opt/unity*/Editor/Unity", "/opt/Unity*/Editor/Unity"):
        editor_paths.extend(glob.glob(os.path.expanduser(pattern)))
    editor_paths = sorted(set(editor_paths))

    exts = Counter()
    cs_areas = Counter()
    shader_files, dummy_shaders = [], []
    missing_ref_files, missing_ref_count = {}, 0
    streaming_files = []
    for dp, dirs, files in os.walk(AR_ASSETS):
        for name in files:
            p = os.path.join(dp, name)
            r = os.path.relpath(p, AR_ASSETS).replace(os.sep, "/")
            ext = os.path.splitext(name)[1].lower()
            exts[ext] += 1
            if ext == ".cs":
                if r.startswith("Scripts/Assembly-CSharp/"):
                    cs_areas["Assembly-CSharp"] += 1
                elif r.startswith("Plugins/Assembly-CSharp-firstpass/"):
                    cs_areas["Assembly-CSharp-firstpass"] += 1
                else:
                    cs_areas["other"] += 1
            if ext == ".shader":
                shader_files.append(r)
                if "//DummyShaderTextExporter" in read_text(p):
                    dummy_shaders.append(r)
            if ext in (".prefab", ".unity"):
                txt = read_text(p)
                n = txt.count("m_Script: {fileID: 0}")
                if n:
                    missing_ref_files[r] = n
                    missing_ref_count += n
            if r.startswith("StreamingAssets/"):
                streaming_files.append(r)

    plugins_dir = os.path.join(AR_ASSETS, "Plugins")
    plugin_dlls = sorted(
        os.path.relpath(os.path.join(dp, n), plugins_dir).replace(os.sep, "/")
        for dp, _, fs in os.walk(plugins_dir) for n in fs if n.endswith(".dll")
    )
    raw_assemblies = sorted(d for d in os.listdir(os.path.join(ROOT, "src", "raw"))
                            if os.path.isdir(os.path.join(ROOT, "src", "raw", d)))
    game_dlls = [d for d in plugin_dlls if os.path.splitext(os.path.basename(d))[0] in raw_assemblies]
    other_dlls = [d for d in plugin_dlls if d not in game_dlls]

    raw_script_counts, ar_script_counts, ar_missing_raw_basenames = {}, {}, {}
    raw_unique_counts, ar_unique_counts = {}, {}
    for asm, sub in (("Assembly-CSharp", "Scripts/Assembly-CSharp"),
                     ("Assembly-CSharp-firstpass", "Plugins/Assembly-CSharp-firstpass")):
        raw_dir = os.path.join(ROOT, "src", "raw", asm)
        ar_dir = os.path.join(AR_ASSETS, sub)
        raw_paths = [os.path.join(dp, n) for dp, _, fs in os.walk(raw_dir) for n in fs if n.endswith(".cs")]
        ar_paths = [os.path.join(dp, n) for dp, _, fs in os.walk(ar_dir) for n in fs if n.endswith(".cs")]
        raw_files = {os.path.basename(p) for p in raw_paths}
        ar_files = {os.path.basename(p) for p in ar_paths}
        raw_script_counts[asm] = len(raw_paths)
        ar_script_counts[asm] = len(ar_paths)
        raw_unique_counts[asm] = len(raw_files)
        ar_unique_counts[asm] = len(ar_files)
        ar_missing_raw_basenames[asm] = sorted(raw_files - ar_files)

    manifest_path = os.path.join(AR_PROJECT, "Packages", "manifest.json")
    package_deps = []
    if os.path.isfile(manifest_path):
        package_deps = sorted(json.loads(read_text(manifest_path)).get("dependencies", {}).keys())
    settings_dir = os.path.join(AR_PROJECT, "ProjectSettings")
    settings_files = sorted(os.listdir(settings_dir)) if os.path.isdir(settings_dir) else []
    charpack_search = []
    for dp, _, fs in os.walk(os.path.dirname(AR_PROJECT)):
        for n in fs:
            if n == "CharacterPack.dat":
                charpack_search.append(os.path.relpath(os.path.join(dp, n), os.path.dirname(AR_PROJECT)).replace(os.sep, "/"))
    original_charpack = os.path.join(GAME, "Character Pack", "CharacterPack.dat")

    native_original_dir = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Plugins")
    native_original = []
    if os.path.isdir(native_original_dir):
        for dp, _, fs in os.walk(native_original_dir):
            for n in sorted(fs):
                if n.endswith(".so"):
                    p = os.path.join(dp, n)
                    native_original.append({
                        "name": n, "path": rel(p), "bytes": os.path.getsize(p),
                        "sha256": sha256_file(p),
                    })
    native_original.sort(key=lambda x: x["name"])
    ar_parent = os.path.dirname(AR_PROJECT)
    native_exported = sorted(
        rel(os.path.join(dp, n))
        for dp, _, fs in os.walk(ar_parent) for n in fs if n.endswith(".so")
    )
    packages_lock_present = os.path.isfile(os.path.join(AR_PROJECT, "Packages", "packages-lock.json"))

    return {
        "project_root": rel(AR_PROJECT),
        "project_version": version,
        "unity_editor_installed": bool(editor_paths),
        "unity_editor_paths": editor_paths,
        "library_dir_present": os.path.isdir(os.path.join(AR_PROJECT, "Library")),
        "extension_counts": dict(sorted(exts.items())),
        "scenes": exts.get(".unity", 0),
        "prefabs": exts.get(".prefab", 0),
        "shader_files": len(shader_files),
        "dummy_shader_files": len(dummy_shaders),
        "all_shaders_dummy": len(shader_files) > 0 and len(dummy_shaders) == len(shader_files),
        "script_files_total": sum(cs_areas.values()),
        "script_files_by_area": dict(sorted(cs_areas.items())),
        "raw_script_files": raw_script_counts,
        "assetripper_script_files": ar_script_counts,
        "raw_script_unique_basenames": raw_unique_counts,
        "assetripper_script_unique_basenames": ar_unique_counts,
        "assetripper_missing_raw_basenames": ar_missing_raw_basenames,
        "plugin_dlls_total": len(plugin_dlls),
        "game_assemblies_still_dlls": len(game_dlls),
        "game_assemblies_still_dlls_names": sorted(os.path.splitext(os.path.basename(x))[0] for x in game_dlls),
        "other_plugin_dlls": len(other_dlls),
        "other_plugin_dlls_names": sorted(os.path.basename(x) for x in other_dlls),
        "missing_script_reference_files": dict(sorted(missing_ref_files.items())),
        "missing_script_reference_count": missing_ref_count,
        "streaming_assets_files": sorted(streaming_files),
        "character_pack_marker_exported": bool(charpack_search),
        "character_pack_marker_paths_in_export": charpack_search,
        "original_character_pack_exists": os.path.isfile(original_charpack),
        "original_character_pack_bytes": os.path.getsize(original_charpack) if os.path.isfile(original_charpack) else None,
        "native_plugins_original": native_original,
        "native_plugins_original_count": len(native_original),
        "native_plugins_original_bytes": sum(x["bytes"] for x in native_original),
        "native_plugins_exported": native_exported,
        "native_plugins_exported_count": len(native_exported),
        "packages_lock_present": packages_lock_present,
        "package_manifest_dependencies": len(package_deps),
        "package_manifest_dependency_names": package_deps,
        "project_settings_files": settings_files,
        "project_settings_file_count": len(settings_files),
        "missing_default_project_settings": [n for n in MISSING_PROJECT_SETTINGS if n not in settings_files],
    }


def main():
    t0 = time.time()
    if not os.path.isdir(os.path.join(GAME, "StreetsOfRogueLinux_Data", "Managed")):
        raise RuntimeError(f"Managed directory not found under {GAME}")
    if not os.path.isdir(BASE_GAME):
        raise RuntimeError(f"base workspace game copy not found: {BASE_GAME}")

    build = json.loads(read_text(os.path.join(ROOT, "reports", "build-check.json")))
    raw_assemblies = sorted(d for d in os.listdir(os.path.join(ROOT, "src", "raw"))
                            if os.path.isdir(os.path.join(ROOT, "src", "raw", d)))
    if len(raw_assemblies) != 26 or build.get("ok") != 26 or build.get("failed") != 0:
        raise RuntimeError("build-check.json does not show 26/26 successful assemblies")

    # Fresh test copy under the workspace; never the original install.
    if os.path.exists(TEST):
        shutil.rmtree(TEST)
    os.makedirs(TEST_LOGS)
    shutil.copytree(BASE_GAME, TEST_GAME)

    orig_managed = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Managed")
    test_managed = os.path.join(TEST_GAME, "StreetsOfRogueLinux_Data", "Managed")
    copy_diff = []
    for name in sorted(os.listdir(orig_managed)):
        op = os.path.join(orig_managed, name)
        tp = os.path.join(test_managed, name)
        if os.path.isfile(op):
            if not os.path.isfile(tp) or sha256_file(op) != sha256_file(tp):
                copy_diff.append(name)
    base_copy_matches_original = not copy_diff

    baseline_plain = run_plain("plain-baseline", False)

    dll_info = {}
    replaced = 0
    for asm in raw_assemblies:
        cand = glob.glob(os.path.join(BUILD_TREE, asm, "bin", "*", "*", asm + ".dll"))
        if len(cand) != 1:
            raise RuntimeError(f"expected one built DLL for {asm}, found {cand}")
        built = cand[0]
        orig = os.path.join(orig_managed, asm + ".dll")
        target = os.path.join(test_managed, asm + ".dll")
        shutil.copyfile(built, target)
        h_built, h_orig, h_target = sha256_file(built), sha256_file(orig), sha256_file(target)
        replaced += 1
        dll_info[asm] = {
            "built_path": rel(built),
            "built_bytes": os.path.getsize(built),
            "built_sha256": h_built,
            "original_bytes": os.path.getsize(orig),
            "original_sha256": h_orig,
            "test_copy_sha256": h_target,
            "changed_from_original": h_built != h_orig,
            "test_copy_matches_built": h_target == h_built,
        }

    rebuilt_plain = run_plain("plain-rebuilt", True)
    rebuilt_plain["missing_scripts_match_baseline"] = (
        rebuilt_plain["missing_script_objects"] == baseline_plain["missing_script_objects"]
        and rebuilt_plain["missing_script_warnings"] == baseline_plain["missing_script_warnings"]
    )
    rebuilt_plain["new_exception_classes"] = sorted(
        set(rebuilt_plain["exception_types"]) - set(baseline_plain["exception_types"])
    )
    rebuilt_plain["exception_classes_subset_of_baseline"] = (
        set(rebuilt_plain["exception_types"]) <= set(baseline_plain["exception_types"])
    )
    rebuilt_plain["exception_classes_match_baseline"] = (
        set(rebuilt_plain["exception_types"]) == set(baseline_plain["exception_types"])
    )
    rebuilt_plain["ok"] = (
        rebuilt_plain["ok"] and rebuilt_plain["missing_scripts_match_baseline"]
        and rebuilt_plain["exception_classes_subset_of_baseline"]
    )

    observe = run_bepinex("observe", 30, 45,
                          ["patches_applied", "menu_ready", "final_snapshot", "quit_now"])
    save = run_bepinex("save", 90, 120,
                       ["patches_applied", "savegame_load2_returned", "level_loaded",
                        "worlddata_roundtrip", "final_snapshot", "quit_now"])

    original_manifest = manifest_check("analysis/hashes-before-game.sha256", GAME)
    sample_manifest = manifest_check("analysis/hashes-before-saves.sha256", os.path.dirname(SAMPLES))
    live_check = live_save_check()
    non_rebuilt_unchanged = True
    for name in sorted(os.listdir(orig_managed)):
        if name[:-4] in dll_info and name.endswith(".dll"):
            continue
        op = os.path.join(orig_managed, name)
        tp = os.path.join(test_managed, name)
        if os.path.isfile(op) and (not os.path.isfile(tp) or sha256_file(op) != sha256_file(tp)):
            non_rebuilt_unchanged = False
            break

    gaps = project_gaps()
    raw_logs = sorted(glob.glob(os.path.join(TEST_LOGS, "*")))
    latest = max(os.path.getmtime(p) for p in raw_logs) if raw_logs else time.time()
    generated_at = datetime.fromtimestamp(latest, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    all_ok = (
        base_copy_matches_original and replaced == 26
        and all(v["test_copy_matches_built"] and v["changed_from_original"] for v in dll_info.values())
        and baseline_plain["ok"] and rebuilt_plain["ok"]
        and observe["ok"] and save["ok"]
        and original_manifest["unchanged"] and sample_manifest["unchanged"]
        and live_check["unchanged"] and non_rebuilt_unchanged
    )
    report = {
        "generated_at_utc": generated_at,
        "status": "passed" if all_ok else "failed",
        "elapsed_sec": round(time.time() - t0, 1),
        "source_game": GAME,
        "base_copy": rel(BASE_GAME),
        "test_copy": rel(TEST_GAME),
        "summary_log": rel(SUMMARY_LOG),
        "base_copy_matches_original_managed": base_copy_matches_original,
        "base_copy_managed_mismatches": copy_diff,
        "build_check": {
            "assemblies_total": build.get("assemblies_total"),
            "ok": build.get("ok"),
            "failed": build.get("failed"),
            "patched_files": build.get("patched_files"),
            "source_tree": build.get("source_tree"),
        },
        "rebuilt_assemblies": {
            "count": replaced,
            "all_changed_from_original": all(v["changed_from_original"] for v in dll_info.values()),
            "all_test_copy_hashes_match_built": all(v["test_copy_matches_built"] for v in dll_info.values()),
            "non_rebuilt_managed_files_unchanged": non_rebuilt_unchanged,
            "assemblies": dll_info,
        },
        "tests": {
            "plain_baseline": baseline_plain,
            "plain_rebuilt": rebuilt_plain,
            "observe": observe,
            "save": save,
        },
        "original_game_manifest": original_manifest,
        "sample_manifest": sample_manifest,
        "live_save_check": live_check,
        "project_gaps": gaps,
        "artifacts": {
            "raw_test_logs": {rel(p): sha_meta(p) for p in raw_logs},
        },
    }
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")

    lines = [
        "rebuilt-code runtime test summary",
        f"generated_at_utc={generated_at}",
        f"status={report['status']}",
        f"base_copy_matches_original_managed={base_copy_matches_original}",
        f"rebuilt_assemblies={replaced} all_changed={report['rebuilt_assemblies']['all_changed_from_original']}",
        f"plain_baseline: scene_loaded={baseline_plain['scene_loaded']} timeout={baseline_plain['timed_out']} "
        f"missing_script_warnings={baseline_plain['missing_script_warnings']} "
        f"exception_types={json.dumps(baseline_plain['exception_types'], sort_keys=True)} ok={baseline_plain['ok']}",
        f"plain_rebuilt: scene_loaded={rebuilt_plain['scene_loaded']} timeout={rebuilt_plain['timed_out']} "
        f"missing_script_warnings={rebuilt_plain['missing_script_warnings']} "
        f"missing_scripts_match_baseline={rebuilt_plain['missing_scripts_match_baseline']} "
        f"exception_classes_subset_of_baseline={rebuilt_plain['exception_classes_subset_of_baseline']} "
        f"new_exception_classes={rebuilt_plain['new_exception_classes']} "
        f"exception_types={json.dumps(rebuilt_plain['exception_types'], sort_keys=True)} ok={rebuilt_plain['ok']}",
        f"observe: exit={observe['exit_code']} patches_applied={observe['patches_applied']} "
        f"patches_failed={observe['patches_failed']} events={observe['event_count']} "
        f"menu_ready={observe.get('menu_ready')} final_snapshot={observe.get('final_snapshot')} ok={observe['ok']}",
        f"save: exit={save['exit_code']} patches_applied={save['patches_applied']} "
        f"patches_failed={save['patches_failed']} events={save['event_count']} "
        f"savegame_load2={save.get('savegame_load2_returned')} level_loaded={save.get('level_loaded')} "
        f"worlddata_roundtrip={save.get('worlddata_roundtrip')} final_snapshot={save.get('final_snapshot')} "
        f"ok={save['ok']}",
        f"original_game_manifest: unchanged={original_manifest['unchanged']} "
        f"files_checked={original_manifest['files_checked']} missing={len(original_manifest['missing'])} "
        f"mismatched={len(original_manifest['mismatched'])}",
        f"sample_manifest: unchanged={sample_manifest['unchanged']} files_checked={sample_manifest['files_checked']} "
        f"missing={len(sample_manifest['missing'])} mismatched={len(sample_manifest['mismatched'])}",
        f"live_saves: unchanged={live_check['unchanged']} files_checked={live_check['files_checked']} "
        f"missing={len(live_check['missing'])} mismatched={len(live_check['mismatched'])}",
        f"project_state: project_version={gaps['project_version']} unity_editor_installed={gaps['unity_editor_installed']} "
        f"library={gaps['library_dir_present']} scenes={gaps['scenes']} prefabs={gaps['prefabs']}",
        f"shaders: files={gaps['shader_files']} dummy={gaps['dummy_shader_files']} all_dummy={gaps['all_shaders_dummy']}",
        f"scripts: total={gaps['script_files_total']} areas={json.dumps(gaps['script_files_by_area'], sort_keys=True)} "
        f"raw_files={json.dumps(gaps['raw_script_files'], sort_keys=True)} "
        f"ar_files={json.dumps(gaps['assetripper_script_files'], sort_keys=True)} "
        f"raw_unique_basenames={json.dumps(gaps['raw_script_unique_basenames'], sort_keys=True)} "
        f"ar_unique_basenames={json.dumps(gaps['assetripper_script_unique_basenames'], sort_keys=True)} "
        f"missing_raw_basenames={json.dumps(gaps['assetripper_missing_raw_basenames'], sort_keys=True)}",
        f"plugins: dlls_total={gaps['plugin_dlls_total']} game_assemblies_still_dlls={gaps['game_assemblies_still_dlls']} "
        f"other_plugin_dlls={gaps['other_plugin_dlls']}",
        f"missing_script_refs: files={len(gaps['missing_script_reference_files'])} "
        f"count={gaps['missing_script_reference_count']}",
        f"streaming_assets={len(gaps['streaming_assets_files'])} "
        f"character_pack_marker_exported={gaps['character_pack_marker_exported']} "
        f"original_character_pack_bytes={gaps['original_character_pack_bytes']}",
        f"native_plugins: original={gaps['native_plugins_original_count']} "
        f"original_bytes={gaps['native_plugins_original_bytes']} "
        f"exported={gaps['native_plugins_exported_count']}",
        f"packages={gaps['package_manifest_dependencies']} packages_lock_present={gaps['packages_lock_present']} "
        f"project_settings_files={gaps['project_settings_file_count']} "
        f"missing_default_project_settings={len(gaps['missing_default_project_settings'])}",
    ]
    os.makedirs(os.path.dirname(SUMMARY_LOG), exist_ok=True)
    with open(SUMMARY_LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"wrote {rel(REPORT)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[rebuilt-test] ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
