#!/usr/bin/env python3
"""Phase 3: static network / platform catalog for Streets of Rogue.

Uses analysis/code-index.jsonl and decompiled sources (no network access):
- Mirror RPC methods ([Command], [ClientRpc], [TargetRpc]), callbacks, [SyncVar] fields
- NetworkBehaviour-derived classes (ObjectMult family highlighted)
- Mirror NetworkMessage types
- URLs / hosts extracted from game DLLs (ASCII + UTF-16LE) and decompiled sources
Writes analysis/network-catalog.json and analysis/network-urls.json.
"""
import collections
import glob
import json
import os
import re
import struct
import sys

ROOT = os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE"))
GAME = os.environ.get("SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue"))
DATA = os.path.join(GAME, "StreetsOfRogueLinux_Data")
MANAGED = os.path.join(DATA, "Managed")
RAW = os.path.join(ROOT, "src", "raw")

DIRECTION = {
    "Mirror.Command": "client -> server",
    "Mirror.ClientRpc": "server -> all clients",
    "Mirror.TargetRpc": "server -> one client",
    "Mirror.ServerCallback": "server-side callback (no wire send by itself)",
    "Mirror.Server": "server-only method/callback",
    "Mirror.ClientCallback": "client-side callback (no wire send by itself)",
    "Mirror.Client": "client-only method/callback",
}
RPC_ATTRS = set(DIRECTION) - {"Mirror.Server", "Mirror.Client"}


def source_files_map():
    m = {}
    for path in glob.glob(os.path.join(RAW, "*", "**", "*.cs"), recursive=True):
        rel = os.path.relpath(path, RAW)
        asm = rel.split(os.sep)[0]
        m.setdefault(asm, []).append(path)
    return m


def find_source(asm, namespace, cls, cache):
    key = (asm, namespace, cls)
    if key in cache:
        return cache[key]
    base = os.path.join(RAW, asm)
    candidates = []
    if namespace:
        candidates.append(os.path.join(base, namespace.replace(".", "/"), cls + ".cs"))
        candidates.append(os.path.join(base, namespace, cls + ".cs"))
    candidates.append(os.path.join(base, cls + ".cs"))
    found = next((c for c in candidates if os.path.isfile(c)), None)
    if not found:
        # search file names stripping generic arity
        stem = cls.split("`")[0] + ".cs"
        for dirpath, _, files in os.walk(base):
            if stem in files:
                found = os.path.join(dirpath, stem)
                break
    cache[key] = found
    return found


def attr_snippets(src_text, method_name):
    if not src_text:
        return []
    # attributes immediately before a declaration containing the method name
    pat = re.compile(
        r"((?:\s*\[[^\]\n]+\]\s*){1,6})"                      # attribute lines
        r"((?:(?:public|private|protected|internal|static|virtual|override|async|new|sealed|unsafe|extern)\s+)*"
        r"[^\n;{}=]*?\b" + re.escape(method_name) + r"\s*\([^\n]*\))",
        re.M,
    )
    out = []
    for m in pat.finditer(src_text):
        attrs = re.findall(r"\[[^\]\n]+\]", m.group(1))
        decl = re.sub(r"\s+", " ", m.group(2)).strip()
        out.append({"attributes_text": [a.strip() for a in attrs], "declaration": decl, "line": src_text.count("\n", 0, m.start()) + 1})
    return out


def extract_channel(attr_text):
    for a in attr_text:
        m = re.search(r"channel\s*=\s*([A-Za-z0-9_\.]+)", a, re.I)
        if m:
            return m.group(1)
    return "default (Mirror default reliable)"


def scan_urls(dlls, sources_by_asm):
    url_ascii = re.compile(rb"(?:https?|steam)://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")
    url_utf16 = re.compile(rb"(?:h\x00t\x00t\x00p\x00s?\x00:\x00/\x00/\x00|s\x00t\x00e\x00a\x00m\x00:\x00/\x00/\x00)(?:[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]\x00)+")
    hits = collections.defaultdict(lambda: {"ascii_dlls": [], "utf16_dlls": [], "sources": []})

    def clean(u):
        u = u.rstrip(".,;:!?)]}'\"")
        return u

    for dll in dlls:
        raw = open(dll, "rb").read()
        base = os.path.basename(dll)
        for m in url_ascii.finditer(raw):
            u = clean(m.group().decode("latin-1"))
            if len(u) >= 10 and base not in hits[u]["ascii_dlls"]:
                hits[u]["ascii_dlls"].append(base)
        for m in url_utf16.finditer(raw):
            u = clean(m.group().decode("utf-16-le", errors="ignore"))
            if len(u) >= 10 and base not in hits[u]["utf16_dlls"]:
                hits[u]["utf16_dlls"].append(base)
    src_url = re.compile(r"(?:https?|steam)://[^\s\"'<>`\\]+")
    for asm, files in sources_by_asm.items():
        for fp in files:
            try:
                txt = open(fp, encoding="utf-8", errors="replace").read()
            except Exception:
                continue
            for m in src_url.finditer(txt):
                u = clean(m.group())
                if len(u) < 10:
                    continue
                rel = os.path.relpath(fp, ROOT)
                line = txt.count("\n", 0, m.start()) + 1
                rec = f"{rel}:{line}"
                if rec not in hits[u]["sources"] and len(hits[u]["sources"]) < 12:
                    hits[u]["sources"].append(rec)
            # also catch string literals ending in domains without scheme
            for m in re.finditer(r"\"([A-Za-z0-9.-]+\.(?:com|net|org|gg|io|tv|co|us7\.list-manage\.com|streetsofrogue\.com|mailchimp\.com)[^\"]*)\"", txt):
                val = m.group(1)
                if re.match(r"^(?:[a-z0-9-]+\.)+(?:com|net|org|gg|io|tv|co)(?:/.*)?$", val) and len(val) > 6:
                    u = val
                    rel = os.path.relpath(fp, ROOT)
                    line = txt.count("\n", 0, m.start(1)) + 1
                    rec = f"{rel}:{line}"
                    if rec not in hits[u]["sources"] and len(hits[u]["sources"]) < 12:
                        hits[u]["sources"].append(rec)

    def domain_of(u):
        m = re.match(r"(?:[a-z]+://)?([^/]+)", u)
        return m.group(1).lower() if m else u.lower()
    urls = []
    for u, h in hits.items():
        d = domain_of(u)
        if "steamcommunity" in d or "steampowered" in d or u.startswith("steam://"):
            cat = "steam"
        elif "twitch" in d:
            cat = "twitch"
        elif "discord" in d:
            cat = "discord"
        elif "mailchimp" in d or "mattdabrowski" in d or "list-manage" in d:
            cat = "mailchimp/forms"
        elif "streetsofrogue" in d or "tinybuild" in d:
            cat = "official"
        elif "forms." in d or "docs.google" in d or "google" in d:
            cat = "google-forms"
        else:
            cat = "other"
        urls.append({"url": u, "domain": d, "category": cat, "ascii_dlls": h["ascii_dlls"], "utf16_dlls": h["utf16_dlls"], "sources": h["sources"]})
    urls.sort(key=lambda x: (x["category"], x["url"]))
    return urls


def main():
    os.makedirs(os.path.join(ROOT, "analysis"), exist_ok=True)
    # game assembly list from ScriptingAssemblies.json (skip Unity/System)
    names = json.load(open(os.path.join(DATA, "ScriptingAssemblies.json")))["names"]
    skip = ("Unity", "System", "mscorlib", "Mono.", "netstandard", "Microsoft.")
    game_asms = [n for n in names if not n.startswith(skip)]
    dlls = [os.path.join(MANAGED, n) for n in game_asms if os.path.isfile(os.path.join(MANAGED, n))]

    src_cache = {}
    rpcs = []
    syncvars = []
    callbacks = []
    net_behaviours = []
    messages = []
    net_messages_custom = []
    objectmult_types = []
    all_types = 0
    source_text_cache = {}

    for line in open(os.path.join(ROOT, "analysis", "code-index.jsonl"), encoding="utf-8"):
        r = json.loads(line)
        all_types += 1
        asm = r["assembly"]
        is_nb = r["base"] == "Mirror.NetworkBehaviour" or "Mirror.NetworkBehaviour" in r["base"]
        if is_nb or (r["full_name"].startswith("ObjectMult") and r["kind"] == "class" and "<" not in r["full_name"]):
            src = find_source(asm, r["namespace"], r["type"], src_cache)
            rec = {"assembly": asm, "class": r["full_name"], "base": r["base"], "interfaces": r["interfaces"],
                   "source_file": os.path.relpath(src, ROOT) if src else None,
                   "syncvars": [], "methods": len(r["methods"]),
                   "rpc_method_count": sum(1 for m in r["methods"] if any(a in RPC_ATTRS for a in m["attributes"])),
                   "is_network_behaviour": is_nb}
            if is_nb:
                net_behaviours.append(rec)
            if r["full_name"].startswith("ObjectMult") and "<" not in r["full_name"]:
                objectmult_types.append(rec)
        if "Mirror.NetworkMessage" in r["interfaces"]:
            rec = {"assembly": asm, "type": r["full_name"], "kind": r["kind"], "base": r["base"],
                   "fields": [{"name": f["name"], "type": f["type"]} for f in r["fields"]]}
            messages.append(rec)
            if asm in ("Assembly-CSharp",):
                net_messages_custom.append(rec)
        # methods with RPC/callback attributes
        src = None
        txt = None
        for m in r["methods"]:
            attrs = set(m["attributes"])
            interesting = attrs & (RPC_ATTRS | {"Mirror.ServerCallback", "Mirror.ClientCallback", "Mirror.Server", "Mirror.Client"})
            if not interesting:
                continue
            if src is None:
                src = find_source(asm, r["namespace"], r["type"], src_cache)
                if src and src not in source_text_cache:
                    source_text_cache[src] = open(src, encoding="utf-8", errors="replace").read()
                txt = source_text_cache.get(src) if src else None
            snippets = attr_snippets(txt, m["name"]) if txt else []
            attr_text = []
            decl = ""
            source_line = None
            for s in snippets:
                if any(a.lstrip("[").startswith(("Command", "ClientRpc", "TargetRpc", "ServerCallback", "ClientCallback", "Server", "Client")) for a in s["attributes_text"]):
                    attr_text = s["attributes_text"]
                    decl = s["declaration"]
                    source_line = s["line"]
                    break
            if not attr_text and snippets:
                attr_text = snippets[0]["attributes_text"]
                decl = snippets[0]["declaration"]
                source_line = snippets[0]["line"]
            primary = sorted(interesting)[0]
            rec = {
                "assembly": asm, "class": r["full_name"], "method": m["name"],
                "return": m["return"], "parameters": m["parameters"],
                "attributes": sorted(interesting), "attribute_text": attr_text,
                "direction": DIRECTION.get(primary, "?"),
                "channel": extract_channel(attr_text) if any(a in interesting for a in RPC_ATTRS) else "n/a",
                "source_file": os.path.relpath(src, ROOT) if src else None,
                "source_line": source_line, "declaration": decl,
            }
            if interesting & RPC_ATTRS:
                rpcs.append(rec)
            else:
                callbacks.append(rec)
        for f in r["fields"]:
            attrs = f["attributes"]
            if any("SyncVar" in a for a in attrs):
                rec = {"assembly": asm, "class": r["full_name"], "field": f["name"], "type": f["type"], "attributes": attrs}
                syncvars.append(rec)
                for nb in net_behaviours:
                    if nb["assembly"] == asm and nb["class"] == r["full_name"]:
                        nb["syncvars"].append(f["name"])

    # URLs from DLLs + sources
    sources_by_asm = source_files_map()
    urls = scan_urls(dlls, sources_by_asm)
    url_cats = collections.Counter(u["category"] for u in urls)
    rpc_by_class = collections.Counter(x["class"] for x in rpcs)
    rpc_by_direction = collections.Counter(x["direction"] for x in rpcs)
    sync_by_class = collections.Counter(x["class"] for x in syncvars)

    catalog = {
        "generated_from": ["analysis/code-index.jsonl", "src/raw/**/*.cs", "Managed/*.dll (26 game assemblies)"],
        "summary": {
            "indexed_types_total": all_types,
            "network_behaviours": len(net_behaviours),
            "network_behaviours_in_Assembly_CSharp": sum(1 for n in net_behaviours if n["assembly"] == "Assembly-CSharp"),
            "rpc_methods_total": len(rpcs),
            "rpc_methods_Assembly_CSharp": sum(1 for x in rpcs if x["assembly"] == "Assembly-CSharp"),
            "rpc_by_direction": dict(rpc_by_direction),
            "syncvars_total": len(syncvars),
            "syncvars_Assembly_CSharp": sum(1 for x in syncvars if x["assembly"] == "Assembly-CSharp"),
            "callbacks_total": len(callbacks),
            "network_message_types": len(messages),
            "network_message_types_Assembly_CSharp": len(net_messages_custom),
            "urls_total": len(urls),
            "urls_by_category": dict(url_cats),
        },
        "rpc_methods": rpcs,
        "callbacks": callbacks,
        "syncvars": syncvars,
        "network_behaviours": net_behaviours,
                    "objectmult_types": sorted(objectmult_types, key=lambda x: x["class"]),
        "network_messages": messages,
        "network_messages_Assembly_CSharp": net_messages_custom,
        "top_classes_by_rpcs": rpc_by_class.most_common(30),
        "top_classes_by_syncvars": sync_by_class.most_common(30),
        "rpc_attributes_found": "See rpc_methods[].attributes; Mirror.Command / ClientRpc / TargetRpc / ServerCallback / ClientCallback",
    }
    json.dump(catalog, open(os.path.join(ROOT, "analysis", "network-catalog.json"), "w", encoding="utf-8"), indent=2)
    json.dump({"total": len(urls), "by_category": dict(url_cats), "urls": urls},
              open(os.path.join(ROOT, "analysis", "network-urls.json"), "w", encoding="utf-8"), indent=2)
    print(json.dumps(catalog["summary"], indent=2))
    print("objectmult types:", len(objectmult_types), [o["class"] for o in objectmult_types])
    print("top RPC classes:", rpc_by_class.most_common(8))
    print("URL categories:", url_cats.most_common())
    return 0


if __name__ == "__main__":
    sys.exit(main())
