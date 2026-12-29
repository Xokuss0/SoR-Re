#!/usr/bin/env python3
"""Phase 2: decode every MonoBehaviour with TypeTreeGenerator + UnityPy.

Writes data/monobehaviours.jsonl.gz and reports/monobehaviour-failures.json.
"""
import base64
import glob
import gzip
import json
import os
import sys
import time
from collections import Counter

import UnityPy
from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator

GAME = os.environ.get("SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue"))
DATA = os.path.join(GAME, "StreetsOfRogueLinux_Data")
ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
OUT = os.path.join(ROOT, "data", "monobehaviours.jsonl.gz")
FAILS = os.path.join(ROOT, "reports", "monobehaviour-failures.json")


def source_files():
    pats = ["globalgamemanagers", "globalgamemanagers.assets", "resources.assets",
            "sharedassets*.assets", "level*"]
    files = []
    for p in pats:
        files.extend(glob.glob(os.path.join(DATA, p)))
    return sorted({f for f in files if os.path.isfile(f)})


def jsonable(o, depth=0):
    if o is None or isinstance(o, (bool, int, float, str)):
        return o
    if isinstance(o, (bytes, bytearray)):
        if len(o) > 4096:
            return {"__bytes_len__": len(o), "__b64_head__": base64.b64encode(bytes(o[:256])).decode()}
        return {"__bytes_b64__": base64.b64encode(bytes(o)).decode()}
    if isinstance(o, dict):
        return {str(k): jsonable(v, depth + 1) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [jsonable(v, depth + 1) for v in o]
    if hasattr(o, "path_id") and hasattr(o, "assetsfile"):
        return {"__pptr__": [getattr(o, "file_id", None), getattr(o, "path_id", None)]}
    return str(o)


def main():
    t0 = time.time()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    os.makedirs(os.path.dirname(FAILS), exist_ok=True)
    gen = TypeTreeGenerator("2022.3.60f1")
    gen.load_local_dll_folder(os.path.join(DATA, "Managed"))
    print(f"[mb] dlls loaded {len(gen.get_loaded_dll_names())} ({time.time()-t0:.1f}s)", flush=True)

    total = ok = 0
    fails = []
    fail_by_class = Counter()
    script_cache = {}
    per_source = {}

    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=6) as out:
        for path in source_files():
            src = os.path.basename(path)
            env = UnityPy.load(path)
            env.typetree_generator = gen
            src_total = src_ok = 0
            for obj in env.objects:
                if obj.type.name != "MonoBehaviour":
                    continue
                total += 1
                src_total += 1
                cls = ""
                asm = ""
                try:
                    head = obj.parse_monobehaviour_head()
                    ptr = head.m_Script
                    key = (src, int(ptr.file_id), int(ptr.path_id))
                    if key in script_cache:
                        cls, asm = script_cache[key]
                    else:
                        sc = ptr.read()
                        ns = getattr(sc, "m_Namespace", "") or ""
                        cn = getattr(sc, "m_ClassName", "") or ""
                        cls = f"{ns}.{cn}" if ns else f"{cn}"
                        asm = getattr(sc, "m_AssemblyName", "") or ""
                        script_cache[key] = (cls, asm)
                    data = obj.parse_as_dict()
                    rec = {
                        "source": src,
                        "path_id": obj.path_id,
                        "name": head.m_Name or data.get("m_Name") or "",
                        "script_class": cls,
                        "script_assembly": asm,
                        "data": jsonable(data),
                    }
                    out.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
                    ok += 1
                    src_ok += 1
                except Exception as e:
                    msg = f"{type(e).__name__}: {str(e)[:400]}"
                    fails.append({"source": src, "path_id": obj.path_id, "script_class": cls, "error": msg})
                    fail_by_class[f"{cls} :: {msg[:120]}"] += 1
            per_source[src] = {"total": src_total, "ok": src_ok}
            print(f"[mb] {src}: {src_ok}/{src_total} ({time.time()-t0:.1f}s)", flush=True)

    summary = {
        "elapsed_sec": round(time.time() - t0, 2),
        "total_monobehaviours": total,
        "decoded": ok,
        "failed": len(fails),
        "per_source": per_source,
        "fail_by_class": dict(fail_by_class.most_common()),
        "failures": fails,
        "output": OUT,
        "output_bytes": os.path.getsize(OUT) if os.path.exists(OUT) else 0,
    }
    with open(FAILS, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(f"[mb] total={total} decoded={ok} failed={len(fails)} out={os.path.getsize(OUT)} bytes elapsed={time.time()-t0:.1f}s")
    for k, v in list(fail_by_class.items())[:15]:
        print(" FAIL", v, k)
    return 0 if ok == total else 2


if __name__ == "__main__":
    sys.exit(main())
