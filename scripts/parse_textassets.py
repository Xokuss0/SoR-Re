#!/usr/bin/env python3
"""Index the 31 TextAssets extracted to assets/text and classify their formats."""
import hashlib
import json
import os
import re
import sys

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
TEXT_DIR = os.path.join(ROOT, "assets", "text")
OUT = os.path.join(ROOT, "data", "textassets-index.json")


def classify(name, raw):
    txt = raw.decode("utf-8", errors="replace")
    if name == "BillingMode":
        return "json", json.loads(txt) if txt.strip() else None
    if name == "fndid":
        return "empty", None
    if name == "domains":
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        return "tld-list", {"entries": len(lines), "first": lines[:3], "last": lines[-3:]}
    if name == "emoji":
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        return "emoji-list", {"lines": len(lines), "head": lines[:8]}
    if name == "names":
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        return "name-list", {"lines": len(lines), "head": lines[:8]}
    if name == "global":
        lines = [l.strip() for l in txt.splitlines() if l.strip() and not l.strip().startswith("#")]
        return "badword-regex-list", {"lines": len(lines), "head": lines[:4]}
    # language profanity filter: regex#replacement per line
    lines = [l.rstrip("\r") for l in txt.splitlines() if l.strip() and not l.startswith("#")]
    pairs = [l for l in lines if "#" in l]
    if pairs:
        return "badword-regex-list", {"language_header": txt.splitlines()[0] if txt.splitlines() else "", "lines": len(lines), "pairs": len(pairs), "head": lines[:4]}
    return "text", {"lines": len(lines), "head": lines[:4]}


def main():
    files = []
    for dirpath, _, names in os.walk(TEXT_DIR):
        for fn in sorted(names):
            files.append(os.path.join(dirpath, fn))
    files.sort()
    assets = []
    for fp in files:
        stem = os.path.splitext(os.path.basename(fp))[0]
        if "__" in stem:
            name, pid = stem.rsplit("__", 1)
        else:
            name, pid = stem, ""
        raw = open(fp, "rb").read()
        kind, detail = classify(name, raw)
        assets.append({
            "name": name, "path_id": int(pid) if pid.isdigit() else None,
            "source": os.path.basename(os.path.dirname(fp)),
            "file": os.path.relpath(fp, ROOT), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "kind": kind, "detail": detail,
        })
    summary = {"total": len(assets), "by_kind": {}, "assets": assets}
    by_kind = {}
    for a in assets:
        by_kind[a["kind"]] = by_kind.get(a["kind"], 0) + 1
    summary["by_kind"] = by_kind
    json.dump(summary, open(OUT, "w", encoding="utf-8"), indent=2)
    print(json.dumps({"total": len(assets), "by_kind": by_kind}, indent=2))
    for a in assets:
        print(f"{a['source']:22} {a['path_id']:>5} {a['name']:12} {a['bytes']:>6} {a['kind']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
