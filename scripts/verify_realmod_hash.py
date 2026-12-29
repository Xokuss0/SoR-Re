#!/usr/bin/env python3
"""Recompute the rebuilt game's mods-v1 content hash.

Usage:
  python3 scripts/verify_realmod_hash.py --payload
      Verify scripts/integrated_workshop_content/manifest.json against the
      bundled Workshop mods and print the expected baseline mods-v1 hash.
  python3 scripts/verify_realmod_hash.py --data-root DIR [--expect HASH]
      Recompute mods-v1 over an installed game data root (the directory that
      contains CloudData/Characters, ChunkPackDownloads, etc.).
"""
import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "scripts", "integrated_workshop_content")
HASH_DIRS = (
    "CloudData/Characters",
    "CloudData/RewardConfigs",
    "CloudData/TraitConfigs",
    "CloudData/MutatorConfigs",
    "ChunkPackDownloads",
    "CampaignDownloads",
)


def hash_data_root(root):
    lines = []
    for sub in HASH_DIRS:
        base = os.path.join(root, sub)
        if not os.path.isdir(base):
            continue
        for dirpath, _, filenames in os.walk(base):
            for name in filenames:
                if name.endswith((".meta", ".tmp", ".bak")):
                    continue
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, root).replace(os.sep, "/")
                data = open(path, "rb").read()
                lines.append("%s:%d:%s" % (rel, len(data), hashlib.sha256(data).hexdigest()))
    lines.sort()
    digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return "mods-v1:" + digest, len(lines)


def verify_payload():
    manifest_path = os.path.join(CONTENT, "manifest.json")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    payload = os.path.join(CONTENT, "payload")
    lines = []
    mismatches = []
    for entry in manifest.get("entries", []):
        category = entry["category"]
        dest = "ChunkPackDownloads" if category == "ChunkPacks" else "CloudData/Characters"
        path = os.path.join(payload, category, entry["folder"], entry["filename"])
        if not os.path.isfile(path):
            mismatches.append(entry["title"] + ": missing file")
            continue
        data = open(path, "rb").read()
        sha = hashlib.sha256(data).hexdigest()
        if len(data) != entry["bytes"] or sha != entry["sha256"]:
            mismatches.append(entry["title"] + ": manifest mismatch")
        rel = "%s/%s/%s" % (dest, entry["folder"], entry["filename"])
        lines.append("%s:%d:%s" % (rel, len(data), sha))
    lines.sort()
    hash_value = "mods-v1:" + hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return hash_value, len(lines), mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--payload", action="store_true", help="verify bundled Workshop payload")
    group.add_argument("--data-root", help="installed data root to hash")
    parser.add_argument("--expect", help="expected mods-v1 hash")
    args = parser.parse_args()

    if args.payload:
        value, count, mismatches = verify_payload()
        result = {"mode": "payload", "files": count, "modsHash": value, "manifestMismatches": mismatches}
    else:
        value, count = hash_data_root(args.data_root)
        result = {"mode": "data-root", "root": args.data_root, "files": count, "modsHash": value}
    if args.expect:
        result["expected"] = args.expect
        result["match"] = value == args.expect
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if result.get("manifestMismatches") or result.get("match") is False:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
