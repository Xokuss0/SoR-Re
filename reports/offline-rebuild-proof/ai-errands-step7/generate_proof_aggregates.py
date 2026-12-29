#!/usr/bin/env python3
"""Genere les agregats et tableaux de preuve depuis les JSON de session.

Sources : proof/*.json (sessions errands), captures PNG et manifeste proof/.
Derive (sans texte manuel) :
  - resumes de sessions : checks, compteurs, episodes, jobs/cibles/agents, ecarts,
    skips, captures et md5 ;
  - branches : scope, command, coverage, coverageNote, vendingMachine.observed et
    sessions ;
  - suivi : errandsOnFollow.scope, errandsOffOnReturn.command ;
  - totaux : courses, retours home, timeouts/cuts/aborts, checks, captures, fichiers ;
  - md5 : cartes screenshotsMd5 par session, groupes md5, manifeste (sha256+md5+taille).

Modes :
  (defaut) ou --check  verifie sans ecrire que les valeurs derivees reproduisent
                       reports/offline-rebuild-proof.json (cle aiErrandsStep7) et
                       les documents generes (README.md, OPTIM_LOG.md Etape 17,
                       proof/sessions.log) ; code retour 1 si ecart
  --write              met a jour les champs derives du JSON puis regenere les
                       3 documents via generate_docs.py
  --tables             affiche les tableaux Markdown derives (sessions, couverture,
                       md5, totaux)
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

GEN_SCRIPT_REL = "reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py"
JSON_REL = "reports/offline-rebuild-proof.json"
EVIDENCE_REL = "reports/offline-rebuild-proof/ai-errands-step7"
PROOF_REL = EVIDENCE_REL + "/proof"
JSON_KEY = "aiErrandsStep7"

ON_BASE = "errands-on"
OFF_BASE = "errands-off"
FOLLOW_BASE = "errands-on-follow"
OFFRET_BASE = "errands-off-on-return"
BRANCH_PREFIX = "errands-on-branches-"

BRANCH_KEY_ORDER = [
    "UseToilet_Toilet", "UseATM_ATMMachine", "UseATM_PawnShopMachine",
    "UseATM_AmmoDispenser", "UseATM_CloneMachine", "UseATM_SlotMachine",
    "UseATM_CapsuleMachine", "UseATM_LoadoutMachine", "UseATM_AugmentationBooth",
    "GetDrink_Bartender", "GetSupplies_Shopkeeper", "GetDrugs_DrugDealer",
]
COV_ORDER = [
    "UseToilet", "GetDrink", "GetSupplies", "GetDrugs", "UseATM_ATMMachine",
    "UseATM_PawnShopMachine", "UseATM_AmmoDispenser", "UseATM_CloneMachine",
    "UseATM_SlotMachine", "UseATM_CapsuleMachine", "UseATM_LoadoutMachine",
    "UseATM_AugmentationBooth",
]
ATM_ORDER = [
    "ATMMachine", "PawnShopMachine", "AmmoDispenser", "CloneMachine",
    "SlotMachine", "CapsuleMachine", "LoadoutMachine", "AugmentationBooth",
]
EP_KEYS = ("agent", "job", "target", "startT", "startD", "useT", "useD", "doneT",
           "idleT", "idleDHome", "homeT", "homeDHome", "homePathing",
           "returnTimedOut", "returnCutT", "returnCutReason", "moved")
HOME_KEYS = ("agent", "job", "doneT", "idleT", "homeT", "homeDHome", "homePathing",
             "returnTimedOut", "returnCutT", "returnCutReason")
COUNTS_MAP = {
    "start": "starts", "use": "uses", "done": "done", "abort": "aborts",
    "idle": "idle", "home": "home", "return_timeout": "returnTimeouts",
    "return_cut": "returnCuts", "skip": "skips", "move": "moves",
}
DEFAULT_MAX_SHOTS = 12
DEFAULT_KINDS = ["start", "use", "done", "idle"]
MONTHS_FR = {
    "01": "janv.", "02": "fev.", "03": "mars", "04": "avr.", "05": "mai",
    "06": "juin", "07": "juil.", "08": "aout", "09": "sept.", "10": "oct.",
    "11": "nov.", "12": "dec.",
}


# ---------------------------------------------------------------- helpers

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def md5_bytes(data):
    return hashlib.md5(data).hexdigest()


def f2(value):
    return f"{float(value):.2f}".replace(".", ",")


def f3(value):
    return f"{float(value):.3f}".replace(".", ",")


def short(value, n=8):
    value = value or ""
    return value[:n] + "..." if len(value) > n else value


def project_episodes(episodes, keys):
    return [{k: ep.get(k) for k in keys} for ep in episodes]


def read_rc(out_path):
    path = Path(out_path)
    if not path.exists():
        return None
    rc = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.fullmatch(r"rc=(-?\d+)", line.strip())
        if m:
            rc = int(m.group(1))
    return rc


def parse_skip_event(ev):
    raw_reason = ev.get("reason", "") or ""
    m = re.match(r"\s*(\S+)\s+bestJob=(\S+)\s+bestDist=([0-9.eE+-]+)", raw_reason)
    if m:
        reason, best_job, best_dist = m.groups()
        best_dist = float(best_dist)
    else:
        reason = raw_reason
        best_job = ev.get("bestJob", "")
        best_dist = float(ev.get("bestDist", 0.0) or 0.0)
    return {
        "t": ev.get("t"),
        "agent": ev.get("agent"),
        "reason": reason,
        "bestJob": best_job,
        "bestDist": best_dist,
    }


def format_skip(parsed):
    return (f"skip t={f3(parsed['t'])}, agent={parsed['agent']} "
            f"reason={parsed['reason']} bestJob={parsed['bestJob']} "
            f"bestDist={f2(parsed['bestDist'])}")


def derive_counts(events):
    counts = {v: 0 for v in COUNTS_MAP.values()}
    for ev in events:
        key = COUNTS_MAP.get(ev.get("kind"))
        if key:
            counts[key] += 1
    counts["lastCount"] = max(counts["done"] - 1, 0)
    return counts


def derive_gaps(episodes):
    starts = [ep["startT"] for ep in episodes]
    global_gaps = [round(starts[i] - starts[i - 1], 3) for i in range(1, len(starts))]
    per_agent = {}
    for ep in episodes:
        per_agent.setdefault(ep["agent"], []).append(ep["startT"])
    agent_gaps = {}
    for agent, times in per_agent.items():
        gaps = [round(times[i] - times[i - 1], 3) for i in range(1, len(times))]
        if gaps:
            agent_gaps[agent] = gaps
    return global_gaps, agent_gaps


def branch_key(ep):
    job, target = ep.get("job"), ep.get("target") or ""
    obj = target.split("#", 1)[0]
    if job == "UseToilet":
        return "UseToilet_Toilet"
    if job == "UseATM":
        return f"UseATM_{obj}"
    if job == "GetDrink":
        return "GetDrink_Bartender"
    if job == "GetSupplies":
        return "GetSupplies_Shopkeeper"
    if job == "GetDrugs":
        return "GetDrugs_DrugDealer"
    return f"{job}_{obj}"


def coverage_key(ep):
    key = branch_key(ep)
    if key == "UseToilet_Toilet":
        return "UseToilet"
    if key == "GetDrink_Bartender":
        return "GetDrink"
    if key == "GetSupplies_Shopkeeper":
        return "GetSupplies"
    if key == "GetDrugs_DrugDealer":
        return "GetDrugs"
    return key


def md5_brief(groups):
    total = sum(len(names) for _, names in groups)
    if not groups:
        return "0 fichier"
    singles = sum(len(names) for _, names in groups if len(names) == 1)
    repeated = sorted([(m, n) for m, n in groups if len(n) > 1],
                      key=lambda kv: (-len(kv[1]), kv[0]))
    parts = []
    if singles:
        parts.append(f"{singles} unique{'s' if singles > 1 else ''}")
    for md5, names in repeated:
        parts.append(f"{md5[:8]} \u00d7{len(names)}")
    return f"{total} fichier{'s' if total > 1 else ''}, {len(groups)} md5 : " + ", ".join(parts)


def capture_desc(md5map):
    groups = list(md5map.items())
    total = sum(len(names) for _, names in groups)

    def short_names(names):
        return ", ".join(n.split("-")[-2] for n in sorted(names))

    repeated = sorted([(m, n) for m, n in groups if len(n) > 1],
                      key=lambda kv: (-len(kv[1]), kv[0]))
    singles = [n for _, names in groups if len(names) == 1 for n in names]
    parts = []
    if singles:
        parts.append(f"{len(singles)} unique{'s' if len(singles) > 1 else ''} "
                     f"({short_names(singles)})")
    for md5, names in repeated:
        parts.append(f"{md5[:8]}... x{len(names)} ({short_names(names)})")
    return f"{total} captures, {len(groups)} md5 distincts : " + ", ".join(parts)


def branch_short(base):
    return base[len(BRANCH_PREFIX):] if base.startswith(BRANCH_PREFIX) else base


def format_date_fr(iso_date):
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso_date or "")
    if not m:
        return iso_date or ""
    year, month, day = m.groups()
    return f"{int(day)} {MONTHS_FR.get(month, month)} {year}"


def join_fr(items):
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return ", ".join(items[:-1]) + " et " + items[-1]


# ---------------------------------------------------------------- chargement session

def derive_session_md5(proof_dir, base, shots):
    shot_names = [Path(sh.get("path", "")).name for sh in shots]
    disk = sorted(p.name for p in proof_dir.glob(f"{base}-[0-9][0-9]-*.png"))
    errors = []
    if shot_names != disk:
        errors.append(f"{base}: captures des shots JSON ({len(shot_names)}) != PNG du disque ({len(disk)})")
    md5map = {}
    for name in disk:
        data = (proof_dir / name).read_bytes()
        md5map.setdefault(md5_bytes(data), []).append(name)
    groups = [(md5, sorted(names)) for md5, names in md5map.items()]
    map_sorted = {md5: sorted(names) for md5, names in md5map.items()}
    return {
        "shot_names": shot_names,
        "names": disk,
        "map": map_sorted,
        "groups": groups,
        "brief": md5_brief(groups),
    }, errors


def load_session(proof_dir, base):
    errors = []
    json_path = proof_dir / f"{base}.json"
    out_path = proof_dir / f"{base}.out"
    log_path = proof_dir / f"{base}.game.log"
    if not json_path.exists():
        return None, [f"{base}: JSON de session absent ({json_path.name})"]
    raw = read_json(json_path)
    rc = read_rc(out_path)
    if rc is None:
        errors.append(f"{base}: ligne rc= absente de {out_path.name}")
    if not log_path.exists():
        errors.append(f"{base}: log absent ({log_path.name})")
    else:
        log_sha = sha256_bytes(log_path.read_bytes())
        if raw.get("log_sha256") and raw.get("log_sha256") != log_sha:
            errors.append(f"{base}: log_sha256 du JSON de session != sha256 du log")
    events = raw.get("events", []) or []
    counts = derive_counts(events)
    if isinstance(raw.get("counts"), dict) and raw["counts"] != counts:
        errors.append(f"{base}: counts du JSON de session != compteurs des evenements")
    episodes_full = raw.get("episodes", []) or []
    episodes = project_episodes(episodes_full, EP_KEYS)
    global_gaps, agent_gaps = derive_gaps(episodes)
    skip_parsed = [parse_skip_event(ev) for ev in events if ev.get("kind") == "skip"]
    checks = raw.get("checks") if isinstance(raw.get("checks"), dict) else {}
    passed = sum(1 for v in checks.values() if v is True)
    failed = [k for k, v in checks.items() if v is not True]
    use_checks = raw.get("useChecks")
    if isinstance(use_checks, list) and use_checks:
        use_ok = all(x.get("useNear") and x.get("movedEnough") and x.get("timingOk")
                     for x in use_checks)
    elif episodes:
        use_ok = all(
            ep.get("useT") is not None
            and (ep.get("useD") if ep.get("useD") is not None else 0.0) <= 1.45
            and (ep.get("moved") if ep.get("moved") is not None else 0.0) >= 0.20
            and (ep.get("doneT") or 0) > (ep.get("useT") or 0) + 1.5
            for ep in episodes
        )
    else:
        use_ok = bool(use_checks == [])
    shots = raw.get("shots", []) or []
    md5_info, md5_errors = derive_session_md5(proof_dir, base, shots)
    errors.extend(md5_errors)
    return {
        "base": base,
        "raw": raw,
        "rc": rc,
        "checks": checks,
        "checksPassed": passed,
        "checksTotal": len(checks),
        "failedChecks": failed,
        "events": events,
        "counts": counts,
        "episodes_full": episodes_full,
        "episodes": episodes,
        "jobs": sorted({ep["job"] for ep in episodes if ep.get("job")}),
        "targets": sorted({ep["target"] for ep in episodes if ep.get("target")}),
        "agents": sorted({ep["agent"] for ep in episodes if ep.get("agent")}),
        "globalGaps": global_gaps,
        "agentGaps": agent_gaps,
        "skips_parsed": skip_parsed,
        "skips": [format_skip(x) for x in skip_parsed],
        "useChecksAllOk": use_ok,
        "shots": shots,
        "md5": md5_info,
    }, errors


# ---------------------------------------------------------------- derivation

def derive_branch_summary(base, s):
    raw = s["raw"]
    seed = raw.get("seed")
    return {
        "rc": s["rc"],
        "checksPassed": s["checksPassed"],
        "checksTotal": s["checksTotal"],
        "failedChecks": s["failedChecks"],
        "counts": s["counts"],
        "completedEpisodes": s["counts"]["done"],
        "jobs": s["jobs"],
        "targets": s["targets"],
        "agents": s["agents"],
        "globalGaps": s["globalGaps"],
        "agentGaps": s["agentGaps"],
        "abortReasons": raw.get("abortReasons", []),
        "returnCuts": raw.get("returnCuts", []),
        "overlaps": raw.get("overlaps", []),
        "strayEvents": raw.get("strayEvents", 0),
        "useChecksAllOk": s["useChecksAllOk"],
        "episodes": s["episodes"],
        "skips": s["skips"],
        "logOrig": raw.get("log"),
        "logSha256": raw.get("log_sha256"),
        "proofName": base,
        "session": raw.get("session"),
        "mode": raw.get("mode"),
        "level": raw.get("level"),
        "seed": seed,
        "seedStored": seed - 1 if seed is not None else None,
        "savePatchOffset": raw.get("savePatchOffset"),
        "saveSeedOffset": raw.get("saveSeedOffset"),
        "waitSeconds": raw.get("waitSeconds"),
        "levelLine": raw.get("level_line"),
        "themeLine": raw.get("theme_line"),
        "prefsLine": raw.get("boot_prefs_line"),
        "playerDead": raw.get("player_dead"),
        "ssvsaveIntact": raw.get("ssvsave_intact"),
        "ssvsaveNoSorAi": raw.get("ssvsave_no_sor_ai"),
        "exceptionCount": raw.get("exception_count"),
        "branchesTrue": [k for k in BRANCH_KEY_ORDER if (raw.get("branches") or {}).get(k)],
        "branchesAll": raw.get("branches"),
        "screenshots": len(s["shots"]),
        "screenshotsMd5": s["md5"]["map"],
    }


def branch_pairs(episodes):
    seen = []
    for ep in episodes:
        tgt = ep.get("target") or ""
        if ep.get("job") != "GetSupplies":
            tgt = tgt.split("#", 1)[0]
        label = f"{ep.get('job')} {tgt}"
        if label not in seen:
            seen.append(label)
    return ", ".join(seen)


def shopkeeper_items(episodes):
    items = []
    seen = set()
    for ep in episodes:
        job = ep.get("job") or ""
        target = ep.get("target") or ""
        base = target.split("#", 1)[0]
        if job == "UseToilet":
            item = "Toilet"
        elif job == "UseATM":
            item = f"{base} (UseATM)"
        elif job in ("GetDrink", "GetSupplies", "GetDrugs"):
            item = f"{job} ({base})"
        else:
            item = f"{job} {base}".strip()
        if item not in seen:
            seen.add(item)
            items.append(item)
    return items


def derive_scope(step, branch_models):
    b = step.get("errandsOnBranches") or {}
    levels = {s["raw"].get("level") for s in branch_models if s["raw"].get("level") is not None}
    level = next(iter(levels)) if len(levels) == 1 else b.get("level")
    themes = set()
    for s in branch_models:
        m = re.search(r"Set Level Theme: (\d+)", s["raw"].get("theme_line") or "")
        if m:
            themes.add(int(m.group(1)))
    theme = next(iter(themes)) if len(themes) == 1 else b.get("levelTheme")
    theme_name = b.get("levelThemeName", "Downtown")
    patches = (step.get("builds") or {}).get("patchesAtBuild", 132)
    date_txt = format_date_fr(step.get("date", ""))
    parts = []
    for s in branch_models:
        raw = s["raw"]
        parts.append(f"{branch_short(s['base'])} (graine {raw.get('seed')}, "
                     f"{int(raw.get('waitSeconds', 0))} s) : {branch_pairs(s['episodes'])}")
    shop_entries = []
    for s in branch_models:
        for ep in s["episodes"]:
            if ep.get("job") == "GetSupplies":
                shop_entries.append((branch_short(s["base"]), ep.get("target")))
                break
    if len(shop_entries) == 1:
        short_name, target = shop_entries[0]
        shop_clause = (f"La branche GetSupplies_Shopkeeper est exercee dans la session "
                       f"{short_name} (GetSupplies -> {target})")
    elif shop_entries:
        shop_clause = ("La branche GetSupplies_Shopkeeper est exercee dans les sessions " +
                       " ; ".join(f"{name} (GetSupplies -> {target})"
                                  for name, target in shop_entries))
    else:
        shop_clause = "La branche GetSupplies_Shopkeeper n est observee dans aucune session"
    shopkeeper = next((s for s in branch_models
                       if branch_short(s["base"]) == "shopkeeper"), None)
    items = shopkeeper_items(shopkeeper["episodes"]) if shopkeeper else []
    scope = (f"branches rares et distributeurs : {len(branch_models)} sessions ON niveau "
             f"{level} theme {theme} {theme_name}, build final {patches} patches ; "
             f"contenu de la passe du {date_txt} (courses terminees) : " +
             " | ".join(parts) + f". {shop_clause}")
    if items:
        scope += f" ; la session shopkeeper couvre {join_fr(items)}."
    else:
        scope += "."
    scope += " Les essais ecartes des passes precedentes sont conserves dans failedAttempts."
    return scope


def derive_command(step, branch_models):
    b = step.get("errandsOnBranches") or {}
    harness = (step.get("harness") or {}).get("errands", EVIDENCE_REL + "/errands_harness.py")
    levels = {s["raw"].get("level") for s in branch_models if s["raw"].get("level") is not None}
    level = next(iter(levels)) if len(levels) == 1 else b.get("level")
    base = (f"SOR_ERRANDS_PROOF=<dir> python3 {harness} --session run --mode on "
            f"--level {level} --seed S --wait W --name NAME")
    groups = []
    index = {}
    for s in branch_models:
        raw = s["raw"]
        wait = int(raw.get("waitSeconds", 0))
        max_shots = int(raw.get("maxShots", DEFAULT_MAX_SHOTS) or DEFAULT_MAX_SHOTS)
        extra = max_shots if max_shots != DEFAULT_MAX_SHOTS else None
        key = (wait, extra)
        if key not in index:
            index[key] = len(groups)
            groups.append([wait, extra, []])
        groups[index[key]][2].append(branch_short(s["base"]))
    parts = []
    for idx, (wait, extra, names) in enumerate(groups):
        prefix = "W=" if idx == 0 else ""
        txt = f"{prefix}{wait} pour {'/'.join(names)}"
        if extra is not None:
            txt += f" avec --max-shots {extra}"
        parts.append(txt)
    last = branch_models[-1]
    raw = last["raw"]
    ex = f"--seed {raw.get('seed')} --wait {int(raw.get('waitSeconds', 0))}"
    max_shots = int(raw.get("maxShots", DEFAULT_MAX_SHOTS) or DEFAULT_MAX_SHOTS)
    if max_shots != DEFAULT_MAX_SHOTS:
        ex += f" --max-shots {max_shots}"
    ex += f" --name {last['base']}"
    return (f"{base} (gabarit ; " + ", ".join(parts) +
            f" ; exemple {branch_short(last['base'])} : {ex})")


def derive_follow_scope(s):
    raw = s["raw"]
    cam_agent = raw.get("camAgent") or ""
    courses = " ; ".join(f"{ep['agent']} {ep['job']} -> {ep['target']}"
                         for ep in s["episodes"])
    return f"preuve visuelle : la camera suit le premier civil ({cam_agent}) ; courses : {courses}"


def derive_offret_command(step, offret):
    raw = offret["raw"]
    harness = (step.get("harness") or {}).get("errands", EVIDENCE_REL + "/errands_harness.py")
    parts = [
        f"SOR_ERRANDS_PROOF=<dir> python3 {harness}",
        "--session run",
        f"--mode {raw.get('mode')}",
        f"--level {raw.get('level')}",
        f"--seed {raw.get('seed')}",
        f"--wait {int(raw.get('waitSeconds', 0))}",
        f"--name {raw.get('session')}",
    ]
    if raw.get("build") and raw.get("build") != "final":
        parts += ["--build", str(raw.get("build"))]
    if raw.get("camAgent"):
        parts += ["--cam-agent", str(raw.get("camAgent"))]
    if raw.get("camHome"):
        parts += ["--cam-home", str(raw.get("camHome"))]
    max_shots = int(raw.get("maxShots", DEFAULT_MAX_SHOTS) or DEFAULT_MAX_SHOTS)
    if max_shots != DEFAULT_MAX_SHOTS:
        parts += ["--max-shots", str(max_shots)]
    kinds = list(raw.get("kinds") or DEFAULT_KINDS)
    if kinds != DEFAULT_KINDS:
        parts += ["--kinds", ",".join(kinds)]
    if raw.get("cutOnReturn"):
        parts.append("--cut-on-return")
    return " ".join(parts)


def derive_on_summary(s):
    raw = s["raw"]
    parsed = s["skips_parsed"]
    derived = {
        "rc": s["rc"],
        "checksPassed": s["checksPassed"],
        "checksTotal": s["checksTotal"],
        "failedChecks": s["failedChecks"],
        "counts": s["counts"],
        "completedEpisodes": s["counts"]["done"],
        "jobs": s["jobs"],
        "targets": s["targets"],
        "agents": s["agents"],
        "globalGaps": s["globalGaps"],
        "agentGaps": s["agentGaps"],
        "abortReasons": raw.get("abortReasons", []),
        "returnCuts": raw.get("returnCuts", []),
        "overlaps": raw.get("overlaps", []),
        "strayEvents": raw.get("strayEvents", 0),
        "useChecksAllOk": s["useChecksAllOk"],
        "episodes": s["episodes"],
        "skips": s["skips"],
        "logOrig": raw.get("log"),
        "logSha256": raw.get("log_sha256"),
        "prefs": raw.get("boot_prefs_line"),
        "homeReturns": project_episodes(s["episodes"], HOME_KEYS),
        "playerAlive": not raw.get("player_dead"),
        "ssvsaveIntact": raw.get("ssvsave_intact"),
        "ssvsaveNoSorAi": raw.get("ssvsave_no_sor_ai"),
        "exceptions": raw.get("exception_count"),
        "screenshots": len(s["shots"]),
        "screenshotsIdentical": len(s["md5"]["map"]) == 1,
        "screenshotsMd5": s["md5"]["map"],
        "proofName": s["base"],
        "level": raw.get("level"),
        "waitSeconds": raw.get("waitSeconds"),
        "build": raw.get("build"),
    }
    if parsed:
        derived["skip"] = parsed[0]
    return derived


def derive_follow_summary(s):
    raw = s["raw"]
    derived = {
        "rc": s["rc"],
        "checksPassed": s["checksPassed"],
        "checksTotal": s["checksTotal"],
        "failedChecks": s["failedChecks"],
        "counts": s["counts"],
        "completedEpisodes": s["counts"]["done"],
        "jobs": s["jobs"],
        "targets": s["targets"],
        "agents": s["agents"],
        "globalGaps": s["globalGaps"],
        "agentGaps": s["agentGaps"],
        "abortReasons": raw.get("abortReasons", []),
        "returnCuts": raw.get("returnCuts", []),
        "overlaps": raw.get("overlaps", []),
        "strayEvents": raw.get("strayEvents", 0),
        "useChecksAllOk": s["useChecksAllOk"],
        "episodes": s["episodes"],
        "skips": s["skips"],
        "skip": s["skips"],
        "logOrig": raw.get("log"),
        "logSha256": raw.get("log_sha256"),
        "scope": derive_follow_scope(s),
        "level": raw.get("level"),
        "seed": raw.get("seed"),
        "theme": raw.get("theme"),
        "levelLine": raw.get("level_line"),
        "themeLine": raw.get("theme_line"),
        "prefsLine": raw.get("boot_prefs_line"),
        "playerDead": raw.get("player_dead"),
        "ssvsaveIntact": raw.get("ssvsave_intact"),
        "ssvsaveNoSorAi": raw.get("ssvsave_no_sor_ai"),
        "exceptionCount": raw.get("exception_count"),
        "branchesTrue": [k for k in BRANCH_KEY_ORDER if (raw.get("branches") or {}).get(k)],
        "screenshotsCount": len(s["shots"]),
        "screenshotsMd5": s["md5"]["map"],
    }
    return derived


def derive_offret_summary(step, proof_dir, s):
    raw = s["raw"]
    shots = []
    for sh in s["shots"]:
        name = Path(sh.get("path", "")).name
        data = (proof_dir / name).read_bytes()
        shots.append({
            "file": name,
            "kind": sh.get("kind"),
            "bytes": len(data),
            "sha256": sha256_bytes(data),
            "md5": md5_bytes(data),
        })
    derived = {
        "rc": s["rc"],
        "checksPassed": s["checksPassed"],
        "checksTotal": s["checksTotal"],
        "failedChecks": s["failedChecks"],
        "completedEpisodes": s["counts"]["done"],
        "command": derive_offret_command(step, s),
        "episode": s["episodes_full"][0] if s["episodes_full"] else None,
        "playerAlive": not raw.get("player_dead"),
        "ssvsaveIntact": raw.get("ssvsave_intact"),
        "ssvsaveNoSorAi": raw.get("ssvsave_no_sor_ai"),
        "exceptions": raw.get("exception_count"),
        "errandLinesTotal": len(s["events"]),
        "outHasRcLine": s["rc"] is not None,
        "screenshots": shots,
        "logOrig": raw.get("log"),
        "logSha256": raw.get("log_sha256"),
    }
    return derived


def derive_off_summary(s):
    raw = s["raw"]
    return {
        "rc": s["rc"],
        "checksPassed": s["checksPassed"],
        "checksTotal": s["checksTotal"],
        "errandLines": len(s["events"]),
        "courses": s["counts"]["done"],
        "ssvsaveIntact": raw.get("ssvsave_intact"),
        "ssvsaveNoSorAi": raw.get("ssvsave_no_sor_ai"),
        "playerAlive": not raw.get("player_dead"),
        "exceptions": raw.get("exception_count"),
        "logSha256": raw.get("log_sha256"),
        "completedEpisodes": s["counts"]["done"],
    }


def derive_coverage_notes(step, sessions, branch_order):
    on_eps = sessions[ON_BASE]["episodes"]
    branch_eps = [ep for base in branch_order for ep in sessions[base]["episodes"]]
    cov_branch = dict(sorted(Counter(coverage_key(ep) for ep in on_eps + branch_eps).items()))
    follow_eps = sessions[FOLLOW_BASE]["episodes"]
    follow_cov = dict(sorted(Counter(coverage_key(ep) for ep in follow_eps).items()))
    offret_eps = sessions[OFFRET_BASE]["episodes"]
    off_cov = dict(sorted(Counter(coverage_key(ep) for ep in offret_eps).items()))
    branch_total = sum(cov_branch.values())
    follow_done = len(follow_eps)
    with_home = sum(1 for base in [ON_BASE] + branch_order + [FOLLOW_BASE]
                    for ep in sessions[base]["episodes"] if ep.get("homeT") is not None)
    total_courses = branch_total + follow_done + len(offret_eps)
    all_eps = on_eps + branch_eps
    jobs_done = sorted({ep["job"] for ep in all_eps + follow_eps if ep.get("job")})
    shop_eps = [ep for base in branch_order for ep in sessions[base]["episodes"]
                if ep.get("job") == "GetSupplies"]
    shop_ep = shop_eps[0] if shop_eps else {"agent": "?", "target": "?"}
    atm_counts = Counter()
    for base in [ON_BASE] + branch_order + [FOLLOW_BASE, OFFRET_BASE]:
        for ep in sessions[base]["episodes"]:
            if ep.get("job") == "UseATM":
                atm_counts[(ep.get("target") or "").split("#", 1)[0]] += 1
    atm_targets = sorted(atm_counts)
    atm_total = sum(atm_counts.values())
    atm_missing = [x for x in ATM_ORDER if x not in atm_counts]
    atm_detail = ", ".join(f"{x} x{atm_counts[x]}" for x in ATM_ORDER if x in atm_counts)
    if atm_missing:
        atm_sentence = (f"{len(atm_targets)}/8 distributeurs/cibles UseATM de la liste blanche sont "
                        f"observes en jeu dans les sessions ON ({atm_detail}) ; cibles de la liste "
                        f"blanche non observees dans les courses terminees : {', '.join(atm_missing)}")
    else:
        atm_sentence = ("les 8 distributeurs/cibles UseATM de la liste blanche sont observes en jeu "
                        f"dans les sessions ON ({atm_detail}) ; total {atm_total} courses UseATM terminees")
    follow_cov_txt = ", ".join(f"{k} x{follow_cov[k]}" for k in COV_ORDER if k in follow_cov)
    coverage_note = (
        "Couverture des courses en jeu (courses terminees) : " +
        ", ".join(f"{k} {cov_branch[k]}" for k in COV_ORDER if k in cov_branch) +
        f" = {branch_total} courses ; plus errands-on-follow (profil cam) : {follow_cov_txt} = "
        f"{follow_done} courses ; total {branch_total + follow_done} courses (dont {with_home} "
        f"avec trace home) ; plus errands-off-on-return (preuve !on) = {total_courses} courses "
        f"terminees, dont {with_home} avec trace home. "
        f"Les metiers exerces en jeu cette passe sont : {', '.join(jobs_done)} ; la branche "
        f"GetSupplies_Shopkeeper est exercee en jeu ({shop_ep['agent']} -> {shop_ep['target']}) ; "
        f"{atm_sentence} ; helpers d atteinte exerces : ai_errands_reach_object (UseToilet, UseATM) "
        "et ai_errands_reach_vendor (GetDrink, GetSupplies, GetDrugs) ; ai_errands_finish exerce."
    )
    observed = (
        "cette passe (sessions ON : errands-on, branches, errands-on-follow, preuve !on) : "
        f"{atm_detail} ; soit {atm_total} courses UseATM terminees ; " +
        (f"{len(atm_targets)}/8 cibles de la liste blanche observees" if atm_missing else
         "les 8 cibles de la liste blanche sont observees") +
        " ; detail par branche : " +
        ", ".join(f"{k} {cov_branch[k]}" for k in COV_ORDER
                  if k in cov_branch and k.startswith("UseATM"))
    )
    return {
        "coverage": cov_branch,
        "coverageNote": coverage_note,
        "observed": observed,
        "cov_branch": cov_branch,
        "cov_follow": follow_cov,
        "cov_off": off_cov,
        "with_home": with_home,
        "branch_total": branch_total,
        "follow_done": follow_done,
        "total_courses": total_courses,
        "follow_cov_txt": follow_cov_txt,
        "jobs_done": jobs_done,
        "shop_agent": shop_ep.get("agent"),
        "shop_target": shop_ep.get("target"),
        "atm_sentence": atm_sentence,
        "offret_count": len(offret_eps),
    }


def derive_docs_checks(proof_info, totals):
    return [
        {"prefix": "manifeste proof/ :",
         "text": (f"manifeste proof/ : presence, SHA256, MD5 et taille des {proof_info['hashedFiles']} "
                  f"fichiers haches ({proof_info['totalFiles']} fichiers avec sessions.log) ; "
                  "sessions.log genere compare par regeneration")},
        {"prefix": "probes et regression :",
         "text": (f"probes et regression : valeurs, hashes de logs, checks ; agregats {totals['courses']} "
                  f"courses, {totals['withHome']} avec trace home, {totals['returnTimeouts']} return_timeout, "
                  f"{totals['returnCuts']} return_cut, {totals['aborts']} abort")},
    ]


def derive_limits(step, sessions, branch_order, cov, totals):
    all_bases = [ON_BASE, OFF_BASE] + branch_order + [FOLLOW_BASE, OFFRET_BASE]
    date_txt = format_date_fr(step.get("date", ""))
    builds = step.get("builds") or {}
    build_count = sum(1 for key in ("final", "measurement", "cam") if key in builds)
    l0 = (f"Campagne de la passe extraction OfflineErrands ({date_txt}) : {len(all_bases)} sessions errands ("
          + ", ".join(f"{b} {sessions[b]['checksPassed']}/{sessions[b]['checksTotal']}"
                      for b in all_bases)
          + f"), {totals['probes']} probes, {totals['regressionSessions']} regressions, "
          f"{build_count} builds (final, mesure, cam) et retour final ; sessions headless lancees une par une "
          "(plusieurs gamescope headless en parallele font echouer le boot : RuntimeError main menu marker missing, "
          "session rejetee) ; les preuves des passes precedentes sont remplacees par celles de cette passe "
          "(meme harnais, memes seeds quand ils restent stables ; un essai drink rejoue apres joueur tue par Melee).")
    l1 = ("Captures des sessions ON : errands-on : " + capture_desc(sessions[ON_BASE]["md5"]["map"])
          + " ; " + " ; ".join(f"{branch_short(b)} : {capture_desc(sessions[b]['md5']['map'])}"
                              for b in branch_order)
          + f" ; total {sum(len(sessions[b]['md5']['names']) for b in [ON_BASE] + branch_order)} "
          "captures hors follow et preuve !on ; la preuve du trajet reste la trace et les compteurs ; "
          "la preuve visuelle par camera sur le civil est errands-on-follow.")
    offret_word = "course" if cov["offret_count"] == 1 else "courses"
    l2 = (f"Totaux des runs finaux de la passe extraction OfflineErrands : "
          f"{cov['total_courses'] - cov['offret_count']} courses terminees hors preuve branche !on "
          f"(errandsOn + branches = {cov['branch_total']}, follow = {cov['follow_done']}) + "
          f"{cov['offret_count']} {offret_word} de la preuve !on = {cov['total_courses']} courses terminees, "
          f"dont {cov['with_home']} avec trace home ; {totals['returnTimeouts']} return_timeout, "
          f"{totals['returnCuts']} return_cut, {totals['aborts']} abort.")
    l3 = (f"les {cov['with_home']} courses terminees hors preuve !on "
          f"({cov['total_courses'] - cov['offret_count']} courses) sont rentrees normalement "
          "(trace home, pathing 0, dHome <= 0,75 u) ; les helpers ai_errands_reach_object / "
          "ai_errands_reach_vendor / ai_errands_finish et les coupes ReturnCutReason vivent dans "
          "OfflineErrands.cs ; agents hors course inchanges par les patches (IsActive faux -> chemin vanilla).")
    l5 = ("Couverture des branches en jeu (courses terminees) : "
          + ", ".join(f"{k} {cov['cov_branch'][k]}" for k in COV_ORDER if k in cov['cov_branch'])
          + f" = {cov['branch_total']} courses ; plus errands-on-follow (profil cam) : {cov['follow_cov_txt']} "
          f"= {cov['follow_done']} courses ; total {cov['branch_total'] + cov['follow_done']} courses "
          f"(dont {cov['with_home']} avec trace home) ; plus errands-off-on-return = {cov['total_courses']} "
          f"courses terminees, dont {cov['with_home']} avec trace home. Les metiers exerces en jeu cette passe "
          f"sont : {', '.join(cov['jobs_done'])} ; la branche GetSupplies_Shopkeeper est exercee en jeu "
          f"({cov['shop_agent']} -> {cov['shop_target']}) ; {cov['atm_sentence']} ; helpers d atteinte exerces : "
          "ai_errands_reach_object (UseToilet, UseATM) et ai_errands_reach_vendor "
          "(GetDrink, GetSupplies, GetDrugs) ; ai_errands_finish exerce.")
    skip_bases = [ON_BASE] + branch_order + [FOLLOW_BASE]
    skip_parts = []
    for b in skip_bases:
        if sessions[b]["skips"]:
            nm = b.replace(BRANCH_PREFIX, "")
            skip_parts.append(f"{nm} : " + " ; ".join(sessions[b]["skips"]))
    skip_total = sum(len(sessions[b]["skips"]) for b in skip_bases)
    l7 = (("Skips observes (tous no_target) : " + " | ".join(skip_parts)
           + f" = {skip_total} skips ; confirment le plancher de 2,5 u et le plafond de 10 u.")
          if skip_total else "Skips observes : aucun dans cette passe.")
    follow_s = sessions[FOLLOW_BASE]
    follow_home = sum(1 for ep in follow_s["episodes"] if ep.get("homeT") is not None)
    first = follow_s["shots"][0] if follow_s["shots"] else {"n": 0, "kind": ""}
    last = follow_s["shots"][-1] if follow_s["shots"] else {"n": 0, "kind": ""}
    l8 = (f"Follow : toutes les courses observees sont terminees (completedEpisodes = {cov['follow_done']}, "
          f"{follow_home} avec trace home) ; captures {first.get('n', 0):02d}-{first.get('kind', '')} "
          f"a {last.get('n', 0):02d}-{last.get('kind', '')}.")
    l9 = ("Captures des sessions de branches : "
          + " ; ".join(f"{branch_short(b)} : {capture_desc(sessions[b]['md5']['map'])}"
                       for b in branch_order)
          + " ; la preuve du trajet reste la trace et les compteurs ; la preuve visuelle par camera "
          "sur le civil est errands-on-follow.")
    branch_list = ""
    if branch_order:
        branch_list = " / ".join([branch_order[0]] + ["-" + branch_short(b) for b in branch_order[1:]])
    l14 = ("Champ log des JSON de session et des .out = chemin d origine (/tmp/errands17/proof/... pour "
           "toutes les sessions de cette passe ; sandbox supprime apres copie) ; copies dans "
           "proof/<nom>.game.log (meme sha256) ; sessions de branches nommees " + branch_list +
           " ; suivies : errands-on, errands-off, errands-on-follow, errands-off-on-return ; essai ecarte "
           "de cette passe : errands-on-branches-drink graine 123456789 270 s (7 courses terminees, joueur "
           "tue par Melee, player_alive et ssvsave_intact faux, rc=2), rejoue ; essais ecartes historiques "
           "des passes precedentes conserves dans failedAttempts de errandsOffOnReturn.")
    return {0: l0, 1: l1, 2: l2, 3: l3, 5: l5, 7: l7, 8: l8, 9: l9, 14: l14}


def verify_manifest(step, proof_dir):
    errors = []
    man = step.get("proofManifest") or {}
    files = man.get("files") or {}
    actual = sorted(p.relative_to(proof_dir).as_posix()
                    for p in proof_dir.rglob("*") if p.is_file())
    generated = man.get("generatedFiles", ["sessions.log"])
    hashed_actual = [rel for rel in actual if rel not in generated]
    if generated != ["sessions.log"]:
        errors.append(f"manifeste: generatedFiles {generated!r} != ['sessions.log']")
    if "sessions.log" not in actual:
        errors.append("manifeste: proof/sessions.log absent")
    missing = sorted(set(hashed_actual) - set(files))
    extra = sorted(set(files) - set(hashed_actual))
    for rel in missing[:10]:
        errors.append(f"manifeste: fichier du disque non liste: {rel}")
    for rel in extra[:10]:
        errors.append(f"manifeste: fichier liste absent du disque: {rel}")
    bad = []
    for rel, meta in files.items():
        path = proof_dir / rel
        if not path.exists():
            continue
        data = path.read_bytes()
        if len(data) != meta.get("bytes"):
            bad.append(f"{rel}: bytes {len(data)} != {meta.get('bytes')}")
        elif md5_bytes(data) != meta.get("md5"):
            bad.append(f"{rel}: md5 different")
        elif sha256_bytes(data) != meta.get("sha256"):
            bad.append(f"{rel}: sha256 different")
    for msg in bad[:20]:
        errors.append("manifeste: " + msg)
    if len(bad) > 20:
        errors.append(f"manifeste: {len(bad) - 20} autres hash/taille differents")
    root_count = sum("/" not in rel for rel in actual)
    reg_count = sum(rel.startswith("regression/") for rel in actual)
    for key, expected in (("hashedFiles", len(files)), ("rootFiles", root_count),
                          ("regressionFiles", reg_count), ("totalFiles", len(actual))):
        if man.get(key) != expected:
            errors.append(f"manifeste: {key} {man.get(key)} != {expected}")
    if step.get("evidenceFiles") != len(actual):
        errors.append(f"manifeste: evidenceFiles {step.get('evidenceFiles')} != {len(actual)}")
    if man.get("root") != PROOF_REL:
        errors.append(f"manifeste: root {man.get('root')!r} != {PROOF_REL!r}")
    if len(files) != len(hashed_actual):
        errors.append(f"manifeste: {len(files)} fichiers haches != {len(hashed_actual)} hors generes")
    proof_bytes = sum(meta.get("bytes", 0) for meta in files.values())
    ext_counts = Counter(Path(rel).suffix for rel in actual)
    return errors, {
        "files": actual,
        "hashedFiles": len(files),
        "rootFiles": root_count,
        "regressionFiles": reg_count,
        "totalFiles": len(actual),
        "proofBytes": proof_bytes,
        "extCounts": dict(sorted(ext_counts.items())),
    }


def derive_totals(sessions, branch_order, proof_dir, proof_info):
    all_bases = [ON_BASE, OFF_BASE] + branch_order + [FOLLOW_BASE, OFFRET_BASE]
    errors = []
    reg_checks_passed = reg_checks_total = 0
    reg_jsons = sorted((proof_dir / "regression").glob("*.json")) if (proof_dir / "regression").is_dir() else []
    for p in reg_jsons:
        d = read_json(p)
        checks = d.get("checks") if isinstance(d.get("checks"), dict) else {}
        reg_checks_passed += sum(1 for v in checks.values() if v is True)
        reg_checks_total += len(checks)
        if any(v is not True for v in checks.values()):
            errors.append(f"regression: checks faux dans {p.name}")
    reg_captures = len(list((proof_dir / "regression").glob("*.png"))) if (proof_dir / "regression").is_dir() else 0
    probe_files = sorted(proof_dir.glob("probe7-*.result.json"))
    probe_checks_passed = probe_checks_total = 0
    for p in probe_files:
        d = read_json(p)
        checks = d.get("checks") if isinstance(d.get("checks"), dict) else {}
        probe_checks_passed += sum(1 for v in checks.values() if v is True)
        probe_checks_total += len(checks)
        if any(v is not True for v in checks.values()):
            errors.append(f"probe: checks faux dans {p.name}")
    counts = {
        "sessions": len(all_bases),
        "courses": sum(sessions[b]["counts"]["done"] for b in all_bases),
        "withHome": sum(1 for b in all_bases for ep in sessions[b]["episodes"]
                        if ep.get("homeT") is not None),
        "returnTimeouts": sum(sessions[b]["counts"]["returnTimeouts"] for b in all_bases),
        "returnCuts": sum(sessions[b]["counts"]["returnCuts"] for b in all_bases),
        "aborts": sum(sessions[b]["counts"]["aborts"] for b in all_bases),
        "checksErrandsPassed": sum(sessions[b]["checksPassed"] for b in all_bases),
        "checksErrandsTotal": sum(sessions[b]["checksTotal"] for b in all_bases),
        "capturesSessions": sum(len(sessions[b]["shots"]) for b in all_bases),
        "regressionSessions": len(reg_jsons),
        "checksRegressionPassed": reg_checks_passed,
        "checksRegressionTotal": reg_checks_total,
        "capturesRegression": reg_captures,
        "probes": len(probe_files),
        "checksProbesPassed": probe_checks_passed,
        "checksProbesTotal": probe_checks_total,
        "proofFiles": proof_info["totalFiles"],
        "proofRootFiles": proof_info["rootFiles"],
        "proofRegressionFiles": proof_info["regressionFiles"],
        "proofHashedFiles": proof_info["hashedFiles"],
        "proofBytes": proof_info["proofBytes"],
        "extCounts": proof_info["extCounts"],
    }
    for b in all_bases:
        s = sessions[b]
        if s["rc"] != 0:
            errors.append(f"{b}: rc {s['rc']} != 0")
        if s["failedChecks"]:
            errors.append(f"{b}: checks faux {s['failedChecks']}")
    return counts, errors


def derive_model(step, root):
    proof_dir = Path(root) / PROOF_REL
    if not proof_dir.is_dir():
        return None, [f"dossier proof absent: {PROOF_REL}"]
    b = step.get("errandsOnBranches") or {}
    stored_sessions = b.get("sessions") or []
    existing = [x.get("proofName") for x in stored_sessions if isinstance(x, dict)]
    disk_bases = sorted(p.stem for p in proof_dir.glob(BRANCH_PREFIX + "*.json"))
    branch_order = []
    for base in existing + disk_bases:
        if base and base not in branch_order:
            branch_order.append(base)
    bases = []
    for base in [ON_BASE, OFF_BASE] + branch_order + [FOLLOW_BASE, OFFRET_BASE]:
        if base not in bases:
            bases.append(base)
    errors = []
    sessions = {}
    for base in bases:
        s, errs = load_session(proof_dir, base)
        errors.extend(errs)
        if s is not None:
            sessions[base] = s
    if errors:
        return None, errors
    branch_models = [sessions[base] for base in branch_order]
    if not branch_models:
        return None, ["branches: aucune session errands-on-branches-*.json"]
    branch_summaries = [derive_branch_summary(base, sessions[base]) for base in branch_order]
    cov = derive_coverage_notes(step, sessions, branch_order)
    proof_errors, proof_info = verify_manifest(step, proof_dir)
    errors.extend(proof_errors)
    totals, total_errors = derive_totals(sessions, branch_order, proof_dir, proof_info)
    errors.extend(total_errors)
    model = {
        "branch_order": branch_order,
        "sessions": sessions,
        "branch_summaries": branch_summaries,
        "scope": derive_scope(step, branch_models),
        "command": derive_command(step, branch_models),
        "coverage": cov["coverage"],
        "coverageNote": cov["coverageNote"],
        "observed": cov["observed"],
        "cov_branch": cov["cov_branch"],
        "cov_follow": cov["cov_follow"],
        "cov_off": cov["cov_off"],
        "follow_scope": derive_follow_scope(sessions[FOLLOW_BASE]),
        "offret_command": derive_offret_command(step, sessions[OFFRET_BASE]),
        "on_derived": derive_on_summary(sessions[ON_BASE]),
        "follow_derived": derive_follow_summary(sessions[FOLLOW_BASE]),
        "offret_derived": derive_offret_summary(step, proof_dir, sessions[OFFRET_BASE]),
        "off_derived": derive_off_summary(sessions[OFF_BASE]),
        "totals": totals,
        "proof": proof_info,
        "limits": derive_limits(step, sessions, branch_order, cov, totals),
        "docs_checks": derive_docs_checks(proof_info, totals),
    }
    return model, errors


# ---------------------------------------------------------------- comparaisons

def value_hint(value):
    text = repr(value)
    return text if len(text) <= 160 else text[:150] + "...'"


def first_diff(derived, stored):
    if isinstance(derived, str) and isinstance(stored, str):
        n = min(len(derived), len(stored))
        i = 0
        while i < n and derived[i] == stored[i]:
            i += 1
        return (f"position {i}: derive {derived[max(0, i - 25):i + 45]!r} "
                f"!= JSON {stored[max(0, i - 25):i + 45]!r}")
    if isinstance(derived, list) and isinstance(stored, list):
        if len(derived) != len(stored):
            return f"longueurs {len(derived)} != {len(stored)}"
        for i, (a, b) in enumerate(zip(derived, stored)):
            if a != b:
                return f"index {i}: {value_hint(a)} != {value_hint(b)}"
    if isinstance(derived, dict) and isinstance(stored, dict):
        ka, kb = set(derived), set(stored)
        if ka != kb:
            return f"cles derive {sorted(ka - kb)} / JSON {sorted(kb - ka)}"
        for key in sorted(ka):
            if derived[key] != stored[key]:
                return f"cle {key}: {value_hint(derived[key])} != {value_hint(stored[key])}"
    return f"derive {value_hint(derived)} != JSON {value_hint(stored)}"


def compare_map(errors, label, derived, stored, strict=False):
    if not isinstance(stored, dict):
        errors.append(f"{label}: JSON absent ou non objet")
        return
    keys = set(derived) | set(stored) if strict else set(derived)
    for key in sorted(keys):
        if key not in derived:
            errors.append(f"{label}.{key}: champ JSON non derive")
            continue
        if key not in stored:
            errors.append(f"{label}.{key}: absent du JSON")
            continue
        dv, sv = derived[key], stored[key]
        if dv != sv:
            errors.append(f"{label}.{key}: {first_diff(dv, sv)}")


def compare_sessions(errors, label, derived_list, stored_list):
    stored_by_name = {}
    for item in stored_list or []:
        if isinstance(item, dict):
            stored_by_name[item.get("proofName")] = item
    derived_names = [x["proofName"] for x in derived_list]
    stored_names = [x.get("proofName") for x in (stored_list or []) if isinstance(x, dict)]
    extra_stored = [n for n in stored_names if n not in derived_names]
    for name in extra_stored:
        errors.append(f"{label}: session JSON sans JSON de session associe: {name}")
    for summary in derived_list:
        base = summary["proofName"]
        stored = stored_by_name.get(base)
        if stored is None:
            errors.append(f"{label}: session derivee absente du JSON: {base}")
            continue
        compare_map(errors, f"{label}[{base}]", summary, stored, strict=True)
    if stored_names != [n for n in derived_names if n in stored_by_name]:
        if not extra_stored and set(stored_names) == set(derived_names):
            errors.append(f"{label}: ordre des sessions JSON different de l ordre derive")


def compare_totals_json(errors, step, model):
    b = step.get("errandsOnBranches") or {}
    stored_sessions = b.get("sessions") or []
    derived_totals = model["totals"]
    json_courses = (step.get("errandsOn", {}).get("completedEpisodes", 0)
                    + step.get("errandsOff", {}).get("courses", 0)
                    + step.get("errandsOnFollow", {}).get("completedEpisodes", 0)
                    + step.get("errandsOffOnReturn", {}).get("completedEpisodes", 0)
                    + sum(x.get("completedEpisodes", 0) for x in stored_sessions))
    if json_courses != derived_totals["courses"]:
        errors.append(f"totaux.courses: derive {derived_totals['courses']} != JSON {json_courses}")
    json_checks = (step.get("errandsOn", {}).get("checksTotal", 0)
                   + step.get("errandsOff", {}).get("checksTotal", 0)
                   + step.get("errandsOnFollow", {}).get("checksTotal", 0)
                   + step.get("errandsOffOnReturn", {}).get("checksTotal", 0)
                   + sum(x.get("checksTotal", 0) for x in stored_sessions))
    if json_checks != derived_totals["checksErrandsTotal"]:
        errors.append(f"totaux.checksErrands: derive {derived_totals['checksErrandsTotal']} != JSON {json_checks}")
    if derived_totals["proofFiles"] != derived_totals["proofRootFiles"] + derived_totals["proofRegressionFiles"]:
        errors.append("totaux.proofFiles: racine + regression != total")
    if derived_totals["capturesSessions"] + derived_totals["capturesRegression"] != derived_totals["extCounts"].get(".png", 0):
        errors.append("totaux.captures: sessions + regression != PNG du manifeste")


def verify_aggregates(step, root):
    """Derive les agregats depuis les JSON de session et les compare au JSON publie."""
    model, errors = derive_model(step, root)
    if model is None:
        return errors, None
    b = step.get("errandsOnBranches") or {}
    for key, label in (("scope", "errandsOnBranches.scope"),
                       ("command", "errandsOnBranches.command"),
                       ("coverage", "errandsOnBranches.coverage"),
                       ("coverageNote", "errandsOnBranches.coverageNote")):
        if key not in b:
            errors.append(f"{label}: absent du JSON")
        elif model[key] != b[key]:
            errors.append(f"{label}: {first_diff(model[key], b[key])}")
    vm = b.get("vendingMachine") or {}
    if "observed" not in vm:
        errors.append("errandsOnBranches.vendingMachine.observed: absent du JSON")
    elif model["observed"] != vm.get("observed"):
        errors.append("errandsOnBranches.vendingMachine.observed: " +
                      first_diff(model["observed"], vm.get("observed")))
    compare_sessions(errors, "errandsOnBranches.sessions", model["branch_summaries"], b.get("sessions") or [])
    compare_map(errors, "errandsOn", model["on_derived"], step.get("errandsOn") or {})
    compare_map(errors, "errandsOnFollow", model["follow_derived"], step.get("errandsOnFollow") or {})
    compare_map(errors, "errandsOffOnReturn", model["offret_derived"], step.get("errandsOffOnReturn") or {})
    compare_map(errors, "errandsOff", model["off_derived"], step.get("errandsOff") or {})
    compare_totals_json(errors, step, model)
    limits = step.get("limits")
    if not isinstance(limits, list):
        errors.append("limits: absent ou non liste")
    else:
        for idx, text in sorted(model["limits"].items()):
            label = f"limits[{idx}]"
            if idx >= len(limits):
                errors.append(f"{label}: absent du JSON")
            elif limits[idx] != text:
                errors.append(f"{label}: {first_diff(text, limits[idx])}")
    checks = (step.get("docsGenerator") or {}).get("checks")
    if not isinstance(checks, list):
        errors.append("docsGenerator.checks: absent ou non liste")
    else:
        for item in model["docs_checks"]:
            label = f"docsGenerator.checks[{item['prefix']!r}]"
            matches = [i for i, c in enumerate(checks)
                       if isinstance(c, str) and c.startswith(item["prefix"])]
            if not matches:
                errors.append(f"{label}: absent du JSON")
            elif len(matches) > 1:
                errors.append(f"{label}: {len(matches)} entrees correspondantes")
            elif checks[matches[0]] != item["text"]:
                errors.append(f"{label}: {first_diff(item['text'], checks[matches[0]])}")
    return errors, model


# ---------------------------------------------------------------- tableaux

def render_tables(model):
    sessions = model["sessions"]
    branch_order = model["branch_order"]
    totals = model["totals"]
    lines = ["## Tableaux de preuve derives des JSON de session", ""]
    lines += [
        "### Sessions errands",
        "",
        "| Session | Mode | Niveau | Graine | Attente (s) | rc | Checks | Courses | Home | return_timeout | return_cut | abort | Captures | MD5 | Log SHA256 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for base in [ON_BASE, OFF_BASE] + branch_order + [FOLLOW_BASE, OFFRET_BASE]:
        s = sessions[base]
        raw = s["raw"]
        home = sum(1 for ep in s["episodes"] if ep.get("homeT") is not None)
        seed = raw.get("seed")
        lines.append(
            f"| `{base}` | {raw.get('mode', 'n/a')} | {raw.get('level', 'n/a')} | "
            f"{seed if seed is not None else '—'} | {int(raw.get('waitSeconds', 0) or 0)} | "
            f"{s['rc']} | {s['checksPassed']}/{s['checksTotal']} | {s['counts']['done']} | "
            f"{home} | {s['counts']['returnTimeouts']} | {s['counts']['returnCuts']} | "
            f"{s['counts']['aborts']} | {len(s['shots'])} | {len(s['md5']['map'])} | "
            f"`{short(raw.get('log_sha256'), 8)}` |")

    keys = list(COV_ORDER)
    extras = sorted((set(model["cov_branch"]) | set(model["cov_follow"]) | set(model["cov_off"])) - set(keys))
    keys += extras
    lines += [
        "",
        "### Couverture des courses terminees",
        "",
        "| Branche | errandsOn + branches | follow | preuve !on | Total |",
        "|---|---:|---:|---:|---:|",
    ]
    for key in keys:
        a = model["cov_branch"].get(key, 0)
        f = model["cov_follow"].get(key, 0)
        o = model["cov_off"].get(key, 0)
        lines.append(f"| `{key}` | {a} | {f} | {o} | {a + f + o} |")
    total_branch = sum(model["cov_branch"].values())
    total_follow = sum(model["cov_follow"].values())
    total_off = sum(model["cov_off"].values())
    lines.append(f"| **Total** | **{total_branch}** | **{total_follow}** | **{total_off}** | "
                 f"**{total_branch + total_follow + total_off}** |")

    lines += [
        "",
        "### Captures et MD5",
        "",
        "| Session | Captures | MD5 distincts | Detail |",
        "|---|---:|---:|---|",
    ]
    for base in [ON_BASE, OFF_BASE] + branch_order + [FOLLOW_BASE, OFFRET_BASE]:
        s = sessions[base]
        lines.append(f"| `{base}` | {len(s['md5']['names'])} | {len(s['md5']['map'])} | "
                     f"{s['md5']['brief']} |")

    ext_txt = ", ".join(f"`{k}` {v}" for k, v in totals["extCounts"].items())
    lines += [
        "",
        "### Totaux",
        "",
        "| Metrique | Valeur |",
        "|---|---:|",
        f"| Sessions errands | {totals['sessions']} |",
        f"| Checks errands | {totals['checksErrandsPassed']}/{totals['checksErrandsTotal']} |",
        f"| Courses terminees | {totals['courses']} |",
        f"| Retours home | {totals['withHome']} |",
        f"| return_timeout / return_cut / abort | {totals['returnTimeouts']} / {totals['returnCuts']} / {totals['aborts']} |",
        f"| Captures sessions | {totals['capturesSessions']} |",
        f"| Sessions regression | {totals['regressionSessions']} |",
        f"| Checks regression | {totals['checksRegressionPassed']}/{totals['checksRegressionTotal']} |",
        f"| Captures regression | {totals['capturesRegression']} |",
        f"| Probes | {totals['probes']} ({totals['checksProbesPassed']}/{totals['checksProbesTotal']} checks) |",
        f"| Preuves proof/ | {totals['proofFiles']} fichiers ({totals['proofRootFiles']} racine + {totals['proofRegressionFiles']} regression) |",
        f"| Fichiers haches | {totals['proofHashedFiles']} |",
        f"| Octets haches | {totals['proofBytes']} |",
        f"| Extensions | {ext_txt} |",
    ]
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- ecriture

def apply_derived_updates(step, model):
    changes = []
    b = step.get("errandsOnBranches")
    if not isinstance(b, dict):
        b = {}
        step["errandsOnBranches"] = b
        changes.append("errandsOnBranches")
    for key in ("scope", "command", "coverage", "coverageNote"):
        if b.get(key) != model[key]:
            b[key] = model[key]
            changes.append(f"errandsOnBranches.{key}")
    vm = b.get("vendingMachine")
    if not isinstance(vm, dict):
        vm = {}
        b["vendingMachine"] = vm
    if vm.get("observed") != model["observed"]:
        vm["observed"] = model["observed"]
        changes.append("errandsOnBranches.vendingMachine.observed")
    if b.get("sessions") != model["branch_summaries"]:
        b["sessions"] = model["branch_summaries"]
        changes.append("errandsOnBranches.sessions")
    for container_key, label, derived in (
        ("errandsOn", "errandsOn", model["on_derived"]),
        ("errandsOnFollow", "errandsOnFollow", model["follow_derived"]),
        ("errandsOffOnReturn", "errandsOffOnReturn", model["offret_derived"]),
        ("errandsOff", "errandsOff", model["off_derived"]),
    ):
        container = step.get(container_key)
        if not isinstance(container, dict):
            step[container_key] = {}
            container = step[container_key]
            changes.append(container_key)
        for key, value in derived.items():
            if container.get(key) != value:
                container[key] = value
                changes.append(f"{label}.{key}")
    limits = step.get("limits")
    if isinstance(limits, list):
        for idx, text in sorted(model["limits"].items()):
            if idx < len(limits) and limits[idx] != text:
                limits[idx] = text
                changes.append(f"limits[{idx}]")
    checks = (step.get("docsGenerator") or {}).get("checks")
    if isinstance(checks, list):
        for item in model["docs_checks"]:
            matches = [i for i, c in enumerate(checks)
                       if isinstance(c, str) and c.startswith(item["prefix"])]
            if len(matches) == 1 and checks[matches[0]] != item["text"]:
                checks[matches[0]] = item["text"]
                changes.append(f"docsGenerator.checks[{matches[0]}]")
    return changes


def run_generator(root, check_only):
    gen_path = Path(root) / GEN_SCRIPT_REL
    cmd = [sys.executable, str(gen_path)] + (["--check"] if check_only else [])
    res = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True)
    return res.returncode, res.stdout, res.stderr


def print_errors(errors):
    print(f"ECHEC: {len(errors)} ecart(s) entre les agregats derives et l etat publie :", file=sys.stderr)
    for msg in errors[:80]:
        print("  - " + msg, file=sys.stderr)
    if len(errors) > 80:
        print(f"  ... {len(errors) - 80} autres ecarts", file=sys.stderr)


def run(argv=None):
    parser = argparse.ArgumentParser(
        description="Derive les agregats de preuve depuis les JSON de session et verifie l etat publie.")
    parser.add_argument("--check", action="store_true",
                        help="verifie sans ecrire (mode par defaut)")
    parser.add_argument("--write", action="store_true",
                        help="met a jour les champs derives du JSON puis regenere les documents")
    parser.add_argument("--tables", action="store_true",
                        help="affiche les tableaux Markdown derives")
    args = parser.parse_args(argv)
    if args.check and args.write:
        print("ERREUR: --check et --write sont exclusifs", file=sys.stderr)
        return 1
    root = Path(__file__).resolve().parents[3]
    json_path = root / JSON_REL
    if not json_path.exists():
        print(f"ERREUR: JSON introuvable: {json_path}", file=sys.stderr)
        return 1
    data = read_json(json_path)
    if JSON_KEY not in data:
        print(f"ERREUR: cle {JSON_KEY} absente du JSON", file=sys.stderr)
        return 1
    step = data[JSON_KEY]

    if args.write:
        errors, model = verify_aggregates(step, root)
        if model is None:
            print_errors(errors)
            return 1
        changes = apply_derived_updates(step, model)
        json_before = json_path.read_bytes() if changes else None
        if changes:
            post_errors, _ = verify_aggregates(step, root)
            if post_errors:
                print_errors(post_errors)
                return 1
            json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                                 encoding="utf-8")
        rc, out, err = run_generator(root, check_only=False)
        if rc != 0:
            if json_before is not None:
                json_path.write_bytes(json_before)
            print(f"ECHEC: generate_docs.py a echoue (rc={rc})", file=sys.stderr)
            if out:
                print(out, file=sys.stderr, end="")
            if err:
                print(err, file=sys.stderr, end="")
            return 1
        if changes:
            print("OK: agregats derives mis a jour dans le JSON (" + ", ".join(changes) + ") ; "
                  "3 documents regeneres (README.md, OPTIM_LOG.md Etape 17, proof/sessions.log).")
        else:
            print("OK: aucun champ derive du JSON a modifier ; 3 documents regeneres "
                  "(README.md, OPTIM_LOG.md Etape 17, proof/sessions.log).")
        if args.tables:
            print(render_tables(model), end="")
        return 0

    errors, model = verify_aggregates(step, root)
    if args.tables and model is not None:
        print(render_tables(model), end="")
    if errors:
        print_errors(errors)
        return 1
    if model is None:
        print("ERREUR: agregats non derives", file=sys.stderr)
        return 1
    rc, out, err = run_generator(root, check_only=True)
    if rc != 0:
        print("ECHEC: les documents generes ne reproduisent pas l etat publie "
              "(generate_docs.py --check a echoue) :", file=sys.stderr)
        if out:
            print(out, file=sys.stderr, end="")
        if err:
            print(err, file=sys.stderr, end="")
        return 1
    t = model["totals"]
    print(f"OK: agregats derives reproduits depuis les JSON de session : {t['sessions']} sessions, "
          f"{t['courses']} courses ({t['withHome']} avec trace home), "
          f"{t['returnTimeouts']}/{t['returnCuts']}/{t['aborts']} return_timeout/return_cut/abort, "
          f"{t['checksErrandsPassed']}/{t['checksErrandsTotal']} checks errands, "
          f"{t['capturesSessions']} captures sessions, {t['proofFiles']} fichiers de preuve "
          f"({t['proofHashedFiles']} haches md5/sha256/bytes) ; JSON et 3 documents reproduits "
          "(README.md, OPTIM_LOG.md Etape 17, proof/sessions.log).")
    return 0


if __name__ == "__main__":
    sys.exit(run())
