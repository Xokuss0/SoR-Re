#!/usr/bin/env python3
"""Verify the retired macOS/iOS archive manifest.

Re-hashes every file of the moved outputs (runtime/archive/macos-ios, 1.7 GB,
gitignored) and compares it with reports/archive/macos-ios/manifest.json:
file count, total bytes, global hash and every per-file path/size/sha256.
The archived reports, logs and manifest themselves are checked for presence.

Usage: python3 scripts/check_macos_ios_archive.py [--json]
Exit code 0 when the archive matches the manifest, 2 otherwise.
"""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, "reports", "archive", "macos-ios", "manifest.json")
OUTPUTS_REL = "runtime/archive/macos-ios"
OUTPUTS = os.path.join(ROOT, OUTPUTS_REL)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    man = json.load(open(MANIFEST, encoding="utf-8"))
    expected = {e["path"]: e for e in man["outputs"]}
    missing, mismatches, found = [], [], []
    total = 0
    global_h = hashlib.sha256()
    if os.path.isdir(OUTPUTS):
        for dp, _, files in os.walk(OUTPUTS):
            for f in files:
                fp = os.path.join(dp, f)
                rel = os.path.relpath(fp, OUTPUTS).replace(os.sep, "/")
                size = os.path.getsize(fp)
                digest = sha256_file(fp)
                found.append((rel, size, digest))
    else:
        missing.append(OUTPUTS_REL)
    found.sort(key=lambda e: e[0])
    for rel, size, digest in found:
        e = expected.get(rel)
        if e is None:
            mismatches.append({"path": rel, "reason": "not in manifest"})
            continue
        if e["bytes"] != size or e["sha256"] != digest:
            mismatches.append({"path": rel, "reason": "size_or_sha256"})
    found_paths = {r for r, _, _ in found}
    for rel in sorted(expected):
        if rel not in found_paths:
            missing.append(rel)
    for rel, size, digest in found:
        global_h.update((rel + "\0" + digest + "\0" + str(size) + "\n").encode())
    total = sum(s for _, s, _ in found)
    computed = "sha256:" + global_h.hexdigest()
    reports_ok = all(os.path.isfile(os.path.join(ROOT, rel))
                     for rel in man.get("archived_reports", []) + man.get("archived_logs", []))
    ok = (not missing and not mismatches
          and len(found) == man["outputs_file_count"] == len(expected)
          and total == man["outputs_total_bytes"]
          and computed == man["outputs_sha256"] and reports_ok)
    res = {
        "ok": ok,
        "manifest": os.path.relpath(MANIFEST, ROOT),
        "outputs_dir": OUTPUTS_REL,
        "manifest_files": len(expected),
        "found_files": len(found),
        "found_total_bytes": total,
        "global_sha256_match": computed == man["outputs_sha256"],
        "computed_outputs_sha256": computed,
        "archived_reports_and_logs_present": reports_ok,
        "missing_count": len(missing),
        "missing_sample": missing[:10],
        "mismatch_count": len(mismatches),
        "mismatch_sample": mismatches[:10],
    }
    if "--json" in sys.argv:
        print(json.dumps(res, indent=2))
    else:
        print("macOS/iOS archive: ok=%s files=%d/%d bytes=%d global_match=%s reports_ok=%s missing=%d mismatches=%d"
              % (ok, len(found), len(expected), total, res["global_sha256_match"], reports_ok,
                 len(missing), len(mismatches)))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
