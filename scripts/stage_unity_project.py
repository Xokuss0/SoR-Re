#!/usr/bin/env python3
"""Offline staging of source-only Unity components into the AssetRipper project copy.

This script never starts Unity Editor, never uses the network, and never writes to
the original game install, the live save directory, or the original AssetRipper
export. It:
  1. recreates runtime/unity-project/ExportedProject from the untouched export,
  2. replaces the 24 original game-assembly DLLs under Assets/Plugins with 24
     Unity source assemblies under Assets/GameAssemblies (asmdefs, deterministic
     metas, 3 csc.rsp files, 1 Rewired compatibility fix), removes the empty
     AssetRipper-generated System.Runtime.CompilerServices.Unsafe.dll dummy,
     restores all 32 real support DLLs byte-for-byte from the installed game's
     Managed directory, and rewrites the 17 game-DLL MonoScript mappings
     (898 references) to source script GUIDs,
  3. replaces the AssetRipper Assembly-CSharp and Assembly-CSharp-firstpass
     scripts with the validated, patched ILSpy source from
     runtime/build-check-src while keeping the existing .cs.meta GUIDs in place
     and excluding Unity's generated MonoScript types files,
  4. stages the four native Linux .so plugins under Assets/Plugins/x86_64 and
     Assets/Plugins/ARM64,
  5. stages Character Pack/CharacterPack.dat at the project root and under
     Assets/StreamingAssets, and adds the Editor post-build copy helper,
  6. repairs the 358 zero-sized WAV headers and the default cursor import meta,
  7. writes reports/unity-staging.json.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import sys
import time

ROOT = os.path.abspath(os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE")))
GAME = os.path.abspath(os.environ.get(
    "SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue")))
ORIG_EXPORT = os.path.join(ROOT, "reconstructed", "assetripper_unityproject", "ExportedProject")
WORK_PARENT = os.path.join(ROOT, "runtime", "unity-project")
WORK_PROJECT = os.path.join(WORK_PARENT, "ExportedProject")
BUILD_SRC = os.path.join(ROOT, "runtime", "build-check-src")
PROJECT_CONFIG = os.path.join(ROOT, "analysis", "build-check-projects.json")
GAME_SOURCE_CONFIG = os.path.join(ROOT, "analysis", "unity-dll-script-refs.json")
GAME_SOURCE_ROOT = "Assets/GameAssemblies"
DEFAULT_REPORT = os.path.join(ROOT, "reports", "unity-staging.json")
EXPORT_MANIFEST = os.path.join(ROOT, "analysis", "original-export.sha256")

GENERATED_MONOSCRIPT_FILE = "UnitySourceGeneratedAssemblyMonoScriptTypes_v1.cs"
REWIRED_LINUX_COMPAT_FILE = "PGWhFwizDwKKzPkovWcsQcfVDcMB.cs"
CSC_RSP_TEXT = "-langversion:preview\n"
def has_unsigned_right_shift(text):
    """Detect C# 11 >>> / >>>= without matching nested generic closings."""
    for m in re.finditer(r">>>", text):
        start, end = m.span()
        if end < len(text) and text[end] == ">":
            continue
        before = text[start - 1] if start else ""
        after = text[end] if end < len(text) else ""
        if after == "=" and (before.isspace() or re.match(r"[A-Za-z0-9_\)\]]", before or "")):
            return True
        if before.isspace() and (after.isspace() or after == "="):
            return True
        if (re.match(r"[A-Za-z0-9_\)\]]", before or "")
                and re.match(r"[A-Za-z0-9_\[]", after or "")):
            return True
    return False


DUMMY_SUPPORT_DLLS = ["System.Runtime.CompilerServices.Unsafe.dll"]
EXPECTED_SUPPORT_DLLS = 32
EXPECTED_GAME_SOURCE = {
    "assemblies": 24,
    "files": 4774,
    "namespace_conversions": 4544,
    "csc_rsp_assemblies": 3,
    "compatibility_fixes": 1,
    "script_ref_entries": 17,
    "script_refs_rewritten": 898,
}
EXPECTED_EXPORT = {"files": 12906, "entries": 13054, "library_present": False}
SCRIPT_ASSEMBLIES = {
    "Assembly-CSharp": {
        "target": os.path.join("Assets", "Scripts", "Assembly-CSharp"),
        "expected_files": 2936,
        "expected_metas": 1515,
    },
    "Assembly-CSharp-firstpass": {
        "target": os.path.join("Assets", "Plugins", "Assembly-CSharp-firstpass"),
        "expected_files": 82,
        "expected_metas": 57,
    },
}
NATIVE_SPECS = [
    {
        "name": "libEOSSDK-Linux-Shipping.so",
        "arch": "x86_64",
        "target": "Assets/Plugins/x86_64/libEOSSDK-Linux-Shipping.so",
        "bytes": 28493432,
        "sha256": "5d06b940d1d67736db2df3ce81520424b55b1fc0924bfc2f88ef7c06dc3c8a5c",
    },
    {
        "name": "libRakNet.so",
        "arch": "x86_64",
        "target": "Assets/Plugins/x86_64/libRakNet.so",
        "bytes": 2648656,
        "sha256": "c087e1faaa38b97cc16ad13c84a360fe121e1d4d9f5fc11ed8e833a5beeb2e0b",
    },
    {
        "name": "libsteam_api.so",
        "arch": "x86_64",
        "target": "Assets/Plugins/x86_64/libsteam_api.so",
        "bytes": 391056,
        "sha256": "f2bdc356e6fdef0cf1bb51e0a71152f26446b7bcb8e2182fcd8c070aa50c3c7a",
    },
    {
        "name": "libEOSSDK-LinuxArm64-Shipping.so",
        "arch": "aarch64",
        "target": "Assets/Plugins/ARM64/libEOSSDK-LinuxArm64-Shipping.so",
        "bytes": 25836048,
        "sha256": "cc51a1d97be28927ffe8327e18f73605e62903d6d05ece14a24d57736554a7de",
    },
]
CHARACTER_PACK = {
    "source": os.path.join("Character Pack", "CharacterPack.dat"),
    "sample": os.path.join("samples", "dlc", "CharacterPack.dat"),
    "bytes": 390260,
    "sha256": "02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec",
    "targets": [
        os.path.join("Character Pack", "CharacterPack.dat"),
        os.path.join("Assets", "StreamingAssets", "Character Pack", "CharacterPack.dat"),
    ],
    "post_build_script": os.path.join("Assets", "Editor", "CharacterPackPostBuild.cs"),
}
CHARACTER_PACK_POSTBUILD = """using System;
using System.IO;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

public class CharacterPackPostBuild : IPostprocessBuildWithReport
{
    public int callbackOrder
    {
        get { return 0; }
    }

    public void OnPostprocessBuild(BuildReport report)
    {
        if (report == null)
        {
            Debug.LogError("[CharacterPackPostBuild] report is null");
            return;
        }
        Debug.Log("[CharacterPackPostBuild] OnPostprocessBuild result=" + report.summary.result +
                  " outputPath=" + report.summary.outputPath + " dataPath=" + Application.dataPath);
        // Inside the post-build callback report.summary.result is still Unknown in
        // Unity 2022.3 batchmode; it becomes Succeeded only after BuildPlayer returns.
        if (report.summary.result == BuildResult.Failed || report.summary.result == BuildResult.Cancelled)
        {
            return;
        }
        string projectRoot = Directory.GetParent(Application.dataPath).FullName;
        string source = Path.Combine(projectRoot, "Character Pack", "CharacterPack.dat");
        if (!File.Exists(source))
        {
            source = Path.Combine(projectRoot, "Assets", "StreamingAssets", "Character Pack", "CharacterPack.dat");
        }
        if (!File.Exists(source))
        {
            Debug.LogError("[CharacterPackPostBuild] source missing under " + projectRoot);
            return;
        }
        string outputRoot = Path.GetDirectoryName(report.summary.outputPath);
        if (string.IsNullOrEmpty(outputRoot))
        {
            outputRoot = projectRoot;
        }
        string target = Path.Combine(outputRoot, "Character Pack", "CharacterPack.dat");
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(target));
            File.Copy(source, target, true);
            Debug.Log("[CharacterPackPostBuild] copied " + source + " -> " + target);
        }
        catch (Exception e)
        {
            Debug.LogError("[CharacterPackPostBuild] copy failed: " + e);
        }
    }
}
"""
EXPECTED_WAV = {"wav_files": 419, "zero_headers_original": 358, "zero_headers_work": 0}
EXPECTED_CURSOR = {"compression_original": 2, "compression_work": 0}
EXPECTED_NATIVE = {"count": len(NATIVE_SPECS), "total_bytes": sum(x["bytes"] for x in NATIVE_SPECS)}
EXPECTED_OFFLINE_GAPS = {
    "dummy_shaders": 35,
    "missing_script_reference_files": 7,
    "missing_script_references": 20,
}
EXPECTED_NAMESPACE_CONVERSIONS = {
    "Assembly-CSharp": 2284,
    "Assembly-CSharp-firstpass": 64,
}
FILE_SCOPED_NAMESPACE_RE = re.compile(
    r"(?m)^([ \t]*namespace[ \t]+[A-Za-z_][A-Za-z0-9_.]*)[ \t]*;[ \t]*$"
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def deterministic_guid(seed):
    return hashlib.sha256(("SoR-RE staging:" + seed).encode("utf-8")).hexdigest()[:32]


def native_guid(spec):
    return deterministic_guid("native plugin:" + spec["target"].replace("\\", "/"))


def native_meta_text(spec):
    cpu = "ARM64" if spec["arch"] == "aarch64" else "x86_64"
    return (
        "fileFormatVersion: 2\n"
        f"guid: {native_guid(spec)}\n"
        "PluginImporter:\n"
        "  externalObjects: {}\n"
        "  serializedVersion: 2\n"
        "  iconMap: {}\n"
        "  executionOrder: {}\n"
        "  defineConstraints: []\n"
        "  isPreloaded: 0\n"
        "  isOverridable: 0\n"
        "  isExplicitlyReferenced: 0\n"
        "  validateReferences: 1\n"
        "  platformData:\n"
        "  - first:\n"
        "      Any: \n"
        "    second:\n"
        "      enabled: 0\n"
        "      settings: {}\n"
        "  - first:\n"
        "      Editor: Editor\n"
        "    second:\n"
        "      enabled: 0\n"
        "      settings:\n"
        "        CPU: x86_64\n"
        "        DefaultValueInitialized: true\n"
        "  - first:\n"
        "      Standalone: Linux64\n"
        "    second:\n"
        "      enabled: 1\n"
        "      settings:\n"
        f"        CPU: {cpu}\n"
        "  userData: \n"
        "  assetBundleName: \n"
        "  assetBundleVariant: \n"
    )


def character_pack_script_guid():
    return deterministic_guid(
        "editor script:" + CHARACTER_PACK["post_build_script"].replace("\\", "/"))


def character_pack_script_meta_text():
    return (
        "fileFormatVersion: 2\n"
        f"guid: {character_pack_script_guid()}\n"
        "MonoImporter:\n"
        "  externalObjects: {}\n"
        "  serializedVersion: 2\n"
        "  defaultReferences: []\n"
        "  executionOrder: 0\n"
        "  icon: {instanceID: 0}\n"
        "  userData: \n"
        "  assetBundleName: \n"
        "  assetBundleVariant: \n"
    )


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def read_text(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def same_bytes(path_a, path_b):
    with open(path_a, "rb") as fa, open(path_b, "rb") as fb:
        return fa.read() == fb.read()


def tree_digest(entries):
    """SHA-256 of sorted 'digest  relative/path' lines for a file tree."""
    h = hashlib.sha256()
    for relp, digest in sorted(entries):
        h.update(f"{digest}  {relp}\n".encode("utf-8"))
    return h.hexdigest()


def build_export_manifest():
    records = []
    for dp, dirs, files in os.walk(ORIG_EXPORT):
        dirs.sort()
        for name in sorted(files):
            p = os.path.join(dp, name)
            relp = os.path.relpath(p, ORIG_EXPORT).replace(os.sep, "/")
            records.append((relp, sha256_file(p)))
    return "".join(f"{digest}  {relp}\n" for relp, digest in sorted(records))


def baseline_export_sha():
    if not os.path.isfile(EXPORT_MANIFEST):
        return None
    return sha256_file(EXPORT_MANIFEST)


def export_state():
    manifest = build_export_manifest()
    files = entries = 0
    for dp, dirs, fs in os.walk(ORIG_EXPORT):
        entries += len(dirs) + len(fs)
        files += len(fs)
    return {
        "files": files,
        "entries": entries,
        "library_present": os.path.isdir(os.path.join(ORIG_EXPORT, "Library")),
        "tree_sha256": hashlib.sha256(manifest.encode("utf-8")).hexdigest(),
    }


def expected_export_ok(state):
    baseline = baseline_export_sha()
    return (baseline is not None
            and all(state.get(k) == v for k, v in EXPECTED_EXPORT.items())
            and state.get("tree_sha256") == baseline)


def parse_plugin_platform_data(txt):
    """Parse platformData entries from a PluginImporter .meta text."""
    if not txt:
        return {}
    in_pd = False
    key = None
    section = None
    result = {}
    for raw in txt.splitlines():
        if raw == "  platformData:":
            in_pd = True
            continue
        if not in_pd:
            continue
        if raw.startswith("  userData:"):
            break
        if raw == "  - first:":
            key = None
            section = None
            continue
        if (raw.startswith("      ") and not raw.startswith("        ")
                and section is None):
            name = raw.strip().split(":", 1)[0]
            if name in ("Any", "Editor", "Standalone"):
                key = name
                result[key] = {"first": raw.strip()}
                section = "first"
            continue
        if key is None:
            continue
        if raw == "    second:":
            section = "second"
            continue
        if section == "second":
            if raw.startswith("      enabled:"):
                result[key]["enabled"] = int(raw.split(":", 1)[1].strip())
                continue
            if raw.startswith("      settings:"):
                section = "settings"
                continue
        if section == "settings":
            if raw.startswith("        "):
                k, v = raw.strip().split(":", 1)
                result[key][k.strip()] = v.strip()
                continue
            section = "second"
    return result


def parse_native_meta(txt):
    pd = parse_plugin_platform_data(txt)
    linux = pd.get("Standalone", {})
    editor = pd.get("Editor", {})
    any_block = pd.get("Any", {})
    cpu = linux.get("CPU")
    return {
        "platforms": sorted(pd),
        "any_enabled": any_block.get("enabled") == 1,
        "editor_enabled": editor.get("enabled") == 1,
        "linux_enabled": linux.get("enabled") == 1,
        "linux_cpu": cpu,
        "linux_first": linux.get("first"),
        "editor_cpu": editor.get("CPU"),
    }


def normalized_source_rel(rel_path):
    parts = list(rel_path.split(os.sep))
    out = []
    for part in parts[:-1]:
        out.extend(part.split("."))
    out.append(parts[-1])
    return os.path.join(*out) if out else ""


def load_game_source_config():
    if not os.path.isfile(GAME_SOURCE_CONFIG):
        raise RuntimeError("missing game source script-ref config: " + GAME_SOURCE_CONFIG)
    cfg = json.load(open(GAME_SOURCE_CONFIG, encoding="utf-8"))
    names = cfg.get("game_assemblies", [])
    if len(names) != 24 or len(set(names)) != 24:
        raise RuntimeError("expected 24 game assemblies in source config")
    if len(cfg.get("entries", [])) != 17:
        raise RuntimeError("expected 17 DLL script-reference mappings")
    return cfg


def game_assembly_names(cfg=None):
    if cfg is None:
        cfg = load_game_source_config()
    return list(cfg["game_assemblies"])


def game_source_guid(project_rel_path):
    return hashlib.sha256(("SoR-RE unity game source:" + project_rel_path).encode("utf-8")).hexdigest()[:32]


def folder_meta_text(guid):
    return ("fileFormatVersion: 2\n"
            f"guid: {guid}\n"
            "folderAsset: yes\n"
            "DefaultImporter:\n"
            "  externalObjects: {}\n"
            "  userData: \n"
            "  assetBundleName: \n"
            "  assetBundleVariant: \n")


def cs_meta_text(guid):
    return ("fileFormatVersion: 2\n"
            f"guid: {guid}\n"
            "MonoImporter:\n"
            "  externalObjects: {}\n"
            "  serializedVersion: 2\n"
            "  defaultReferences: []\n"
            "  executionOrder: 0\n"
            "  icon: {instanceID: 0}\n"
            "  userData: \n"
            "  assetBundleName: \n"
            "  assetBundleVariant: \n")


def asmdef_meta_text(guid):
    return ("fileFormatVersion: 2\n"
            f"guid: {guid}\n"
            "AssemblyDefinitionImporter:\n"
            "  externalObjects: {}\n"
            "  userData: \n"
            "  assetBundleName: \n"
            "  assetBundleVariant: \n")


def default_meta_text(guid):
    return ("fileFormatVersion: 2\n"
            f"guid: {guid}\n"
            "DefaultImporter:\n"
            "  externalObjects: {}\n"
            "  userData: \n"
            "  assetBundleName: \n"
            "  assetBundleVariant: \n")


def game_internal_refs(asm, game_names):
    p = os.path.join(BUILD_SRC, asm, asm + ".csproj")
    refs = re.findall(r'<Reference Include="([^"]+)"', read_text(p))
    return sorted(r for r in set(refs) if r in game_names)


def game_asmdef_text(asm, refs, allow_unsafe):
    obj = {
        "name": asm,
        "rootNamespace": "",
        "references": refs,
        "includePlatforms": [],
        "excludePlatforms": [],
        "allowUnsafeCode": bool(allow_unsafe),
        "overrideReferences": False,
        "precompiledReferences": [],
        "autoReferenced": True,
        "defineConstraints": [],
        "versionDefines": [],
        "noEngineReferences": False,
    }
    return json.dumps(obj, indent=2) + "\n"


def apply_game_source_fixes(asm, rel_in, txt):
    fixes = []
    if asm == "Rewired_Linux" and rel_in == REWIRED_LINUX_COMPAT_FILE:
        old_get = "return *(_0001*)(void*)sinjGRvUzFGkSeCJEuvIZayUYkuQ.cYvAVwioBEZtcYpLLNUtaKcLpYog;"
        new_get = "return Marshal.PtrToStructure<_0001>(sinjGRvUzFGkSeCJEuvIZayUYkuQ.cYvAVwioBEZtcYpLLNUtaKcLpYog);"
        old_set = ("_0001* ptr = &value;\n"
                   "\t\t\tsinjGRvUzFGkSeCJEuvIZayUYkuQ.RoOIZgPDORmiQoroMfPYuZrEaIbJ"
                   "((IntPtr)ptr, CevxRgfosgjKgZWntcZAbiTlwfgH, CevxRgfosgjKgZWntcZAbiTlwfgH);")
        new_set = ("Marshal.StructureToPtr(value, "
                   "sinjGRvUzFGkSeCJEuvIZayUYkuQ.cYvAVwioBEZtcYpLLNUtaKcLpYog, false);")
        if old_get not in txt or old_set not in txt:
            raise RuntimeError("Rewired_Linux generic pointer compat source mismatch")
        txt = txt.replace(old_get, new_get).replace(old_set, new_set)
        fixes.append("generic-pointer-marshal")
    return txt, fixes


def source_map_for(assembly):
    base = os.path.join(BUILD_SRC, assembly)
    if not os.path.isdir(base):
        raise RuntimeError("missing build-check source tree: " + base)
    mapping = {}
    excluded = []
    for dp, dirs, files in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in ("bin", "obj"))
        for name in sorted(files):
            if not name.endswith(".cs"):
                continue
            p = os.path.join(dp, name)
            rel_in_tree = os.path.relpath(p, base)
            if name == GENERATED_MONOSCRIPT_FILE:
                excluded.append(rel_in_tree.replace(os.sep, "/"))
                continue
            mapped = normalized_source_rel(rel_in_tree).replace(os.sep, "/")
            if mapped in mapping:
                raise RuntimeError(f"source path collision in {assembly}: {mapped}")
            mapping[mapped] = p
    return mapping, excluded


def convert_file_scoped_namespace(txt):
    """Convert one C# 10 file-scoped namespace to a C# 9 block namespace."""
    if not FILE_SCOPED_NAMESPACE_RE.search(txt):
        return txt, 0
    converted, count = FILE_SCOPED_NAMESPACE_RE.subn(r"\1\n{", txt, count=1)
    if count != 1:
        raise RuntimeError("unexpected file-scoped namespace count")
    if converted.endswith("\n"):
        converted += "}\n"
    else:
        converted += "\n}\n"
    return converted, 1


def zero_header_wavs(directory):
    total = zero = 0
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".wav"):
            continue
        total += 1
        with open(os.path.join(directory, name), "rb") as f:
            b = f.read(44)
        if len(b) < 44 or b[:4] != b"RIFF" or b[8:12] != b"WAVE":
            zero += 1
            continue
        if int.from_bytes(b[4:8], "little") == 0 or int.from_bytes(b[40:44], "little") == 0:
            zero += 1
    return total, zero


def ensure_work_copy():
    if os.path.isdir(WORK_PROJECT):
        shutil.rmtree(WORK_PROJECT)
    os.makedirs(WORK_PARENT, exist_ok=True)
    shutil.copytree(ORIG_EXPORT, WORK_PROJECT)


def game_source_inventory(game_names):
    """Return ({assembly: {rel_path: src_path}}, expected dirs, total files)."""
    target_root = os.path.join(WORK_PROJECT, *GAME_SOURCE_ROOT.split("/"))
    files_by_asm = {}
    dirs = {target_root}
    total = 0
    for asm in game_names:
        base = os.path.join(BUILD_SRC, asm)
        if not os.path.isdir(base):
            raise RuntimeError("missing build-check source tree: " + base)
        mapping = {}
        for dp, dnames, fs in os.walk(base):
            dnames[:] = sorted(d for d in dnames if d not in ("bin", "obj"))
            for fn in sorted(fs):
                if not fn.endswith(".cs") or fn == GENERATED_MONOSCRIPT_FILE:
                    continue
                p = os.path.join(dp, fn)
                rel_in = os.path.relpath(p, base).replace(os.sep, "/")
                mapping[rel_in] = p
                d = os.path.dirname(os.path.join(target_root, asm, *rel_in.split("/")))
                while d.startswith(target_root):
                    dirs.add(d)
                    if d == target_root:
                        break
                    d = os.path.dirname(d)
        files_by_asm[asm] = mapping
        total += len(mapping)
    return files_by_asm, dirs, total


def converted_game_source(asm, rel_in, src):
    txt, converted = convert_file_scoped_namespace(read_text(src))
    txt, fixes = apply_game_source_fixes(asm, rel_in, txt)
    return txt, converted, fixes


def stage_game_sources():
    """Stage the 24 DLL-only game assemblies as source asmdef projects."""
    cfg = load_game_source_config()
    game_names = game_assembly_names(cfg)
    assets_root = os.path.join(WORK_PROJECT, "Assets")
    target_root = os.path.join(WORK_PROJECT, *GAME_SOURCE_ROOT.split("/"))
    if os.path.isdir(target_root):
        shutil.rmtree(target_root)
    os.makedirs(target_root, exist_ok=True)

    try:
        files_by_asm, dirs, total_source = game_source_inventory(game_names)
    except RuntimeError as e:
        raise RuntimeError(str(e))

    for d in sorted(dirs):
        os.makedirs(d, exist_ok=True)
    for d in sorted(dirs):
        relp = os.path.relpath(d, WORK_PROJECT).replace(os.sep, "/")
        with open(d + ".meta", "w", encoding="utf-8", newline="\n") as f:
            f.write(folder_meta_text(game_source_guid(relp)))

    compatibility_fix_count = 0
    csc_rsp_count = 0
    total_conversions = 0
    for asm in game_names:
        files = files_by_asm[asm]
        asm_dir = os.path.join(target_root, asm)
        conversions = 0
        allow_unsafe = False
        needs_rsp = False
        for rel_in, src in sorted(files.items()):
            dst = os.path.join(asm_dir, *rel_in.split("/"))
            txt, converted, fixes = converted_game_source(asm, rel_in, src)
            compatibility_fix_count += len(fixes)
            conversions += converted
            if re.search(r"\bunsafe\b", txt):
                allow_unsafe = True
            if has_unsigned_right_shift(txt):
                needs_rsp = True
            with open(dst, "w", encoding="utf-8", newline="\n") as f:
                f.write(txt)
            relp = os.path.relpath(dst, WORK_PROJECT).replace(os.sep, "/")
            meta_txt = cs_meta_text(game_source_guid(relp))
            with open(dst + ".meta", "w", encoding="utf-8", newline="\n") as f:
                f.write(meta_txt)
        refs = game_internal_refs(asm, set(game_names))
        asmdef_path = os.path.join(asm_dir, asm + ".asmdef")
        asmdef_txt = game_asmdef_text(asm, refs, allow_unsafe)
        with open(asmdef_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(asmdef_txt)
        asmdef_rel = os.path.relpath(asmdef_path, WORK_PROJECT).replace(os.sep, "/")
        with open(asmdef_path + ".meta", "w", encoding="utf-8", newline="\n") as f:
            f.write(asmdef_meta_text(game_source_guid(asmdef_rel)))
        rsp_written = False
        if needs_rsp:
            rsp_path = os.path.join(asm_dir, "csc.rsp")
            with open(rsp_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(CSC_RSP_TEXT)
            rsp_rel = os.path.relpath(rsp_path, WORK_PROJECT).replace(os.sep, "/")
            with open(rsp_path + ".meta", "w", encoding="utf-8", newline="\n") as f:
                f.write(default_meta_text(game_source_guid(rsp_rel)))
            csc_rsp_count += 1
        total_conversions += conversions

    plugins_dir = os.path.join(assets_root, "Plugins")
    removed = 0
    for asm in game_names:
        for p in (os.path.join(plugins_dir, asm + ".dll"),
                  os.path.join(plugins_dir, asm + ".dll.meta")):
            if os.path.isfile(p):
                os.remove(p)
                removed += 1

    # Remove the empty AssetRipper dummy assembly and restore every real
    # support DLL from the installed game's real Managed directory.
    original_managed = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Managed")
    support_replaced = 0
    dummy_removed = 0
    for name in sorted(n for n in os.listdir(plugins_dir) if n.endswith(".dll")):
        p = os.path.join(plugins_dir, name)
        if name in DUMMY_SUPPORT_DLLS:
            os.remove(p)
            mp = p + ".meta"
            if os.path.isfile(mp):
                os.remove(mp)
            dummy_removed += 1
            continue
        src = os.path.join(original_managed, name)
        if not os.path.isfile(src):
            raise RuntimeError("missing original support DLL in game Managed: " + name)
        shutil.copy2(src, p)
        support_replaced += 1

    guid_by_source = {}
    for e in cfg["entries"]:
        relp = os.path.join(GAME_SOURCE_ROOT, e["assembly"], *e["source_path"].split("/")).replace(os.sep, "/")
        if not os.path.isfile(os.path.join(WORK_PROJECT, *relp.split("/"))):
            raise RuntimeError("missing staged source for script ref: " + json.dumps(e))
        guid_by_source[(e["assembly"], e["source_path"])] = game_source_guid(relp)
    replacements = {}
    for e in cfg["entries"]:
        old = "{fileID: %s, guid: %s, type: 3}" % (e["dll_file_id"], e["dll_guid"])
        new = "{fileID: 11500000, guid: %s, type: 3}" % guid_by_source[(e["assembly"], e["source_path"])]
        replacements[old] = new
    ref_counts = collections.Counter()
    changed_ref_files = 0
    for dp, dnames, fs in os.walk(assets_root):
        dnames[:] = sorted(d for d in dnames if d != "Plugins")
        for fn in sorted(fs):
            if not fn.endswith((".prefab", ".unity", ".asset")):
                continue
            p = os.path.join(dp, fn)
            txt = read_text(p)
            if "guid: " not in txt:
                continue
            new_txt = txt
            for old, new in replacements.items():
                n = new_txt.count(old)
                if n:
                    ref_counts[old] += n
                    new_txt = new_txt.replace(old, new)
            if new_txt != txt:
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(new_txt)
                changed_ref_files += 1
    total_references = sum(ref_counts.values())
    return {
        "game_source_assemblies": len(game_names),
        "game_source_files": total_source,
        "game_source_namespace_conversions": total_conversions,
        "game_source_csc_rsp": csc_rsp_count,
        "game_source_compatibility_fixes": compatibility_fix_count,
        "game_dlls_removed": removed,
        "support_dlls_replaced_from_original": support_replaced,
        "dummy_support_dlls_removed": dummy_removed,
        "monoscript_refs_rewritten": total_references,
        "monoscript_ref_files_changed": changed_ref_files,
    }


def stage_validated_source(source_maps):
    result = {}
    for asm, spec in SCRIPT_ASSEMBLIES.items():
        target_root = os.path.join(WORK_PROJECT, spec["target"])
        if not os.path.isdir(target_root):
            raise RuntimeError("missing script target directory: " + target_root)
        mapping, excluded = source_maps[asm]
        if len(mapping) != spec["expected_files"]:
            raise RuntimeError(
                f"{asm}: validated source has {len(mapping)} files, expected {spec['expected_files']}"
            )
        if excluded != [GENERATED_MONOSCRIPT_FILE]:
            raise RuntimeError(f"{asm}: unexpected generated file set: {excluded}")
        target_rel = {
            os.path.relpath(os.path.join(dp, n), target_root).replace(os.sep, "/")
            for dp, _, fs in os.walk(target_root) for n in fs if n.endswith(".cs")
        }
        if target_rel != set(mapping):
            missing = sorted(target_rel - set(mapping))[:5]
            extra = sorted(set(mapping) - target_rel)[:5]
            raise RuntimeError(f"{asm}: source/export path mismatch; only_export={missing} only_source={extra}")
        converted_count = 0
        for relp, src in mapping.items():
            dst = os.path.join(target_root, *relp.split("/"))
            if not os.path.isdir(os.path.dirname(dst)):
                raise RuntimeError("missing target source directory: " + os.path.dirname(dst))
            txt, converted = convert_file_scoped_namespace(read_text(src))
            converted_count += converted
            with open(dst, "w", encoding="utf-8", newline="\n") as f:
                f.write(txt)
        result[asm] = {"files": len(mapping), "namespace_conversions": converted_count}
    return result


def stage_native_plugins():
    source_dir = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Plugins")
    staged = metas = 0
    for spec in NATIVE_SPECS:
        src = os.path.join(source_dir, spec["name"])
        if not os.path.isfile(src):
            raise RuntimeError("missing original native plugin: " + src)
        if os.path.getsize(src) != spec["bytes"] or sha256_file(src) != spec["sha256"]:
            raise RuntimeError("original native plugin hash/size mismatch: " + spec["name"])
        dst = os.path.join(WORK_PROJECT, *spec["target"].split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        with open(dst + ".meta", "w", encoding="utf-8", newline="\n") as f:
            f.write(native_meta_text(spec))
        staged += 1
        metas += 1
    return {"plugins": staged, "metas": metas}


def stage_character_pack():
    src = os.path.join(GAME, *CHARACTER_PACK["source"].split("/"))
    sample = os.path.join(ROOT, *CHARACTER_PACK["sample"].split("/"))
    if not os.path.isfile(src):
        raise RuntimeError("missing original CharacterPack.dat: " + src)
    if os.path.getsize(src) != CHARACTER_PACK["bytes"] or sha256_file(src) != CHARACTER_PACK["sha256"]:
        raise RuntimeError("original CharacterPack.dat hash/size mismatch")
    if not os.path.isfile(sample) or sha256_file(sample) != CHARACTER_PACK["sha256"]:
        raise RuntimeError("workspace CharacterPack.dat sample hash mismatch")
    for relp in CHARACTER_PACK["targets"]:
        dst = os.path.join(WORK_PROJECT, *relp.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    script = os.path.join(WORK_PROJECT, *CHARACTER_PACK["post_build_script"].split("/"))
    os.makedirs(os.path.dirname(script), exist_ok=True)
    with open(script, "w", encoding="utf-8", newline="\n") as f:
        f.write(CHARACTER_PACK_POSTBUILD)
    with open(script + ".meta", "w", encoding="utf-8", newline="\n") as f:
        f.write(character_pack_script_meta_text())
    return {"markers": len(CHARACTER_PACK["targets"]), "post_build_script": 1,
            "post_build_script_meta": 1}


def repair_wav_headers():
    audio_dir = os.path.join(WORK_PROJECT, "Assets", "AudioClip")
    repaired = 0
    for name in sorted(os.listdir(audio_dir)):
        if not name.endswith(".wav"):
            continue
        p = os.path.join(audio_dir, name)
        with open(p, "rb") as f:
            b = bytearray(f.read())
        if len(b) < 44 or b[:4] != b"RIFF" or b[8:12] != b"WAVE" or b[36:40] != b"data":
            continue
        riff = int.from_bytes(b[4:8], "little")
        data = int.from_bytes(b[40:44], "little")
        if riff == 0 and data == 0:
            b[4:8] = (len(b) - 8).to_bytes(4, "little")
            b[40:44] = (len(b) - 44).to_bytes(4, "little")
            with open(p, "wb") as f:
                f.write(b)
            repaired += 1
    return repaired


def repair_cursor_meta():
    meta = os.path.join(WORK_PROJECT, "Assets", "Texture2D", "NormalCursor.png.meta")
    txt = read_text(meta)
    if "textureCompression: 2" in txt:
        if txt.count("textureCompression: 2") != 1:
            raise RuntimeError("unexpected cursor compression entries")
        with open(meta, "w", encoding="utf-8") as f:
            f.write(txt.replace("textureCompression: 2", "textureCompression: 0"))
        return 1
    return 0


_DEFAULT_EXPECTED_GAPS = object()


def post_repair_plan():
    """Describe the deterministic edits complete_unity_project.py applies after staging.

    Returns a dict with a text transform (FollowerPlus, CrueltyOfRogue,
    RandomChimpEvent, IntegratedWorkshopContent and offline rebuild patches,
    DLC folder fallback and the persistentDataPath redirect), the template
    files copied into the working copy, and the native plugins relocated to
    UnusedPlugins/EOS.
    """
    import complete_unity_project as cup
    with open(cup.OFFLINE_REBUILD_PATCHES_FILE, encoding="utf-8") as f:
        patches = json.load(f)
    patch_sets = [cup.FOLLOWER_PLUS_PATCHES, cup.CRUELTY_OF_ROGUE_PATCHES,
                  cup.RANDOM_CHIMP_EVENT_PATCHES, cup.INTEGRATED_WORKSHOP_PATCHES, patches]
    templates = {}
    for tname, dst, relp in cup.offline_rebuild_profile_files("final"):
        templates[relp] = os.path.join(cup.OFFLINE_REBUILD_SRC_DIR, *tname.split("/"))
    templates[cup.FOLLOWER_PLUS_RELP] = cup.FOLLOWER_PLUS_SRC
    templates[cup.CRUELTY_OF_ROGUE_RELP] = cup.CRUELTY_OF_ROGUE_SRC
    templates[cup.RANDOM_CHIMP_EVENT_RELP] = cup.RANDOM_CHIMP_EVENT_SRC
    templates[cup.INTEGRATED_WORKSHOP_CS_RELP] = cup.INTEGRATED_WORKSHOP_CS_SRC
    for relp, src in templates.items():
        if not os.path.isfile(src):
            raise RuntimeError("post-repair template missing: " + src)

    def transform(relp, txt):
        if relp == "Assets/Scripts/Assembly-CSharp/SteamGog.cs":
            if cup.DLC_FALLBACK_MARKER not in txt and cup.DLC_OLD_BLOCK in txt:
                txt = txt.replace(cup.DLC_OLD_BLOCK, cup.DLC_NEW_BLOCK, 1)
        for patch_set in patch_sets:
            for patch in patch_set:
                if patch["file"] != relp:
                    continue
                if patch["marker"] in txt and (patch.get("allow_partial_new") or patch["new"] in txt):
                    continue
                anchor_count = txt.count(patch["old"])
                if patch.get("all"):
                    if anchor_count < 1:
                        raise RuntimeError("post-repair patch %s: no anchor in %s" % (patch["name"], relp))
                    txt = txt.replace(patch["old"], patch["new"])
                else:
                    if anchor_count != 1:
                        raise RuntimeError("post-repair patch %s: %d anchors in %s" % (patch["name"], anchor_count, relp))
                    txt = txt.replace(patch["old"], patch["new"], 1)
        if relp.startswith("Assets/Scripts/Assembly-CSharp/"):
            name = relp[len("Assets/Scripts/Assembly-CSharp/"):]
            if "/" not in name and name not in ("OfflineSaveStore.cs", "OfflineRuntime.cs"):
                txt = txt.replace("Application.persistentDataPath", "OfflineSaveStore.DataRoot")
        return txt

    def expected_bytes(relp, staged_bytes):
        if relp in templates:
            with open(templates[relp], "rb") as f:
                txt = f.read().decode("utf-8")
        else:
            txt = staged_bytes.decode("utf-8")
        return transform(relp, txt).encode("utf-8")

    return {
        "templates": templates,
        "relocated_native": set(cup.UNUSED_EOS_PLUGIN_RELPATHS),
        "expected_bytes": expected_bytes,
    }


def measure_working_copy(expected_gaps=_DEFAULT_EXPECTED_GAPS, post_repair=False):
    """Recompute staged working-copy facts and return (state, errors).

    ``expected_gaps=None`` lets post-repair verification check all staged
    invariants without requiring the historical pre-repair gap counts.
    ``post_repair=True`` checks the working copy after complete_unity_project.py:
    staged files must equal the staged content plus the documented repairs and
    patches, and the copied template files must match their templates.
    """
    errors = []
    plan = post_repair_plan() if post_repair else None
    cfg = load_game_source_config()
    game_names = game_assembly_names(cfg)
    game_set = set(game_names)
    if expected_gaps is _DEFAULT_EXPECTED_GAPS:
        expected_gaps = EXPECTED_OFFLINE_GAPS
    assets_root = os.path.join(WORK_PROJECT, "Assets")
    plugins_dir = os.path.join(assets_root, "Plugins")
    plugin_dlls = sorted(n for n in os.listdir(plugins_dir) if n.endswith(".dll"))
    game_dlls_present = sorted(n for n in plugin_dlls if n[:-4] in game_set)
    support_dlls = sorted(n for n in plugin_dlls if n[:-4] not in game_set)
    support_unchanged = 0
    support_meta_unchanged = 0
    original_managed = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Managed")
    for name in support_dlls:
        work = os.path.join(plugins_dir, name)
        orig = os.path.join(original_managed, name)
        if os.path.isfile(orig) and same_bytes(work, orig):
            support_unchanged += 1
        else:
            errors.append("support DLL does not match original game Managed: " + name)
        wm = work + ".meta"
        om = os.path.join(ORIG_EXPORT, "Assets", "Plugins", name) + ".meta"
        if os.path.isfile(wm) and os.path.isfile(om) and same_bytes(wm, om):
            support_meta_unchanged += 1
        else:
            errors.append("support DLL meta changed/missing unexpectedly: " + name)
    for name in DUMMY_SUPPORT_DLLS:
        if os.path.exists(os.path.join(plugins_dir, name)):
            errors.append("dummy support DLL still present: " + name)
    for asm in game_names:
        for p in (os.path.join(plugins_dir, asm + ".dll"),
                  os.path.join(plugins_dir, asm + ".dll.meta")):
            if os.path.exists(p):
                errors.append("game DLL or meta still present in Assets/Plugins: " + os.path.basename(p))

    # 1. 24 game assemblies staged as source, with asmdefs, deterministic metas,
    #    compatibility fixes, and rewritten MonoScript GUID references.
    target_root = os.path.join(WORK_PROJECT, *GAME_SOURCE_ROOT.split("/"))
    src_items = {}
    total_game_files = 0
    total_convs = 0
    all_game_source_entries = []
    all_game_meta_entries = []
    csc_rsp_assemblies = []
    compat_fix_items = []
    try:
        game_files_by_asm, expected_dirs, _ = game_source_inventory(game_names)
    except RuntimeError as e:
        errors.append(str(e))
        game_files_by_asm = {}
        expected_dirs = {target_root}
    for asm in game_names:
        mapping = game_files_by_asm.get(asm)
        if mapping is None:
            continue
        asm_dir = os.path.join(target_root, asm)
        matched = 0
        conversions = 0
        allow_unsafe = False
        needs_rsp = False
        src_entries = []
        meta_entries = []
        for rel_in, src in sorted(mapping.items()):
            dst = os.path.join(asm_dir, *rel_in.split("/"))
            txt, converted, fixes = converted_game_source(asm, rel_in, src)
            conversions += converted
            if fixes:
                rel_proj = os.path.relpath(dst, WORK_PROJECT).replace(os.sep, "/")
                compat_fix_items.append({"assembly": asm, "source_path": rel_in,
                                         "project_path": rel_proj, "fixes": fixes})
            if re.search(r"\bunsafe\b", txt):
                allow_unsafe = True
            if has_unsigned_right_shift(txt):
                needs_rsp = True
            rel_proj_dir = f"Assets/GameAssemblies/{asm}"
            expected_bytes = txt.encode("utf-8")
            if plan:
                try:
                    expected_bytes = plan["expected_bytes"](f"{rel_proj_dir}/{rel_in}", expected_bytes)
                except Exception as e:
                    errors.append(f"post-repair transform failed: {asm}/{rel_in}: {e}")
            actual_bytes = None
            if os.path.isfile(dst):
                with open(dst, "rb") as f:
                    actual_bytes = f.read()
            if actual_bytes == expected_bytes:
                matched += 1
            else:
                errors.append(f"staged game source mismatch: {asm}/{rel_in}")
            src_entries.append((rel_in, hashlib.sha256(actual_bytes).hexdigest()
                                if actual_bytes is not None else "missing"))
            rel_proj = os.path.relpath(dst, WORK_PROJECT).replace(os.sep, "/")
            expected_meta = cs_meta_text(game_source_guid(rel_proj))
            meta_path = dst + ".meta"
            actual_meta = read_text(meta_path) if os.path.isfile(meta_path) else ""
            if actual_meta != expected_meta:
                errors.append(f"staged game source meta mismatch: {asm}/{rel_in}")
            meta_entries.append((rel_in, hashlib.sha256(actual_meta.encode("utf-8")).hexdigest()))
        target_cs = {
            os.path.relpath(os.path.join(dp, n), asm_dir).replace(os.sep, "/")
            for dp, _, fs in os.walk(asm_dir) for n in fs if n.endswith(".cs")
        }
        if target_cs != set(mapping):
            errors.append(f"unexpected game source file set: {asm}")
        refs_expected = game_internal_refs(asm, game_set)
        asmdef_path = os.path.join(asm_dir, asm + ".asmdef")
        asmdef_ok = False
        if os.path.isfile(asmdef_path):
            try:
                ad = json.loads(read_text(asmdef_path))
                asmdef_ok = (ad == json.loads(game_asmdef_text(asm, refs_expected, allow_unsafe)))
            except Exception:
                asmdef_ok = False
        if not asmdef_ok:
            errors.append("asmdef missing/mismatch: " + asm)
        meta_ad = read_text(asmdef_path + ".meta") if os.path.isfile(asmdef_path + ".meta") else ""
        if meta_ad != asmdef_meta_text(game_source_guid(
                os.path.relpath(asmdef_path, WORK_PROJECT).replace(os.sep, "/"))):
            errors.append("asmdef meta missing/mismatch: " + asm)
        rsp_path = os.path.join(asm_dir, "csc.rsp")
        if needs_rsp:
            csc_rsp_assemblies.append(asm)
            rsp_txt = read_text(rsp_path) if os.path.isfile(rsp_path) else ""
            meta_rsp = read_text(rsp_path + ".meta") if os.path.isfile(rsp_path + ".meta") else ""
            if rsp_txt != CSC_RSP_TEXT:
                errors.append("csc.rsp missing/mismatch: " + asm)
            if meta_rsp != default_meta_text(game_source_guid(
                    os.path.relpath(rsp_path, WORK_PROJECT).replace(os.sep, "/"))):
                errors.append("csc.rsp meta missing/mismatch: " + asm)
        elif os.path.exists(rsp_path) or os.path.exists(rsp_path + ".meta"):
            errors.append("unexpected csc.rsp for assembly: " + asm)
        src_items[asm] = {
            "files": matched,
            "namespace_conversions": conversions,
            "allow_unsafe": allow_unsafe,
            "csc_rsp": needs_rsp,
            "references": refs_expected,
            "source_tree_sha256": tree_digest(src_entries),
            "meta_tree_sha256": tree_digest(meta_entries),
        }
        total_game_files += matched
        total_convs += conversions
        all_game_source_entries.extend((f"{asm}/{rel_in}", digest) for rel_in, digest in src_entries)
        all_game_meta_entries.extend((f"{asm}/{rel_in}", digest) for rel_in, digest in meta_entries)
    for d in sorted(expected_dirs):
        relp = os.path.relpath(d, WORK_PROJECT).replace(os.sep, "/")
        meta_path = d + ".meta"
        actual = read_text(meta_path) if os.path.isfile(meta_path) else ""
        if actual != folder_meta_text(game_source_guid(relp)):
            errors.append("game source folder meta missing/mismatch: " + relp)

    # Rewritten MonoScript references: no old game DLL GUID references remain.
    guid_by_source = {}
    for e in cfg["entries"]:
        relp = os.path.join(GAME_SOURCE_ROOT, e["assembly"], *e["source_path"].split("/")).replace(os.sep, "/")
        guid_by_source[(e["assembly"], e["source_path"])] = game_source_guid(relp)
    replacements = {}
    for e in cfg["entries"]:
        old = "{fileID: %s, guid: %s, type: 3}" % (e["dll_file_id"], e["dll_guid"])
        new = "{fileID: 11500000, guid: %s, type: 3}" % guid_by_source[(e["assembly"], e["source_path"])]
        replacements[old] = new
    present_counts = collections.Counter()
    old_remaining = 0
    for dp, dnames, fs in os.walk(assets_root):
        dnames[:] = sorted(d for d in dnames if d != "Plugins")
        for fn in sorted(fs):
            if not fn.endswith((".prefab", ".unity", ".asset")):
                continue
            txt = read_text(os.path.join(dp, fn))
            if "guid: " not in txt:
                continue
            for old, new in replacements.items():
                if old in txt:
                    old_remaining += txt.count(old)
                if new in txt:
                    present_counts[old] += txt.count(new)
    ref_entries = []
    for e in cfg["entries"]:
        old = "{fileID: %s, guid: %s, type: 3}" % (e["dll_file_id"], e["dll_guid"])
        relp = os.path.join(GAME_SOURCE_ROOT, e["assembly"], *e["source_path"].split("/")).replace(os.sep, "/")
        guid = guid_by_source[(e["assembly"], e["source_path"])]
        meta_path = os.path.join(WORK_PROJECT, *relp.split("/")) + ".meta"
        if not os.path.isfile(meta_path) or ("guid: " + guid) not in read_text(meta_path):
            errors.append("script-ref source meta missing/mismatch: " + e["full_name"])
        if present_counts[old] < e["original_reference_count"]:
            errors.append("script-ref source references missing: " + e["full_name"])
        ref_entries.append({
            "assembly": e["assembly"],
            "dll_guid": e["dll_guid"],
            "dll_file_id": e["dll_file_id"],
            "class_name": e["class_name"],
            "full_name": e["full_name"],
            "source_path": relp,
            "source_guid": guid,
            "original_reference_count": e["original_reference_count"],
            "present_references": present_counts[old],
        })
    if old_remaining:
        errors.append("old game DLL MonoScript references remain: %d" % old_remaining)

    # 2. Validated script source in place, existing script .meta files preserved.
    source_maps = {asm: source_map_for(asm) for asm in SCRIPT_ASSEMBLIES}
    src_summary = {}
    total_staged = 0
    all_source_entries = []
    all_meta_entries = []
    for asm, spec in SCRIPT_ASSEMBLIES.items():
        mapping, excluded = source_maps[asm]
        target_root = os.path.join(WORK_PROJECT, spec["target"])
        orig_root = os.path.join(ORIG_EXPORT, spec["target"])
        matched = 0
        converted_count = 0
        staged_entries = []
        meta_entries = []
        proj_prefix = f"Assets/Scripts/{asm}"
        template_extras = {}
        if plan:
            for trelp in plan["templates"]:
                if trelp.startswith(proj_prefix + "/"):
                    sub = trelp[len(proj_prefix) + 1:]
                    if sub not in mapping:
                        template_extras[sub] = trelp
        for relp, src in mapping.items():
            dst = os.path.join(target_root, *relp.split("/"))
            expected_txt, converted = convert_file_scoped_namespace(read_text(src))
            converted_count += converted
            expected_bytes = expected_txt.encode("utf-8")
            if plan:
                try:
                    expected_bytes = plan["expected_bytes"](f"{proj_prefix}/{relp}", expected_bytes)
                except Exception as e:
                    errors.append(f"post-repair transform failed: {asm}/{relp}: {e}")
            actual_bytes = None
            if os.path.isfile(dst):
                with open(dst, "rb") as f:
                    actual_bytes = f.read()
            if actual_bytes == expected_bytes:
                matched += 1
            else:
                errors.append(f"staged source mismatch: {asm}/{relp}")
            staged_entries.append((relp, hashlib.sha256(actual_bytes).hexdigest()
                                   if actual_bytes is not None else "missing"))
        target_cs = {
            os.path.relpath(os.path.join(dp, n), target_root).replace(os.sep, "/")
            for dp, _, fs in os.walk(target_root) for n in fs if n.endswith(".cs")
        }
        if target_cs != set(mapping) | set(template_extras):
            errors.append(f"unexpected source file set in working copy: {asm}")
        for sub, trelp in sorted(template_extras.items()):
            dst = os.path.join(target_root, *sub.split("/"))
            actual_bytes = None
            if os.path.isfile(dst):
                with open(dst, "rb") as f:
                    actual_bytes = f.read()
            try:
                expected_bytes = plan["expected_bytes"](trelp, b"")
            except Exception as e:
                errors.append(f"post-repair transform failed: {asm}/{sub}: {e}")
                continue
            if actual_bytes != expected_bytes:
                errors.append(f"post-repair template mismatch: {asm}/{sub}")
        orig_metas = sorted(
            os.path.join(dp, n) for dp, _, fs in os.walk(orig_root) for n in fs if n.endswith(".cs.meta")
        )
        metas_preserved = 0
        for orig_meta in orig_metas:
            relp = os.path.relpath(orig_meta, orig_root)
            dst_meta = os.path.join(target_root, relp)
            meta_entry_rel = relp.replace(os.sep, "/")
            if os.path.isfile(dst_meta) and same_bytes(orig_meta, dst_meta):
                metas_preserved += 1
                meta_entries.append((meta_entry_rel, sha256_file(dst_meta)))
            else:
                errors.append(f"script meta changed/missing: {asm}/{relp}")
                meta_entries.append((meta_entry_rel, "missing"))
        if len(orig_metas) != spec["expected_metas"]:
            errors.append(f"original meta count changed for {asm}: {len(orig_metas)}")
        # Scan staged source for the patterns previously fixed in the AR script set.
        accessor_calls = enum_none = public_mirror = 0
        for src in mapping.values():
            txt = read_text(src)
            accessor_calls += len(re.findall(r"\.(?:get|set|add|remove)_[A-Za-z0-9_]+\(", txt))
            enum_none += txt.count("CollisionDetectionMode2D.None")
            public_mirror += len(re.findall(
                r"public override void (?:SerializeSyncVars|DeserializeSyncVars)\(", txt))
        src_summary[asm] = {
            "staged_files": matched,
            "expected_files": spec["expected_files"],
            "source_tree": rel(os.path.join(BUILD_SRC, asm)),
            "excluded_generated": excluded,
            "preserved_cs_meta_files": metas_preserved,
            "expected_cs_meta_files": spec["expected_metas"],
            "file_scoped_namespaces_converted": converted_count,
            "expected_namespace_conversions": EXPECTED_NAMESPACE_CONVERSIONS[asm],
            "staged_tree_sha256": tree_digest(staged_entries),
            "preserved_meta_tree_sha256": tree_digest(meta_entries),
            "accessor_calls": accessor_calls,
            "enum_none_uses": enum_none,
            "public_mirror_overrides": public_mirror,
        }
        all_source_entries.extend((f"{asm}/{relp}", digest) for relp, digest in staged_entries)
        all_meta_entries.extend((f"{asm}/{relp}", digest) for relp, digest in meta_entries)
        total_staged += matched
        if accessor_calls or enum_none or public_mirror:
            errors.append(f"validated source still has old Unity error patterns: {asm}")
        if converted_count != EXPECTED_NAMESPACE_CONVERSIONS[asm]:
            errors.append(f"unexpected C# 9 namespace conversion count for {asm}: {converted_count}")
    if total_staged != 3018:
        errors.append(f"expected 3,018 validated source files, got {total_staged}")

    # 3. Native plugins and deterministic Linux plugin .meta files.
    native_items = []
    native_source_dir = os.path.join(GAME, "StreetsOfRogueLinux_Data", "Plugins")
    for spec in NATIVE_SPECS:
        src = os.path.join(native_source_dir, spec["name"])
        dst = os.path.join(WORK_PROJECT, *spec["target"].split("/"))
        ok_src = (os.path.isfile(src) and os.path.getsize(src) == spec["bytes"]
                  and sha256_file(src) == spec["sha256"])
        archived = bool(plan and spec["target"] in plan["relocated_native"])
        if archived:
            archive_dir = os.path.join(WORK_PROJECT, "UnusedPlugins", "EOS")
            archived_file = os.path.join(archive_dir, spec["name"])
            ok_dst = (not os.path.exists(dst)
                      and os.path.isfile(archived_file)
                      and os.path.getsize(archived_file) == spec["bytes"]
                      and sha256_file(archived_file) == spec["sha256"])
            meta = archived_file + ".meta"
            meta_rel = "UnusedPlugins/EOS/" + spec["name"] + ".meta"
        else:
            ok_dst = (os.path.isfile(dst) and os.path.getsize(dst) == spec["bytes"]
                      and sha256_file(dst) == spec["sha256"])
            meta = dst + ".meta"
            meta_rel = spec["target"] + ".meta"
        expected_meta = native_meta_text(spec)
        actual_meta = read_text(meta) if os.path.isfile(meta) else None
        meta_analysis = parse_native_meta(actual_meta)
        expected_cpu = "ARM64" if spec["arch"] == "aarch64" else "x86_64"
        meta_ok = (actual_meta == expected_meta
                   and meta_analysis["platforms"] == ["Any", "Editor", "Standalone"]
                   and meta_analysis["any_enabled"] is False
                   and meta_analysis["editor_enabled"] is False
                   and meta_analysis["linux_enabled"] is True
                   and meta_analysis["linux_cpu"] == expected_cpu
                   and meta_analysis["linux_first"] == "Standalone: Linux64")
        if not ok_src:
            errors.append("original native plugin changed/missing: " + spec["name"])
        if not ok_dst:
            errors.append("staged native plugin missing/mismatch: " + spec["name"])
        if not meta_ok:
            errors.append("staged native plugin meta missing/mismatch: " + spec["name"])
        enabled_for = (f"Standalone:Linux64:{meta_analysis['linux_cpu']}"
                       if meta_analysis["linux_enabled"] and meta_analysis["linux_cpu"] else None)
        native_items.append({
            "name": spec["name"],
            "arch": spec["arch"],
            "target": spec["target"],
            "bytes": spec["bytes"],
            "sha256": spec["sha256"],
            "target_ok": ok_dst,
            "meta_path": meta_rel,
            "meta_present": os.path.isfile(meta),
            "meta_ok": meta_ok,
            "meta_sha256": sha256_file(meta) if os.path.isfile(meta) else None,
            "meta_expected_sha256": hashlib.sha256(expected_meta.encode("utf-8")).hexdigest(),
            "guid": native_guid(spec),
            "parsed_platforms": meta_analysis["platforms"],
            "any_enabled": meta_analysis["any_enabled"],
            "editor_cpu": meta_analysis["editor_cpu"],
            "linux_enabled": meta_analysis["linux_enabled"],
            "linux_cpu": meta_analysis["linux_cpu"],
            "enabled_for": enabled_for,
            "editor_enabled": meta_analysis["editor_enabled"],
        })
    native_bytes = sum(x["bytes"] for x in native_items)

    # 4. Character Pack marker, post-build helper, and deterministic helper meta.
    char_items = []
    for relp in CHARACTER_PACK["targets"]:
        p = os.path.join(WORK_PROJECT, *relp.split("/"))
        ok = (os.path.isfile(p) and os.path.getsize(p) == CHARACTER_PACK["bytes"]
              and sha256_file(p) == CHARACTER_PACK["sha256"])
        if not ok:
            errors.append("CharacterPack marker mismatch: " + relp)
        char_items.append({
            "path": relp,
            "bytes": os.path.getsize(p) if os.path.isfile(p) else 0,
            "sha256": sha256_file(p) if os.path.isfile(p) else None,
        })
    postbuild = os.path.join(WORK_PROJECT, *CHARACTER_PACK["post_build_script"].split("/"))
    postbuild_txt = read_text(postbuild) if os.path.isfile(postbuild) else ""
    postbuild_ok = bool(postbuild_txt) and "CharacterPack.dat" in postbuild_txt
    if not postbuild_ok:
        errors.append("missing CharacterPack post-build helper")
    postbuild_meta = postbuild + ".meta"
    expected_script_meta = character_pack_script_meta_text()
    script_meta_ok = (os.path.isfile(postbuild_meta)
                      and read_text(postbuild_meta) == expected_script_meta)
    if not script_meta_ok:
        errors.append("missing/mismatched CharacterPack post-build helper meta")

    # 5. WAV headers and default cursor meta.
    audio_work = os.path.join(WORK_PROJECT, "Assets", "AudioClip")
    audio_orig = os.path.join(ORIG_EXPORT, "Assets", "AudioClip")
    wav_total, wav_zero_work = zero_header_wavs(audio_work)
    _, wav_zero_orig = zero_header_wavs(audio_orig)
    meta_orig = read_text(os.path.join(ORIG_EXPORT, "Assets", "Texture2D", "NormalCursor.png.meta"))
    meta_work = read_text(os.path.join(WORK_PROJECT, "Assets", "Texture2D", "NormalCursor.png.meta"))
    cur_orig = 2 if "textureCompression: 2" in meta_orig else -1
    cur_work = 0 if ("textureCompression: 0" in meta_work
                     and "textureCompression: 2" not in meta_work) else -1

    # 6. Remaining offline gaps measured in the staged project.
    dummy_shaders = 0
    missing_ref_files = {}
    missing_ref_count = 0
    assets_root = os.path.join(WORK_PROJECT, "Assets")
    for dp, _, fs in os.walk(assets_root):
        for name in fs:
            p = os.path.join(dp, name)
            if name.endswith(".shader"):
                if "//DummyShaderTextExporter" in read_text(p):
                    dummy_shaders += 1
            if name.endswith((".prefab", ".unity")):
                n = read_text(p).count("m_Script: {fileID: 0}")
                if n:
                    r = os.path.relpath(p, assets_root).replace(os.sep, "/")
                    missing_ref_files[r] = n
                    missing_ref_count += n
    gaps = {
        "dummy_shaders": dummy_shaders,
        "missing_script_reference_files": len(missing_ref_files),
        "missing_script_references": missing_ref_count,
    }

    state = {
        "game_source_assemblies": {
            "count": len(src_items),
            "expected": 24,
            "source_root": GAME_SOURCE_ROOT,
            "total_files": total_game_files,
            "total_namespace_conversions": total_convs,
            "total_metas": total_game_files,
            "asmdef_count": len(src_items),
            "csc_rsp_assemblies": sorted(csc_rsp_assemblies),
            "compatibility_fixes": compat_fix_items,
            "plugin_dlls_total": len(plugin_dlls),
            "support_dlls_total": len(support_dlls),
            "support_dlls_original_source": "original game StreetsOfRogueLinux_Data/Managed",
            "support_dlls_unchanged": support_unchanged,
            "support_dll_metas_unchanged": support_meta_unchanged,
            "game_dlls_remaining": len(game_dlls_present),
            "items": src_items,
            "source_tree_sha256": tree_digest(all_game_source_entries),
            "meta_tree_sha256": tree_digest(all_game_meta_entries),
        },
        "monoscript_references": {
            "mapping_config": rel(GAME_SOURCE_CONFIG),
            "mapping_config_sha256": sha256_file(GAME_SOURCE_CONFIG),
            "unique_mappings": len(cfg["entries"]),
            "total_original_references": sum(e["original_reference_count"] for e in cfg["entries"]),
            "present_references": sum(present_counts.values()),
            "old_game_dll_references_remaining": old_remaining,
            "entries": ref_entries,
        },
        "validated_source": {
            "total_staged_files": total_staged,
            "staged_tree_sha256": tree_digest(all_source_entries),
            "preserved_meta_tree_sha256": tree_digest(all_meta_entries),
            "assemblies": src_summary,
        },
        "native_plugins": {
            "count": sum(1 for item in native_items if item["target_ok"]),
            "meta_count": sum(1 for item in native_items if item["meta_ok"]),
            "total_bytes": native_bytes,
            "items": native_items,
        },
        "character_pack": {
            "bytes": CHARACTER_PACK["bytes"],
            "sha256": CHARACTER_PACK["sha256"],
            "targets": char_items,
            "post_build_script": CHARACTER_PACK["post_build_script"],
            "post_build_script_present": postbuild_ok,
            "post_build_script_sha256": sha256_file(postbuild) if os.path.isfile(postbuild) else None,
            "post_build_script_meta": CHARACTER_PACK["post_build_script"] + ".meta",
            "post_build_script_meta_present": os.path.isfile(postbuild_meta),
            "post_build_script_meta_ok": script_meta_ok,
            "post_build_script_meta_sha256": (sha256_file(postbuild_meta)
                                              if os.path.isfile(postbuild_meta) else None),
            "post_build_script_guid": character_pack_script_guid(),
        },
        "wav_headers": {
            "wav_files": wav_total,
            "zero_headers_original": wav_zero_orig,
            "zero_headers_work": wav_zero_work,
        },
        "cursor_meta": {
            "compression_original": cur_orig,
            "compression_work": cur_work,
        },
        "unresolved_offline_gaps": gaps,
    }

    gs = state["game_source_assemblies"]
    refs_state = state["monoscript_references"]
    expect = [
        (gs["count"] == EXPECTED_GAME_SOURCE["assemblies"]
         and gs["total_files"] == EXPECTED_GAME_SOURCE["files"]
         and gs["total_namespace_conversions"] == EXPECTED_GAME_SOURCE["namespace_conversions"],
         "expected 24 game assemblies / 4,774 source files / 4,544 namespace conversions staged"),
        (len(gs["csc_rsp_assemblies"]) == EXPECTED_GAME_SOURCE["csc_rsp_assemblies"]
         and len(gs["compatibility_fixes"]) == EXPECTED_GAME_SOURCE["compatibility_fixes"],
         "expected csc.rsp preview and compatibility fixes for game source"),
        (gs["plugin_dlls_total"] == EXPECTED_SUPPORT_DLLS
         and gs["support_dlls_total"] == EXPECTED_SUPPORT_DLLS
         and gs["support_dlls_unchanged"] == EXPECTED_SUPPORT_DLLS
         and gs["support_dll_metas_unchanged"] == EXPECTED_SUPPORT_DLLS
         and gs["game_dlls_remaining"] == 0,
         "expected 32 real support DLLs/metas from original Managed and 0 game DLLs left in Assets/Plugins"),
        (len(gs["source_tree_sha256"]) == 64 and len(gs["meta_tree_sha256"]) == 64
         and all(len(a.get("source_tree_sha256", "")) == 64
                 and len(a.get("meta_tree_sha256", "")) == 64
                 for a in gs["items"].values()),
         "game source/meta tree digests are invalid"),
        (refs_state["unique_mappings"] == EXPECTED_GAME_SOURCE["script_ref_entries"]
         and refs_state["old_game_dll_references_remaining"] == 0
         and refs_state["present_references"] >= EXPECTED_GAME_SOURCE["script_refs_rewritten"],
         "DLL MonoScript references were not fully rewritten to source scripts"),
        (state["native_plugins"]["count"] == EXPECTED_NATIVE["count"]
         and state["native_plugins"]["meta_count"] == EXPECTED_NATIVE["count"],
         "expected 4 staged native plugins with deterministic metas"),
        (state["native_plugins"]["total_bytes"] == EXPECTED_NATIVE["total_bytes"]
         and all(x["bytes"] == y["bytes"] for x, y in zip(native_items, NATIVE_SPECS)),
         "native plugin sizes do not match"),
        (all(item["meta_ok"] and item["any_enabled"] is False
             and item["editor_enabled"] is False and item["linux_enabled"] is True
             and item["enabled_for"] in ("Standalone:Linux64:x86_64", "Standalone:Linux64:ARM64")
             for item in native_items),
         "native plugin metas are not Linux-only deterministic settings"),
        (all(len(a.get("staged_tree_sha256", "")) == 64
             and len(a.get("preserved_meta_tree_sha256", "")) == 64
             for a in src_summary.values())
         and len(state["validated_source"]["staged_tree_sha256"]) == 64
         and len(state["validated_source"]["preserved_meta_tree_sha256"]) == 64,
         "staged source/meta tree digests are invalid"),
        ({k: state["wav_headers"][k] for k in EXPECTED_WAV} == EXPECTED_WAV,
         "WAV header repair counts do not match"),
        ({k: state["cursor_meta"][k] for k in EXPECTED_CURSOR} == EXPECTED_CURSOR,
         "default cursor compression state does not match"),
    ]
    if expected_gaps is not None:
        expect.append((gaps == expected_gaps, "unresolved offline gap counts changed"))
    errors.extend(msg for ok, msg in expect if not ok)
    return state, errors


def stage_offline(report_path=DEFAULT_REPORT):
    """Stage all artifacts offline, write the report, and return (status, report, path)."""
    errors = []
    report_path = os.path.abspath(report_path)
    try:
        load_game_source_config()
        source_maps = {asm: source_map_for(asm) for asm in SCRIPT_ASSEMBLIES}
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)
        report = {
            "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "failed",
            "errors": [str(e)],
            "original_export": {"path": rel(ORIG_EXPORT),
                                "manifest": rel(EXPORT_MANIFEST),
                                "manifest_sha256": baseline_export_sha(),
                                **export_state()},
            "working_copy": rel(WORK_PROJECT),
        }
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
            f.write("\n")
        return "failed", report, report_path

    orig_before = export_state()
    if baseline_export_sha() is None:
        errors.append("missing original export baseline manifest: " + rel(EXPORT_MANIFEST))
    if not expected_export_ok(orig_before):
        errors.append(f"original export state mismatch before staging: {orig_before}")
    ensure_work_copy()
    applied = {}
    try:
        game_applied = stage_game_sources()
        applied["game_source_assemblies"] = game_applied["game_source_assemblies"]
        applied["game_source_files"] = game_applied["game_source_files"]
        applied["game_source_namespace_conversions"] = game_applied["game_source_namespace_conversions"]
        applied["game_source_csc_rsp"] = game_applied["game_source_csc_rsp"]
        applied["game_source_compatibility_fixes"] = game_applied["game_source_compatibility_fixes"]
        applied["game_dlls_removed"] = game_applied["game_dlls_removed"]
        applied["support_dlls_replaced_from_original"] = game_applied["support_dlls_replaced_from_original"]
        applied["dummy_support_dlls_removed"] = game_applied["dummy_support_dlls_removed"]
        applied["monoscript_refs_rewritten"] = game_applied["monoscript_refs_rewritten"]
        applied["monoscript_ref_files_changed"] = game_applied["monoscript_ref_files_changed"]
        applied["validated_source"] = stage_validated_source(source_maps)
        native_result = stage_native_plugins()
        applied["native_plugins"] = native_result["plugins"]
        applied["native_plugin_metas"] = native_result["metas"]
        char_result = stage_character_pack()
        applied["character_pack_markers"] = char_result["markers"]
        applied["editor_postbuild_files"] = (char_result["post_build_script"]
                                             + char_result["post_build_script_meta"])
        applied["wav_headers_repaired"] = repair_wav_headers()
        applied["cursor_meta_updated"] = repair_cursor_meta()
    except Exception as e:
        errors.append(str(e))
    state, measure_errors = measure_working_copy()
    errors.extend(measure_errors)
    orig_after = export_state()
    if orig_after != orig_before:
        errors.append(f"original export changed during staging: {orig_after}")
    if not expected_export_ok(orig_after):
        errors.append("original export does not match baseline manifest after staging")

    status = "passed" if not errors else "failed"
    report = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": status,
        "errors": errors,
        "original_export": {"path": rel(ORIG_EXPORT),
                            "manifest": rel(EXPORT_MANIFEST),
                            "manifest_sha256": baseline_export_sha(),
                            **orig_after},
        "working_copy": rel(WORK_PROJECT),
        "applied_this_run": applied,
        **state,
    }
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    return status, report, report_path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", default=DEFAULT_REPORT, help="JSON report path")
    args = ap.parse_args()

    status, report, report_path = stage_offline(report_path=args.report)
    print("status=" + status)
    if "game_source_assemblies" in report:
        gs = report["game_source_assemblies"]
        refs = report["monoscript_references"]
        print("game source assemblies: %d/24; source files: %d; namespace conversions: %d; "
              "csc.rsp: %d; compatibility fixes: %d; game DLLs remaining: %d; support DLLs unchanged: %d" % (
                  gs["count"], gs["total_files"], gs["total_namespace_conversions"],
                  len(gs["csc_rsp_assemblies"]), len(gs["compatibility_fixes"]),
                  gs["game_dlls_remaining"], gs["support_dlls_unchanged"]))
        print("MonoScript refs: %d mappings, %d present refs, %d old DLL refs remaining; "
              "script source files: %d/3018" % (
                  refs["unique_mappings"], refs["present_references"],
                  refs["old_game_dll_references_remaining"],
                  report["validated_source"]["total_staged_files"]))
        print("native plugins: %d (%d bytes, %d metas); CharacterPack targets: %d; "
              "WAV headers repaired: %d; cursor meta: %s" % (
                  report["native_plugins"]["count"], report["native_plugins"]["total_bytes"],
                  report["native_plugins"]["meta_count"],
                  len(report["character_pack"]["targets"]),
                  report["applied_this_run"].get("wav_headers_repaired", 0),
                  report["cursor_meta"]["compression_work"]))
        print("unresolved offline gaps: " + json.dumps(report["unresolved_offline_gaps"]))
    if report.get("errors"):
        for e in report["errors"]:
            print("error: " + e, file=sys.stderr)
    print("wrote " + rel(report_path))
    return 0 if status == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
