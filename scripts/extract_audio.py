#!/usr/bin/env python3
"""Phase 2: extract all 419 AudioClips in a clean process.

The UnityPy image decoders in the same process can leave FMOD (used by
AudioClip.samples) unable to decode later clips, so audio gets its own pass.
Writes assets/audio/<source>/<name>__<path_id>.wav and
reports/audio-extraction-summary.json.
"""
import glob
import json
import os
import re
import sys
import time
import traceback
from collections import Counter

import UnityPy

GAME = os.environ.get("SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue"))
DATA = os.path.join(GAME, "StreetsOfRogueLinux_Data")
ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
ASSETS = os.path.join(ROOT, "assets")
SUMMARY = os.path.join(ROOT, "reports", "audio-extraction-summary.json")
SAFE = re.compile(r"[^A-Za-z0-9_.\-]+")


def safe(name):
    return (SAFE.sub("_", name or "unnamed").strip("_") or "unnamed")[:120]


def source_files():
    pats = ["globalgamemanagers", "globalgamemanagers.assets", "resources.assets",
            "sharedassets*.assets", "level*"]
    files = []
    for p in pats:
        files.extend(glob.glob(os.path.join(DATA, p)))
    return sorted({f for f in files if os.path.isfile(f)})


def main():
    t0 = time.time()
    os.makedirs(os.path.join(ASSETS, "audio"), exist_ok=True)
    counts = Counter()
    errors = []
    files_out = []
    for path in source_files():
        src = os.path.basename(path)
        env = UnityPy.load(path)
        for obj in env.objects:
            if obj.type.name != "AudioClip":
                continue
            try:
                d = obj.read()
                name = getattr(d, "m_Name", "") or "unnamed"
                samples = d.samples or {}
                if not samples:
                    raise RuntimeError("no samples")
                outdir = os.path.join(ASSETS, "audio", src)
                os.makedirs(outdir, exist_ok=True)
                multi = len(samples) > 1
                for idx, (sname, sample) in enumerate(samples.items()):
                    ext = os.path.splitext(str(sname))[1].lstrip(".") or "wav"
                    suffix = f"_{idx}_{safe(os.path.splitext(str(sname))[0])}" if multi else ""
                    outp = os.path.join(outdir, f"{safe(name)}__{obj.path_id}{suffix}.{ext}")
                    raw = bytes(sample)
                    with open(outp, "wb") as f:
                        f.write(raw)
                    files_out.append({"source": src, "path_id": obj.path_id, "name": name, "file": os.path.relpath(outp, ROOT), "bytes": len(raw), "header": raw[:4].decode("latin-1")})
                counts["AudioClip"] += 1
            except Exception as e:
                errors.append({"source": src, "path_id": obj.path_id, "type": "AudioClip", "error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()})
                counts["AudioClip_ERROR"] += 1
        print(f"[audio] {src}: done ({time.time()-t0:.1f}s)", flush=True)
    summary = {"elapsed_sec": round(time.time()-t0, 2), "counts": dict(counts), "errors": errors, "files": files_out,
               "total_bytes": sum(x["bytes"] for x in files_out)}
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({"counts": dict(counts), "files": len(files_out), "total_bytes": summary["total_bytes"], "errors": len(errors)}, indent=2))
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
