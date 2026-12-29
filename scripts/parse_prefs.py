#!/usr/bin/env python3
"""Parse Unity PlayerPrefs XML (prefs) and decode base64 Rewired payloads."""
import base64
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
SRC = os.path.join(ROOT, "samples", "saves", "prefs")
OUT = os.path.join(ROOT, "data", "saves", "prefs.parsed.json")
DEC_DIR = os.path.join(ROOT, "data", "saves", "prefs_decoded")


def main():
    os.makedirs(DEC_DIR, exist_ok=True)
    tree = ET.parse(SRC)
    root = tree.getroot()
    entries = []
    for idx, pref in enumerate(root.findall("pref")):
        name = pref.get("name")
        typ = pref.get("type")
        value = pref.text or ""
        rec = {"index": idx, "name": name, "type": typ, "value_length": len(value), "decoded": None, "decoded_kind": None, "decoded_file": None}
        if typ == "string" and len(value) >= 8 and re.fullmatch(r"[A-Za-z0-9+/=\s]+", value):
            try:
                raw = base64.b64decode(value, validate=False)
                rec["decoded_bytes"] = len(raw)
                decoded = None
                kind = "binary"
                if raw[:5] == b"<?xml" or raw[:1] == b"<":
                    try:
                        text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" in raw[:40] else raw.decode("utf-8")
                    except Exception:
                        text = raw.decode("utf-16", errors="replace") if b"\x00" in raw[:60] else raw.decode("utf-8", errors="replace")
                    kind = "xml"
                    fn = f"{idx:02d}_{re.sub(r'[^A-Za-z0-9_.-]+', '_', name or 'pref')[:80]}.xml"
                    open(os.path.join(DEC_DIR, fn), "w", encoding="utf-8").write(text)
                    rec["decoded_file"] = os.path.relpath(os.path.join(DEC_DIR, fn), ROOT)
                    rec["decoded_xml_root"] = re.search(r"<([A-Za-z0-9_]+)", text).group(1) if re.search(r"<([A-Za-z0-9_]+)", text) else None
                elif raw[:1] in (b"{", b"["):
                    kind = "json"
                    try:
                        obj = json.loads(raw.decode("utf-8"))
                        rec["decoded_json"] = obj
                    except Exception:
                        rec["decoded_json_error"] = True
                elif all(32 <= b < 127 or b in (9, 10, 13) for b in raw[:200]):
                    kind = "text"
                    rec["decoded_text_head"] = raw.decode("utf-8", errors="replace")[:300]
                rec["decoded_kind"] = kind
                if kind == "binary":
                    rec["decoded_hex_head"] = raw[:64].hex()
            except Exception as e:
                rec["decode_error"] = str(e)
        else:
            rec["decoded"] = value
        entries.append(rec)
    summary = {
        "source": os.path.relpath(SRC, ROOT),
        "xml_root": root.tag,
        "version_major": root.get("version_major"),
        "version_minor": root.get("version_minor"),
        "pref_count": len(entries),
        "kinds": {k: sum(1 for e in entries if (e.get("decoded_kind") or e["type"]) == k) for k in sorted(set((e.get("decoded_kind") or e["type"]) for e in entries))},
        "prefs": entries,
    }
    json.dump(summary, open(OUT, "w", encoding="utf-8"), indent=2)
    print(json.dumps({k: summary[k] for k in ("pref_count", "kinds", "version_major", "version_minor")}, indent=2))
    for e in entries[:8]:
        print(e["index"], e["name"][:90], e["type"], "len", e["value_length"], "decoded", e["decoded_kind"], e.get("decoded_bytes"), e.get("decoded_file"), (e.get("decoded_text_head") or "")[:60])
    return 0


if __name__ == "__main__":
    sys.exit(main())
