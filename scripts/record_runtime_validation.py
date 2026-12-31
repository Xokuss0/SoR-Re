#!/usr/bin/env python3
"""Collect the isolated BepInEx runtime-validation evidence into
reports/runtime-validation.json, analysis/09-runtime-validation.md and
logs/runtime-validation.log.

All runtime claims, network-scope wording, safety flags, platform-block counts and
findings are derived from the recorded logs, SaveDump outputs, isolated XDG roots and
before/after hash checks. Re-running this script without new runtime evidence produces
byte-identical outputs (the timestamp is the latest evidence mtime, not wall-clock time).
"""
import collections
import glob
import hashlib
import json
import os
import re
import time

ROOT = os.path.abspath(os.environ.get("SOR_ROOT", os.path.expanduser("~/SoR-RE")))
GAME = os.path.abspath(os.environ.get(
    "SOR_GAME", os.path.expanduser("~/.local/share/Steam/steamapps/common/Streets of Rogue")))
LIVE = os.path.expanduser("~/.config/unity3d/Streets of Rogue/Streets of Rogue")
BASE = os.path.join(ROOT, "runtime", "bepinex-validation")
LOGS = os.path.join(BASE, "logs")
DUMPS = os.path.join(ROOT, "data", "runtime")
ROLES = ("observe", "save", "host", "client")
PREF_NAMES = (
    "Screenmanager Fullscreen mode",
    "Screenmanager Resolution Width",
    "Screenmanager Resolution Height",
    "Screenmanager Resolution Use Native",
)
DUMP_SOURCES = {
    "SavedGame": ("save", "CloudData/SavedGame.dat"),
    "GameSettings": ("save", "CloudData/GameSettings.dat"),
    "GameUnlocks": ("save", "CloudData/GameUnlocks.dat"),
    "TechSettings": ("save", "TechSettings.dat"),
    "WorldData": ("save", "WorldData.dat"),
    "SavedGameHost": ("host", "CloudData/SavedGameHost.dat"),
    "SavedGameClient": ("client", "CloudData/SavedGameClient.dat"),
    "HostGameSettings": ("host", "CloudData/GameSettings.dat"),
    "ClientGameSettings": ("client", "CloudData/GameSettings.dat"),
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def tilde_path(path):
    home = os.path.expanduser("~")
    if path == home:
        return "~"
    if path.startswith(home + os.sep):
        return "~/" + os.path.relpath(path, home)
    return path


def file_meta(path):
    return {"path": rel(path), "bytes": os.path.getsize(path), "sha256": sha256_file(path)}


def manifest_check(manifest_rel, base_dir):
    """Compare every entry of a before-session manifest with the current files."""
    path = os.path.join(ROOT, manifest_rel)
    missing = []
    mismatched = []
    checked = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            expected, p = line.split("  ", 1)
            fp = os.path.join(base_dir, p)
            checked += 1
            if not os.path.isfile(fp):
                missing.append(p)
            elif sha256_file(fp) != expected:
                mismatched.append(p)
    return {
        "manifest": manifest_rel,
        "files_checked": checked,
        "missing": missing,
        "mismatched": mismatched,
        "unchanged": not missing and not mismatched,
    }


def live_save_check():
    """Compare the live-save manifest entries with the current live save directory."""
    missing = []
    mismatched = []
    checked = 0
    with open(os.path.join(ROOT, "analysis", "hashes-before-saves.sha256"), encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            expected, p = line.split("  ", 1)
            if not p.startswith("./saves/"):
                continue
            rel_p = p[len("./saves/"):]
            fp = os.path.join(LIVE, rel_p)
            checked += 1
            if not os.path.isfile(fp):
                missing.append(p)
            elif sha256_file(fp) != expected:
                mismatched.append(p)
    return {
        "manifest": "analysis/hashes-before-saves.sha256",
        "files_checked": checked,
        "missing": missing,
        "mismatched": mismatched,
        "unchanged": not missing and not mismatched,
    }


def read_prefs(role):
    path = os.path.join(BASE, "xdg-" + role, "unity3d", "Streets of Rogue", "Streets of Rogue", "prefs")
    out = {name: None for name in PREF_NAMES}
    if not os.path.isfile(path):
        return out
    txt = open(path, encoding="utf-8", errors="replace").read()
    for name in PREF_NAMES:
        m = re.search(r'<pref name="' + re.escape(name) + r'" type="int">([^<]*)</pref>', txt)
        if m:
            try:
                out[name] = int(m.group(1))
            except ValueError:
                out[name] = m.group(1)
    return out


def collect_prefs():
    by_role = {role: read_prefs(role) for role in ROLES}
    first = by_role["observe"]
    return {
        "prefs_edits": first,
        "prefs_edits_by_role": by_role,
        "prefs_edits_consistent": all(by_role[r] == first for r in ROLES),
    }


def load_jsonl(role):
    with open(os.path.join(LOGS, role + ".jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def events(evs, name):
    return [e for e in evs if e.get("event") == name]


def data_of(evs, name, last=False):
    hits = events(evs, name)
    if not hits:
        return {}
    return (hits[-1] if last else hits[0]).get("data", {})


def count_events(evs, name):
    return len(events(evs, name))


def snap_summary(s):
    if not isinstance(s, dict):
        return {}
    keys = [
        "scene", "gcPresent", "gcInstanceId", "version", "usingGalaxy", "usingGog", "usingUWP",
        "usingGDK", "debugMode", "useKCPTransport", "usingEosMatchmaking", "usingUNetMatchmaking",
        "dcContent", "levelType", "levelTheme", "floorName", "loadComplete", "loadCompleteEarly",
        "loadCompleteReally", "serverPlayer", "multiplayerMode", "playerAgentPresent",
        "playerAgentName", "playerAgentHealth", "playerAgentListCount", "agentListCount",
        "gameLogErrors", "gameLogExceptions", "steamInitialized", "transportActive",
        "networkServerActive", "networkServerListen", "networkServerConnections",
        "networkServerLocalConnection", "networkServerActiveHost", "networkClientActive",
        "networkClientConnected", "networkClientConnecting", "networkClientConnectionType",
        "menuGUI.onMenu", "menuGUI.titleScreen", "menuGUI.startingGame",
        "menuGUI.offlineSaveValid", "menuGUI.onlineHostSaveValid", "menuGUI.onlineClientSaveValid",
        "saveLoad.loadedSettings", "saveLoad.loadedTechSettings", "saveGame.loadedGame",
        "saveGame.loadingSavedGame", "unlocks.savingUnlockData", "persistentDataPath",
    ]
    out = {k: s.get(k) for k in keys if k in s}
    if "sessionDataBig" in s:
        sdb = s["sessionDataBig"]
        out["sessionDataBig"] = {k: sdb.get(k) for k in [
            "loaded", "loadedUnlockData", "startedGame", "startedFirstGame", "restoringGame",
            "multiplayerMode", "curLevel", "curLevelEndless", "curLevelActual", "saveSlot",
            "usingSteam", "usingSteamReal", "gameLanguage", "musicVolume", "SFXVolume", "autoAim",
            "minimapSetting", "fontSelection", "fullScreen", "fullScreenMode", "nuggets",
            "totalDeaths", "totalWins", "totalGamesPlayed", "finishedTutorial", "viewedReadThis",
            "unlocksCount", "multGameType", "multLANLevelSetting", "multHostPort",
            "multClientPort", "multIPAddress", "multLANPlayerName",
        ] if k in sdb}
    if "sessionData" in s:
        out["sessionData"] = s["sessionData"]
    if "networkManager" in s:
        nm = s["networkManager"]
        out["networkManager"] = {k: nm.get(k) for k in [
            "type", "networkAddress", "maxConnections", "activeSelf", "playerNum", "currentNum",
            "hasKcpTransport", "kcpPort", "kcpDualMode", "kcpTimeout", "kcpNoDelay",
            "kcpMaxRetransmit", "hasEosLobbyExtra", "usingNATTraversal", "matchCreated",
            "wireClientVerified", "canAddPlayer", "networkConnectionList", "agentListNames",
        ] if k in nm}
    if "networkServerConnectionList" in s:
        out["networkServerConnectionList"] = s["networkServerConnectionList"]
    if "patchCounters" in s:
        out["patchCounters"] = s["patchCounters"]
    return out


def file_state_summary(fs):
    keys = [
        "CloudData/SavedGame.dat", "CloudData/GameSettings.dat", "CloudData/GameUnlocks.dat",
        "CloudData/SavedGameHost.dat", "CloudData/SavedGameClient.dat", "TechSettings.dat",
        "WorldData.dat", "BackupData/BackupSavedGame.dat", "BackupData/BackupSavedGame2.dat",
        "BackupData/BackupGameSettings.dat", "BackupData/BackupGameSettings2.dat",
        "BackupData/BackupGameUnlocks.dat", "BackupData/BackupGameUnlocks2.dat",
        "BackupData/BackupTechSettings.dat", "BackupData/BackupTechSettings2.dat",
        "BackupData/BackupSavedGameClient.dat", "BackupData/BackupSavedGameClient2.dat",
        "CloudData/Temp.dat", "BackupData/Temp.dat", "Temp.dat",
    ]
    out = {}
    for k in keys:
        v = fs.get(k)
        if isinstance(v, dict):
            out[k] = {kk: v.get(kk) for kk in ("exists", "bytes", "sha256") if kk in v}
    for k in ("CloudDataListing", "BackupDataListing"):
        if k in fs:
            out[k] = fs[k]
    return out


def dump_data(name):
    with open(os.path.join(DUMPS, name + ".json"), encoding="utf-8") as f:
        return json.load(f)


def dump_summary():
    out = {}
    sg = dump_data("SavedGame")
    d = sg.get("data", {})
    out["SavedGame"] = {
        "root_type": sg.get("root_type"), "input_sha256": sg.get("input_sha256"),
        "input_bytes": sg.get("input_bytes"),
        "values": {
            "curLevel": d.get("curLevel"), "curLevelEndless": d.get("curLevelEndless"),
            "curLevelActual": d.get("curLevelActual"), "gameCode": d.get("gameCode"),
            "randomSeedLetter": d.get("randomSeedLetter"), "randomSeedNum": d.get("randomSeedNum"),
            "levelTheme": d.get("levelTheme"),
            "agentName1": (d.get("agentName") or [None, None])[1],
            "firstName1": (d.get("firstName") or [None, None])[1],
            "filled1": (d.get("filled") or [None, None])[1],
            "health1": (d.get("health") or [None, None])[1],
            "healthMax1": (d.get("healthMax") or [None, None])[1],
        },
    }
    gs = dump_data("GameSettings")
    d = gs.get("data", {})
    out["GameSettings"] = {
        "root_type": gs.get("root_type"), "input_sha256": gs.get("input_sha256"),
        "input_bytes": gs.get("input_bytes"),
        "values": {k: d.get(k) for k in ["musicVolume", "SFXVolume", "autoAim", "gameLanguage",
                                         "minimapSetting", "fontSelection"]},
    }
    gu = dump_data("GameUnlocks")
    d = gu.get("data", {})
    out["GameUnlocks"] = {
        "root_type": gu.get("root_type"), "input_sha256": gu.get("input_sha256"),
        "input_bytes": gu.get("input_bytes"),
        "values": {k: d.get(k) for k in ["nuggets", "totalDeaths", "totalWins", "totalGamesPlayed",
                                         "finishedTutorial", "viewedReadThis", "currentVersion"]},
    }
    out["GameUnlocks"]["values"]["unlocksCount"] = len(d.get("unlocks") or [])
    ts = dump_data("TechSettings")
    d = ts.get("data", {})
    out["TechSettings"] = {
        "root_type": ts.get("root_type"), "input_sha256": ts.get("input_sha256"),
        "input_bytes": ts.get("input_bytes"),
        "values": {k: d.get(k) for k in ["fullScreen", "fullScreenMode", "saveSlot", "currentVersion",
                                         "vSyncEnabled", "lightingType"]},
    }
    wd = dump_data("WorldData")
    d = wd.get("data", {})
    wall = (d.get("saveWorldDataWall") or {}).get("__dict__") or []
    obj = (d.get("saveWorldDataObject") or {}).get("__dict__") or []
    out["WorldData"] = {
        "root_type": wd.get("root_type"), "input_sha256": wd.get("input_sha256"),
        "input_bytes": wd.get("input_bytes"),
        "values": {
            "wallKeys": [x.get("key") for x in wall],
            "wallMarker": wall[0].get("value") if wall else None,
            "objectKeys": [x.get("key") for x in obj],
            "objectMarker": obj[0].get("value") if obj else None,
            "wallCount": len(wall), "objectCount": len(obj),
        },
    }
    for name in ["SavedGameHost", "SavedGameClient"]:
        dd = dump_data(name)
        d = dd.get("data", {})
        out[name] = {
            "root_type": dd.get("root_type"), "input_sha256": dd.get("input_sha256"),
            "input_bytes": dd.get("input_bytes"),
            "values": {k: d.get(k) for k in ["invalidate", "multiplayerMode", "curLevel",
                                             "curLevelActual", "gameCode", "randomSeedLetter"]},
        }
    for name in ["HostGameSettings", "ClientGameSettings"]:
        dd = dump_data(name)
        d = dd.get("data", {})
        out[name] = {
            "root_type": dd.get("root_type"), "input_sha256": dd.get("input_sha256"),
            "input_bytes": dd.get("input_bytes"),
            "values": {k: d.get(k) for k in ["multLANPlayerName", "multHostPort", "multClientPort",
                                             "multIPAddress", "musicVolume", "SFXVolume", "autoAim"]},
        }
    return out


def _is_wildcard_host(host):
    return host in ("*", "0.0.0.0", "::", "[::]", "0:0:0:0:0:0:0:0")


def _is_loopback_host(host):
    return host == "::1" or host.startswith("127.")


def _split_endpoint(ep):
    if ep == "*:*":
        return "*", "*"
    host, _, port = ep.rpartition(":")
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    return host, port


def parse_ss_line(line):
    m = re.match(
        r'^(?P<prefix>.*?)\s+(?P<local>\S+:\S+)\s+(?P<peer>\S+:\S+)\s+users:\(\("(?P<process>[^"]+)",pid=(?P<pid>\d+),fd=(?P<fd>\d+)\)',
        line.strip())
    if not m:
        return None
    local_host, local_port = _split_endpoint(m.group("local"))
    peer_host, peer_port = _split_endpoint(m.group("peer"))
    return {
        "line": line.rstrip("\n"),
        "local": m.group("local"), "peer": m.group("peer"),
        "local_host": local_host, "local_port": local_port,
        "peer_host": peer_host, "peer_port": peer_port,
        "process": m.group("process"), "pid": int(m.group("pid")), "fd": int(m.group("fd")),
    }


def collect_sockets():
    path = os.path.join(LOGS, "lan-ss.txt")
    raw = open(path, encoding="utf-8", errors="replace").read().splitlines() if os.path.isfile(path) else []
    samples = sum(1 for line in raw if line.startswith("--- sample"))
    records = []
    for line in raw:
        rec = parse_ss_line(line)
        if rec:
            records.append(rec)
    listeners = [r for r in records if r["local_port"] == "7777" and r["peer_port"] == "*"]
    conns = [r for r in records if r["peer_port"] == "7777" and r["local_port"] not in ("*", "7777")]

    def pick(rows):
        for r in rows:
            if "StreetsOfRogue" in r["process"]:
                return r
        return rows[0] if rows else None

    listener = pick(listeners)
    conn = pick(conns)
    conn_pairs = sorted(set(r["local"] + " -> " + r["peer"] for r in conns))
    non_wildcard_hosts = sorted({
        h for r in records for h in (r["local_host"], r["peer_host"]) if not _is_wildcard_host(h)
    })
    non_loopback_hosts = sorted(h for h in non_wildcard_hosts if not _is_loopback_host(h))
    processes = sorted(set(r["process"] for r in records))
    pcap_files = sorted(
        f for f in (os.listdir(LOGS) if os.path.isdir(LOGS) else [])
        if f.lower().endswith((".pcap", ".pcapng", ".cap"))
    )
    loop_conn = bool(conn and _is_loopback_host(conn["local_host"]) and _is_loopback_host(conn["peer_host"]))
    return {
        "capture_file": rel(path),
        "samples": samples,
        "socket_lines_total": len(records),
        "listener_seen": listener is not None,
        "listener_line": listener["line"] if listener else None,
        "listener_endpoint": listener["local"] if listener else None,
        "connection_seen": conn is not None,
        "connection_line": conn["line"] if conn else None,
        "connection_pairs": conn_pairs,
        "loopback_connection_seen": loop_conn,
        "loopback_connection_line": conn["line"] if loop_conn else None,
        "non_wildcard_endpoints": non_wildcard_hosts,
        "non_loopback_endpoints": non_loopback_hosts,
        "all_captured_non_wildcard_endpoints_loopback": bool(non_wildcard_hosts) and not non_loopback_hosts,
        "processes": processes,
        "packet_capture_files": pcap_files,
    }


def network_scope_from_sockets(sockets):
    parts = []
    if sockets.get("listener_seen"):
        parts.append(
            "captured ss listener " + str(sockets.get("listener_endpoint")) +
            " (process=" + ", ".join(sockets.get("processes") or ["unknown"]) + ")")
    else:
        parts.append("no port-7777 listener line was captured")
    if sockets.get("connection_pairs"):
        parts.append("captured connected socket path(s): " + ", ".join(sockets["connection_pairs"]))
    else:
        parts.append("no connected port-7777 socket line was captured")
    if sockets.get("non_loopback_endpoints"):
        parts.append("captured non-loopback endpoint(s): " + ", ".join(sockets["non_loopback_endpoints"]))
    elif sockets.get("non_wildcard_endpoints"):
        parts.append("captured non-wildcard endpoints are loopback addresses: " +
                     ", ".join(sockets["non_wildcard_endpoints"]))
    else:
        parts.append("no non-wildcard socket endpoints were captured")
    parts.append(
        "lan-ss.txt has " + str(sockets.get("samples")) + " ss sample block(s) and " +
        str(sockets.get("socket_lines_total")) + " parsed socket line(s) filtered to port 7777/StreetsOfRogueL"
    )
    if sockets.get("packet_capture_files"):
        parts.append("packet-capture files present: " + ", ".join(sockets["packet_capture_files"]))
    else:
        parts.append("no packet-capture files are present in the logs directory")
    return "; ".join(parts)


def gamelog_analysis(role):
    path = os.path.join(LOGS, role + ".gamelog")
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines() if os.path.isfile(path) else []
    errors = [l for l in lines if "[Error]" in l]
    exceptions = [l for l in lines if "[Exception]" in l]
    err_cats = collections.Counter()
    exc_cats = collections.Counter()
    for line in errors:
        if "SteamAPI_Init" in line:
            cat = "steam_init_blocked"
        elif "Coroutine couldn't be started" in line:
            m = re.search(r"game object '([^']+)'", line)
            cat = "inactive_coroutine:" + (m.group(1) if m else "unknown")
        elif "GetObjectFromNetID ZERO" in line:
            cat = "getobjectfromnetid_zero"
        elif "Pool Object Null" in line:
            cat = "pool_object_null"
        else:
            m = re.search(r"Error in ([^:]+):", line)
            cat = "runtime_error:" + m.group(1).strip() if m else "other_error"
        err_cats[cat] += 1
    for line in exceptions:
        m = re.search(r"\[Exception\]\s+(?:System\.)?(\w*Exception)", line)
        exc_cats[m.group(1) if m else "other_exception"] += 1
    eos_lines = [l for l in lines if "EOS" in l and ("Exception" in l or "Error" in l)]
    return {
        "error_lines": len(errors),
        "exception_lines": len(exceptions),
        "error_categories": dict(sorted(err_cats.items())),
        "exception_categories": dict(sorted(exc_cats.items())),
        "eos_mention_lines": sum(1 for l in lines if "EOS" in l),
        "eos_exception_lines": len(eos_lines),
    }


def evidence_timestamp():
    paths = []
    for role in ROLES:
        for suffix in (".jsonl", ".gamelog", ".exit", ".bepinex.log", ".stdout"):
            p = os.path.join(LOGS, role + suffix)
            if os.path.isfile(p):
                paths.append(p)
    p = os.path.join(LOGS, "lan-ss.txt")
    if os.path.isfile(p):
        paths.append(p)
    if os.path.isdir(DUMPS):
        for name in sorted(os.listdir(DUMPS)):
            if name.endswith(".json") or name.endswith(".txt"):
                paths.append(os.path.join(DUMPS, name))
    for dp, _, files in os.walk(BASE):
        if "/xdg-" in dp.replace(os.sep, "/"):
            for f in files:
                paths.append(os.path.join(dp, f))
    if not paths:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(0))
    latest = max(os.path.getmtime(p) for p in paths)
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(latest))


def role_run(report, role):
    if role in ("observe", "save"):
        return report["runs"][role]
    return report["runs"]["lan"][role]


def role_snapshot(report, role, key):
    """Return the snapshot dict for a role/key, unwrapping host_success.snapshot."""
    value = role_run(report, role).get(key, {})
    if isinstance(value, dict) and isinstance(value.get("snapshot"), dict):
        return value["snapshot"]
    return value if isinstance(value, dict) else {}


def build_findings(report, evs, gamelogs):
    safety = report["safety"]
    tooling = report["tooling"]
    runs = report["runs"]
    dumps = report["dumps"]
    sockets = runs["lan"]["sockets"]
    all_evs = [evs[r] for r in ROLES]
    patch_counts = {}
    failed_counts = {}
    for role in ROLES:
        rr = role_run(report, role)
        patch_counts[role] = rr.get("patches_applied")
        failed_counts[role] = len(rr.get("patches_failed") or [])
    applied = data_of(evs["observe"], "patches_applied").get("applied", [])
    galaxy_labels = [x for x in applied if str(x).startswith("galaxy.")]
    eos_labels = [x for x in applied if str(x).startswith("eos.")]
    eos_tick = any("eos.tick" in str(x) for x in applied)
    pb = safety["platform_blocks"]
    obs_final = runs["observe"]["final_snapshot"]
    obs_sdb = obs_final.get("sessionDataBig", {})
    obs_menu = runs["observe"]["menu_ready"]
    obs_msdb = obs_menu.get("sessionDataBig", {})
    eos_exc = sum(gamelogs[r]["eos_exception_lines"] for r in ROLES)

    findings = []
    findings.append({
        "id": "R01",
        "finding": (
            f"BepInEx {tooling['bepinex']['version']} (Unity {tooling['unity_version']}) loaded plugin "
            f"{tooling['plugin']['name']} v{tooling['plugin']['version']} in {sum(1 for r in ROLES if events(evs[r], 'plugin_loaded'))}/4 runs; "
            f"Harmony patches applied per run={patch_counts}, failed per run={failed_counts}. "
            f"Platform events across runs: blocked_steam_restart={pb['steam_restart']}, blocked_steam_init={pb['steam_init']}, "
            f"SteamManager.initialized={pb['steam_manager_initialized']}; galaxy patch labels={len(galaxy_labels)} and "
            f"blocked_galaxy={pb['galaxy_blocked_events']}; EOS patch labels={len(eos_labels)} (tick label present={eos_tick}), "
            f"blocked_eos_initialize={pb['eos_initialize_blocked']}, blocked_eos_lobby_start={pb['eos_lobby_start_blocked']}; "
            f"EOS exception/error lines in gamelogs={eos_exc}. Observe final flags: usingSteam={obs_sdb.get('usingSteam')}, "
            f"usingSteamReal={obs_sdb.get('usingSteamReal')}, usingGalaxy={obs_final.get('usingGalaxy')}, "
            f"usingGog={obs_final.get('usingGog')}, steamInitialized={obs_final.get('steamInitialized')}."
        ),
    })
    findings.append({
        "id": "R02",
        "finding": (
            f"Isolated observe run exit={runs['observe']['exit_code']} reached main menu "
            f"(menuGUI.onMenu={obs_menu.get('menuGUI.onMenu')}, titleScreen={obs_menu.get('menuGUI.titleScreen')}, "
            f"scene={obs_menu.get('scene')}) with loaded={obs_msdb.get('loaded')}, loadedUnlockData={obs_msdb.get('loadedUnlockData')}, "
            f"save validity flags offline={obs_menu.get('menuGUI.offlineSaveValid')}/host={obs_menu.get('menuGUI.onlineHostSaveValid')}/"
            f"client={obs_menu.get('menuGUI.onlineClientSaveValid')}, unlocksCount={obs_msdb.get('unlocksCount')}, "
            f"nuggets={obs_msdb.get('nuggets')}, totalDeaths={obs_msdb.get('totalDeaths')}, totalWins={obs_msdb.get('totalWins')}, "
            f"totalGamesPlayed={obs_msdb.get('totalGamesPlayed')}; observe final gameLogErrors={obs_final.get('gameLogErrors')}, "
            f"gameLogExceptions={obs_final.get('gameLogExceptions')}."
        ),
    })
    load2 = runs["save"]["savegame_load2"]
    save_level = runs["save"]["level_loaded"]
    save_final = runs["save"]["final_snapshot"]
    save_sdb = save_final.get("sessionDataBig", {})
    save_sd = save_final.get("sessionData", {})
    save_files = runs["save"]["save_files_state"]
    save_events = runs["save"]["events"]
    invocation_events = [n for n in ("save_settings_invoked", "save_unlocks_invoked", "save_tech_invoked",
                                     "save_game_invoked", "save_tiles_returned", "load_tiles_returned")
                         if n in save_events]
    backups = sorted(k for k, v in save_files.items()
                     if k.startswith("BackupData/") and isinstance(v, dict) and v.get("exists"))
    findings.append({
        "id": "R03",
        "finding": (
            f"Save/load run exit={runs['save']['exit_code']}; RestoreGame SaveGame.Load2 returned foundFile={load2.get('foundFile')}, "
            f"curLevel={load2.get('curLevel')}, agentName1={load2.get('agentName1')}, health1={load2.get('health1')}, "
            f"healthMax1={load2.get('healthMax1')}, gameCode={load2.get('gameCode')}; level_loaded loadComplete={save_level.get('loadComplete')}, "
            f"playerAgentName={save_level.get('playerAgentName')}; final sessionDataBig curLevel={save_sdb.get('curLevel')}; "
            f"save invocation events present={invocation_events}; backup files present={backups}; "
            f"final sessionData health1={save_sd.get('health1')}, healthMax1={save_sd.get('healthMax1')}, firstName1={save_sd.get('firstName1')}; "
            f"final gameLogErrors={save_final.get('gameLogErrors')}, gameLogExceptions={save_final.get('gameLogExceptions')}."
        ),
    })
    sg = dumps["SavedGame"]
    gs = dumps["GameSettings"]
    gu = dumps["GameUnlocks"]
    ts = dumps["TechSettings"]
    wd = dumps["WorldData"]
    findings.append({
        "id": "R04",
        "finding": (
            f"SaveDump confirms persisted values: SavedGame root={sg['root_type']} health1={sg['values'].get('health1')}, "
            f"healthMax1={sg['values'].get('healthMax1')}, firstName1={sg['values'].get('firstName1')}, curLevel={sg['values'].get('curLevel')}; "
            f"GameSettings root={gs['root_type']} musicVolume={gs['values'].get('musicVolume')}, SFXVolume={gs['values'].get('SFXVolume')}, "
            f"autoAim={gs['values'].get('autoAim')}; GameUnlocks root={gu['root_type']} nuggets={gu['values'].get('nuggets')}, "
            f"totalDeaths={gu['values'].get('totalDeaths')}, totalWins={gu['values'].get('totalWins')}, "
            f"totalGamesPlayed={gu['values'].get('totalGamesPlayed')}, unlocksCount={gu['values'].get('unlocksCount')}; "
            f"TechSettings root={ts['root_type']} fullScreen={ts['values'].get('fullScreen')}, "
            f"fullScreenMode={ts['values'].get('fullScreenMode')}; WorldData root={wd['root_type']} "
            f"wallKeys={wd['values'].get('wallKeys')}, objectKeys={wd['values'].get('objectKeys')}."
        ),
    })
    rt = runs["save"]["worlddata_roundtrip"]
    findings.append({
        "id": "R05",
        "finding": (
            f"WorldData SaveTiles/LoadTiles round-trip: keyRestored={rt.get('keyRestored')}, "
            f"objectKeyRestored={rt.get('objectKeyRestored')}, afterSave={rt.get('afterSave')}, afterClear={rt.get('afterClear')}, "
            f"afterLoad={rt.get('afterLoad')}, restoredWallX={rt.get('restoredWallX')}, restoredWallY={rt.get('restoredWallY')}, "
            f"restoredWallDestroyed={rt.get('restoredWallDestroyed')}, restoredWallTypes={rt.get('restoredWallTypes')}."
        ),
    })
    host = runs["lan"]["host"]
    server_active = host["server_active"]
    host_success = host["host_success"]
    hsnap = host_success.get("snapshot", {})
    hnm = hsnap.get("networkManager", {})
    conn_desc = ", ".join(
        f"{c.get('connType')}@{c.get('address')}(local={c.get('isLocal')})" for c in host["server_connect"])
    add_desc = ", ".join(
        f"currentNum={a.get('currentNum')}/playerNum={a.get('playerNum')}" for a in host["server_add_player"])
    hstop = host["host_stop_returned"]
    findings.append({
        "id": "R06",
        "finding": (
            f"LAN host exit={host['exit_code']}; server_active networkServerActive={server_active.get('networkServerActive')}, "
            f"transportActive={server_active.get('transportActive')}, networkServerListen={server_active.get('networkServerListen')}; "
            f"server_connect entries=[{conn_desc}]; server_add_player entries=[{add_desc}]; "
            f"host_success counts={host_success.get('counts')}, loadComplete={hsnap.get('loadComplete')}, "
            f"playerAgentName={hsnap.get('playerAgentName')}, multiplayerMode={hsnap.get('multiplayerMode')}, "
            f"serverPlayer={hsnap.get('serverPlayer')}, networkServerConnections={hsnap.get('networkServerConnections')}, "
            f"networkServerLocalConnection={hsnap.get('networkServerLocalConnection')}, kcpPort={hnm.get('kcpPort')}, "
            f"matchCreated={hnm.get('matchCreated')}; host_stop_returned networkServerActive={hstop.get('networkServerActive')}; "
            f"captured listener={sockets.get('listener_line')!r}."
        ),
    })
    client = runs["lan"]["client"]
    cc = client["client_connected"]
    cl = client["client_level_loaded"]
    cd = client["client_saw_disconnect"]
    csr = client["savegame_save_returned"]
    cnm = cl.get("networkManager", {})
    sh = dumps["SavedGameHost"]
    sc = dumps["SavedGameClient"]
    findings.append({
        "id": "R07",
        "finding": (
            f"LAN client exit={client['exit_code']}; client_connected networkClientActive={cc.get('networkClientActive')}, "
            f"networkClientConnected={cc.get('networkClientConnected')}, transportActive={cc.get('transportActive')}, "
            f"connectionType={cc.get('networkClientConnectionType')}; client_level_loaded loadComplete={cl.get('loadComplete')}, "
            f"playerAgentName={cl.get('playerAgentName')}, multiplayerMode={cl.get('multiplayerMode')}, "
            f"serverPlayer={cl.get('serverPlayer')}, playerAgentListCount={cl.get('playerAgentListCount')}, "
            f"agentListCount={cl.get('agentListCount')}, kcpPort={cnm.get('kcpPort')}, networkAddress={cnm.get('networkAddress')}; "
            f"savegame_save_returned savedGameFile.exists={(csr.get('savedGameFile') or {}).get('exists')}; "
            f"SavedGameClient dump invalidate={sc['values'].get('invalidate')}, multiplayerMode={sc['values'].get('multiplayerMode')}, "
            f"curLevel={sc['values'].get('curLevel')}; SavedGameHost dump invalidate={sh['values'].get('invalidate')}, "
            f"curLevel={sh['values'].get('curLevel')}; host_stop_returned present={'host_stop_returned' in host['events']}, "
            f"client_saw_disconnect networkClientActive={cd.get('networkClientActive')}, "
            f"networkClientConnected={cd.get('networkClientConnected')}; captured connection path(s)={sockets.get('connection_pairs')}."
        ),
    })
    noise_parts = []
    for role in ROLES:
        snap_key = {"observe": "final_snapshot", "save": "final_snapshot",
                    "host": "host_success", "client": "client_level_loaded"}[role]
        snap = role_snapshot(report, role, snap_key)
        g = gamelogs[role]
        noise_parts.append(
            f"{role}: {snap_key} gameLogErrors={snap.get('gameLogErrors')}/gameLogExceptions={snap.get('gameLogExceptions')}; "
            f"gamelog error_lines={g['error_lines']}, exception_lines={g['exception_lines']}, "
            f"error_categories={json.dumps(g['error_categories'], sort_keys=True)}, "
            f"exception_categories={json.dumps(g['exception_categories'], sort_keys=True)}"
        )
    harness = {n: sum(count_events(ev, n) for ev in all_evs)
               for n in ("action_error", "update_error", "path_guard_failed", "plugin_awake_error")}
    findings.append({
        "id": "R08",
        "finding": (
            "Observed game-side noise (derived from snapshots and gamelogs): " + "; ".join(noise_parts) +
            f". Harness error event counts={json.dumps(harness, sort_keys=True)}; EOS exception/error lines={eos_exc}."
        ),
    })
    flags = tooling["launch"]["batch_flags"]
    hc = safety["hash_checks"]
    failure_names = ("timeout", "action_error", "update_error", "path_guard_failed", "plugin_awake_error")
    event_tails = {}
    failure_events = {}
    for role in ROLES:
        names = [e.get("event") for e in evs[role]]
        event_tails[role] = names[-3:]
        failure_events[role] = [n for n in failure_names if n in names]
    findings.append({
        "id": "R09",
        "finding": (
            f"Limitations: {safety['network_scope']}; LAN launch flags host={flags.get('host')}, client={flags.get('client')} "
            f"(batch mode flags absent={not flags.get('host') and not flags.get('client')}); prefs edits="
            f"{json.dumps(safety['prefs_edits'], sort_keys=True)}; "
            f"safety from before/after hash checks: original_game_install_modified={safety['original_game_install_modified']} "
            f"(game_unchanged={hc['game_unchanged']}, files_checked={hc['game_files_checked']}), "
            f"live_save_dir_modified={safety['live_save_dir_modified']} (live_saves_unchanged={hc['live_saves_unchanged']}, "
            f"files_checked={hc['live_save_files_checked']}), sample_saves_unchanged={hc['sample_saves_unchanged']}. "
            f"Recorded event counts={json.dumps({r: len(role_run(report, r)['events']) for r in ROLES}, sort_keys=True)}; "
            f"recorded event tails={json.dumps(event_tails, sort_keys=True)}; "
            f"failure events present={json.dumps(failure_events, sort_keys=True)}. "
            f"Validation coverage is limited to the recorded event sequence above; gameplay-session, external-network-play, "
            f"platform-service and lobby-matchmaking coverage are not claimed beyond these events."
        ),
    })
    return findings


def collect_report(recorded_hash_checks=None):
    """Build the report from the archived validation evidence.

    ``recorded_hash_checks`` lets a frozen archived report be re-derived: the
    before/after hash checks were taken during the recorded run, while the live
    Steam install and live saves drift afterwards. When omitted the checks run
    against the current files.
    """
    evs = {role: load_jsonl(role) for role in ROLES}
    sockets = collect_sockets()
    gamelogs = {role: gamelog_analysis(role) for role in ROLES}
    prefs = collect_prefs()
    game_check = manifest_check("analysis/hashes-before-game.sha256", GAME)
    sample_check = manifest_check("analysis/hashes-before-saves.sha256", os.path.join(ROOT, "samples"))
    live_check = live_save_check()
    if recorded_hash_checks is not None:
        game_check = {
            "manifest": "analysis/hashes-before-game.sha256",
            "files_checked": recorded_hash_checks["game_files_checked"],
            "missing": recorded_hash_checks["game_missing"],
            "mismatched": recorded_hash_checks["game_mismatched"],
            "unchanged": recorded_hash_checks["game_unchanged"],
        }
        sample_check = {
            "manifest": "analysis/hashes-before-saves.sha256",
            "files_checked": recorded_hash_checks["sample_saves_files_checked"],
            "missing": recorded_hash_checks["sample_saves_missing"],
            "mismatched": recorded_hash_checks["sample_saves_mismatched"],
            "unchanged": recorded_hash_checks["sample_saves_unchanged"],
        }
        live_check = {
            "manifest": "analysis/hashes-before-saves.sha256",
            "files_checked": recorded_hash_checks["live_save_files_checked"],
            "missing": recorded_hash_checks["live_save_missing"],
            "mismatched": recorded_hash_checks["live_save_mismatched"],
            "unchanged": recorded_hash_checks["live_saves_unchanged"],
        }

    obs_final = data_of(evs["observe"], "final_snapshot")
    obs_menu = data_of(evs["observe"], "menu_ready")
    save_final = data_of(evs["save"], "final_snapshot")
    save_menu = data_of(evs["save"], "menu_ready")
    host_active = data_of(evs["host"], "server_active")
    host_success = data_of(evs["host"], "host_success")
    host_final = data_of(evs["host"], "final_snapshot")
    client_level = data_of(evs["client"], "client_level_loaded")
    client_final = data_of(evs["client"], "final_snapshot")

    def conn_list(evs_role, name):
        out = []
        for e in events(evs_role, name):
            d = e.get("data", {})
            out.append({k: d.get(k) for k in ["connType", "isLocal", "connectionId", "address",
                                              "isReady", "isAuthenticated", "hasIdentity",
                                              "playerNum", "currentNum"]})
        return out

    def exit_code(role):
        p = os.path.join(LOGS, role + ".exit")
        return int(open(p, encoding="utf-8").read().strip()) if os.path.isfile(p) else None

    def gamelog_counts(role):
        path = os.path.join(LOGS, role + ".gamelog")
        txt = open(path, encoding="utf-8", errors="replace").read() if os.path.isfile(path) else ""
        return {"error_lines": txt.count("[Error]"), "exception_lines": txt.count("[Exception]")}

    def plugin_loaded(role):
        return data_of(evs[role], "plugin_loaded")

    def patches(role):
        d = data_of(evs[role], "patches_applied")
        return len(d.get("applied", [])), list(d.get("failed", []))

    def command_flags(role):
        cmd = plugin_loaded(role).get("commandLine") or []
        return list(cmd[1:])

    bep_zips = sorted(glob.glob(os.path.join(BASE, "download", "BepInEx_linux_x64_*.zip")))
    bep_zip = bep_zips[0] if bep_zips else None
    bep_version = "unknown"
    if bep_zip:
        m = re.match(r"BepInEx_linux_x64_(.+)\.zip$", os.path.basename(bep_zip))
        if m:
            bep_version = m.group(1)
    plugin_src_path = os.path.join(BASE, "plugin-src", "SoRRuntimeValidation.cs")
    plugin_src = open(plugin_src_path, encoding="utf-8", errors="replace").read()
    pm = re.search(r'\[BepInPlugin\("[^"]+",\s*"([^"]+)",\s*"([^"]+)"\)\]', plugin_src)
    plugin_name = pm.group(1) if pm else "unknown"
    plugin_version = pm.group(2) if pm else plugin_loaded("observe").get("pluginVersion", "unknown")
    plugin_dll_path = os.path.join(BASE, "plugin-out", "SoRRuntimeValidation.dll")
    patches_by_run = {}
    failed_by_run = {}
    patch_failed_union = []
    for role in ROLES:
        applied_n, failed_l = patches(role)
        patches_by_run[role] = applied_n
        failed_by_run[role] = failed_l
        for item in failed_l:
            if item not in patch_failed_union:
                patch_failed_union.append(item)
    applied_labels = data_of(evs["observe"], "patches_applied").get("applied", [])
    all_evs = [evs[r] for r in ROLES]

    def total_event(name):
        return sum(count_events(ev, name) for ev in all_evs)

    platform_blocks = {
        "steam_restart": total_event("blocked_steam_restart"),
        "steam_init": total_event("blocked_steam_init"),
        "steam_manager_initialized": data_of(evs["observe"], "steam_manager_awake").get("initialized"),
        "galaxy_prefix_installed": any(str(x).startswith("galaxy.") for x in applied_labels),
        "galaxy_blocked_events": total_event("blocked_galaxy"),
        "eos_initialize_blocked": total_event("blocked_eos_initialize"),
        "eos_tick_prefix_installed": any("eos.tick" in str(x) for x in applied_labels),
        "eos_lobby_start_blocked": total_event("blocked_eos_lobby_start"),
    }
    persistent_paths = [
        obs_final.get("persistentDataPath"), save_final.get("persistentDataPath"),
        host_final.get("persistentDataPath"), client_final.get("persistentDataPath"),
    ]
    isolated_roots = []
    for p in persistent_paths:
        if p and "/unity3d/" in p:
            isolated_roots.append(rel(p.split("/unity3d/")[0]))
        elif p:
            isolated_roots.append(rel(p))
        else:
            isolated_roots.append(None)
    expect_roots = [plugin_loaded(role).get("expectRoot") for role in ROLES]
    network_scope = network_scope_from_sockets(sockets)
    unity_version = plugin_loaded("observe").get("unityVersion")
    launch_flags = {role: command_flags(role) for role in ROLES}
    batch_flags = {
        role: [a for a in launch_flags[role] if a in ("-batchmode", "-nographics")]
        for role in ROLES
    }

    report = {
        "generated_at_utc": evidence_timestamp(),
        "scope": (
            f"Isolated BepInEx {bep_version} runtime validation of Streets of Rogue "
            f"(Unity {unity_version} Mono): boot/menu, save/load + WorldData round-trip, and LAN host/client validation."
        ),
        "safety": {
            "original_game_install_modified": not game_check["unchanged"],
            "live_save_dir_modified": not live_check["unchanged"],
            "sample_saves_modified": not sample_check["unchanged"],
            "live_save_dir": tilde_path(LIVE),
            "hash_checks": {
                "game_manifest": "analysis/hashes-before-game.sha256",
                "game_files_checked": game_check["files_checked"],
                "game_unchanged": game_check["unchanged"],
                "game_missing": game_check["missing"],
                "game_mismatched": game_check["mismatched"],
                "sample_saves_manifest": "analysis/hashes-before-saves.sha256",
                "sample_saves_files_checked": sample_check["files_checked"],
                "sample_saves_unchanged": sample_check["unchanged"],
                "sample_saves_missing": sample_check["missing"],
                "sample_saves_mismatched": sample_check["mismatched"],
                "live_save_files_checked": live_check["files_checked"],
                "live_saves_unchanged": live_check["unchanged"],
                "live_save_missing": live_check["missing"],
                "live_save_mismatched": live_check["mismatched"],
            },
            "isolated_xdg_roots": isolated_roots,
            "expect_roots": expect_roots,
            "persistent_data_paths": persistent_paths,
            **prefs,
            "network_scope": network_scope,
            "platform_blocks": platform_blocks,
        },
        "tooling": {
            "bepinex": {
                "version": bep_version,
                "archive": rel(bep_zip) if bep_zip else None,
                "archive_bytes": os.path.getsize(bep_zip) if bep_zip else None,
                "archive_sha256": sha256_file(bep_zip) if bep_zip else None,
            },
            "plugin": {
                "name": plugin_name,
                "version": plugin_version,
                "source": "runtime/bepinex-validation/plugin-src/SoRRuntimeValidation.cs",
                "source_sha256": sha256_file(plugin_src_path),
                "dll": "runtime/bepinex-validation/plugin-out/SoRRuntimeValidation.dll",
                "dll_bytes": os.path.getsize(plugin_dll_path),
                "dll_sha256": sha256_file(plugin_dll_path),
                "patches_applied": patches_by_run["observe"],
                "patches_failed": patch_failed_union,
                "patches_by_run": patches_by_run,
                "patches_failed_by_run": {r: len(failed_by_run[r]) for r in ROLES},
            },
            "unity_version": unity_version,
            "game_copies": ["game-" + role for role in ROLES],
            "launch": {
                "flags": launch_flags,
                "batch_flags": batch_flags,
                "lan_windowed": not batch_flags["host"] and not batch_flags["client"],
            },
        },
        "runs": {
            "observe": {
                "exit_code": exit_code("observe"),
                "events": [e["event"] for e in evs["observe"]],
                "plugin_loaded": plugin_loaded("observe"),
                "patches_applied": patches_by_run["observe"],
                "patches_failed": failed_by_run["observe"],
                "steam_manager_awake": data_of(evs["observe"], "steam_manager_awake"),
                "load_tech_settings": data_of(evs["observe"], "load_tech_settings_returned"),
                "load_settings": data_of(evs["observe"], "load_settings_returned"),
                "load_unlocks": data_of(evs["observe"], "load_unlocks_returned"),
                "save_valid_checks": [e.get("data", {}) for e in events(evs["observe"], "save_valid_check")],
                "menu_ready": snap_summary(obs_menu),
                "final_snapshot": snap_summary(obs_final),
                "save_files_state": file_state_summary(data_of(evs["observe"], "save_files_state", last=True)),
                "gamelog_counts": gamelog_counts("observe"),
                "gamelog_analysis": gamelogs["observe"],
            },
            "save": {
                "exit_code": exit_code("save"),
                "events": [e["event"] for e in evs["save"]],
                "plugin_loaded": plugin_loaded("save"),
                "patches_applied": patches_by_run["save"],
                "patches_failed": failed_by_run["save"],
                "menu_ready": snap_summary(save_menu),
                "restore_game_call": snap_summary(data_of(evs["save"], "restore_game_call")),
                "savegame_load2": data_of(evs["save"], "savegame_load2_returned"),
                "level_loaded": snap_summary(data_of(evs["save"], "level_loaded")),
                "save_actions_prepared": data_of(evs["save"], "save_actions_prepared"),
                "savegame_save_returned": {
                    "savedGameFile": data_of(evs["save"], "savegame_save_returned").get("savedGameFile"),
                    "savedGameHostFile": data_of(evs["save"], "savegame_save_returned").get("savedGameHostFile"),
                },
                "save_tiles_returned": data_of(evs["save"], "save_tiles_returned"),
                "load_tiles_returned": data_of(evs["save"], "load_tiles_returned"),
                "worlddata_roundtrip": data_of(evs["save"], "worlddata_roundtrip"),
                "save_files_state": file_state_summary(data_of(evs["save"], "save_files_state", last=True)),
                "final_snapshot": snap_summary(save_final),
                "gamelog_counts": gamelog_counts("save"),
                "gamelog_analysis": gamelogs["save"],
            },
            "lan": {
                "host": {
                    "exit_code": exit_code("host"),
                    "events": [e["event"] for e in evs["host"]],
                    "plugin_loaded": plugin_loaded("host"),
                    "patches_applied": patches_by_run["host"],
                    "patches_failed": failed_by_run["host"],
                    "menu_ready": snap_summary(data_of(evs["host"], "menu_ready")),
                    "character_select_accepted": data_of(evs["host"], "character_select_accepted"),
                    "server_active": snap_summary(host_active),
                    "server_connect": conn_list(evs["host"], "server_connect"),
                    "server_ready": conn_list(evs["host"], "server_ready"),
                    "server_add_player": conn_list(evs["host"], "server_add_player"),
                    "server_disconnect": conn_list(evs["host"], "server_disconnect"),
                    "host_success": {
                        "counts": {k: host_success.get(k) for k in [
                            "remoteServerConnectCount", "serverAddPlayerCount", "serverReadyCount",
                            "serverConnectCount"]},
                        "snapshot": snap_summary(host_success.get("snapshot", {})),
                    },
                    "host_stop_call": snap_summary(data_of(evs["host"], "host_stop_call")),
                    "host_stop_returned": snap_summary(data_of(evs["host"], "host_stop_returned")),
                    "final_snapshot": snap_summary(host_final),
                    "save_files_state": file_state_summary(data_of(evs["host"], "save_files_state", last=True)),
                    "gamelog_counts": gamelog_counts("host"),
                    "gamelog_analysis": gamelogs["host"],
                },
                "client": {
                    "exit_code": exit_code("client"),
                    "events": [e["event"] for e in evs["client"]],
                    "plugin_loaded": plugin_loaded("client"),
                    "patches_applied": patches_by_run["client"],
                    "patches_failed": failed_by_run["client"],
                    "menu_ready": snap_summary(data_of(evs["client"], "menu_ready")),
                    "character_select_accepted": data_of(evs["client"], "character_select_accepted"),
                    "client_connected": snap_summary(data_of(evs["client"], "client_connected")),
                    "create_saved_game_client_returned": data_of(evs["client"], "create_saved_game_client_returned"),
                    "savegame_save_returned": {
                        "savedGameFile": data_of(evs["client"], "savegame_save_returned").get("savedGameFile"),
                        "scene": data_of(evs["client"], "savegame_save_returned").get("scene"),
                        "loadComplete": data_of(evs["client"], "savegame_save_returned").get("loadComplete"),
                        "playerAgentName": data_of(evs["client"], "savegame_save_returned").get("playerAgentName"),
                        "multiplayerMode": data_of(evs["client"], "savegame_save_returned").get("multiplayerMode"),
                    },
                    "client_level_loaded": snap_summary(client_level),
                    "client_saw_disconnect": snap_summary(data_of(evs["client"], "client_saw_disconnect")),
                    "final_snapshot": snap_summary(client_final),
                    "save_files_state": file_state_summary(data_of(evs["client"], "save_files_state", last=True)),
                    "gamelog_counts": gamelog_counts("client"),
                    "gamelog_analysis": gamelogs["client"],
                },
                "sockets": sockets,
            },
        },
        "dumps": dump_summary(),
    }
    report["findings"] = build_findings(report, evs, gamelogs)
    artifacts = {"logs": {}, "dumps": {}, "plugin": {
        "source": file_meta(plugin_src_path),
        "dll": file_meta(plugin_dll_path),
    }}
    if bep_zip:
        artifacts["plugin"]["bepinex_archive"] = file_meta(bep_zip)
    for role in ROLES:
        for suffix in (".jsonl", ".gamelog", ".bepinex.log", ".exit", ".stdout"):
            p = os.path.join(LOGS, role + suffix)
            if os.path.isfile(p):
                artifacts["logs"][rel(p)] = file_meta(p)
    p = os.path.join(LOGS, "lan-ss.txt")
    if os.path.isfile(p):
        artifacts["logs"][rel(p)] = file_meta(p)
    if os.path.isdir(DUMPS):
        for name in sorted(os.listdir(DUMPS)):
            if name.endswith(".json") or name.endswith(".txt"):
                p = os.path.join(DUMPS, name)
                artifacts["dumps"][rel(p)] = file_meta(p)
    report["artifacts"] = artifacts
    return report


def _fmt(value):
    if value is None or value == "":
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def render_markdown(report):
    s = report["safety"]
    t = report["tooling"]
    r = report["runs"]
    d = report["dumps"]
    lan = r["lan"]
    host = lan["host"]
    client = lan["client"]
    socks = lan["sockets"]
    hc = s["hash_checks"]
    lines = []
    lines.append("# 09 — Runtime validation (BepInEx, isolated)")
    lines.append("")
    lines.append("This document is generated from `reports/runtime-validation.json` by "
                 "`scripts/record_runtime_validation.py`; every runtime claim, finding, "
                 "network-scope statement and safety flag is derived from the recorded logs, "
                 "SaveDump outputs, isolated XDG roots and before/after hash checks.")
    lines.append("")
    lines.append(f"- Evidence timestamp: `{report['generated_at_utc']}` (latest raw-evidence mtime)")
    lines.append(f"- Scope: {report['scope']}")
    lines.append(f"- Network scope from captured socket evidence: {s['network_scope']}.")
    lines.append(f"- Safety flags: `original_game_install_modified={_fmt(s['original_game_install_modified'])}`, "
                 f"`live_save_dir_modified={_fmt(s['live_save_dir_modified'])}`, "
                 f"`sample_saves_modified={_fmt(s['sample_saves_modified'])}`.")
    lines.append("")
    lines.append("Machine-readable evidence: `reports/runtime-validation.json`; summary log: "
                 "`logs/runtime-validation.log`; raw logs: `runtime/bepinex-validation/logs/`; "
                 "dumps: `data/runtime/`.")
    lines.append("")
    lines.append("## 1. Tooling, isolation and hash checks")
    lines.append("")
    lines.append("| Item | Value |")
    lines.append("|---|---|")
    lines.append(f"| BepInEx runtime | `{t['bepinex']['version']}` Linux x64; archive "
                 f"{_fmt(t['bepinex']['archive'])} ({t['bepinex']['archive_bytes']} B, SHA-256 "
                 f"`{t['bepinex']['archive_sha256']}`) |")
    lines.append(f"| Plugin | {_fmt(t['plugin']['name'])} v{_fmt(t['plugin']['version'])}; source "
                 f"`{t['plugin']['source']}` (SHA-256 `{t['plugin']['source_sha256']}`); DLL "
                 f"`{t['plugin']['dll']}` ({t['plugin']['dll_bytes']} B, SHA-256 `{t['plugin']['dll_sha256']}`) |")
    lines.append(f"| Harmony patches | applied per run {_fmt(t['plugin']['patches_by_run'])}; failed per run "
                 f"{_fmt(t['plugin']['patches_failed_by_run'])}; failed union {_fmt(t['plugin']['patches_failed'])} |")
    lines.append(f"| Unity version from `plugin_loaded` | `{t['unity_version']}` |")
    lines.append(f"| Game copies | {_fmt(t['game_copies'])} |")
    lines.append(f"| Isolated XDG roots | {_fmt(s['isolated_xdg_roots'])} |")
    lines.append(f"| Plugin-logged `expectRoot` | {_fmt(s['expect_roots'])} |")
    lines.append(f"| Plugin-logged `persistentDataPath` | {_fmt(s['persistent_data_paths'])} |")
    lines.append(f"| Prefs edits in isolated roots | top-level {_fmt(s['prefs_edits'])}; consistent across roles "
                 f"{_fmt(s['prefs_edits_consistent'])} |")
    lines.append(f"| Launch batch flags by role | {_fmt(t['launch']['batch_flags'])}; LAN windowed "
                 f"{_fmt(t['launch']['lan_windowed'])} |")
    lines.append(f"| Launch flags by role | {_fmt(t['launch']['flags'])} |")
    lines.append("")
    lines.append("Hash checks (before-session manifests compared with current original/sample/live files):")
    lines.append("")
    lines.append("| Check | Files checked | Missing | Mismatched | Unchanged |")
    lines.append("|---|---:|---|---|---|")
    lines.append(f"| Original game install | {hc['game_files_checked']} | {len(hc['game_missing'])} | "
                 f"{len(hc['game_mismatched'])} | {_fmt(hc['game_unchanged'])} |")
    lines.append(f"| Workspace sample saves | {hc['sample_saves_files_checked']} | {len(hc['sample_saves_missing'])} | "
                 f"{len(hc['sample_saves_mismatched'])} | {_fmt(hc['sample_saves_unchanged'])} |")
    lines.append(f"| Live save directory | {hc['live_save_files_checked']} | {len(hc['live_save_missing'])} | "
                 f"{len(hc['live_save_mismatched'])} | {_fmt(hc['live_saves_unchanged'])} |")
    lines.append("")
    lines.append("Platform-block counts from parsed log events and applied patch labels:")
    lines.append("")
    lines.append("| Platform block field | Value |")
    lines.append("|---|---|")
    for key in sorted(s["platform_blocks"]):
        lines.append(f"| `{key}` | {_fmt(s['platform_blocks'][key])} |")
    lines.append("")
    lines.append("At startup the plugin logs `expectRoot` and `persistentDataPath` and refuses to run if "
                 "`persistentDataPath` is outside the expected isolated XDG root; these values are shown above "
                 "from `plugin_loaded` and final snapshots. Steam/Galaxy/EOS native paths are handled by the "
                 "logged patch labels and block events listed in R01.")
    lines.append("")
    lines.append("## 2. Observe run — boot and main menu")
    lines.append("")
    obs = r["observe"]
    om = obs["menu_ready"]
    osdb = om.get("sessionDataBig", {})
    of = obs["final_snapshot"]
    lines.append(f"Log: `runtime/bepinex-validation/logs/observe.jsonl`; exit {_fmt(obs['exit_code'])}; "
                 f"{len(obs['events'])} events; patches applied {obs['patches_applied']}, failed "
                 f"{len(obs['patches_failed'])}; gamelog error lines {obs['gamelog_counts']['error_lines']}, "
                 f"exception lines {obs['gamelog_counts']['exception_lines']}.")
    lines.append("")
    lines.append(f"- `menu_ready`: `menuGUI.onMenu={_fmt(om.get('menuGUI.onMenu'))}`, "
                 f"`offlineSaveValid={_fmt(om.get('menuGUI.offlineSaveValid'))}`, "
                 f"`onlineHostSaveValid={_fmt(om.get('menuGUI.onlineHostSaveValid'))}`, "
                 f"`onlineClientSaveValid={_fmt(om.get('menuGUI.onlineClientSaveValid'))}`, "
                 f"`loaded={_fmt(osdb.get('loaded'))}`, `loadedUnlockData={_fmt(osdb.get('loadedUnlockData'))}`, "
                 f"`unlocksCount={_fmt(osdb.get('unlocksCount'))}`, `nuggets={_fmt(osdb.get('nuggets'))}`, "
                 f"`totalDeaths={_fmt(osdb.get('totalDeaths'))}`, `totalWins={_fmt(osdb.get('totalWins'))}`, "
                 f"`totalGamesPlayed={_fmt(osdb.get('totalGamesPlayed'))}`.")
    lines.append(f"- `final_snapshot`: scene {_fmt(of.get('scene'))}, "
                 f"`usingGalaxy={_fmt(of.get('usingGalaxy'))}`, `usingGog={_fmt(of.get('usingGog'))}`, "
                 f"`usingSteam={_fmt(of.get('sessionDataBig', {}).get('usingSteam'))}`, "
                 f"`usingSteamReal={_fmt(of.get('sessionDataBig', {}).get('usingSteamReal'))}`, "
                 f"`steamInitialized={_fmt(of.get('steamInitialized'))}`, "
                 f"`gameLogErrors={_fmt(of.get('gameLogErrors'))}`, "
                 f"`gameLogExceptions={_fmt(of.get('gameLogExceptions'))}`.")
    lines.append(f"- Steam manager awake: {_fmt(obs.get('steam_manager_awake'))}; load returns: "
                 f"`load_tech_settings` {_fmt(obs.get('load_tech_settings'))}, `load_settings` "
                 f"{_fmt(obs.get('load_settings'))}, `load_unlocks` {_fmt(obs.get('load_unlocks'))}.")
    lines.append("")
    lines.append("## 3. Save/load run")
    lines.append("")
    sv = r["save"]
    load2 = sv["savegame_load2"]
    lines.append(f"Log: `runtime/bepinex-validation/logs/save.jsonl`; exit {_fmt(sv['exit_code'])}; "
                 f"{len(sv['events'])} events; patches applied {sv['patches_applied']}, failed "
                 f"{len(sv['patches_failed'])}; gamelog error lines {sv['gamelog_counts']['error_lines']}, "
                 f"exception lines {sv['gamelog_counts']['exception_lines']}.")
    lines.append("")
    lines.append(f"- `savegame_load2_returned`: {_fmt(load2)}")
    lines.append(f"- `level_loaded`: `loadComplete={_fmt(sv['level_loaded'].get('loadComplete'))}`, "
                 f"`loadCompleteEarly={_fmt(sv['level_loaded'].get('loadCompleteEarly'))}`, "
                 f"`playerAgentName={_fmt(sv['level_loaded'].get('playerAgentName'))}`, "
                 f"`multiplayerMode={_fmt(sv['level_loaded'].get('multiplayerMode'))}`, "
                 f"`serverPlayer={_fmt(sv['level_loaded'].get('serverPlayer'))}`.")
    lines.append(f"- `save_actions_prepared`: {_fmt(sv['save_actions_prepared'])}")
    rt = sv["worlddata_roundtrip"]
    lines.append("")
    lines.append("### WorldData round-trip")
    lines.append("")
    lines.append("| Check | Value |")
    lines.append("|---|---|")
    for key in ("afterSave", "savedFile", "afterClear", "afterLoad", "keyRestored",
                "restoredWallX", "restoredWallY", "restoredWallDestroyed",
                "restoredWallTypes", "objectKeyRestored"):
        lines.append(f"| `{key}` | {_fmt(rt.get(key))} |")
    lines.append("")
    lines.append("### Written files, backups and SaveDump values")
    lines.append("")
    lines.append("| File state key | Exists | Bytes | SHA-256 |")
    lines.append("|---|---|---:|---|")
    for key in sorted(sv["save_files_state"]):
        v = sv["save_files_state"][key]
        if isinstance(v, dict):
            lines.append(f"| `{key}` | {_fmt(v.get('exists'))} | {_fmt(v.get('bytes'))} | {_fmt(v.get('sha256'))} |")
    lines.append("")
    lines.append(f"Backup listing: {_fmt(sv['save_files_state'].get('BackupDataListing'))}. "
                 f"CloudData listing: {_fmt(sv['save_files_state'].get('CloudDataListing'))}.")
    lines.append("")
    lines.append("| Dump | Root type | Values |")
    lines.append("|---|---|---|")
    for name in ("SavedGame", "GameSettings", "GameUnlocks", "TechSettings", "WorldData"):
        dd = d[name]
        lines.append(f"| `{name}.json` | {_fmt(dd['root_type'])} | {_fmt(dd['values'])} |")
    lines.append("")
    lines.append(f"Final snapshot: `loadComplete={_fmt(sv['final_snapshot'].get('loadComplete'))}`, "
                 f"`playerAgentName={_fmt(sv['final_snapshot'].get('playerAgentName'))}`, "
                 f"`gameLogErrors={_fmt(sv['final_snapshot'].get('gameLogErrors'))}`, "
                 f"`gameLogExceptions={_fmt(sv['final_snapshot'].get('gameLogExceptions'))}`. "
                 f"Worker/dump input bytes and SHA-256 are recorded in the report.")
    lines.append("")
    lines.append("## 4. LAN host/client run")
    lines.append("")
    lines.append("Both processes ran windowed with separate isolated XDG roots and the same plugin DLL. "
                 "The plugin accepts the default initial character in-process when the selection screen is "
                 "ready; `character_select_accepted` events are recorded below.")
    lines.append("")
    lines.append("### Host")
    lines.append("")
    lines.append(f"Log: `runtime/bepinex-validation/logs/host.jsonl`; exit {_fmt(host['exit_code'])}; "
                 f"{len(host['events'])} events; patches applied {host['patches_applied']}, failed "
                 f"{len(host['patches_failed'])}; gamelog error lines {host['gamelog_counts']['error_lines']}, "
                 f"exception lines {host['gamelog_counts']['exception_lines']}.")
    lines.append("")
    lines.append(f"- `character_select_accepted`: {_fmt(host['character_select_accepted'])}")
    lines.append(f"- `server_active`: {_fmt({k: host['server_active'].get(k) for k in ['networkServerActive', 'networkServerListen', 'networkServerConnections', 'networkServerLocalConnection', 'transportActive', 'multiplayerMode']})}")
    lines.append(f"- `server_connect`: {_fmt(host['server_connect'])}")
    lines.append(f"- `server_add_player`: {_fmt(host['server_add_player'])}")
    hsnap = host["host_success"]["snapshot"]
    lines.append(f"- `host_success`: counts {_fmt(host['host_success']['counts'])}; snapshot fields "
                 f"`loadComplete={_fmt(hsnap.get('loadComplete'))}`, `loadCompleteEarly={_fmt(hsnap.get('loadCompleteEarly'))}`, "
                 f"`playerAgentName={_fmt(hsnap.get('playerAgentName'))}`, `multiplayerMode={_fmt(hsnap.get('multiplayerMode'))}`, "
                 f"`serverPlayer={_fmt(hsnap.get('serverPlayer'))}`, `playerAgentListCount={_fmt(hsnap.get('playerAgentListCount'))}`, "
                 f"`agentListCount={_fmt(hsnap.get('agentListCount'))}`, `networkServerConnections={_fmt(hsnap.get('networkServerConnections'))}`, "
                 f"`transportActive={_fmt(hsnap.get('transportActive'))}`, `gameLogErrors={_fmt(hsnap.get('gameLogErrors'))}`, "
                 f"`gameLogExceptions={_fmt(hsnap.get('gameLogExceptions'))}`, networkManager {_fmt(hsnap.get('networkManager'))}.")
    lines.append(f"- `host_stop_returned`: `networkServerActive={_fmt(host['host_stop_returned'].get('networkServerActive'))}`, "
                 f"`networkServerConnections={_fmt(host['host_stop_returned'].get('networkServerConnections'))}`, "
                 f"`patchCounters={_fmt(host['host_stop_returned'].get('patchCounters'))}`; final snapshot "
                 f"`gameLogErrors={_fmt(host['final_snapshot'].get('gameLogErrors'))}`, "
                 f"`gameLogExceptions={_fmt(host['final_snapshot'].get('gameLogExceptions'))}`.")
    lines.append("")
    lines.append("### Client")
    lines.append("")
    lines.append(f"Log: `runtime/bepinex-validation/logs/client.jsonl`; exit {_fmt(client['exit_code'])}; "
                 f"{len(client['events'])} events; patches applied {client['patches_applied']}, failed "
                 f"{len(client['patches_failed'])}; gamelog error lines {client['gamelog_counts']['error_lines']}, "
                 f"exception lines {client['gamelog_counts']['exception_lines']}.")
    lines.append("")
    lines.append(f"- `character_select_accepted`: {_fmt(client['character_select_accepted'])}")
    lines.append(f"- `client_connected`: {_fmt({k: client['client_connected'].get(k) for k in ['networkClientActive', 'networkClientConnected', 'networkClientConnecting', 'networkClientConnectionType', 'transportActive']})}")
    lines.append(f"- `create_saved_game_client_returned`: {_fmt(client['create_saved_game_client_returned'])}")
    lines.append(f"- `savegame_save_returned`: {_fmt(client['savegame_save_returned'])}")
    cl = client["client_level_loaded"]
    lines.append(f"- `client_level_loaded`: `loadComplete={_fmt(cl.get('loadComplete'))}`, "
                 f"`loadCompleteEarly={_fmt(cl.get('loadCompleteEarly'))}`, `playerAgentName={_fmt(cl.get('playerAgentName'))}`, "
                 f"`multiplayerMode={_fmt(cl.get('multiplayerMode'))}`, `serverPlayer={_fmt(cl.get('serverPlayer'))}`, "
                 f"`playerAgentListCount={_fmt(cl.get('playerAgentListCount'))}`, `agentListCount={_fmt(cl.get('agentListCount'))}`, "
                 f"`networkClientActive={_fmt(cl.get('networkClientActive'))}`, `networkClientConnected={_fmt(cl.get('networkClientConnected'))}`, "
                 f"`transportActive={_fmt(cl.get('transportActive'))}`, `gameLogErrors={_fmt(cl.get('gameLogErrors'))}`, "
                 f"`gameLogExceptions={_fmt(cl.get('gameLogExceptions'))}`, networkManager {_fmt(cl.get('networkManager'))}.")
    lines.append(f"- `client_saw_disconnect`: `networkClientActive={_fmt(client['client_saw_disconnect'].get('networkClientActive'))}`, "
                 f"`networkClientConnected={_fmt(client['client_saw_disconnect'].get('networkClientConnected'))}`; final snapshot "
                 f"`gameLogErrors={_fmt(client['final_snapshot'].get('gameLogErrors'))}`, "
                 f"`gameLogExceptions={_fmt(client['final_snapshot'].get('gameLogExceptions'))}`.")
    lines.append("")
    lines.append("### Socket evidence")
    lines.append("")
    lines.append(f"Capture file: `{socks['capture_file']}`; samples {socks['samples']}, parsed socket lines "
                 f"{socks['socket_lines_total']}, processes {_fmt(socks['processes'])}.")
    lines.append("")
    lines.append(f"- Listener line: {_fmt(socks['listener_line'])}")
    lines.append(f"- Connection line: {_fmt(socks['connection_line'])}")
    lines.append(f"- Connection pairs: {_fmt(socks['connection_pairs'])}")
    lines.append(f"- Non-wildcard endpoints: {_fmt(socks['non_wildcard_endpoints'])}; non-loopback endpoints: "
                 f"{_fmt(socks['non_loopback_endpoints'])}; all captured non-wildcard endpoints loopback: "
                 f"{_fmt(socks['all_captured_non_wildcard_endpoints_loopback'])}; packet-capture files: "
                 f"{_fmt(socks['packet_capture_files'])}.")
    lines.append(f"- Derived network scope: {s['network_scope']}.")
    lines.append("")
    lines.append("### Runtime-written multiplayer files")
    lines.append("")
    lines.append("| Dump | Root type | Bytes | Input SHA-256 | Values |")
    lines.append("|---|---|---:|---|---|")
    for name in ("SavedGameHost", "SavedGameClient", "HostGameSettings", "ClientGameSettings"):
        dd = d[name]
        lines.append(f"| `{name}.json` | {_fmt(dd['root_type'])} | {dd.get('input_bytes')} | "
                     f"`{dd.get('input_sha256')}` | {_fmt(dd['values'])} |")
    lines.append("")
    lines.append("## 5. Observed noise, findings and limitations")
    lines.append("")
    lines.append("Per-role gamelog analysis from parsed log lines:")
    lines.append("")
    lines.append("| Run | Snapshot errors/exceptions | Final errors/exceptions | Gamelog error lines | Exception lines | Error categories | Exception categories |")
    lines.append("|---|---|---|---:|---:|---|---|")
    for role in ROLES:
        rr = role_run(report, role)
        ga = rr["gamelog_analysis"]
        snap_key = {"observe": "final_snapshot", "save": "final_snapshot",
                    "host": "host_success", "client": "client_level_loaded"}[role]
        snap = role_snapshot(report, role, snap_key)
        final = rr.get("final_snapshot", {})
        lines.append(f"| {role} | {_fmt(snap.get('gameLogErrors'))}/{_fmt(snap.get('gameLogExceptions'))} | "
                     f"{_fmt(final.get('gameLogErrors'))}/{_fmt(final.get('gameLogExceptions'))} | "
                     f"{ga['error_lines']} | {ga['exception_lines']} | {_fmt(ga['error_categories'])} | "
                     f"{_fmt(ga['exception_categories'])} |")
    lines.append("")
    lines.append("### Findings (computed from logs, dumps, sockets and hash checks)")
    lines.append("")
    lines.append("| ID | Finding |")
    lines.append("|---|---|")
    for f in report["findings"]:
        lines.append(f"| {f['id']} | {f['finding'].replace('|', '\\|')} |")
    lines.append("")
    lines.append("### Socket/network scope")
    lines.append("")
    lines.append(s["network_scope"] + ".")
    lines.append("")
    lines.append("## 6. Reproduction and artifacts")
    lines.append("")
    lines.append("Documented command sequence (run from `~/SoR-RE`):")
    lines.append("")
    lines.append("```bash")
    lines.append("bash runtime/bepinex-validation/build-plugin.sh")
    lines.append("bash runtime/bepinex-validation/run-observe-save.sh")
    lines.append("bash runtime/bepinex-validation/run-lan.sh")
    lines.append("python3 scripts/record_runtime_validation.py")
    lines.append("python3 scripts/verify.py")
    lines.append("```")
    lines.append("")
    lines.append("- `build-plugin.sh` compiles the plugin with `mcs` and installs it into the four game copies.")
    lines.append("- `run-observe-save.sh` resets the observe/save XDG roots, runs both `-batchmode -nographics` modes, dumps the five save-run files with SaveDump, and checks exits/patches/events.")
    lines.append("- `run-lan.sh` resets the host/client XDG roots, checks UDP 7777 is free, runs windowed host/client, captures filtered `ss` output, dumps four host/client files, and checks exits/patches/events/socket lines.")
    lines.append("- `record_runtime_validation.py` regenerates `reports/runtime-validation.json`, this document and `logs/runtime-validation.log` from the logs/dumps/XDG/hash checks.")
    lines.append("- `verify.py` cross-checks the report, fresh recomputation, raw logs/dumps/XDG files, this document, the summary log, hash manifests and artifact hashes.")
    lines.append("")
    lines.append("Artifacts:")
    lines.append("")
    lines.append("- `reports/runtime-validation.json` — structured report (safety, tooling, runs, dumps, findings R01–R09, artifact hashes).")
    lines.append("- `logs/runtime-validation.log` — one-page summary.")
    lines.append("- `runtime/bepinex-validation/logs/{observe,save,host,client}.{jsonl,gamelog,bepinex.log,stdout,exit}` and `lan-ss.txt`.")
    lines.append("- `data/runtime/` — SaveDump JSON/TXT outputs for the save run (`SavedGame`, `GameSettings`, `GameUnlocks`, `TechSettings`, `WorldData`) and the LAN run (`SavedGameHost`, `SavedGameClient`, `HostGameSettings`, `ClientGameSettings`).")
    lines.append("- `runtime/bepinex-validation/xdg-{observe,save,host,client}/...` — isolated runtime-written files and prefs.")
    lines.append("- `analysis/hashes-before-{game,saves}.sha256` and `analysis/hashes-after-{game,saves}.sha256` — before/after hashes for the original game install and sample/live saves.")
    lines.append("")
    return "\n".join(lines) + "\n"


def render_summary(report):
    s = report["safety"]
    t = report["tooling"]
    r = report["runs"]
    lan = r["lan"]
    lines = [
        "runtime validation summary",
        "generated_at_utc=" + report["generated_at_utc"],
        "bepinex=" + str(t["bepinex"]["version"]) + " sha256=" + str(t["bepinex"]["archive_sha256"]),
        "plugin_sha256=" + str(t["plugin"]["dll_sha256"]),
        "patches_by_run=" + json.dumps(t["plugin"]["patches_by_run"], sort_keys=True) +
        " patches_failed_by_run=" + json.dumps(t["plugin"]["patches_failed_by_run"], sort_keys=True),
        "safety original_game_install_modified=" + str(s["original_game_install_modified"]) +
        " live_save_dir_modified=" + str(s["live_save_dir_modified"]) +
        " sample_saves_modified=" + str(s["sample_saves_modified"]),
        "hash_checks game_unchanged=" + str(s["hash_checks"]["game_unchanged"]) +
        " game_files_checked=" + str(s["hash_checks"]["game_files_checked"]) +
        " sample_saves_unchanged=" + str(s["hash_checks"]["sample_saves_unchanged"]) +
        " sample_saves_files_checked=" + str(s["hash_checks"]["sample_saves_files_checked"]) +
        " live_saves_unchanged=" + str(s["hash_checks"]["live_saves_unchanged"]) +
        " live_save_files_checked=" + str(s["hash_checks"]["live_save_files_checked"]),
        "platform_blocks=" + json.dumps(s["platform_blocks"], sort_keys=True),
        "network_scope=" + s["network_scope"],
    ]
    for role in ("observe", "save"):
        rr = r[role]
        lines.append(
            f"{role}: exit={rr['exit_code']} events={len(rr['events'])} "
            f"gameLogErrors={rr['final_snapshot'].get('gameLogErrors')} "
            f"gameLogExceptions={rr['final_snapshot'].get('gameLogExceptions')}"
        )
    for role in ("host", "client"):
        rr = lan[role]
        lines.append(
            f"lan_{role}: exit={rr['exit_code']} events={len(rr['events'])} "
            f"gameLogErrors={rr['final_snapshot'].get('gameLogErrors')} "
            f"gameLogExceptions={rr['final_snapshot'].get('gameLogExceptions')}"
        )
    lines.append("lan_listener=" + str(lan["sockets"].get("listener_line")))
    lines.append("lan_connection=" + str(lan["sockets"].get("connection_line")))
    lines.append("lan_connection_pairs=" + json.dumps(lan["sockets"].get("connection_pairs"), sort_keys=True))
    for fnd in report["findings"]:
        lines.append(fnd["id"] + ": " + fnd["finding"])
    return "\n".join(lines) + "\n"


def main():
    report = collect_report()
    out_json = os.path.join(ROOT, "reports", "runtime-validation.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    with open(os.path.join(ROOT, "analysis", "09-runtime-validation.md"), "w", encoding="utf-8") as f:
        f.write(render_markdown(report))
    with open(os.path.join(ROOT, "logs", "runtime-validation.log"), "w", encoding="utf-8") as f:
        f.write(render_summary(report))
    print("wrote", rel(out_json), "analysis/09-runtime-validation.md and logs/runtime-validation.log")
    print("plugin sha256", report["tooling"]["plugin"]["dll_sha256"])
    print("patches", report["tooling"]["plugin"]["patches_by_run"], "failed", report["tooling"]["plugin"]["patches_failed_by_run"])
    print("safety original_game_install_modified", report["safety"]["original_game_install_modified"],
          "live_save_dir_modified", report["safety"]["live_save_dir_modified"])
    print("network_scope", report["safety"]["network_scope"])


if __name__ == "__main__":
    main()
