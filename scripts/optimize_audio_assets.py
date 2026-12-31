#!/usr/bin/env python3
"""Shrink long ADPCM AudioClip imports without removing any sound.

Analysis of the 176 MB Linux build showed 419 AudioClips in
sharedassets0.resource (70,633,376 bytes): 61 music/long clips already use
Vorbis at lowest quality (40,007,232 bytes), while 358 shorter clips use
ADPCM (30,626,144 bytes).  The 70 ADPCM clips lasting 2 seconds or more
(ambience loops, alarms, long effects) account for 19,688,448 bytes.

This script rewrites only the import settings of those long ADPCM clips in
the staged working copy: compressionFormat ADPCM -> Vorbis, quality 0.5,
keeping loadType (CompressedInMemory) and preloadAudioData unchanged.  No
sound is deleted, no source WAV is modified, and short frequent SFX keep
ADPCM.  The transform is idempotent and is called by
complete_unity_project.py so a fresh staging gets the same settings.
"""
import glob
import hashlib
import json
import os
import re
import struct
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK_DEFAULT = os.path.join(ROOT, "runtime", "unity-project", "ExportedProject")
REPORT = os.path.join(ROOT, "reports", "audio-optimization.json")

ADPCM = 2
VORBIS = 1
MIN_DURATION_SECONDS = 2.0
TARGET_QUALITY = "0.5"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def wav_info(path):
    """Return (format_tag, channels, sample_rate, bits, duration_seconds)."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as f:
            head = f.read(12)
            if len(head) < 12 or head[:4] not in (b"RIFF", b"RIFX") or head[8:12] != b"WAVE":
                return None
            fmt = None
            data_size = None
            while True:
                ch = f.read(8)
                if len(ch) < 8:
                    break
                cid, csz = ch[:4], struct.unpack("<I", ch[4:8])[0]
                if cid == b"fmt " and csz >= 16:
                    raw = f.read(csz)
                    fmt = struct.unpack("<HHIIHH", raw[:16])
                elif cid == b"data":
                    data_size = min(csz, max(0, size - f.tell()))
                    break
                else:
                    f.seek(csz + (csz & 1), 1)
            if fmt is None or data_size is None:
                return None
            tag, channels, rate, byte_rate, block_align, bits = fmt
            if byte_rate <= 0:
                byte_rate = rate * block_align
            if byte_rate <= 0:
                return None
            return {
                "format_tag": tag,
                "channels": channels,
                "sample_rate": rate,
                "bits": bits,
                "byte_rate": byte_rate,
                "data_bytes": data_size,
                "duration_seconds": round(data_size / float(byte_rate), 4),
            }
    except Exception:
        return None


def _default_settings_match(meta_text, key):
    m = re.search(r"(?ms)^  defaultSettings:\n(.*?)(?=^  platformSettingOverrides:)", meta_text)
    if not m:
        return None
    block = m.group(1)
    km = re.search(r"(?m)^    " + re.escape(key) + r":\s*([^\s#]+)\s*$", block)
    if not km:
        return None
    return block, km, m.start(1), m.end(1)


def meta_settings(meta_text):
    out = {}
    for key in ("compressionFormat", "quality", "loadType", "preloadAudioData", "sampleRateSetting"):
        found = _default_settings_match(meta_text, key)
        out[key] = found[1].group(1) if found else None
    return out


def set_default_settings(meta_text, updates):
    m = re.search(r"(?ms)^  defaultSettings:\n(.*?)(?=^  platformSettingOverrides:)", meta_text)
    if not m:
        return meta_text, False
    block = m.group(1)
    new_block = block
    for key, value in updates.items():
        new_block, count = re.subn(r"(?m)^    " + re.escape(key) + r":\s*[^\s#]+\s*$",
                                   "    %s: %s" % (key, value), new_block, count=1)
        if count != 1:
            raise ValueError("could not update %s in defaultSettings" % key)
    if new_block == block:
        return meta_text, False
    return meta_text[:m.start(1)] + new_block + meta_text[m.end(1):], True


def optimize_audio_assets(work_root=None, write_report=True):
    work_root = work_root or WORK_DEFAULT
    clip_dir = os.path.join(work_root, "Assets", "AudioClip")
    errors = []
    converted = []
    already = []
    skipped_short_adpcm = 0
    other_vorbis = []
    wav_bytes = 0
    audio_meta_count = 0
    if not os.path.isdir(clip_dir):
        return {"status": "failed", "errors": ["AudioClip directory missing: " + clip_dir]}

    for meta_path in sorted(glob.glob(os.path.join(clip_dir, "*.wav.meta"))):
        audio_meta_count += 1
        name = os.path.basename(meta_path)[:-len(".wav.meta")]
        wav_path = meta_path[:-len(".meta")]
        try:
            with open(meta_path, "r", encoding="utf-8", newline="") as f:
                meta_text = f.read()
        except Exception as exc:
            errors.append("%s: cannot read meta: %s" % (name, exc))
            continue
        settings = meta_settings(meta_text)
        if settings.get("compressionFormat") is None:
            errors.append("%s: defaultSettings compressionFormat not found" % name)
            continue
        info = wav_info(wav_path) if os.path.isfile(wav_path) else None
        duration = info["duration_seconds"] if info else None
        # Original music/long Vorbis clips use loadType 2 (Streaming), quality 0.
        is_original_vorbis = (settings["compressionFormat"] == str(VORBIS)
                              and settings["quality"] == "0")
        is_optimized = (settings["compressionFormat"] == str(VORBIS)
                        and settings["quality"] == TARGET_QUALITY)
        if is_original_vorbis:
            if info:
                wav_bytes += info["data_bytes"]
            other_vorbis.append({"name": name, "duration_seconds": duration,
                                 "wav_bytes": info["data_bytes"] if info else None})
            continue
        if is_optimized:
            if duration is not None:
                already.append({
                    "name": name,
                    "duration_seconds": duration,
                    "source_bytes": os.path.getsize(wav_path) if os.path.isfile(wav_path) else None,
                    "source_format_tag": info["format_tag"] if info else None,
                    "source_channels": info["channels"] if info else None,
                    "source_sample_rate": info["sample_rate"] if info else None,
                    "loadType": settings["loadType"],
                    "preloadAudioData": settings["preloadAudioData"],
                    "meta_sha256": hashlib.sha256(meta_text.encode("utf-8")).hexdigest(),
                    "status": "already_applied",
                })
            continue
        if settings["compressionFormat"] != str(ADPCM):
            continue
        if duration is None:
            errors.append("%s: cannot read WAV duration" % name)
            continue
        if duration < MIN_DURATION_SECONDS:
            skipped_short_adpcm += 1
            continue
        entry = {
            "name": name,
            "duration_seconds": duration,
            "source_bytes": os.path.getsize(wav_path) if os.path.isfile(wav_path) else None,
            "source_format_tag": info["format_tag"],
            "source_channels": info["channels"],
            "source_sample_rate": info["sample_rate"],
            "loadType": settings["loadType"],
            "preloadAudioData": settings["preloadAudioData"],
            "meta_before_sha256": hashlib.sha256(meta_text.encode("utf-8")).hexdigest(),
        }
        try:
            new_text, changed = set_default_settings(meta_text, {
                "compressionFormat": str(VORBIS),
                "quality": TARGET_QUALITY,
            })
        except Exception as exc:
            errors.append("%s: %s" % (name, exc))
            continue
        if changed:
            with open(meta_path, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            entry["status"] = "converted"
            entry["meta_after_sha256"] = hashlib.sha256(new_text.encode("utf-8")).hexdigest()
            converted.append(entry)
        else:
            entry["status"] = "already_applied"
            already.append(entry)

    payload = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "passed" if not errors else "failed",
        "errors": errors,
        "policy": {
            "source_codec": "ADPCM",
            "target_codec": "Vorbis",
            "target_quality": float(TARGET_QUALITY),
            "min_duration_seconds": MIN_DURATION_SECONDS,
            "preserve_load_type": True,
            "preserve_preload_audio_data": True,
            "preserve_source_wav": True,
            "delete_sounds": False,
            "note": "ADPCM -> Vorbis only for clips lasting >= 2.0 s; short SFX stay ADPCM; original 61 Vorbis clips (quality 0, Streaming) are untouched.",
        },
        "audio_metas_total": audio_meta_count,
        "converted_this_run": len(converted),
        "already_optimized": len(already),
        "converted_clips_total": len(converted) + len(already),
        "converted": converted,
        "already_optimized_clips": already,
        "skipped_short_adpcm_count": skipped_short_adpcm,
        "original_vorbis_count": len(other_vorbis),
        "original_vorbis_wav_bytes": wav_bytes,
    }
    if write_report:
        keep_old = False
        try:
            prev = json.load(open(REPORT, encoding="utf-8"))
            strip = lambda d: {k: v for k, v in d.items() if k != "generated_at_utc"}
            keep_old = strip(prev) == strip(payload)
        except Exception:
            keep_old = False
        if not keep_old:
            os.makedirs(os.path.dirname(REPORT), exist_ok=True)
            with open(REPORT, "w", encoding="utf-8", newline="\n") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)
                f.write("\n")
    return payload


def main():
    payload = optimize_audio_assets()
    print("audio optimization: status=%s converted_this_run=%d converted_total=%d skipped_short_adpcm=%d errors=%d" % (
        payload["status"], payload["converted_this_run"], payload["converted_clips_total"],
        payload.get("skipped_short_adpcm_count", 0), len(payload.get("errors", []))))
    for e in payload.get("errors", []):
        print("error: " + e, file=sys.stderr)
    return 0 if payload["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
