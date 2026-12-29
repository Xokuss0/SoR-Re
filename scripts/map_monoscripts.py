#!/usr/bin/env python3
"""Phase 2: map the 2,997 MonoScript assets to decompiled classes and source files.

Reads analysis/monoscripts.jsonl and analysis/code-index.jsonl, resolves every
MonoScript to a class in the index, and looks for the decompiled C# file under
src/raw/<assembly>/. Writes analysis/monoscripts-mapped.jsonl and
reports/monoscripts-mapping-summary.json.
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))


def main():
    idx = {}
    indexed_assemblies = set()
    for line in open(os.path.join(ROOT, "analysis", "code-index.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        idx.setdefault(r["full_name"], []).append(r)
        indexed_assemblies.add(r["assembly"])
    # also index by namespace.class for nested mismatch fallback
    monos = [json.loads(l) for l in open(os.path.join(ROOT, "analysis", "monoscripts.jsonl"), encoding="utf-8") if l.strip()]
    out_path = os.path.join(ROOT, "analysis", "monoscripts-mapped.jsonl")
    mapped = 0
    unresolved = []
    no_source = []
    asm_counts = Counter()
    by_asm = defaultdict(int)
    unresolved_by_assembly = Counter()
    # cache source file lookups
    src_cache = {}

    def find_source(assembly, ns, cls):
        key = (assembly, ns, cls)
        if key in src_cache:
            return src_cache[key]
        base = os.path.join(ROOT, "src", "raw", assembly)
        if not os.path.isdir(base):
            src_cache[key] = None
            return None
        # ILSpy names files by namespace directory + type name (.cs); nested types may be Type.Name.cs variants
        candidates = []
        if ns:
            candidates.append(os.path.join(base, ns.replace(".", "/"), cls + ".cs"))
            candidates.append(os.path.join(base, ns, cls + ".cs"))
        candidates.append(os.path.join(base, cls + ".cs"))
        found = next((c for c in candidates if os.path.isfile(c)), None)
        if not found:
            # fallback: search file names (bounded); strip generic arity
            fnames = [cls + ".cs"]
            stem = cls.split("`")[0]
            if stem + ".cs" not in fnames:
                fnames.append(stem + ".cs")
            for dirpath, _, files in os.walk(base):
                hit = next((fn for fn in fnames if fn in files), None)
                if hit:
                    found = os.path.join(dirpath, hit)
                    break
        src_cache[key] = found
        return found

    with open(out_path, "w", encoding="utf-8") as out:
        for m in monos:
            ns = m.get("namespace") or ""
            cls = m.get("class_name") or ""
            full = m.get("full_name") or (f"{ns}.{cls}" if ns else cls)
            asm = m.get("assembly") or ""
            asm_short = asm[:-4] if asm.lower().endswith(".dll") else asm
            matches = idx.get(full, [])
            match = next((r for r in matches if r["assembly"] == asm_short), matches[0] if matches else None)
            source = None
            if match:
                source = find_source(match["assembly"], match["namespace"], match["type"])
            rec = {
                "monoscript_source": m.get("source"),
                "monoscript_path_id": m.get("path_id"),
                "namespace": ns,
                "class_name": cls,
                "full_name": full,
                "script_assembly": asm,
                "indexed_assembly": match["assembly"] if match else None,
                "indexed_full_name": match["full_name"] if match else None,
                "indexed_kind": match["kind"] if match else None,
                "source_file": os.path.relpath(source, ROOT) if source else None,
            }
            if match:
                mapped += 1
                asm_counts[match["assembly"]] += 1
                by_asm[match["assembly"]] += 1
                rec["resolution"] = "mapped_to_indexed_class"
                if not source:
                    no_source.append(rec)
            else:
                asm_for_lookup = asm_short[:-4] if asm_short.lower().endswith(".dll") else asm_short
                if asm_for_lookup in indexed_assemblies:
                    rec["resolution"] = "unresolved_dangling_reference_in_indexed_assembly"
                else:
                    rec["resolution"] = "unresolved_framework_or_package_assembly_not_in_scope"
                unresolved_by_assembly[asm] += 1
                unresolved.append(rec)
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")

    dangling = [r for r in unresolved if r["resolution"].startswith("unresolved_dangling")]
    framework = [r for r in unresolved if r["resolution"].startswith("unresolved_framework")]
    summary = {
        "total_monoscripts": len(monos),
        "mapped_to_index": mapped,
        "unresolved_in_index": len(unresolved),
        "unresolved_classification": {
            "framework_or_package_assembly_not_in_scope": len(framework),
            "dangling_reference_in_indexed_assembly": len(dangling),
        },
        "unresolved_by_script_assembly": dict(unresolved_by_assembly.most_common()),
        "unresolved_dangling": dangling,
        "mapped_with_source_file": mapped - len(no_source),
        "mapped_without_source_file": len(no_source),
        "mapped_by_assembly": dict(asm_counts.most_common()),
        "unresolved_sample": unresolved[:30],
        "no_source_sample": no_source[:30],
        "output": os.path.relpath(out_path, ROOT),
        "output_rows": len(monos),
    }
    with open(os.path.join(ROOT, "reports", "monoscripts-mapping-summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: summary[k] for k in ("total_monoscripts", "mapped_to_index", "unresolved_in_index", "unresolved_classification", "mapped_with_source_file", "mapped_without_source_file", "mapped_by_assembly")}, indent=2))
    print("dangling:", [(r["full_name"], r["script_assembly"]) for r in dangling])
    for r in framework[:10]:
        print(" UNRESOLVED", r["full_name"], r["script_assembly"])
    for r in no_source[:10]:
        print(" NO_SOURCE", r["indexed_assembly"], r["indexed_full_name"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
