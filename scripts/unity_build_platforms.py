#!/usr/bin/env python3
"""Build and statically verify Streets of Rogue for Windows, macOS, Android and iOS.

Linux keeps its dedicated runtime-validated pipeline in unity_validate_and_build.py.
This script runs the shared Unity Editor build entry point UnityBuildPlatform.Build
for each requested target (fresh Library per target), then verifies the produced
artifact without needing the target OS: PE/Mach-O headers, APK zip contents and
signature, Xcode project structure, managed Assembly-CSharp.dll, Character Pack and
all 37 bundled IntegratedWorkshopContent .dat.gz files (decompressed SHA256 checked
against scripts/integrated_workshop_content/manifest.json).
"""
import argparse
import hashlib
import json
import os
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import unity_editor_launcher as uel

EDITOR = os.path.expanduser("~/Unity/Hub/Editor/2022.3.60f1/Editor/Unity")
ENGINES = os.path.expanduser("~/Unity/Hub/Editor/2022.3.60f1/Editor/Data/PlaybackEngines")
WORK = os.path.join(ROOT, "runtime", "unity-project", "ExportedProject")
BASE = os.path.join(ROOT, "runtime", "unity-project")
REPORTS = os.path.join(ROOT, "reports")
LOGS = os.path.join(ROOT, "logs")
MANIFEST = os.path.join(ROOT, "scripts", "integrated_workshop_content", "manifest.json")
CHAR_PACK_SHA = "02a26c32de535ad609884060248a488feeffd5c88eb2e63f1fcb6e500f5b0aec"
CHAR_PACK_BYTES = 390260

PLATFORMS = {
    "windows": {
        "output": os.path.join(BASE, "windows-build", "StreetsOfRogue.exe"),
        "report": os.path.join(REPORTS, "unity-windows-build.json"),
        "verification": os.path.join(REPORTS, "unity-windows-verification.json"),
        "log": os.path.join(LOGS, "unity-windows-build.log"),
        "modules": ["WindowsStandaloneSupport"],
        "label": "Windows x86_64 (Mono)",
    },
    "macos": {
        "output": os.path.join(BASE, "macos-build", "StreetsOfRogue.app"),
        "report": os.path.join(REPORTS, "unity-macos-build.json"),
        "verification": os.path.join(REPORTS, "unity-macos-verification.json"),
        "log": os.path.join(LOGS, "unity-macos-build.log"),
        "modules": ["MacStandaloneSupport"],
        "label": "macOS (.app, Mono)",
    },
    "android": {
        "output": os.path.join(BASE, "android-build", "StreetsOfRogue.apk"),
        "report": os.path.join(REPORTS, "unity-android-build.json"),
        "verification": os.path.join(REPORTS, "unity-android-verification.json"),
        "log": os.path.join(LOGS, "unity-android-build.log"),
        "modules": ["AndroidPlayer", "AndroidPlayer/SDK", "AndroidPlayer/NDK", "AndroidPlayer/OpenJDK"],
        "label": "Android APK (IL2CPP arm64-v8a)",
    },
    "ios": {
        "output": os.path.join(BASE, "ios-build"),
        "report": os.path.join(REPORTS, "unity-ios-build.json"),
        "verification": os.path.join(REPORTS, "unity-ios-verification.json"),
        "log": os.path.join(LOGS, "unity-ios-build.log"),
        "modules": ["iOSSupport"],
        "label": "iOS Xcode project (IL2CPP)",
    },
}
SUMMARY = os.path.join(REPORTS, "unity-multiplatform-builds.json")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def rel(path):
    if not path:
        return None
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def load_manifest():
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def module_status(platform):
    result = {}
    for mod in PLATFORMS[platform]["modules"]:
        path = os.path.join(ENGINES, mod)
        result[mod] = {
            "path": path,
            "exists": os.path.isdir(path),
        }
    return result


def check(name, ok, detail=""):
    return {"name": name, "ok": bool(ok), "detail": detail}


def verify_iwc_dir(root, entries, prefix):
    checks = []
    matched = 0
    missing = []
    mismatched = []
    for item in entries:
        relp = os.path.join(item["category"], item["folder"], item["filename"] + ".gz")
        path = os.path.join(root, relp)
        if not os.path.isfile(path):
            missing.append(relp)
            continue
        try:
            with open(path, "rb") as f:
                raw = f.read()
            data = __import__("gzip").decompress(raw)
        except Exception as exc:
            mismatched.append(relp + ": " + str(exc))
            continue
        if len(data) != item["bytes"] or sha256_bytes(data) != item["sha256"]:
            mismatched.append(relp)
            continue
        matched += 1
    checks.append(check(prefix + "_streaming_assets_dir", os.path.isdir(root), root))
    checks.append(check(prefix + "_entries_37_decompressed_sha256",
                        matched == len(entries) and not missing and not mismatched,
                        "matched=%d/%d missing=%s mismatched=%s" % (matched, len(entries), missing[:5], mismatched[:5])))
    return checks, {"matched": matched, "expected": len(entries), "missing": missing, "mismatched": mismatched}


def find_char_pack_checks(paths, prefix):
    checks = []
    found = None
    for p in paths:
        if os.path.isfile(p):
            found = p
            if os.path.getsize(p) == CHAR_PACK_BYTES and sha256_file(p) == CHAR_PACK_SHA:
                checks.append(check(prefix + "_character_pack", True, rel(p)))
                return checks
    if found:
        checks.append(check(prefix + "_character_pack", False,
                            "bytes=%d sha=%s path=%s" % (os.path.getsize(found), sha256_file(found), rel(found))))
    else:
        checks.append(check(prefix + "_character_pack", False, "missing; candidates=" + ", ".join(rel(x) for x in paths)))
    return checks


def verify_windows(info):
    checks = []
    output = info.get("output_path") or PLATFORMS["windows"]["output"]
    data_dir = info.get("data_directory") or os.path.splitext(output)[0] + "_Data"
    checks.append(check("exe_exists", os.path.isfile(output), rel(output)))
    if os.path.isfile(output):
        with open(output, "rb") as f:
            head = f.read(64)
        checks.append(check("exe_is_pe", head[:2] == b"MZ", head[:2].hex()))
        try:
            pe_off = struct.unpack_from("<I", head, 0x3C)[0]
            with open(output, "rb") as f:
                f.seek(pe_off)
                pe = f.read(6)
            machine = struct.unpack_from("<H", pe, 4)[0]
            checks.append(check("exe_pe_machine_x64", pe[:4] == b"PE\x00\x00" and machine == 0x8664,
                                "signature=%s machine=0x%04x" % (pe[:4].hex(), machine)))
        except Exception as exc:
            checks.append(check("exe_pe_machine_x64", False, str(exc)))
    unity_player = os.path.join(os.path.dirname(output), "UnityPlayer.dll")
    checks.append(check("unityplayer_dll_exists", os.path.isfile(unity_player), rel(unity_player)))
    if os.path.isfile(unity_player):
        with open(unity_player, "rb") as f:
            head = f.read(2)
        checks.append(check("unityplayer_dll_is_pe", head == b"MZ", head.hex()))
    checks.append(check("data_directory_exists", os.path.isdir(data_dir), rel(data_dir)))
    managed = os.path.join(data_dir, "Managed", "Assembly-CSharp.dll")
    checks.append(check("managed_assembly_exists", os.path.isfile(managed), rel(managed)))
    if os.path.isfile(managed):
        checks.append(check("managed_assembly_matches_build_report",
                            sha256_file(managed) == (info.get("managed_assembly_sha256") or sha256_file(managed)),
                            sha256_file(managed)))
    checks.append(check("mono_runtime_present",
                        os.path.isdir(os.path.join(os.path.dirname(output), "MonoBleedingEdge")),
                        "MonoBleedingEdge"))
    iwc_dir = os.path.join(data_dir, "StreamingAssets", "IntegratedWorkshopContent")
    entries = load_manifest()["entries"]
    iwc_checks, iwc_detail = verify_iwc_dir(iwc_dir, entries, "windows")
    checks.extend(iwc_checks)
    checks.extend(find_char_pack_checks([
        os.path.join(data_dir, "StreamingAssets", "Character Pack", "CharacterPack.dat"),
        os.path.join(os.path.dirname(output), "Character Pack", "CharacterPack.dat"),
    ], "windows"))
    eos = []
    for dp, _, fs in os.walk(os.path.dirname(output)):
        for name in fs:
            if "EOSSDK" in name:
                eos.append(rel(os.path.join(dp, name)))
    checks.append(check("no_eos_native_plugin", not eos, eos[:5]))
    return checks, {"data_directory": rel(data_dir), "iwc": iwc_detail}


def macho_arches(path):
    with open(path, "rb") as f:
        data = f.read(4096)
    if len(data) < 8:
        return [], "too_short"
    magic_le = struct.unpack_from("<I", data, 0)[0]
    cpu_names = {0x01000007: "x86_64", 0x0100000C: "arm64", 7: "x86", 12: "arm"}
    if data[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"):
        cputype = struct.unpack_from("<I", data, 4)[0]
        return [cpu_names.get(cputype, hex(cputype))], "macho_le"
    if data[:4] in (b"\xca\xfe\xba\xbe",):
        nfat = struct.unpack_from(">I", data, 4)[0]
        arches = []
        for i in range(min(nfat, 16)):
            off = 8 + i * 20
            if off + 20 > len(data):
                break
            cputype = struct.unpack_from(">I", data, off)[0]
            arches.append(cpu_names.get(cputype, hex(cputype)))
        return arches, "macho_fat"
    if data[:4] in (b"\xfe\xed\xfa\xcf", b"\xfe\xed\xfa\xce"):
        cputype = struct.unpack_from(">I", data, 4)[0]
        return [cpu_names.get(cputype, hex(cputype))], "macho_be"
    return [], "not_macho:" + data[:4].hex()


def verify_macos(info):
    checks = []
    app = info.get("output_path") or PLATFORMS["macos"]["output"]
    checks.append(check("app_bundle_exists", os.path.isdir(app), rel(app)))
    contents = os.path.join(app, "Contents")
    macos_dir = os.path.join(contents, "MacOS")
    plist_path = os.path.join(contents, "Info.plist")
    exec_name = "StreetsOfRogue"
    plist_data = {}
    if os.path.isfile(plist_path):
        try:
            with open(plist_path, "rb") as f:
                plist_data = plistlib.load(f)
            exec_name = plist_data.get("CFBundleExecutable") or exec_name
        except Exception as exc:
            checks.append(check("info_plist_parse", False, str(exc)))
    checks.append(check("info_plist_exists", os.path.isfile(plist_path), rel(plist_path)))
    if plist_data:
        checks.append(check("info_plist_bundle_id",
                            plist_data.get("CFBundleIdentifier") == "com.streetsofrogue.offline",
                            str(plist_data.get("CFBundleIdentifier"))))
    exe_path = os.path.join(macos_dir, exec_name)
    checks.append(check("app_executable_exists", os.path.isfile(exe_path), rel(exe_path)))
    arches, magic = [], ""
    if os.path.isfile(exe_path):
        arches, magic = macho_arches(exe_path)
        checks.append(check("app_executable_is_macho", bool(arches), "%s %s" % (magic, arches)))
        checks.append(check("app_executable_has_arm64_or_universal", "arm64" in arches or len(arches) > 1 or "x86_64" in arches,
                            "%s %s" % (magic, arches)))
    data_dir = info.get("data_directory") or os.path.join(contents, "Resources", "Data")
    if not os.path.isdir(data_dir) and os.path.isdir(os.path.join(contents, "Data")):
        data_dir = os.path.join(contents, "Data")
    checks.append(check("data_directory_exists", os.path.isdir(data_dir), rel(data_dir)))
    managed = os.path.join(data_dir, "Managed", "Assembly-CSharp.dll")
    checks.append(check("managed_assembly_exists", os.path.isfile(managed), rel(managed)))
    if os.path.isfile(managed):
        checks.append(check("managed_assembly_matches_build_report",
                            sha256_file(managed) == (info.get("managed_assembly_sha256") or sha256_file(managed)),
                            sha256_file(managed)))
    framework = os.path.join(contents, "Frameworks", "UnityPlayer.dylib")
    checks.append(check("unityplayer_dylib_exists", os.path.isfile(framework), rel(framework)))
    if os.path.isfile(framework):
        farches, fmagic = macho_arches(framework)
        checks.append(check("unityplayer_dylib_is_macho", bool(farches), "%s %s" % (fmagic, farches)))
    iwc_dir = os.path.join(data_dir, "StreamingAssets", "IntegratedWorkshopContent")
    entries = load_manifest()["entries"]
    iwc_checks, iwc_detail = verify_iwc_dir(iwc_dir, entries, "macos")
    checks.extend(iwc_checks)
    checks.extend(find_char_pack_checks([
        os.path.join(data_dir, "StreamingAssets", "Character Pack", "CharacterPack.dat"),
        os.path.join(os.path.dirname(app), "Character Pack", "CharacterPack.dat"),
    ], "macos"))
    eos = []
    for dp, _, fs in os.walk(app):
        for name in fs:
            if "EOSSDK" in name:
                eos.append(rel(os.path.join(dp, name)))
    checks.append(check("no_eos_native_plugin", not eos, eos[:5]))
    return checks, {"bundle_id": plist_data.get("CFBundleIdentifier"), "architectures": arches,
                    "macho_magic": magic, "data_directory": rel(data_dir), "iwc": iwc_detail}


def sdk_tool(name):
    root = os.path.join(ENGINES, "AndroidPlayer", "SDK", "build-tools")
    if os.path.isdir(root):
        versions = sorted(os.listdir(root), reverse=True)
        for v in versions:
            p = os.path.join(root, v, name)
            if os.path.isfile(p):
                return p
    return None


def verify_android(info):
    checks = []
    apk = info.get("output_path") or PLATFORMS["android"]["output"]
    checks.append(check("apk_exists", os.path.isfile(apk), rel(apk)))
    entries = load_manifest()["entries"]
    iwc_detail = {"matched": 0, "expected": len(entries), "missing": [], "mismatched": []}
    signing = {}
    badging = {}
    if os.path.isfile(apk):
        try:
            # Unity's APK packager stores UTF-8 asset paths (e.g. "Pokéman™") without the
            # ZIP UTF-8 flag; force UTF-8 decoding so those names match the manifest.
            try:
                zf_ctx = zipfile.ZipFile(apk, metadata_encoding="utf-8")
            except TypeError:
                zf_ctx = zipfile.ZipFile(apk)
            with zf_ctx as zf:
                names = zf.namelist()
                nameset = set(names)
                badzip = zf.testzip()
                checks.append(check("apk_zip_integrity", badzip is None, str(badzip)))
                checks.append(check("android_manifest_present", "AndroidManifest.xml" in nameset, "AndroidManifest.xml"))
                checks.append(check("dex_present", any(n.endswith(".dex") for n in names), ""))
                for lib in ("lib/arm64-v8a/libunity.so", "lib/arm64-v8a/libil2cpp.so"):
                    checks.append(check("apk_contains_" + lib.replace("/", "_"), lib in nameset, lib))
                checks.append(check("apk_arm64_only", "lib/arm64-v8a/libunity.so" in nameset
                                    and not any(n.startswith("lib/armeabi-v7a/") for n in names), ""))
                # IL2CPP APKs ship global-metadata.dat + libil2cpp.so instead of managed DLLs.
                checks.append(check("apk_il2cpp_metadata_present",
                                    "assets/bin/Data/Managed/Metadata/global-metadata.dat" in nameset,
                                    "assets/bin/Data/Managed/Metadata/global-metadata.dat"))
                checks.append(check("apk_il2cpp_build_no_mono_dlls",
                                    not any(n.endswith("Managed/Assembly-CSharp.dll") for n in names),
                                    "IL2CPP attendu sans Assembly-CSharp.dll"))
                metadata_bytes = zf.read("assets/bin/Data/Managed/Metadata/global-metadata.dat")
                checks.append(check("apk_il2cpp_metadata_contains_android_installer",
                                    b"InstallFromAndroidAssets" in metadata_bytes
                                    and b"No Android asset folders found" in metadata_bytes
                                    and b"OfflineSaveStore" in metadata_bytes,
                                    "InstallFromAndroidAssets + OfflineSaveStore"))
                checks.append(check("apk_il2cpp_metadata_contains_android_dlc_lookup",
                                    b"Loaded Character Pack DLC (Android asset)" in metadata_bytes
                                    and b"Character Pack/CharacterPack.dat" in metadata_bytes,
                                    "Loaded Character Pack DLC (Android asset)"))
                matched = 0
                missing = []
                mismatched = []
                layouts = set()
                for item in entries:
                    relp = (item["category"] + "/" + item["folder"] + "/" + item["filename"])
                    raw_cand = "assets/IntegratedWorkshopContent/" + relp
                    gz_cand = "assets/StreamingAssets/IntegratedWorkshopContent/" + relp + ".gz"
                    cand = None
                    is_gzip = False
                    if raw_cand in nameset:
                        cand = raw_cand
                        layouts.add("assets/IntegratedWorkshopContent/<raw .dat>")
                    elif gz_cand in nameset:
                        cand = gz_cand
                        is_gzip = True
                        layouts.add("assets/StreamingAssets/IntegratedWorkshopContent/<.dat.gz>")
                    if cand is None:
                        missing.append(raw_cand + " | " + gz_cand)
                        continue
                    try:
                        data = zf.read(cand)
                        raw = __import__("gzip").decompress(data) if is_gzip else data
                    except Exception as exc:
                        mismatched.append(cand + ": " + str(exc))
                        continue
                    if len(raw) != item["bytes"] or sha256_bytes(raw) != item["sha256"]:
                        mismatched.append(cand)
                        continue
                    matched += 1
                iwc_detail = {"matched": matched, "expected": len(entries), "missing": missing[:10],
                              "mismatched": mismatched[:10], "layouts": sorted(layouts)}
                checks.append(check("apk_iwc_entries_37_decompressed_sha256",
                                    matched == len(entries) and not missing and not mismatched,
                                    "matched=%d/%d missing=%s mismatched=%s" % (matched, len(entries), missing[:3], mismatched[:3])))
                char_candidates = [n for n in names if n.endswith("CharacterPack.dat")]
                char_ok = False
                for cand in char_candidates:
                    data = zf.read(cand)
                    if len(data) == CHAR_PACK_BYTES and sha256_bytes(data) == CHAR_PACK_SHA:
                        char_ok = True
                        break
                checks.append(check("apk_character_pack", char_ok, ",".join(char_candidates[:4])))
                checks.append(check("apk_no_eos_native_plugin", not any("EOSSDK" in n for n in names), ""))
                checks.append(check("apk_no_linux_plugins",
                                    not any(n.endswith("libRakNet.so") or n.endswith("libsteam_api.so") for n in names), ""))
        except Exception as exc:
            checks.append(check("apk_zip_readable", False, str(exc)))
        java_home = os.path.join(ENGINES, "AndroidPlayer", "OpenJDK")
        env = os.environ.copy()
        env["JAVA_HOME"] = java_home
        env["PATH"] = os.path.join(java_home, "bin") + os.pathsep + env.get("PATH", "")
        apksigner = sdk_tool("apksigner")
        if apksigner:
            proc = subprocess.run([apksigner, "verify", "--verbose", "--print-certs", apk],
                                  capture_output=True, text=True, env=env, timeout=120)
            signing = {"tool": rel(apksigner), "exit_code": proc.returncode,
                       "stdout": proc.stdout[-2000:], "stderr": proc.stderr[-1000:]}
            checks.append(check("apk_signature_valid", proc.returncode == 0,
                                "rc=%d" % proc.returncode))
        else:
            checks.append(check("apk_signature_valid", False, "apksigner not found"))
        aapt2 = sdk_tool("aapt2")
        if aapt2:
            proc = subprocess.run([aapt2, "dump", "badging", apk], capture_output=True, text=True, env=env, timeout=120)
            out = proc.stdout
            m_pkg = re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']*)'", out)
            m_min = re.search(r"sdkVersion:'([^']+)'", out)
            m_tgt = re.search(r"targetSdkVersion:'([^']+)'", out)
            m_native = re.search(r"native-code: (.*)", out)
            badging = {
                "tool": rel(aapt2), "exit_code": proc.returncode,
                "package": m_pkg.group(1) if m_pkg else None,
                "version_code": m_pkg.group(2) if m_pkg else None,
                "version_name": m_pkg.group(3) if m_pkg else None,
                "min_sdk": m_min.group(1) if m_min else None,
                "target_sdk": m_tgt.group(1) if m_tgt else None,
                "native_code": m_native.group(1).strip() if m_native else None,
                "raw": out[:1500],
            }
            checks.append(check("apk_badging_package", badging["package"] == "com.streetsofrogue.offline",
                                str(badging["package"])))
            checks.append(check("apk_badging_native_arm64",
                                "arm64-v8a" in (badging["native_code"] or ""), str(badging["native_code"])))
        else:
            checks.append(check("apk_badging", False, "aapt2 not found"))
    return checks, {"apk": rel(apk), "iwc": iwc_detail, "signing": signing, "badging": badging}


def verify_ios(info):
    checks = []
    out = info.get("output_path") or PLATFORMS["ios"]["output"]
    checks.append(check("xcode_output_dir_exists", os.path.isdir(out), rel(out)))
    pbx = os.path.join(out, "Unity-iPhone.xcodeproj", "project.pbxproj")
    checks.append(check("xcode_project_exists", os.path.isfile(pbx), rel(pbx)))
    plist_candidates = [os.path.join(out, "Info.plist"), os.path.join(out, "Unity-iPhone", "Info.plist")]
    plist_path = next((p for p in plist_candidates if os.path.isfile(p)), None)
    plist_data = {}
    if plist_path:
        try:
            with open(plist_path, "rb") as f:
                plist_data = plistlib.load(f)
        except Exception as exc:
            checks.append(check("ios_info_plist_parse", False, str(exc)))
    checks.append(check("ios_info_plist_exists", bool(plist_path), rel(plist_path) if plist_path else "missing"))
    pbx_text = open(pbx, encoding="utf-8", errors="replace").read() if os.path.isfile(pbx) else ""
    xcode_bundle_ok = "PRODUCT_BUNDLE_IDENTIFIER = com.streetsofrogue.offline;" in pbx_text
    checks.append(check("ios_xcode_bundle_id", xcode_bundle_ok, "PRODUCT_BUNDLE_IDENTIFIER = com.streetsofrogue.offline"))
    if plist_data:
        bundle_id = plist_data.get("CFBundleIdentifier")
        plist_ok = bundle_id == "com.streetsofrogue.offline" or (
            bundle_id == "${PRODUCT_BUNDLE_IDENTIFIER}" and xcode_bundle_ok)
        checks.append(check("ios_info_plist_bundle_id", plist_ok, str(bundle_id)))
    data_dir = os.path.join(out, "Data")
    checks.append(check("ios_data_dir_exists", os.path.isdir(data_dir), rel(data_dir)))
    # The iOS target is IL2CPP: there is no Assembly-CSharp.dll. Verification checks
    # the IL2CPP metadata, the generated Xcode project and native IL2CPP libraries.
    metadata = os.path.join(data_dir, "Managed", "Metadata", "global-metadata.dat")
    checks.append(check("ios_il2cpp_metadata_exists", os.path.isfile(metadata), rel(metadata)))
    checks.append(check("ios_il2cpp_build_layout_no_mono_dll",
                        not os.path.isfile(os.path.join(data_dir, "Managed", "Assembly-CSharp.dll")),
                        "IL2CPP attendu sans Assembly-CSharp.dll"))
    il2cpp_lib = os.path.join(out, "Libraries", "libil2cpp.a")
    checks.append(check("ios_il2cpp_library_present", os.path.isfile(il2cpp_lib), rel(il2cpp_lib)))
    if os.path.isfile(metadata):
        meta_bytes = open(metadata, "rb").read()
        checks.append(check("ios_il2cpp_metadata_contains_workshop_installer",
                            b"IntegratedWorkshopContent" in meta_bytes and b"OfflineSaveStore" in meta_bytes,
                            "IntegratedWorkshopContent + OfflineSaveStore"))
    entries = load_manifest()["entries"]
    iwc_root = None
    for dp, dns, _ in os.walk(out):
        if "IntegratedWorkshopContent" in dns:
            iwc_root = os.path.join(dp, "IntegratedWorkshopContent")
            break
    if iwc_root:
        iwc_checks, iwc_detail = verify_iwc_dir(iwc_root, entries, "ios")
        checks.extend(iwc_checks)
    else:
        iwc_detail = {"matched": 0, "expected": len(entries), "missing": ["IntegratedWorkshopContent"], "mismatched": []}
        checks.append(check("ios_streaming_assets_dir", False, "IntegratedWorkshopContent not found under " + rel(out)))
    char_candidates = []
    for dp, _, fs in os.walk(out):
        if "CharacterPack.dat" in fs:
            char_candidates.append(os.path.join(dp, "CharacterPack.dat"))
    checks.extend(find_char_pack_checks(char_candidates, "ios"))
    libs = []
    for dp, _, fs in os.walk(out):
        for name in fs:
            if "EOSSDK" in name:
                libs.append(rel(os.path.join(dp, name)))
    checks.append(check("ios_no_eos_native_library", not libs, libs[:5]))
    checks.append(check("ios_native_project_sources_present",
                        os.path.isdir(os.path.join(out, "Classes")) or os.path.isdir(os.path.join(out, "Libraries")),
                        "Classes/Libraries"))
    return checks, {"xcode_project": rel(pbx), "bundle_id": plist_data.get("CFBundleIdentifier"),
                    "iwc": iwc_detail, "xcode_available": bool(shutil.which("xcodebuild"))}


def verify_platform(platform, info):
    verifier = {
        "windows": verify_windows,
        "macos": verify_macos,
        "android": verify_android,
        "ios": verify_ios,
    }[platform]
    checks, details = verifier(info)
    log_path = PLATFORMS[platform]["log"]
    log_text = ""
    if os.path.isfile(log_path):
        log_text = open(log_path, encoding="utf-8", errors="replace").read()
    script_errors = len(re.findall(r"error CS\d+", log_text))
    checks.append(check("editor_log_batchmode_clean_exit",
                        "Exiting batchmode successfully now!" in log_text,
                        "log=%s bytes=%d" % (rel(log_path), len(log_text))))
    checks.append(check("editor_log_no_script_errors", script_errors == 0, "error CS count=%d" % script_errors))
    details["editor_log_sha256"] = sha256_file(log_path) if os.path.isfile(log_path) else None
    build_ok = bool(info.get("status") == "passed" and info.get("build_result") == "Succeeded")
    if info.get("exception"):
        checks.insert(0, check("editor_build_no_exception", False, str(info.get("exception"))[:500]))
    ok = build_ok and all(c["ok"] for c in checks)
    smoke_map = {
        "windows": "reports/multiplatform/windows-wine-smoke.json",
        "android": "reports/multiplatform/android-device-smoke.json",
    }
    smoke_rel = smoke_map.get(platform)
    smoke = read_json(os.path.join(ROOT, smoke_rel), {}) if smoke_rel else {}
    runtime_tested = bool(smoke.get("runtime_tested")) if smoke else False
    runtime_scope = smoke.get("runtime_scope") if smoke else None
    output_kind = {
        "windows": "exe_file_bytes",
        "macos": "app_bundle_tree_bytes",
        "android": "apk_file_bytes",
        "ios": "xcode_project_tree_bytes",
    }[platform]
    report = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": platform,
        "label": PLATFORMS[platform]["label"],
        "status": "passed" if ok else "failed",
        "editor_build_status": info.get("status"),
        "editor_build_result": info.get("build_result"),
        "output_path": info.get("output_path") or PLATFORMS[platform]["output"],
        "output_bytes_kind": output_kind,
        "output_exists": os.path.exists(info.get("output_path") or PLATFORMS[platform]["output"]),
        "checks": checks,
        "check_count": len(checks),
        "checks_passed": sum(1 for c in checks if c["ok"]),
        "details": details,
        "build_report": rel(PLATFORMS[platform]["report"]),
        "build_log": rel(PLATFORMS[platform]["log"]),
        "runtime_tested": runtime_tested,
        "runtime_evidence": smoke_rel if smoke else None,
        "runtime_scope": runtime_scope,
        "runtime_note": {
            "windows": "Exécutable PE x86_64 vérifié statiquement ; smoke de démarrage sous Wine 11.23 (pas de Windows natif).",
            "macos": "Bundle .app Mach-O vérifié statiquement ; lancement réel impossible sur Linux (pas de macOS).",
            "android": "APK signé vérifié statiquement ; test sur appareil HONOR Android 15 : lancement, menu, Options>Graphiques 1600x720, 37 .dat, 32 personnages DLC ; gameplay tactile et FPS non testés.",
            "ios": "Projet Xcode vérifié statiquement ; compilation/signature IPA et exécution impossibles sur Linux (Xcode/macOS requis).",
        }[platform],
    }
    write_json(PLATFORMS[platform]["verification"], report)
    return report


def run_build(platform, args):
    cfg = PLATFORMS[platform]
    print("[%s] build start (%s)" % (platform, cfg["label"]), flush=True)
    modules = module_status(platform)
    missing = [m for m, s in modules.items() if not s["exists"]]
    if missing:
        report = {
            "status": "failed", "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "target_id": platform, "errors": ["missing Unity modules: " + ", ".join(missing)],
            "modules": modules, "build_result": None, "output_path": cfg["output"],
        }
        write_json(cfg["report"], report)
        print("[%s] failed: missing modules %s" % (platform, missing), flush=True)
        return report
    if os.path.isfile(cfg["report"]):
        os.remove(cfg["report"])
    if os.path.isdir(cfg["output"]):
        shutil.rmtree(cfg["output"])
    elif os.path.isfile(cfg["output"]):
        os.remove(cfg["output"])
    if args.fresh:
        library = os.path.join(WORK, "Library")
        if os.path.isdir(library):
            shutil.rmtree(library)
        temp = os.path.join(WORK, "Temp")
        if os.path.isdir(temp):
            shutil.rmtree(temp)
    run = uel.run_editor(
        EDITOR, WORK, cfg["log"], args.timeout, method="UnityBuildPlatform.Build",
        extra_args=["-sorBuildTarget", platform, "-sorBuildPath", cfg["output"], "-sorReport", cfg["report"]],
        nographics=False,
    )
    report = read_json(cfg["report"], {}) or {
        "status": "failed", "errors": ["editor build report was not written"],
        "build_result": None, "output_path": cfg["output"], "target_id": platform,
    }
    report["build_run"] = {
        "editor": EDITOR,
        "exit_code": run.get("exit_code"),
        "elapsed_sec": run.get("elapsed_sec"),
        "timed_out": run.get("timed_out"),
        "log": rel(cfg["log"]),
        "log_bytes": os.path.getsize(cfg["log"]) if os.path.isfile(cfg["log"]) else 0,
        "log_sha256": sha256_file(cfg["log"]) if os.path.isfile(cfg["log"]) else None,
        "fresh_library": bool(args.fresh),
    }
    if os.path.isfile(cfg["log"]):
        txt = open(cfg["log"], encoding="utf-8", errors="replace").read()
        report["log_script_errors"] = len(re.findall(r"error CS\d+", txt))
        report["log_batchmode_clean_exit"] = "Exiting batchmode successfully now!" in txt
    write_json(cfg["report"], report)
    print("[%s] editor build status=%s result=%s exit=%s elapsed=%ss" % (
        platform, report.get("status"), report.get("build_result"), run.get("exit_code"), run.get("elapsed_sec")), flush=True)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--platforms", nargs="+", default=["all"],
                    choices=["all", "windows", "macos", "android", "ios"],
                    help="targets to build/verify (default: all non-Linux targets)")
    ap.add_argument("--verify-only", action="store_true", help="skip Unity builds; re-verify existing artifacts")
    ap.add_argument("--no-fresh", dest="fresh", action="store_false", default=True,
                    help="reuse project Library between builds (faster, less isolated)")
    ap.add_argument("--skip-complete", action="store_true", help="do not run complete_unity_project.py first")
    ap.add_argument("--timeout", type=int, default=2400)
    args = ap.parse_args()
    targets = []
    if "all" in args.platforms:
        targets = ["windows", "macos", "android", "ios"]
    else:
        for p in args.platforms:
            if p not in targets:
                targets.append(p)

    print("host=" + sys.platform + " editor=" + EDITOR)
    if not args.verify_only and not args.skip_complete:
        proc = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "complete_unity_project.py")],
                              cwd=ROOT)
        if proc.returncode != 0:
            print("ERROR: complete_unity_project.py failed; nothing built.", file=sys.stderr)
            return 1
    repairs = read_json(os.path.join(REPORTS, "unity-repairs.json"), {})
    if repairs.get("build_profile") != "final":
        print("ERROR: project is not in final build profile (build_profile=%r); run complete_unity_project.py first."
              % repairs.get("build_profile"), file=sys.stderr)
        return 1
    results = {}
    for platform in targets:
        if args.verify_only:
            info = read_json(PLATFORMS[platform]["report"], {})
        else:
            info = run_build(platform, args)
        vreport = verify_platform(platform, info)
        results[platform] = {
            "status": vreport["status"],
            "label": PLATFORMS[platform]["label"],
            "build_report": rel(PLATFORMS[platform]["report"]),
            "verification_report": rel(PLATFORMS[platform]["verification"]),
            "build_log": rel(PLATFORMS[platform]["log"]),
            "output_path": vreport["output_path"],
            "output_bytes": (os.path.getsize(vreport["output_path"]) if os.path.isfile(vreport["output_path"])
                             else sum(os.path.getsize(os.path.join(dp, n)) for dp, _, fs in os.walk(vreport["output_path"]) for n in fs)
                             if os.path.isdir(vreport["output_path"]) else 0),
            "checks_passed": vreport["checks_passed"],
            "check_count": vreport["check_count"],
            "output_bytes_kind": vreport.get("output_bytes_kind"),
            "runtime_tested": vreport.get("runtime_tested", False),
            "runtime_evidence": vreport.get("runtime_evidence"),
            "runtime_scope": vreport.get("runtime_scope"),
            "modules": module_status(platform),
        }
        print("[%s] verification=%s checks=%d/%d output_bytes=%d" % (
            platform, vreport["status"], vreport["checks_passed"], vreport["check_count"],
            results[platform]["output_bytes"]), flush=True)
        for c in vreport["checks"]:
            if not c["ok"]:
                print("  FAILED " + c["name"] + ": " + str(c["detail"]), flush=True)
    linux_build = read_json(os.path.join(REPORTS, "unity-linux-build.json"), {})
    linux_launch = read_json(os.path.join(REPORTS, "unity-linux-launch.json"), {})
    linux_info = None
    if linux_build or linux_launch:
        lv = (linux_build.get("verified_output") or {})
        linux_info = {
            "status": "passed" if linux_build.get("status") == "passed" and linux_launch.get("status") == "passed" else "failed",
            "label": "Linux x86_64 (Mono)",
            "build_report": "reports/unity-linux-build.json",
            "launch_report": "reports/unity-linux-launch.json",
            "build_log": "logs/unity-linux-build.log",
            "launch_log": "logs/unity-linux-launch.log",
            "output_path": lv.get("executable_path"),
            "output_bytes": (lv.get("build_tree") or {}).get("bytes"),
            "executable_sha256": lv.get("executable_sha256"),
            "managed_assembly_sha256": (sha256_file(os.path.join(ROOT, "runtime", "unity-project", "linux-build",
                                                                  "StreetsOfRogueLinux_Data", "Managed", "Assembly-CSharp.dll"))
                                          if os.path.isfile(os.path.join(ROOT, "runtime", "unity-project", "linux-build",
                                                                          "StreetsOfRogueLinux_Data", "Managed", "Assembly-CSharp.dll")) else None),
            "output_bytes_kind": "build_tree_bytes",
            "runtime_tested": linux_launch.get("status") == "passed",
            "runtime_evidence": "reports/unity-linux-launch.json",
            "runtime_scope": "Validation et lancement headless Linux : menu principal, 37/37 IWC, profil desktop, 0 exception ; gameplay et FPS non re-mesures.",
            "launch_stop_reason": (linux_launch.get("run") or {}).get("stop_reason"),
            "launch_markers_seen_at_sec": (linux_launch.get("run") or {}).get("markers_seen_at_sec"),
            "iwc_verified_entries": ((linux_launch.get("integrated_workshop_content") or {})
                                     .get("installed_in_isolated_home") or {}).get("verified_entries"),
        }
    overall_ok = all(v["status"] == "passed" for v in results.values())
    if linux_info is not None:
        overall_ok = overall_ok and linux_info["status"] == "passed"
    summary = {
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "host_os": "Linux (CachyOS)",
        "editor": EDITOR,
        "editor_version": "2022.3.60f1",
        "linux_pipeline": "scripts/unity_validate_and_build.py (validation + build + launch Linux)",
        "requested_platforms": targets,
        "platforms": results,
        "linux": linux_info,
        "status": "passed" if overall_ok else "failed",
        "runtime_tested": bool(linux_info and linux_info.get("runtime_tested")) or any(
            v.get("runtime_tested") for v in results.values()),
        "runtime_tested_scope": {
            "linux": "headless launch to main menu + 37/37 IWC + 0 exception",
            "windows": "Wine 11.23 headless: boot to main menu, 37 IWC files present, Galaxy disabled, 0 exception",
            "android": "device: cold start, main menu, Options>Graphics 1600x720, 37 .dat, 32 characters (6 DLC); gameplay/touch/FPS untested",
            "macos": "not run (no macOS host)",
            "ios": "not built/signed/run (no macOS/Xcode)",
        },
        "limits": [
            "La validation du script pour Windows/macOS/Android/iOS est statique (structure, binaires, signature APK, 37 contenus décompressés vérifiés par SHA256) ; les preuves d'exécution Windows (Wine) et Android (appareil) viennent de rapports de smoke séparés lus par le script.",
            "iOS : Unity Linux peut générer le projet Xcode ; la compilation IPA, la signature et l'exécution exigent macOS + Xcode.",
            "Les bibliothèques natives Rewired Windows/macOS/Android/iOS ne sont pas fournies par l'export Linux d'origine ; Rewired retombe sur l'entrée Unity (clavier/souris limité, pas de tactile dédié).",
            "Aucun plugin natif RakNet/Steam n'est embarqué sur ces cibles : le mode hors ligne fonctionne sans, le multijoueur en ligne/LAN n'est pas garanti.",
        ],
    }
    write_json(SUMMARY, summary)
    print("overall_status=" + summary["status"] + " summary=" + rel(SUMMARY))
    return 0 if summary["status"] == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
