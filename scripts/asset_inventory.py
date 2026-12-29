#!/usr/bin/env python3
"""Phase 2: inventory every serialized object in the Unity data folder.

Writes analysis/assets-inventory.csv with columns:
path_id,type,name,source,byte_size,script_class
Also writes analysis/monoscripts.jsonl, reports/inventory-summary.json and
probes CharacterPack.dat (0 Unity objects expected; non-Unity custom format).
"""
import csv
import glob
import json
import os
import struct
import sys
import time
from collections import Counter, defaultdict

import UnityPy

GAME = os.environ.get("SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue"))
DATA = os.path.join(GAME, "StreetsOfRogueLinux_Data")
ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
OUT_CSV = os.path.join(ROOT, "analysis", "assets-inventory.csv")
OUT_MONO = os.path.join(ROOT, "analysis", "monoscripts.jsonl")
OUT_SUMMARY = os.path.join(ROOT, "reports", "inventory-summary.json")
EXPECTED_TOTAL = 181372
EXPECTED_TYPES = {
    "MonoBehaviour": 48751, "GameObject": 33442, "Transform": 26855,
    "MeshFilter": 24182, "MeshRenderer": 24129, "RectTransform": 6587,
    "CanvasRenderer": 5905, "CanvasGroup": 3150, "MonoScript": 2997,
    "Texture2D": 1132, "Sprite": 1082, "BoxCollider2D": 755,
    "AudioClip": 419, "Canvas": 414, "Rigidbody2D": 299,
    "CircleCollider2D": 183, "AnimationClip": 169, "ParticleSystem": 154,
    "Animator": 102, "Material": 53, "Shader": 42, "TextAsset": 31,
    "AnimatorController": 29, "Camera": 24, "Font": 14, "Mesh": 0,
}


def source_files():
    pats = ["globalgamemanagers", "globalgamemanagers.assets", "resources.assets",
            "sharedassets*.assets", "level*"]
    files = []
    for p in pats:
        files.extend(glob.glob(os.path.join(DATA, p)))
    # level* also matches unrelated files; keep files only and exclude dirs
    files = sorted({f for f in files if os.path.isfile(f)})
    return files


def main():
    t0 = time.time()
    files = source_files()
    os.makedirs(os.path.dirname(OUT_CSV), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_SUMMARY), exist_ok=True)

    rows = []
    type_counts = Counter()
    per_source = {}
    script_cache = {}  # (source, file_id, path_id) -> fully-qualified class or ""
    monoscripts = []
    mb_without_script = 0
    mb_missing_script = 0
    mb_script_resolve_fail = 0
    peek_name_fail = 0
    read_errors = []
    resolved_monoscript_keys = set()

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as fc:
        w = csv.writer(fc)
        w.writerow(["path_id", "type", "name", "source", "byte_size", "script_class"])
        for path in files:
            src = os.path.basename(path)
            env = UnityPy.load(path)
            src_counts = Counter()
            objs = list(env.objects)
            for obj in objs:
                tname = obj.type.name
                try:
                    name = obj.peek_name()
                except Exception:
                    name = None
                    peek_name_fail += 1
                if name is None:
                    name = ""
                try:
                    byte_size = int(obj.byte_size)
                except Exception:
                    byte_size = len(obj.get_raw_data())
                script_class = ""
                if tname == "MonoBehaviour":
                    try:
                        head = obj.parse_monobehaviour_head()
                        ptr = head.m_Script
                        if int(ptr.path_id) == 0:
                            mb_missing_script += 1
                        else:
                            key = (src, int(ptr.file_id), int(ptr.path_id))
                            if key in script_cache:
                                script_class = script_cache[key]
                            else:
                                sc = ptr.read()
                                ns = getattr(sc, "m_Namespace", "") or ""
                                cn = getattr(sc, "m_ClassName", "") or ""
                                script_class = f"{ns}.{cn}" if ns else cn
                                script_cache[key] = script_class
                                # key of the actual MonoScript object file
                                try:
                                    sc_src = sc.object_reader.assets_file.name
                                    resolved_monoscript_keys.add((sc_src, int(sc.object_reader.path_id)))
                                except Exception:
                                    pass
                            if not script_class:
                                mb_without_script += 1
                    except Exception as e:
                        mb_script_resolve_fail += 1
                        if len(read_errors) < 50:
                            read_errors.append(f"MB script {src}:{obj.path_id}: {type(e).__name__}: {e}")
                elif tname == "MonoScript":
                    try:
                        sc = obj.read()
                        ns = getattr(sc, "m_Namespace", "") or ""
                        cn = getattr(sc, "m_ClassName", "") or ""
                        full = f"{ns}.{cn}" if ns else cn
                        monoscripts.append({
                            "source": src, "file_id": 0, "path_id": int(obj.path_id),
                            "namespace": ns, "class_name": cn,
                            "assembly": getattr(sc, "m_AssemblyName", "") or "",
                            "full_name": full,
                        })
                    except Exception as e:
                        if len(read_errors) < 50:
                            read_errors.append(f"MonoScript {src}:{obj.path_id}: {type(e).__name__}: {e}")
                rows.append((obj.path_id, tname, name, src, byte_size, script_class))
                w.writerow(rows[-1])
                type_counts[tname] += 1
                src_counts[tname] += 1
            per_source[src] = {"objects": len(objs), "types": dict(sorted(src_counts.items()))}
            print(f"[inventory] {src}: {len(objs)} objects ({time.time()-t0:.1f}s)", flush=True)

    # CharacterPack.dat probe
    cp = os.path.join(GAME, "Character Pack", "CharacterPack.dat")
    probe = {"path": cp, "exists": os.path.isfile(cp)}
    if probe["exists"]:
        raw = open(cp, "rb").read()
        probe.update({"size": len(raw), "first32_hex": raw[:32].hex(), "sha256_prefix": __import__("hashlib").sha256(raw).hexdigest()})
        try:
            cp_env = UnityPy.load(cp)
            cp_objs = list(cp_env.objects)
            probe["unitypy_objects"] = len(cp_objs)
            probe["unitypy_types"] = dict(Counter(o.type.name for o in cp_objs))
        except Exception as e:
            probe["unitypy_error"] = f"{type(e).__name__}: {e}"
        # sanity: file is UTF-16-ish at offset; show strings presence
        probe["utf16_markers"] = [m for m in ("Assembly-CSharp", "CharacterPack.dat", "Character Pack") if m.encode("utf-16-le") in raw]

    summary = {
        "generated_epoch": time.time(),
        "elapsed_sec": round(time.time() - t0, 2),
        "expected_total": EXPECTED_TOTAL,
        "rows": len(rows),
        "total_matches": len(rows) == EXPECTED_TOTAL,
        "type_counts": dict(type_counts.most_common()),
        "expected_type_counts_match": all(type_counts.get(k, 0) == v for k, v in EXPECTED_TYPES.items()),
        "expected_type_detail": {k: {"expected": v, "actual": type_counts.get(k, 0), "match": type_counts.get(k, 0) == v} for k, v in EXPECTED_TYPES.items()},
        "extra_types_not_in_expected_list": {k: v for k, v in type_counts.items() if k not in EXPECTED_TYPES},
        "per_source": per_source,
        "unique_inventory_script_classes": len(set(r[5] for r in rows if r[5])),
        "monoscripts_actual": len(monoscripts),
        "monoscripts_referenced_by_mb": len(resolved_monoscript_keys),
        "monoscripts_unreferenced": sorted(set((m["source"], m["path_id"]) for m in monoscripts) - resolved_monoscript_keys)[:50],
        "mb_missing_script": mb_missing_script,
        "mb_without_script": mb_without_script,
        "mb_script_resolve_fail": mb_script_resolve_fail,
        "peek_name_fail": peek_name_fail,
        "read_errors": read_errors,
        "characterpack_probe": probe,
    }
    with open(OUT_MONO, "w", encoding="utf-8") as f:
        seen = set()
        for m in monoscripts:
            k = (m["source"], m["file_id"], m["path_id"])
            if k in seen:
                continue
            seen.add(k)
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    with open(OUT_SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: summary[k] for k in ("rows", "total_matches", "expected_type_counts_match", "monoscripts_actual", "monoscripts_referenced_by_mb", "mb_missing_script", "mb_without_script", "mb_script_resolve_fail", "peek_name_fail")}, indent=2))
    return 0 if len(rows) == EXPECTED_TOTAL else 1


if __name__ == "__main__":
    sys.exit(main())
