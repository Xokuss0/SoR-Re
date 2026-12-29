#!/usr/bin/env python3
"""CharacterPack.dat format analysis and working-copy transforms.

Findings (see analysis/05-characterpack-custom-content.md):
- The loader (SteamGog.DlcInstalled) only calls File.Exists on
  ./Character Pack/CharacterPack.dat; no assembly deserializes it.
- The root record is NRBF class CharacterPackData in Assembly-CSharp, which is
  not a type in any of the 26 decompiled game assemblies.
- The payload is a legacy SaveGameData-shaped object with 149 members (same
  names/order as current SaveGameData minus copsDontCare and mechHealth).
- Byte transform: every 0x00 byte is stored as 0x20 (space); genuine 0x20 bytes
  (e.g. spaces in string payloads) are also 0x20. This is lossy/ambiguous.
- The class-name length byte is 0x0c (12) while "CharacterPackData" is 17 bytes;
  the stream is therefore not directly readable by BinaryFormatter.
"""
import hashlib
import json
import os
import re
import struct
import sys

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
SRC = os.path.join(ROOT, "samples", "dlc", "CharacterPack.dat")
OUT_DIR = os.path.join(ROOT, "data", "characterpack")
SGD_TXT = os.path.join(ROOT, "data", "saves", "SavedGame.txt")


def read7(data, p):
    val = 0
    shift = 0
    while True:
        b = data[p]
        p += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    return val, p


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    raw = open(SRC, "rb").read()
    inv = bytes(0 if b == 0x20 else b for b in raw)
    inv_path = os.path.join(OUT_DIR, "CharacterPack.naive_inverse.dat")
    open(inv_path, "wb").write(inv)

    # Parse the class header and the 149 member names directly (lengths are < 0x80).
    name_bytes = b"CharacterPackData"
    ni = raw.find(name_bytes)
    declared_name_len = raw[ni - 1] if ni > 0 else None
    pos = ni + len(name_bytes)
    member_count = struct.unpack("<I", bytes(0 if b == 0x20 else b for b in raw[pos:pos + 4]))[0]
    pos += 4
    members = []
    for _ in range(member_count):
        ln, pos = read7(raw, pos)
        members.append(raw[pos:pos + ln].decode("latin-1"))
        pos += ln
    type_enums_at = pos
    type_enums = raw[pos:pos + member_count]
    from collections import Counter
    type_enum_counts = dict(Counter(type_enums).most_common())

    # Compare with current SaveGameData fields from the SaveDump text summary.
    sg_fields = []
    if os.path.isfile(SGD_TXT):
        for line in open(SGD_TXT, encoding="utf-8"):
            m = re.match(r"  (\w+) : ", line)
            if m:
                sg_fields.append(m.group(1))

    # Repaired copy: invert 0x20 -> 0x00 and fix the class-name length byte.
    rep = bytearray(inv)
    rep[ni - 1] = len(name_bytes)
    rep_path = os.path.join(OUT_DIR, "CharacterPack.repaired.dat")
    open(rep_path, "wb").write(rep)

    # Longest natural-language run (evidence of embedded strings).
    runs = [(m.start(), m.group().decode("latin-1")) for m in re.finditer(rb"[\x20-\x7e]{6,}", raw)]
    natural = [r for r in runs if re.search(r"[a-z]{3,} [a-z]{3,}", r[1])]
    natural.sort(key=lambda x: -len(x[1]))

    summary = {
        "source": os.path.relpath(SRC, ROOT),
        "source_bytes": len(raw),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "source_zero_bytes": raw.count(0),
        "source_space_bytes": raw.count(0x20),
        "root_class_name": "CharacterPackData",
        "root_class_name_length_declared": declared_name_len,
        "root_class_name_length_actual": len(name_bytes),
        "member_count": member_count,
        "members": members,
        "type_enum_byte_counts": type_enum_counts,
        "type_enums_offset": type_enums_at,
        "saved_game_data_fields": len(sg_fields),
        "members_missing_from_characterpack_vs_current_savegamedata": [f for f in sg_fields if f not in members],
        "members_extra_in_characterpack": [m for m in members if sg_fields and m not in sg_fields],
        "byte_transform": "0x00 -> 0x20; 0x20 stays 0x20 (ambiguous/lossy). Class-name length 0x0c was not updated for the 17-byte name.",
        "invertible": False,
        "binaryformatter_deserializable": False,
        "deserialization_evidence": "Mono BinaryFormatter fails with DecoderFallbackException/ArgumentOutOfRangeException even after repairing the name length; no game code path calls BinaryFormatter on this file.",
        "loader_evidence": "SteamGog.DlcInstalled only calls File.Exists(Path.GetFullPath('.') + '/Character Pack/CharacterPack.dat'); return value sets GameController.dcContent; DLC characters are hardcoded in CharacterSelect.cs.",
        "dlc_steam_appid": 1285810,
        "dlc_gog_product_id": 1138017190,
        "dlc_characters": ["Bouncer", "Courier", "Alien", "Guard", "Demolitionist", "MechPilot"],
        "naive_inverse_file": os.path.relpath(inv_path, ROOT),
        "naive_inverse_sha256": hashlib.sha256(inv).hexdigest(),
        "repaired_header_file": os.path.relpath(rep_path, ROOT),
        "repaired_header_sha256": hashlib.sha256(bytes(rep)).hexdigest(),
        "longest_natural_text_runs": natural[:10],
        "first_members": members[:10],
    }
    with open(os.path.join(OUT_DIR, "transform-summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps({k: summary[k] for k in (
        "root_class_name", "root_class_name_length_declared", "root_class_name_length_actual",
        "member_count", "members_missing_from_characterpack_vs_current_savegamedata",
        "invertible", "binaryformatter_deserializable", "dlc_characters",
        "type_enum_byte_counts")}, indent=2))
    if natural:
        print("longest text run:", natural[0][0], repr(natural[0][1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
