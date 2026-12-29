#!/usr/bin/env python3
"""Regenerate the build-check patch manifest and project configuration.

The pristine tree is src/raw.  The target tree is runtime/build-check-src,
which must already contain the intended repairs.  The manifest records only
changed C# source files.  Project files are generated separately by
scripts/build_check.py from analysis/build-check-projects.json, so the
Managed DLL path can follow SOR_GAME.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
RAW = os.path.join(ROOT, "src", "raw")
PATCHED = os.path.join(ROOT, "runtime", "build-check-src")
OUT = os.path.join(ROOT, "reports", "build-check-patches.json")
PROJECT_CONFIG = os.path.join(ROOT, "analysis", "build-check-projects.json")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_refs(text):
    refs = {}
    for m in re.finditer(r'<Reference Include="([^"]+)">(.*?)</Reference>', text, re.S):
        hint = re.search(r"<HintPath>([^<]+)</HintPath>", m.group(2))
        refs[m.group(1)] = hint.group(1) if hint else None
    return refs


def parse_target_framework(text):
    m = re.search(r"<TargetFramework>([^<]+)</TargetFramework>", text)
    return m.group(1) if m else None


def project_entry(rel, raw_text, patched_text):
    raw_refs = parse_refs(raw_text)
    patched_refs = parse_refs(patched_text)
    for name in raw_refs.keys() & patched_refs.keys():
        if raw_refs[name] != patched_refs[name]:
            raise RuntimeError(f"existing reference changed in {rel}: {name}")
    added = [name for name in patched_refs if name not in raw_refs]
    removed = [name for name in raw_refs if name not in patched_refs]
    raw_tf = parse_target_framework(raw_text)
    patched_tf = parse_target_framework(patched_text)
    if raw_tf != patched_tf and not patched_tf:
        raise RuntimeError(f"target framework removed in {rel}")
    expected = raw_text
    if patched_tf != raw_tf:
        m = re.search(r"<TargetFramework>([^<]+)</TargetFramework>", expected)
        if not m:
            raise RuntimeError(f"no TargetFramework in {rel}")
        expected = expected.replace(m.group(0), f"<TargetFramework>{patched_tf}</TargetFramework>")
    for name in removed:
        expected, count = re.subn(
            r'\s*<Reference Include="' + re.escape(name) + r'">.*?</Reference>',
            "", expected, flags=re.S,
        )
        if count != 1:
            raise RuntimeError(f"could not remove reference {name} from {rel}")
    if added:
        block = "  <ItemGroup>\n"
        for name in added:
            hint = patched_refs.get(name)
            if not hint:
                raise RuntimeError(f"missing HintPath for added reference {name} in {rel}")
            block += (
                f'    <Reference Include="{name}">\n'
                f"      <HintPath>{hint}</HintPath>\n"
                "      <Private>False</Private>\n"
                "    </Reference>\n"
            )
        block += "  </ItemGroup>\n"
        if expected.count("</Project>") != 1:
            raise RuntimeError(f"unexpected project XML in {rel}")
        expected = expected.replace("</Project>", block + "</Project>")
    if expected != patched_text:
        raise RuntimeError(f"unexpected project XML change in {rel}; update the generator")
    return {
        "assembly": rel.split("/", 1)[0],
        "csproj": rel,
        "target_framework": patched_tf if patched_tf != raw_tf else None,
        "added_references": added,
        "removed_references": removed,
    }


def main():
    entries = []
    projects = []
    for dp, dirs, files in os.walk(RAW):
        dirs[:] = sorted(d for d in dirs if d not in ("bin", "obj"))
        for name in sorted(files):
            raw_path = os.path.join(dp, name)
            rel = os.path.relpath(raw_path, RAW).replace(os.sep, "/")
            patched_path = os.path.join(PATCHED, rel)
            if not os.path.isfile(patched_path):
                raise RuntimeError(f"missing patched file: {rel}")
            raw_hash = sha256_file(raw_path)
            patched_hash = sha256_file(patched_path)
            if rel.endswith(".csproj"):
                projects.append(project_entry(
                    rel,
                    open(raw_path, encoding="utf-8").read(),
                    open(patched_path, encoding="utf-8").read(),
                ))
                continue
            if raw_hash == patched_hash:
                continue
            if not rel.endswith(".cs"):
                raise RuntimeError(f"unsupported changed non-source file: {rel}")
            proc = subprocess.run(
                ["diff", "-u", "--label", "a/" + rel, "--label", "b/" + rel,
                 raw_path, patched_path],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                env={**os.environ, "LC_ALL": "C"},
            )
            if proc.returncode != 1:
                raise RuntimeError(f"diff failed for {rel}: {proc.stderr}")
            entries.append({
                "path": rel,
                "sha256_raw": raw_hash,
                "sha256_patched": patched_hash,
                "patch": proc.stdout,
            })
    entries.sort(key=lambda e: e["path"])
    projects.sort(key=lambda p: p["assembly"])
    if len(projects) != 26:
        raise RuntimeError(f"expected 26 project files, found {len(projects)}")
    manifest = {
        "base_tree": "src/raw",
        "target_tree": "runtime/build-check-src",
        "patch_format": "unified diff (GNU diff -u labels a/<path> b/<path>; apply with patch -p1)",
        "file_count": len(entries),
        "patch_bytes": sum(len(e["patch"].encode("utf-8")) for e in entries),
        "project_config": "analysis/build-check-projects.json",
        "files": entries,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    config = {
        "base_tree": "src/raw",
        "target_tree": "runtime/build-check-src",
        "managed_dir_note": "HintPath is computed relative to each project directory from SOR_GAME/StreetsOfRogueLinux_Data/Managed.",
        "project_count": len(projects),
        "projects": projects,
    }
    with open(PROJECT_CONFIG, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
        f.write("\n")
    print(f"wrote {OUT}: source_files={len(entries)} patch_bytes={manifest['patch_bytes']}")
    print(f"wrote {PROJECT_CONFIG}: projects={len(projects)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
