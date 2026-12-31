#!/usr/bin/env python3
"""Run SaveDump (Mono) on every workspace sample copy and record results.

Inputs are read only from samples/saves and data/characterpack (never from the
live save directory). Outputs go to data/saves and data/characterpack.
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
EXE = os.path.join(ROOT, "scripts", "SaveDump", "SaveDump.exe")
DEPS = os.path.join(ROOT, "runtime", "deps")

SAMPLES = [
    ("samples/saves/CloudData/SavedGame.dat", "data/saves/SavedGame", []),
    ("samples/saves/CloudData/GameUnlocks.dat", "data/saves/GameUnlocks", []),
    ("samples/saves/CloudData/GameSettings.dat", "data/saves/GameSettings", []),
    ("samples/saves/TechSettings.dat", "data/saves/TechSettings", []),
    ("samples/saves/BackupData/BackupSavedGame.dat", "data/saves/BackupSavedGame", []),
    ("samples/saves/BackupData/BackupSavedGame2.dat", "data/saves/BackupSavedGame2", []),
    ("samples/saves/BackupData/BackupGameUnlocks.dat", "data/saves/BackupGameUnlocks", []),
    ("samples/saves/BackupData/BackupGameUnlocks2.dat", "data/saves/BackupGameUnlocks2", []),
    ("samples/saves/BackupData/BackupGameSettings.dat", "data/saves/BackupGameSettings", []),
    ("samples/saves/BackupData/BackupGameSettings2.dat", "data/saves/BackupGameSettings2", []),
    ("samples/saves/BackupData/BackupTechSettings.dat", "data/saves/BackupTechSettings", []),
    ("samples/saves/BackupData/BackupTechSettings2.dat", "data/saves/BackupTechSettings2", []),
]


def main():
    env = dict(os.environ)
    env.pop("MONO_PATH", None)
    env["MONO_PATH"] = DEPS
    results = []
    t0 = time.time()
    for src, outbase, extra in SAMPLES:
        srcp = os.path.join(ROOT, src)
        outjson = os.path.join(ROOT, outbase + ".json")
        outtxt = os.path.join(ROOT, outbase + ".txt")
        if not os.path.isfile(srcp):
            results.append({"source": src, "status": "missing"})
            print("[savedump] MISSING", src, flush=True)
            continue
        cmd = ["mono", EXE] + extra + ["--text", outtxt, srcp, outjson]
        p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        root_type = None
        if p.returncode == 0 and os.path.isfile(outjson):
            try:
                meta = json.load(open(outjson, encoding="utf-8"))
                root_type = meta.get("root_type")
            except Exception:
                pass
        rec = {
            "source": src, "output_json": os.path.relpath(outjson, ROOT),
            "output_txt": os.path.relpath(outtxt, ROOT), "exit_code": p.returncode,
            "root_type": root_type, "json_bytes": os.path.getsize(outjson) if os.path.isfile(outjson) else 0,
            "stdout_tail": p.stdout.strip()[-300:], "stderr_tail": p.stderr.strip()[-300:],
        }
        results.append(rec)
        print(f"[savedump] {src}: rc={p.returncode} root={root_type} bytes={rec['json_bytes']}", flush=True)
    summary = {
        "elapsed_sec": round(time.time() - t0, 2),
        "total": len(results),
        "ok": sum(1 for r in results if r.get("exit_code") == 0),
        "failed": sum(1 for r in results if r.get("exit_code") != 0),
        "results": results,
    }
    out = os.path.join(ROOT, "reports", "save-dump-summary.json")
    keep_old = False
    try:
        prev = json.load(open(out, encoding="utf-8"))
        keep_old = ({k: v for k, v in prev.items() if k != "elapsed_sec"}
                    == {k: v for k, v in summary.items() if k != "elapsed_sec"})
    except Exception:
        keep_old = False
    if not keep_old:
        json.dump(summary, open(out, "w", encoding="utf-8"), indent=2)
    print(f"[savedump] ok={summary['ok']}/{summary['total']}")
    return 0 if summary["failed"] == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
