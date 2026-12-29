#!/usr/bin/env python3
"""Phase 2: extract typed ScriptableObjects and data tables from decoded
MonoBehaviours + AssetRipper retry records.

Outputs:
- data/scriptableobjects.jsonl.gz  (all ScriptableObject-derived instances)
- data/tables/<Class>.json         (per-class instances or Google2u rows)
- data/data-tables-summary.json
Also builds analysis/save-schema.json (serializable save/custom-content types).
"""
import collections
import glob
import gzip
import json
import os
import re
import sys

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
ROOT_CI = os.path.join(ROOT, "analysis", "code-index.jsonl")
MB = os.path.join(ROOT, "data", "monobehaviours.jsonl.gz")
RETRY = os.path.join(ROOT, "data", "monobehaviours_retry.jsonl.gz")


def load_index():
    types = {}
    by_full = collections.defaultdict(list)
    for line in open(ROOT_CI, encoding="utf-8"):
        r = json.loads(line)
        types[(r["assembly"], r["full_name"])] = r
        by_full[r["full_name"]].append(r)
    return types, by_full


def derive_so_classes(types, by_full):
    def find_base(asm, b):
        if (asm, b) in types:
            return types[(asm, b)]
        if by_full.get(b):
            return by_full[b][0]
        return None

    def is_so(asm, full):
        cur = types.get((asm, full))
        seen = set()
        while cur:
            b = cur.get("base") or ""
            if b in ("UnityEngine.ScriptableObject", "ScriptableObject"):
                return True
            if not b or b in ("System.Object", "UnityEngine.Object", "UnityEngine.MonoBehaviour", "MonoBehaviour"):
                return False
            if b in seen:
                return False
            seen.add(b)
            cur = find_base(asm, b)
        return False

    return [r for r in types.values() if r["kind"] == "class" and is_so(r["assembly"], r["full_name"])], is_so


def sanitize(name):
    return re.sub(r"[^A-Za-z0-9_.-]", "_", name)


def main():
    os.makedirs(os.path.join(ROOT, "data", "tables"), exist_ok=True)
    types, by_full = load_index()
    so_classes, is_so = derive_so_classes(types, by_full)
    so_names = {r["full_name"] for r in so_classes}
    counts = collections.Counter()
    retry_counts = collections.Counter()
    instances = collections.defaultdict(list)

    out_jsonl = os.path.join(ROOT, "data", "scriptableobjects.jsonl.gz")
    with gzip.open(out_jsonl, "wt", encoding="utf-8", compresslevel=6) as out:
        for line in gzip.open(MB, "rt", encoding="utf-8"):
            rec = json.loads(line)
            if rec["script_class"] in so_names:
                counts[rec["script_class"]] += 1
                instances[rec["script_class"]].append({"source": rec["source"], "path_id": rec["path_id"], "name": rec["name"], "script_class": rec["script_class"], "data": rec["data"]})
                out.write(line)
        for line in gzip.open(RETRY, "rt", encoding="utf-8"):
            rec = json.loads(line)
            if rec["script_class"] in so_names:
                retry_counts[rec["script_class"]] += 1
                slim = {k: v for k, v in rec.items() if k not in ("data",)}
                row = dict(slim)
                row["name"] = rec.get("name", "")
                row["data"] = rec.get("data")
                instances[rec["script_class"]].append(row)
                out.write(json.dumps({"source": "assetripper_yaml", "path_id": None, "name": rec.get("name", ""), "script_class": rec["script_class"], "retry": slim, "data": rec["data"]}, ensure_ascii=False, separators=(",", ":")) + "\n")

    # Per-class files for ScriptableObjects with instances.
    table_files = []
    for cls, rows in sorted(instances.items()):
        if not rows:
            continue
        short = sanitize(cls.split(".")[-1])
        fn = os.path.join(ROOT, "data", "tables", short + ".json")
        payload = {"class": cls, "instances": len(rows), "records": rows}
        if cls == "Rewired.Data.Mapping.HardwareJoystickMap":
            # summarise huge nested Rewired structure by name/guid plus keep first full record separately
            payload = {"class": cls, "instances": len(rows),
                       "summary": [{"name": r.get("name"), "controllerName": (r.get("data") or {}).get("controllerName"),
                                    "controllerGuid": (r.get("data") or {}).get("controllerGuid"),
                                    "source": r.get("ar_source_file") or r.get("source")} for r in rows]}
            fn = os.path.join(ROOT, "data", "tables", "HardwareJoystickMap-index.json")
        json.dump(payload, open(fn, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
        table_files.append(os.path.relpath(fn, ROOT))

    # Extra retry tables: Google2u databases + scene config components.
    extra = {}
    for line in gzip.open(RETRY, "rt", encoding="utf-8"):
        rec = json.loads(line)
        cls = rec["script_class"]
        if cls.startswith("Google2u."):
            data = rec["data"]
            rows = data.get("Rows")
            rownames = data.get("rowNames")
            fn = os.path.join(ROOT, "data", "tables", sanitize(cls.split(".")[-1]) + ".json")
            json.dump({"class": cls, "ar_source_file": rec["ar_source_file"], "ar_block_id": rec["ar_block_id"],
                       "row_count": len(rows) if isinstance(rows, list) else None,
                       "rowNames_type": type(rownames).__name__,
                       "Rows": rows, "rowNames": rownames},
                      open(fn, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            table_files.append(os.path.relpath(fn, ROOT))
            extra[cls] = {"source": "assetripper_yaml", "rows": len(rows) if isinstance(rows, list) else None,
                          "fields": list(data.keys()), "file": os.path.relpath(fn, ROOT)}
        elif cls in ("SessionDataBig", "LoadLevel", "CharacterSelect", "TileInfo"):
            fn = os.path.join(ROOT, "data", "tables", sanitize(cls) + ".json")
            json.dump({"class": cls, "ar_source_file": rec["ar_source_file"], "ar_block_id": rec["ar_block_id"],
                       "data": rec["data"]}, open(fn, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            table_files.append(os.path.relpath(fn, ROOT))
            extra[cls] = {"source": "assetripper_yaml", "fields": len(rec["data"]), "file": os.path.relpath(fn, ROOT)}

    # ---- save/custom-content schema from CodeIndex ----
    wanted_roots = ["SaveGameData", "UnlockSaveData", "SettingsSaveData", "TechSettingsSaveData",
                    "SaveTileData", "SaveCharacterData", "ChunkPackData", "ChunkData", "EndStats",
                    "Color32Light", "InvItemLight", "StatusEffectLight", "Trait", "SyringeReference",
                    "RandomList", "RandomElement", "CharacterPackData", "CampaignData", "LevelData", "ConfigSaveData", "WorldDataWall", "WorldDataFloor", "WorldDataObject", "WorldDataAgent", "WorldDataItem", "WorldDataLight", "QuestLight", "AgentRels", "HighScore", "SpawnerBasic", "Unlock"]
    # Add nested field types referenced by roots recursively (simple transitive closure on indexed type names)
    by_simple = collections.defaultdict(list)
    for r in types.values():
        by_simple[r["full_name"].split(".")[-1]].append(r)
    selected = {}
    queue = list(wanted_roots)
    seen = set()
    while queue:
        nm = queue.pop(0)
        if nm in seen:
            continue
        seen.add(nm)
        matches = by_simple.get(nm, [])
        if not matches:
            continue
        # prefer Assembly-CSharp
        r = next((x for x in matches if x["assembly"] == "Assembly-CSharp"), matches[0])
        selected[r["full_name"]] = r
        for f in r["fields"]:
            t = f["type"]
            base_t = re.sub(r"^(System\.Collections\.Generic\.)?(List|Dictionary)<.*", "", t)
            # get nested type names from field type string
            for cand in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", t):
                if cand in ("System", "Collections", "Generic", "List", "Dictionary", "String", "Int32", "Single", "Boolean", "Byte", "Int64", "UInt32", "Color32", "Color", "Vector2", "Vector3", "UnityEngine"):
                    continue
                if any(cand == x["full_name"].split(".")[-1] for x in types.values() if False):
                    pass
                if by_simple.get(cand):
                    queue.append(cand)
    schema_classes = {}
    for full, r in sorted(selected.items()):
        schema_classes[full] = {
            "assembly": r["assembly"], "kind": r["kind"], "base": r["base"],
            "attributes": r.get("attributes", []),
            "fields": [{"name": f["name"], "type": f["type"], "attributes": f.get("attributes", [])} for f in r["fields"]],
            "field_count": len(r["fields"]),
            "methods": [{"name": m["name"], "return": m.get("return"), "parameters": m.get("parameters", []), "attributes": m.get("attributes", [])} for m in r["methods"]],
        }
    save_samples = {}
    if os.path.isfile(os.path.join(ROOT, "data", "saves", "save-summary.json")):
        save_samples = json.load(open(os.path.join(ROOT, "data", "saves", "save-summary.json")))
    schema = {
        "generated_from": ["analysis/code-index.jsonl", "data/saves/save-summary.json", "reports/save-dump-summary.json"],
        "save_related_classes": schema_classes,
        "class_count": len(schema_classes),
        "save_samples_summary": save_samples,
        "notes": [
            "All save roots are [Serializable] classes serialized by System.Runtime.Serialization.Formatters.Binary.BinaryFormatter (Mono).",
            "CharacterPackData is not present in any of the 26 decompiled assemblies; CharacterPack.dat root carries that name but is not a BinaryFormatter type.",
        ],
    }
    json.dump(schema, open(os.path.join(ROOT, "analysis", "save-schema.json"), "w", encoding="utf-8"), indent=2)

    summary = {
        "scriptableobject_classes_declared": len(so_classes),
        "scriptableobject_classes_by_assembly": dict(collections.Counter(r["assembly"] for r in so_classes)),
        "scriptableobject_classes_with_instances": len([c for c in counts if counts[c]]),
        "scriptableobject_instances_from_unitypy": sum(counts.values()),
        "scriptableobject_instances_from_assetripper_retry": sum(retry_counts.values()),
        "instances_by_class": {r["full_name"]: {"declared_in": r["assembly"], "base": r["base"], "fields": len(r["fields"]),
                                                 "unitypy_instances": counts.get(r["full_name"], 0),
                                                 "assetripper_retry_instances": retry_counts.get(r["full_name"], 0)}
                               for r in sorted(so_classes, key=lambda x: x["full_name"])},
        "extra_data_tables": extra,
        "table_files": sorted(set(table_files)),
        "scriptableobjects_jsonl_gz": os.path.relpath(out_jsonl, ROOT),
        "scriptableobjects_jsonl_gz_bytes": os.path.getsize(out_jsonl),
        "save_schema_file": "analysis/save-schema.json",
        "save_schema_classes": sorted(schema_classes.keys()),
        "textassets_summary": None,
    }
    # TextAsset summary from index
    ti = json.load(open(os.path.join(ROOT, "data", "textassets-index.json")))
    items = ti.get("assets") if isinstance(ti, dict) else ti
    if items is None and isinstance(ti, dict):
        items = ti.get("textassets", [])
    if isinstance(ti, dict):
        summary["textassets_summary"] = {"keys": list(ti.keys())[:10], "total": len(items) if items is not None else ti.get("total")}
    json.dump(summary, open(os.path.join(ROOT, "data", "data-tables-summary.json"), "w", encoding="utf-8"), indent=2)
    print(json.dumps({k: summary[k] for k in ("scriptableobject_classes_declared", "scriptableobject_classes_by_assembly", "scriptableobject_classes_with_instances", "scriptableobject_instances_from_unitypy", "scriptableobject_instances_from_assetripper_retry", "extra_data_tables", "save_schema_classes")}, indent=2))
    print("table files:", len(summary["table_files"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
