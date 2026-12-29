#!/usr/bin/env python3
"""Restore original Sprite metadata in the Unity working copy.

AssetRipper exported each Sprite as a tight m_Rect with zero offset/pivot,
which stretches sprites in the UI (inventory/weapon icons, minimap arrows).
This script reads the original Sprite objects from the installed game assets
with UnityPy (read-only) and copies their metadata into the exported YAML
assets (except the stray non-sprite Sprite.asset).
"""
import argparse
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, "runtime", "unity-project", "ExportedProject")
SPRITE_DIR = os.path.join(WORK, "Assets", "Sprite")
TEXTURE_DIR = os.path.join(WORK, "Assets", "Texture2D")
DEFAULT_DATA_DIR = os.path.expanduser(
    "~/.local/share/Steam/steamapps/common/Streets of Rogue/StreetsOfRogueLinux_Data"
)
ASSET_FILES = ["sharedassets0.assets", "resources.assets", "globalgamemanagers.assets"]


def num(value):
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    f = float(value)
    if f == 0.0:
        return "0"
    s = format(f, ".9g")
    if "e" in s:
        s = s.replace("e", "E")
    return s


def vec2(v):
    return "{x: %s, y: %s}" % (num(v.x), num(v.y))


def vec4(v):
    return "{x: %s, y: %s, z: %s, w: %s}" % (num(v.x), num(v.y), num(v.z), num(v.w))


def rect_values(rect):
    return (rect.x, rect.y, rect.width, rect.height)


def rect_block(rect, indent, key):
    x, y, width, height = rect
    pad = " " * indent
    return (
        f"{pad}{key}:\n"
        f"{pad}  serializedVersion: 2\n"
        f"{pad}  x: {num(x)}\n"
        f"{pad}  y: {num(y)}\n"
        f"{pad}  width: {num(width)}\n"
        f"{pad}  height: {num(height)}\n"
    )


def load_original_sprites(data_dir):
    import UnityPy

    by_name = {}
    total = 0
    for fn in ASSET_FILES:
        path = os.path.join(data_dir, fn)
        if not os.path.isfile(path):
            continue
        env = UnityPy.load(path)
        for obj in env.objects:
            if obj.type.name != "Sprite":
                continue
            try:
                d = obj.read()
                rd = d.m_RD
                if rd is None or rd.texture is None:
                    continue
                tex = rd.texture.read()
                entry = {
                    "rect": rect_values(d.m_Rect),
                    "offset": d.m_Offset,
                    "border": d.m_Border,
                    "pixels_to_units": d.m_PixelsToUnits,
                    "pivot": d.m_Pivot,
                    "extrude": d.m_Extrude,
                    "is_polygon": d.m_IsPolygon,
                    "texture_rect": rect_values(rd.textureRect),
                    "texture_rect_offset": rd.textureRectOffset,
                    "atlas_rect_offset": rd.atlasRectOffset,
                    "settings_raw": rd.settingsRaw,
                    "uv_transform": rd.uvTransform,
                    "downscale_multiplier": rd.downscaleMultiplier,
                    "texture_name": tex.m_Name,
                }
            except Exception as exc:  # pragma: no cover - diagnostic path
                print(f"WARN: cannot read Sprite {fn}:{obj.path_id}: {exc}", file=sys.stderr)
                continue
            total += 1
            by_name.setdefault(d.m_Name, []).append(entry)
    return by_name, total


def load_texture_names():
    mapping = {}
    for meta in glob.glob(os.path.join(TEXTURE_DIR, "*.meta")):
        text = open(meta, encoding="utf-8", errors="replace").read()
        m = re.search(r"^guid: ([0-9a-fA-F]+)$", text, re.M)
        if not m:
            continue
        base = os.path.basename(meta)[:-len(".meta")]
        if base.endswith(".png"):
            base = base[:-4]
        mapping[m.group(1)] = base
    return mapping


def parse_exported(text):
    m = re.search(r"^  m_Name: (.*)$", text, re.M)
    if not m:
        return None
    name = m.group(1).strip()
    rm = re.search(r"^  m_RD:\n((?:    .*\n)+)", text, re.M)
    if not rm:
        raise RuntimeError("missing m_RD block")
    rd = rm.group(1)
    tm = re.search(r"^    texture: \{fileID: 2800000, guid: ([0-9a-fA-F]+)", rd, re.M)
    guid = tm.group(1) if tm else None
    trm = re.search(
        r"^    textureRect:\n      serializedVersion: 2\n"
        r"      x: ([-0-9.eE]+)\n      y: ([-0-9.eE]+)\n"
        r"      width: ([-0-9.eE]+)\n      height: ([-0-9.eE]+)",
        rd,
        re.M,
    )
    if not trm:
        raise RuntimeError("missing textureRect")
    tight = tuple(float(x) for x in trm.groups())
    return name, guid, rd, tight


def choose_original(name, guid, tight, by_name, tex_names):
    candidates = by_name.get(name, [])
    if not candidates:
        raise RuntimeError(f"no original Sprite named {name!r}")
    if len(candidates) == 1:
        return candidates[0]
    tex_name = tex_names.get(guid)
    narrowed = [c for c in candidates if c["texture_name"] == tex_name]
    if len(narrowed) == 1:
        return narrowed[0]
    pool = narrowed or candidates

    def score(c):
        tr = c["texture_rect"]
        return (
            abs(tr[0] - tight[0])
            + abs(tr[1] - tight[1])
            + abs(tr[2] - tight[2])
            + abs(tr[3] - tight[3])
        )

    ordered = sorted(pool, key=score)
    if len(ordered) > 1 and abs(score(ordered[0]) - score(ordered[1])) < 1e-6:
        raise RuntimeError(f"ambiguous original Sprite match for {name!r} ({len(pool)} candidates)")
    return ordered[0]


def replace_once(pattern, replacement, text, label, counters):
    new_text, count = re.subn(pattern, replacement, text, count=1, flags=re.M)
    if count != 1:
        raise RuntimeError(f"pattern not found exactly once: {label}")
    counters[label] = counters.get(label, 0) + 1
    return new_text


def patch_sprite(text, orig, counters):
    text = replace_once(
        r"^  m_Rect:\n(?:    .*\n){5}",
        rect_block(orig["rect"], 2, "m_Rect"),
        text,
        "m_Rect",
        counters,
    )
    text = replace_once(
        r"^  m_Offset: \{.*\}$",
        "  m_Offset: " + vec2(orig["offset"]),
        text,
        "m_Offset",
        counters,
    )
    text = replace_once(
        r"^  m_Border: \{.*\}$",
        "  m_Border: " + vec4(orig["border"]),
        text,
        "m_Border",
        counters,
    )
    text = replace_once(
        r"^  m_PixelsToUnits: .*$",
        "  m_PixelsToUnits: " + num(orig["pixels_to_units"]),
        text,
        "m_PixelsToUnits",
        counters,
    )
    text = replace_once(
        r"^  m_Pivot: \{.*\}$",
        "  m_Pivot: " + vec2(orig["pivot"]),
        text,
        "m_Pivot",
        counters,
    )
    text = replace_once(
        r"^  m_Extrude: .*$",
        "  m_Extrude: " + num(orig["extrude"]),
        text,
        "m_Extrude",
        counters,
    )
    text = replace_once(
        r"^  m_IsPolygon: .*$",
        "  m_IsPolygon: " + num(orig["is_polygon"]),
        text,
        "m_IsPolygon",
        counters,
    )

    rd_match = re.search(r"^  m_RD:\n((?:    .*\n)+)", text, re.M)
    if not rd_match:
        raise RuntimeError("missing m_RD block after top-level patch")
    rd_start, rd_end = rd_match.span(1)
    rd = text[rd_start:rd_end]
    rd = replace_once(
        r"^    textureRect:\n      serializedVersion: 2\n"
        r"(?:      (?:x|y|width|height): .*\n){4}",
        rect_block(orig["texture_rect"], 4, "textureRect"),
        rd,
        "textureRect",
        counters,
    )
    rd = replace_once(
        r"^    textureRectOffset: \{.*\}$",
        "    textureRectOffset: " + vec2(orig["texture_rect_offset"]),
        rd,
        "textureRectOffset",
        counters,
    )
    rd = replace_once(
        r"^    atlasRectOffset: \{.*\}$",
        "    atlasRectOffset: " + vec2(orig["atlas_rect_offset"]),
        rd,
        "atlasRectOffset",
        counters,
    )
    rd = replace_once(
        r"^    settingsRaw: .*$",
        "    settingsRaw: " + num(orig["settings_raw"]),
        rd,
        "settingsRaw",
        counters,
    )
    rd = replace_once(
        r"^    uvTransform: \{.*\}$",
        "    uvTransform: " + vec4(orig["uv_transform"]),
        rd,
        "uvTransform",
        counters,
    )
    rd = replace_once(
        r"^    downscaleMultiplier: .*$",
        "    downscaleMultiplier: " + num(orig["downscale_multiplier"]),
        rd,
        "downscaleMultiplier",
        counters,
    )
    return text[:rd_start] + rd + text[rd_end:]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--game-data", default=os.environ.get("SOR_GAME_DATA_DIR", DEFAULT_DATA_DIR))
    ap.add_argument("--check", action="store_true", help="report mismatches without writing")
    args = ap.parse_args()

    if not os.path.isdir(args.game_data):
        print("ERROR: original game data directory not found: " + args.game_data, file=sys.stderr)
        return 2
    by_name, total = load_original_sprites(args.game_data)
    tex_names = load_texture_names()
    counters = {}
    files = sorted(glob.glob(os.path.join(SPRITE_DIR, "*.asset")))
    patched_files = 0
    skipped = 0
    mismatched = []
    for path in files:
        text = open(path, encoding="utf-8", newline="").read()
        parsed = parse_exported(text)
        if parsed is None:
            skipped += 1
            continue
        name, guid, _rd, tight = parsed
        try:
            orig = choose_original(name, guid, tight, by_name, tex_names)
            new_text = patch_sprite(text, orig, counters)
        except Exception as exc:
            print(f"WARN: {os.path.basename(path)}: {exc}", file=sys.stderr)
            mismatched.append(os.path.basename(path))
            continue
        if new_text != text:
            if not args.check:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new_text)
            patched_files += 1

    verb = "would_patch" if args.check else "patched"
    print(
        "sprites: originals=%d exported=%d %s=%d unchanged=%d skipped=%d warnings=%d"
        % (
            total,
            len(files) - skipped,
            verb,
            patched_files,
            len(files) - skipped - patched_files - len(mismatched),
            skipped,
            len(mismatched),
        )
    )
    print("fields checked: " + ", ".join(f"{k}={v}" for k, v in sorted(counters.items())))
    return 0 if not mismatched else 1


if __name__ == "__main__":
    sys.exit(main())
