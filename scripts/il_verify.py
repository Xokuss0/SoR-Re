#!/usr/bin/env python3
"""IL-verify critical code paths with ilspycmd -il.

ilspycmd 9.1 ignores -t when -il is used, so this script disassembles
Assembly-CSharp.dll to IL once, then slices the selected top-level types out of
the assembly IL and checks for expected strings/calls (and required absences).
No game code is executed.
"""
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
GAME = os.environ.get("SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue"))
MANAGED = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Managed")
OUTDIR = os.path.join(ROOT, "analysis", "il-verify")
ASM_IL = os.path.join(OUTDIR, "Assembly-CSharp.il")
SUMMARY = os.path.join(ROOT, "analysis", "il-verify-summary.json")

# (type, required substrings, optional substrings, required-absent substrings)
CHECKS = [
    ("SaveGame", ["SavedGame", "CloudData/", "BackupData/", "BinaryFormatter", "File::Replace", "Temp.dat", "Serialize", "Deserialize"], [], []),
    ("SaveLoad", ["GameSettings", "TechSettings", "BinaryFormatter", "CloudData/"], [], []),
    ("Unlocks", ["GameUnlocks", "BinaryFormatter", "CloudData/"], [], []),
    ("SaveLoadStreaming", ["WorldData.dat", "SaveTileData", "BinaryFormatter"], [], []),
    ("SaveConfigs", ["CloudData/", "ConfigSaveData", "BinaryFormatter", "File::Replace"], [], []),
    ("CharacterCreation", ["CloudData/Characters/", "SaveCharacterData", "BinaryFormatter", "BackupData/"], [], []),
    ("CharacterSelect", ["Bouncer", "Courier", "Alien", "Guard", "Demolitionist", "MechPilot", "AddDLCCharactersSeparate"], [], []),
    ("SteamGog", ["Character Pack/CharacterPack.dat", "File::Exists", "BIsDlcInstalled", "1285810", "1138017190", "IsDlcInstalled", "SteamUGC", "SteamMatchmaking", "SteamFriends", "CampaignData", "ChunkPackData", "SaveCharacterData"], [], []),
    ("GameController", ["DlcInstalled", "dcContent", "usingEosMatchmaking", "networkManagerKCPPrefab", "CharacterSelect"], [], []),
    ("StartScreen", ["MainGame", "LoadSceneAsync"], [], []),
    ("BetweenLevels", ["MainGame", "LoadScene"], [], []),
    ("LoadLevel", ["LoadScene", "BetweenLevels", "SceneManager"], [], []),
    ("ObjectMult", ["CmdAttackMeleeObject", "RpcAttackMeleeObject"], ["RemoteCallHelper", "Mirror.Command", "Mirror.ClientRpc", "Mirror.SyncVar"], []),
]


def slice_type(il, type_name):
    start = re.search(r"^\.class [^\n]* " + re.escape(type_name) + r"\s*$", il, re.M)
    if not start:
        return None
    end_marker = "} // end of class " + type_name
    end = il.find(end_marker, start.end())
    if end == -1:
        return None
    return il[start.start():end + len(end_marker)]


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    # Remove stale per-type dumps from earlier run (wrong full-assembly copies).
    for fn in os.listdir(OUTDIR):
        if fn.endswith(".il") and fn != "Assembly-CSharp.il":
            os.remove(os.path.join(OUTDIR, fn))
    if not (os.path.isfile(ASM_IL) and os.path.getsize(ASM_IL) > 10_000_000):
        print("[il] disassembling Assembly-CSharp.dll ...")
        with open(ASM_IL, "w", encoding="utf-8") as f:
            p = subprocess.run(["ilspycmd", "-il", os.path.join(MANAGED, "Assembly-CSharp.dll")],
                               stdout=f, stderr=subprocess.PIPE, text=True, timeout=900)
        if p.returncode != 0:
            print("ilspycmd failed:", p.stderr[:500])
            return 2
    il = open(ASM_IL, encoding="utf-8", errors="replace").read()
    asm_sha = hashlib.sha256(il.encode("utf-8")).hexdigest()
    results = []
    all_ok = True
    for typ, required, optional, absent in CHECKS:
        chunk = slice_type(il, typ)
        if chunk is None:
            all_ok = False
            results.append({"type": typ, "ok": False, "error": "type block not found in assembly IL"})
            print("FAIL", typ, "not found")
            continue
        out_path = os.path.join(OUTDIR, typ + ".il")
        open(out_path, "w", encoding="utf-8").write(chunk)
        counts = {s: chunk.count(s) for s in required + optional + absent}
        missing = [s for s in required if counts[s] == 0]
        forbidden = [s for s in absent if counts[s] > 0]
        method_checks = {}
        if typ == "SteamGog":
            # CharacterPack.dat path: DlcInstalled must only check existence (no BinaryFormatter).
            m = re.search(r"instance bool DlcInstalled \([\s\S]*?end of method SteamGog::DlcInstalled", chunk)
            dlc = m.group(0) if m else ""
            method_checks["DlcInstalled"] = {
                "found": bool(m), "bytes": len(dlc),
                "has_BinaryFormatter": "BinaryFormatter" in dlc,
                "has_File_Exists": "File::Exists" in dlc,
                "has_CharacterPack_path": "Character Pack/CharacterPack.dat" in dlc,
            }
            if not m or "BinaryFormatter" in dlc:
                forbidden.append("BinaryFormatter in DlcInstalled")
            # CopyWorkshopItems deserializes custom content types.
            m2 = re.search(r"instance void CopyWorkshopItems \([\s\S]*?end of method SteamGog::CopyWorkshopItems", chunk)
            copy = m2.group(0) if m2 else ""
            method_checks["CopyWorkshopItems"] = {
                "found": bool(m2), "bytes": len(copy),
                "has_CampaignData": "CampaignData" in copy,
                "has_ChunkPackData": "ChunkPackData" in copy,
                "has_SaveCharacterData": "SaveCharacterData" in copy,
                "match_counts": {k: len(re.findall(r"castclass " + k, copy)) for k in ("CampaignData", "ChunkPackData", "SaveCharacterData")},
            }
        ok = not missing and not forbidden
        if not ok:
            all_ok = False
        results.append({
            "type": typ, "ok": ok, "il_file": os.path.relpath(out_path, ROOT),
            "il_bytes": len(chunk.encode("utf-8")), "il_sha256": hashlib.sha256(chunk.encode("utf-8")).hexdigest(),
            "required": required, "optional": optional, "required_absent": absent,
            "counts": counts,
            "missing_required": missing, "present_forbidden": forbidden,
            "method_checks": method_checks,
        })
        print(("OK   " if ok else "FAIL ") + typ + " bytes=" + str(len(chunk)) + " missing=" + str(missing) + " forbidden=" + str(forbidden) + " optional=" + str({s: counts[s] for s in optional if counts[s]}))
    summary = {
        "tool": "ilspycmd -il (single assembly disassembly; types sliced by .class block)",
        "assembly_il": os.path.relpath(ASM_IL, ROOT),
        "assembly_il_bytes": os.path.getsize(ASM_IL),
        "assembly_il_sha256": asm_sha,
        "dll_sha256": hashlib.sha256(open(os.path.join(MANAGED, "Assembly-CSharp.dll"), "rb").read()).hexdigest(),
        "types_checked": len(CHECKS),
        "types_ok": sum(1 for r in results if r.get("ok")),
        "results": results,
    }
    json.dump(summary, open(SUMMARY, "w", encoding="utf-8"), indent=2)
    print(f"IL verify: {summary['types_ok']}/{summary['types_checked']} ok")
    return 0 if all_ok else 2


if __name__ == "__main__":
    sys.exit(main())
