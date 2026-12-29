#!/usr/bin/env python3
"""Phase 1 build-check: build every decompiled assembly from a patched copy.

The pristine ILSpy output in src/raw is never modified.  This script
  1. verifies src/raw against analysis/src-raw-ilspy.sha256,
  2. copies src/raw to runtime/build-check-src,
  3. applies the deterministic source patches in
     reports/build-check-patches.json and verifies every patched file hash,
  4. generates the 26 project files from analysis/build-check-projects.json,
     using the Managed directory selected by SOR_GAME,
  5. runs dotnet build for all 26 projects,
  6. writes logs/build_<assembly>.log, logs/build_check.log and
     reports/build-check.json.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
GAME = os.path.abspath(os.environ.get(
    "SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue")))
MANAGED = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Managed")
RAW = os.path.join(ROOT, "src", "raw")
BUILD_TREE = os.path.join(ROOT, "runtime", "build-check-src")
PATCH_MANIFEST = os.path.join(ROOT, "reports", "build-check-patches.json")
PROJECT_CONFIG = os.path.join(ROOT, "analysis", "build-check-projects.json")
RAW_MANIFEST = os.path.join(ROOT, "analysis", "src-raw-ilspy.sha256")
LOGS = os.path.join(ROOT, "logs")
OUT = os.path.join(ROOT, "reports", "build-check.json")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_raw_manifest():
    expected = {}
    with open(RAW_MANIFEST, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            digest, rel = line.split("  ", 1)
            expected[rel] = digest
    actual = {}
    for dp, _, files in os.walk(RAW):
        for name in files:
            path = os.path.join(dp, name)
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
            actual[rel] = sha256_file(path)
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        changed = sorted(k for k in set(actual) & set(expected) if actual[k] != expected[k])
        raise RuntimeError(
            "src/raw does not match the pristine ILSpy manifest: "
            f"missing={len(missing)} extra={len(extra)} changed={len(changed)}"
        )
    return len(actual)


def apply_patches():
    with open(PATCH_MANIFEST, encoding="utf-8") as f:
        manifest = json.load(f)
    entries = manifest["files"]
    if manifest.get("file_count") != len(entries):
        raise RuntimeError("patch manifest file_count mismatch")
    if any(e["path"].endswith(".csproj") for e in entries):
        raise RuntimeError("patch manifest must contain source files only; regenerate it")
    for entry in entries:
        rel = entry["path"]
        raw_path = os.path.join(RAW, rel)
        if sha256_file(raw_path) != entry["sha256_raw"]:
            raise RuntimeError(f"raw hash mismatch before patch: {rel}")
        proc = subprocess.run(
            ["patch", "-p1", "--batch", "--forward", "--no-backup-if-mismatch"],
            input=entry["patch"], cwd=BUILD_TREE, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"patch failed for {rel}: {proc.stdout}")
        target = os.path.join(BUILD_TREE, rel)
        if sha256_file(target) != entry["sha256_patched"]:
            raise RuntimeError(f"patched hash mismatch: {rel}")
    manifest_bytes = os.path.getsize(PATCH_MANIFEST)
    return len(entries), manifest_bytes


def generate_project_text(raw_text, project, project_dir):
    text = raw_text
    target_framework = project.get("target_framework")
    if target_framework:
        m = re.search(r"<TargetFramework>([^<]+)</TargetFramework>", text)
        if not m:
            raise RuntimeError(f"no TargetFramework in {project['csproj']}")
        text = text.replace(m.group(0), f"<TargetFramework>{target_framework}</TargetFramework>")
    for name in project.get("removed_references", []):
        text, count = re.subn(
            r'\s*<Reference Include="' + re.escape(name) + r'">.*?</Reference>',
            "", text, flags=re.S,
        )
        if count != 1:
            raise RuntimeError(f"could not remove reference {name} from {project['csproj']}")
    added = project.get("added_references", [])
    if added:
        rel_managed = os.path.relpath(MANAGED, project_dir).replace(os.sep, "/")
        block = "  <ItemGroup>\n"
        for name in added:
            dll = os.path.join(MANAGED, name + ".dll")
            if not os.path.isfile(dll):
                raise RuntimeError(f"missing Managed DLL for {project['csproj']}: {dll}")
            block += (
                f'    <Reference Include="{name}">\n'
                f"      <HintPath>{rel_managed}/{name}.dll</HintPath>\n"
                "      <Private>False</Private>\n"
                "    </Reference>\n"
            )
        block += "  </ItemGroup>\n"
        if text.count("</Project>") != 1:
            raise RuntimeError(f"unexpected project XML in {project['csproj']}")
        text = text.replace("</Project>", block + "</Project>")
    return text


def write_project_files():
    with open(PROJECT_CONFIG, encoding="utf-8") as f:
        config = json.load(f)
    projects = config["projects"]
    if config.get("project_count") != len(projects) or len(projects) != 26:
        raise RuntimeError("project configuration must contain 26 projects")
    written = []
    for project in projects:
        rel = project["csproj"]
        raw_path = os.path.join(RAW, rel)
        target_path = os.path.join(BUILD_TREE, rel)
        project_dir = os.path.dirname(target_path)
        text = generate_project_text(open(raw_path, encoding="utf-8").read(), project, project_dir)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(text)
        written.append({"assembly": project["assembly"], "csproj": rel,
                        "sha256": sha256_file(target_path)})
    return written


def main():
    if not os.path.isdir(MANAGED):
        raise RuntimeError(f"Managed directory not found: {MANAGED}")
    os.makedirs(LOGS, exist_ok=True)
    raw_count = verify_raw_manifest()
    if os.path.exists(BUILD_TREE):
        shutil.rmtree(BUILD_TREE)
    shutil.copytree(RAW, BUILD_TREE)
    patched_count, manifest_bytes = apply_patches()
    project_files = write_project_files()
    projects = sorted(
        os.path.join(BUILD_TREE, d, d + ".csproj")
        for d in os.listdir(BUILD_TREE)
        if os.path.isfile(os.path.join(BUILD_TREE, d, d + ".csproj"))
    )
    results = []
    t0 = time.time()
    for csproj in projects:
        base = os.path.basename(os.path.dirname(csproj))
        log = os.path.join(LOGS, f"build_{base}.log")
        t1 = time.time()
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            try:
                p = subprocess.run(
                    ["dotnet", "build", base + "/" + base + ".csproj",
                     "-v", "q", "--nologo", "-p:WarningLevel=0"],
                    cwd=BUILD_TREE, stdout=f, stderr=subprocess.STDOUT,
                    timeout=300,
                )
                rc = p.returncode
            except subprocess.TimeoutExpired:
                rc = -9
                f.write("\nBUILD TIMEOUT\n")
        txt = open(log, encoding="utf-8", errors="replace").read()
        errs = sorted(set(re.findall(r"error (CS\d+): (.*?)(?: \[[^\]]*\])?$", txt, re.M)))
        codes = {}
        for m in re.finditer(r"error (CS\d+)", txt):
            codes[m.group(1)] = codes.get(m.group(1), 0) + 1
        results.append({
            "assembly": base, "build_rc": rc, "seconds": round(time.time() - t1, 1),
            "patched": True, "error_count": sum(codes.values()),
            "error_codes": codes, "unique_errors_sample": [f"{c}: {m}" for c, m in errs[:12]],
            "log": os.path.relpath(log, ROOT),
        })
        print(f"[build] {base}: rc={rc} errors={sum(codes.values())} codes={codes} ({time.time()-t1:.1f}s)", flush=True)
    summary = {
        "elapsed_sec": round(time.time() - t0, 1),
        "assemblies_total": len(results),
        "ok": sum(1 for r in results if r["build_rc"] == 0),
        "failed": sum(1 for r in results if r["build_rc"] != 0),
        "assemblies_with_decompiler_errors": sum(1 for r in results if r["error_count"] > 0),
        "base_tree": "src/raw",
        "source_tree": "runtime/build-check-src",
        "game_dir": GAME,
        "managed_dir": MANAGED,
        "src_raw_file_count": raw_count,
        "src_raw_manifest": "analysis/src-raw-ilspy.sha256",
        "patch_manifest": "reports/build-check-patches.json",
        "patch_manifest_bytes": manifest_bytes,
        "patched_files": patched_count,
        "project_config": "analysis/build-check-projects.json",
        "project_config_sha256": sha256_file(PROJECT_CONFIG),
        "project_files": len(project_files),
        "project_file_hashes": {p["csproj"]: p["sha256"] for p in project_files},
        "results": results,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(LOGS, "build_check.log"), "w", encoding="utf-8") as f:
        f.write("build-check summary\n")
        f.write(f"assemblies_total={summary['assemblies_total']}\n")
        f.write(f"ok={summary['ok']}\n")
        f.write(f"failed={summary['failed']}\n")
        f.write(f"game_dir={summary['game_dir']}\n")
        f.write(f"managed_dir={summary['managed_dir']}\n")
        f.write(f"patched_files={summary['patched_files']}\n")
        f.write(f"project_files={summary['project_files']}\n")
        f.write(f"patch_manifest_bytes={summary['patch_manifest_bytes']}\n")
        f.write(f"src_raw_file_count={summary['src_raw_file_count']}\n")
        f.write(f"elapsed_sec={summary['elapsed_sec']}\n")
        for r in results:
            f.write(f"{r['assembly']} rc={r['build_rc']} errors={r['error_count']} log={r['log']}\n")
    print(f"[build] total={len(results)} ok={summary['ok']} failed={summary['failed']} "
          f"patched_files={patched_count} project_files={len(project_files)} "
          f"managed={MANAGED} elapsed={summary['elapsed_sec']}s")
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[build] ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
