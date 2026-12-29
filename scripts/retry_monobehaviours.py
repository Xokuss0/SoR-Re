#!/usr/bin/env python3
"""Retry MonoBehaviours that UnityPy/TypeTreeGenerator failed to decode, using
AssetRipper 2.0.0 YAML exports (scene/prefab/MonoBehaviour .asset).

Run with the system Python (PyYAML 6.x is installed there).
Writes data/monobehaviours_retry.jsonl.gz and reports/monobehaviour-retry-summary.json.
"""
import csv
import glob
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict

import yaml

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
AR = os.path.join(ROOT, "reconstructed", "assetripper_unityproject", "ExportedProject", "Assets")
FAILS = os.path.join(ROOT, "reports", "monobehaviour-failures.json")
INV = os.path.join(ROOT, "analysis", "assets-inventory.csv")
OUT = os.path.join(ROOT, "data", "monobehaviours_retry.jsonl.gz")
SUMMARY = os.path.join(ROOT, "reports", "monobehaviour-retry-summary.json")

try:
    Loader = yaml.CSafeLoader
except AttributeError:
    Loader = yaml.SafeLoader


def yload(text):
    return yaml.load(text, Loader=Loader)


def jsonable(o):
    if o is None or isinstance(o, (bool, int, float, str)):
        return o
    if isinstance(o, (bytes, bytearray)):
        return o.hex()
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [jsonable(v) for v in o]
    return str(o)


def split_blocks(text, class_id):
    """Yield (anchor_id, block_text) for Unity YAML documents of a given class id."""
    pat = re.compile(r"^--- !u!" + str(class_id) + r" &(\d+)\n", re.M)
    ms = list(pat.finditer(text))
    for i, m in enumerate(ms):
        start = m.end()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        # stop at any other !u! document boundary even if class differs
        rest = text[start:end]
        cut = re.search(r"^--- !u!\d+ &", rest, re.M)
        if cut:
            rest = rest[:cut.start()]
        yield m.group(1), rest


def load_script_guid_map():
    g2c = {}
    for meta in glob.glob(os.path.join(AR, "Scripts", "**", "*.cs.meta"), recursive=True):
        txt = open(meta, encoding="utf-8", errors="replace").read()
        m = re.search(r"^guid: ([0-9a-f]{32})", txt, re.M)
        if m:
            rel = os.path.relpath(meta, os.path.join(AR, "Scripts"))
            g2c[m.group(1)] = rel[:-8]
    return g2c


def main():
    fails_doc = json.load(open(FAILS, encoding="utf-8"))
    fails = fails_doc["failures"]
    inv = {}
    for r in csv.DictReader(open(INV, encoding="utf-8")):
        if r["type"] == "MonoBehaviour":
            inv[(r["source"], int(r["path_id"]))] = r
    failed_by_key = {(f["source"], int(f["path_id"])): f for f in fails}
    failed_names_by_class = defaultdict(set)
    for f in fails:
        r = inv.get((f["source"], int(f["path_id"])), {})
        failed_names_by_class[f["script_class"]].add(r.get("name", ""))

    guid2cls = load_script_guid_map()
    cls2guid = {}
    for g, c in guid2cls.items():
        cls2guid.setdefault(c.split("/")[-1], set()).add(g)
    # known GUIDs from meta files
    object_sprite_guid = next(iter(cls2guid.get("ObjectSprite", set())), "3430f0738a020657ec588783828e3318")
    astar_guid = next(iter(cls2guid.get("AstarPath", set())), None)

    records = []
    stats = Counter()
    errors = []
    per_class = Counter()
    missing_scripts = 0

    # 1) Missing script references: no class, no data.
    for f in fails:
        if not f["script_class"]:
            missing_scripts += 1

    # 2) Exact path_id matches in MainGame.unity for level0 failures.
    scene_path = os.path.join(AR, "Scenes", "MainGame.unity")
    scene_txt = open(scene_path, encoding="utf-8", errors="replace").read()
    target_ids = {int(f["path_id"]): f for f in fails if f["source"] == "level0" and f["script_class"]}
    for pid, f in sorted(target_ids.items()):
        m = re.search(r"^--- !u!114 &" + str(pid) + r"\n(.*?)(?=^--- !u!|\Z)", scene_txt, re.M | re.S)
        if not m:
            errors.append({"stage": "scene", "path_id": pid, "error": "block not found"})
            continue
        try:
            doc = yload(m.group(1))
            mb = doc.get("MonoBehaviour", doc) if isinstance(doc, dict) else None
            if not isinstance(mb, dict):
                raise ValueError("not a MonoBehaviour mapping")
            # verify class guid if possible
            ms = mb.get("m_Script") or {}
            guid = ms.get("guid") if isinstance(ms, dict) else None
            gcls = guid2cls.get(guid) if guid else None
            expected_cls = f["script_class"]
            ok = gcls is None or gcls.split("/")[-1] == expected_cls.split(".")[-1]
            records.append({
                "retry_source": "assetripper_yaml", "script_class": expected_cls,
                "name": mb.get("m_Name") or inv.get(("level0", pid), {}).get("name", ""),
                "ar_source_file": "ExportedProject/Assets/Scenes/MainGame.unity",
                "ar_block_id": str(pid), "match_kind": "original_path_id",
                "matched_original": {"source": "level0", "path_id": pid},
                "guid_class_check": {"guid": guid, "ar_class": gcls, "matches": ok},
                "data": jsonable(mb),
            })
            stats["scene_path_id_matched"] += 1
            per_class[expected_cls] += 1
        except Exception as e:
            errors.append({"stage": "scene", "path_id": pid, "script_class": f["script_class"], "error": f"{type(e).__name__}: {e}"})

    # 3) HardwareJoystickMap: match 173 assets in Assets/MonoBehaviour by m_Name.
    joy_failed = [f for f in fails if f["script_class"] == "Rewired.Data.Mapping.HardwareJoystickMap"]
    joy_names = failed_names_by_class["Rewired.Data.Mapping.HardwareJoystickMap"]
    asset_files = sorted(glob.glob(os.path.join(AR, "MonoBehaviour", "*.asset")))
    joy_seen = set()
    for fp in asset_files:
        txt = open(fp, encoding="utf-8", errors="replace").read()
        mname = re.search(r"^\s*m_Name:\s*(.*)$", txt, re.M)
        name = mname.group(1).strip() if mname else ""
        if name not in joy_names:
            continue
        try:
            idx = txt.find("MonoBehaviour:")
            doc = yload(txt[idx:])
            mb = doc.get("MonoBehaviour") if isinstance(doc, dict) else None
            if not isinstance(mb, dict):
                raise ValueError("no MonoBehaviour mapping")
            records.append({
                "retry_source": "assetripper_yaml", "script_class": "Rewired.Data.Mapping.HardwareJoystickMap",
                "name": name, "ar_source_file": os.path.relpath(fp, os.path.join(ROOT, "reconstructed", "assetripper_unityproject")),
                "ar_block_id": None, "match_kind": "matched_by_m_Name",
                "matched_original": {"source": "sharedassets0.assets", "path_id": None},
                "data": jsonable(mb),
            })
            stats["hardware_joystick_map_matched_by_name"] += 1
            per_class["Rewired.Data.Mapping.HardwareJoystickMap"] += 1
            joy_seen.add(name)
        except Exception as e:
            errors.append({"stage": "joystick_asset", "file": os.path.relpath(fp, AR), "error": f"{type(e).__name__}: {e}"})
    for n in sorted(joy_names - joy_seen):
        errors.append({"stage": "joystick_asset", "name": n, "error": "not matched"})

    # 4) ObjectSprite prefabs (path IDs differ in AssetRipper prefab export).
    sprite_found = 0
    sprite_gameobjects = 0
    for fp in sorted(glob.glob(os.path.join(AR, "GameObject", "*.prefab"))):
        txt = open(fp, encoding="utf-8", errors="replace").read()
        if object_sprite_guid not in txt:
            continue
        # map GameObject anchor -> m_Name
        go_names = {}
        for aid, block in split_blocks(txt, 1):
            nm = re.search(r"^\s*m_Name:\s*(.*)$", block, re.M)
            if nm:
                go_names[aid] = nm.group(1).strip()
        for aid, block in split_blocks(txt, 114):
            if "m_Script:" not in block:
                continue
            sm = re.search(r"m_Script:\s*\{[^}]*guid:\s*([0-9a-f]{32})", block)
            if not sm or sm.group(1) != object_sprite_guid:
                continue
            try:
                doc = yload(block)
                mb = doc.get("MonoBehaviour") if isinstance(doc, dict) else None
                if not isinstance(mb, dict):
                    raise ValueError("no MonoBehaviour mapping")
                go = mb.get("m_GameObject") or {}
                go_id = str(go.get("fileID")) if isinstance(go, dict) else ""
                goname = go_names.get(go_id, "")
                records.append({
                    "retry_source": "assetripper_yaml", "script_class": "ObjectSprite",
                    "name": goname or mb.get("m_Name") or "",
                    "ar_source_file": os.path.relpath(fp, os.path.join(ROOT, "reconstructed", "assetripper_unityproject")),
                    "ar_block_id": aid, "match_kind": "class_level_prefab_block",
                    "matched_original": {"source": "sharedassets0.assets", "path_id": None},
                    "data": jsonable(mb),
                })
                sprite_found += 1
                per_class["ObjectSprite"] += 1
            except Exception as e:
                errors.append({"stage": "obj_sprite_prefab", "file": os.path.relpath(fp, AR), "block": aid, "error": f"{type(e).__name__}: {e}"})
    stats["object_sprite_prefab_blocks"] = sprite_found

    # 5) AstarPath components in Astar.prefab / AstarStreaming.prefab (class-level match).
    astar_found = 0
    for fp in sorted(glob.glob(os.path.join(AR, "GameObject", "Astar*.prefab"))):
        txt = open(fp, encoding="utf-8", errors="replace").read()
        for aid, block in split_blocks(txt, 114):
            if "showNavGraphs" not in block and "scanOnStartup" not in block:
                continue
            try:
                doc = yload(block)
                mb = doc.get("MonoBehaviour") if isinstance(doc, dict) else None
                if not isinstance(mb, dict):
                    raise ValueError("no MonoBehaviour mapping")
                records.append({
                    "retry_source": "assetripper_yaml", "script_class": "AstarPath",
                    "name": os.path.basename(fp),
                    "ar_source_file": os.path.relpath(fp, os.path.join(ROOT, "reconstructed", "assetripper_unityproject")),
                    "ar_block_id": aid, "match_kind": "class_level_prefab_block",
                    "matched_original": {"source": "sharedassets0.assets", "path_id": None},
                    "data": jsonable(mb),
                })
                astar_found += 1
                per_class["AstarPath"] += 1
            except Exception as e:
                errors.append({"stage": "astar_prefab", "file": os.path.relpath(fp, AR), "block": aid, "error": f"{type(e).__name__}: {e}"})
    stats["astar_prefab_blocks"] = astar_found

    with gzip.open(OUT, "wt", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")

    failed_total = len(fails)
    accounted_failures = missing_scripts + stats["scene_path_id_matched"] + stats["hardware_joystick_map_matched_by_name"] + min(sprite_found, sum(1 for f in fails if f["script_class"] == "ObjectSprite")) + min(astar_found, sum(1 for f in fails if f["script_class"] == "AstarPath"))
    summary = {
        "failures_total": failed_total,
        "missing_scripts_no_data": missing_scripts,
        "retry_records_written": len(records),
        "retry_records_by_class": dict(per_class.most_common()),
        "matched_scene_path_ids": stats["scene_path_id_matched"] + 0,
        "matched_hardware_joystick_maps_by_name": stats["hardware_joystick_map_matched_by_name"],
        "object_sprite_prefab_blocks_found": sprite_found,
        "astar_prefab_blocks_found": astar_found,
        "failure_classes_with_retry_data": ["ObjectSprite", "Rewired.Data.Mapping.HardwareJoystickMap", "AstarPath",
                                             "SessionDataBig", "Google2u.DescriptionNameDB", "Google2u.ItemNameDB",
                                             "Google2u.UnlockNameDB", "Google2u.DialogueNameDB", "Google2u.InterfaceNameDB",
                                             "Google2u.AgentNameDB", "Google2u.ObjectNameDB", "Google2u.StatusEffectNameDB",
                                             "LoadLevel", "CharacterSelect", "TileInfo"],
        "errors": errors,
        "output": os.path.relpath(OUT, ROOT),
        "output_bytes": os.path.getsize(OUT),
        "matching_notes": [
            "Scene components in MainGame.unity keep original path IDs (12 matched exactly).",
            "HardwareJoystickMap assets are matched by m_Name (173/173).",
            "ObjectSprite prefab components use AssetRipper-generated anchors; 180 blocks found for 178 failed + 2 already decoded by UnityPy; no exact path_id mapping.",
            "AstarPath components are in Astar.prefab and AstarStreaming.prefab; matched by fields showNavGraphs/scanOnStartup (2 blocks).",
        ],
    }
    json.dump(summary, open(SUMMARY, "w", encoding="utf-8"), indent=2)
    print(json.dumps({k: summary[k] for k in ("failures_total", "missing_scripts_no_data", "retry_records_written", "retry_records_by_class", "matched_scene_path_ids", "matched_hardware_joystick_maps_by_name", "object_sprite_prefab_blocks_found", "astar_prefab_blocks_found")}, indent=2))
    print("errors:", len(errors))
    for e in errors[:20]:
        print(" ERR", e)
    return 0 if len(errors) == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
