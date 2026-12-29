#!/usr/bin/env python3
"""Phase 2: extract textures, sprites, text and fonts using UnityPy.

Audio is extracted by extract_audio.py in its own process (FMOD is affected by
image decoding state in the same process). Output layout:
assets/<kind>/<source>/<safe_name>__<path_id>.<ext>
Writes reports/asset-extraction-summary.json. Read-only on the game folder.
"""
import glob
import io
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
SUMMARY = os.path.join(ROOT, "reports", "asset-extraction-summary.json")

SAFE = re.compile(r"[^A-Za-z0-9_.\-]+")


def safe(name: str) -> str:
    s = SAFE.sub("_", name or "unnamed").strip("_") or "unnamed"
    return s[:120]


def source_files():
    pats = ["globalgamemanagers", "globalgamemanagers.assets", "resources.assets",
            "sharedassets*.assets", "level*"]
    files = []
    for p in pats:
        files.extend(glob.glob(os.path.join(DATA, p)))
    return sorted({f for f in files if os.path.isfile(f)})


def main():
    t0 = time.time()
    files = source_files()
    counts = Counter()
    errors = []
    font_atlases = []
    unreadable_textures = []
    unique_hashes = {}
    seen_bytes = set()

    for path in files:
        src = os.path.basename(path)
        env = UnityPy.load(path)
        for obj in env.objects:
            t = obj.type.name
            if t not in ("Texture2D", "Sprite", "TextAsset", "Font"):
                continue
            pid = obj.path_id
            try:
                d = obj.read()
                name = getattr(d, "m_Name", "") or "unnamed"
                if t == "Texture2D":
                    # 14 runtime-generated font atlas placeholders have 0x0 size and no
                    # pixel payload (empty StreamingInfo); they cannot be decoded.
                    w = getattr(d, "m_Width", None)
                    h = getattr(d, "m_Height", None)
                    complete = getattr(d, "m_CompleteImageSize", 0)
                    stream = getattr(d, "m_StreamData", None)
                    stream_size = getattr(stream, "size", 0) if stream is not None else 0
                    if not w or not h or (complete == 0 and stream_size == 0):
                        unreadable_textures.append({"source": src, "path_id": pid, "name": name, "width": w, "height": h, "complete_image_size": complete, "stream_size": stream_size})
                        counts["Texture2D_unreadable_placeholder"] += 1
                        continue
                    outdir = os.path.join(ASSETS, "textures", src)
                    os.makedirs(outdir, exist_ok=True)
                    outp = os.path.join(outdir, f"{safe(name)}__{pid}.png")
                    d.image.save(outp)
                    counts["Texture2D"] += 1
                elif t == "Sprite":
                    outdir = os.path.join(ASSETS, "sprites", src)
                    os.makedirs(outdir, exist_ok=True)
                    outp = os.path.join(outdir, f"{safe(name)}__{pid}.png")
                    d.image.save(outp)
                    counts["Sprite"] += 1
                elif t == "AudioClip":
                    outdir = os.path.join(ASSETS, "audio", src)
                    os.makedirs(outdir, exist_ok=True)
                    samples = getattr(d, "samples", {}) or {}
                    if not samples:
                        # fallback: raw audio data if exposed
                        raise RuntimeError("no samples in AudioClip")
                    multi = len(samples) > 1
                    for idx, (sname, sample) in enumerate(samples.items()):
                        ext = os.path.splitext(str(sname))[1].lstrip(".") or getattr(sample, "extension", None) or "wav"
                        if ext.startswith("."):
                            ext = ext[1:]
                        suffix = f"_{idx}_{safe(os.path.splitext(str(sname))[0])}" if multi else ""
                        outp = os.path.join(outdir, f"{safe(name)}__{pid}{suffix}.{ext}")
                        with open(outp, "wb") as f:
                            f.write(bytes(sample))
                    counts["AudioClip"] += 1
                elif t == "TextAsset":
                    outdir = os.path.join(ASSETS, "text", src)
                    os.makedirs(outdir, exist_ok=True)
                    raw = d.m_Script
                    if isinstance(raw, str):
                        raw = raw.encode("utf-8")
                    raw = bytes(raw)
                    try:
                        raw.decode("utf-8")
                        ext = "txt"
                    except UnicodeDecodeError:
                        raw = raw.decode("latin-1").encode("utf-8")
                        ext = "txt"
                    outp = os.path.join(outdir, f"{safe(name)}__{pid}.{ext}")
                    with open(outp, "wb") as f:
                        f.write(raw)
                    counts["TextAsset"] += 1
                elif t == "Font":
                    outdir = os.path.join(ASSETS, "fonts", src)
                    os.makedirs(outdir, exist_ok=True)
                    raw = getattr(d, "m_FontData", None)
                    if raw is None:
                        raw = b""
                    raw = bytes(raw)
                    ext = "ttf" if raw[:4] in (b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"true") else "fontdata"
                    outp = os.path.join(outdir, f"{safe(name)}__{pid}.{ext}")
                    with open(outp, "wb") as f:
                        f.write(raw)
                    counts["Font"] += 1
                    # record font atlas candidates: fonts often reference a texture
                    font_atlases.append({"source": src, "path_id": pid, "name": name, "fontdata_bytes": len(raw), "ext": ext})
            except Exception as e:
                err = {"source": src, "path_id": pid, "type": t, "error": f"{type(e).__name__}: {e}"}
                if counts[f"{t}_ERROR"] < 3:
                    err["traceback"] = traceback.format_exc()
                errors.append(err)
                counts[f"{t}_ERROR"] += 1
        print(f"[extract] {src}: done ({time.time()-t0:.1f}s)", flush=True)

    summary = {
        "elapsed_sec": round(time.time() - t0, 2),
        "counts": dict(counts),
        "errors": errors,
        "unreadable_textures": unreadable_textures,
        "audio_note": "AudioClips are extracted by scripts/extract_audio.py",
        "fonts": font_atlases,
        "output_dirs": {k: len(glob.glob(os.path.join(ASSETS, k, "*", "*"))) for k in ("textures", "sprites", "audio", "text", "fonts")},
    }
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: summary[k] for k in ("elapsed_sec", "counts", "output_dirs")}, indent=2))
    print("errors:", len(errors))
    for e in errors[:20]:
        print(" ERR", e)
    return 0 if not [e for e in errors] else 2


if __name__ == "__main__":
    sys.exit(main())
