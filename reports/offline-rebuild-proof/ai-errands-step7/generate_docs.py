#!/usr/bin/env python3
"""Generateur unique de README.md, de la section Etape 17 d'OPTIM_LOG.md et de proof/sessions.log.

Source unique : reports/offline-rebuild-proof.json -> aiErrandsStep7.
Modes :
  (defaut)             verifie puis ecrit les trois documents
  --check              verifie et compare les documents sans ecrire (code retour 1 si ecart)
  --refresh-manifest   recalcule proofManifest depuis proof/ puis ecrit JSON + documents
"""
import argparse
import difflib
import hashlib
import json
import re
import sys
import textwrap
from collections import Counter
from pathlib import Path

SCRIPT_REL = "reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py"
AGGREGATES_REL = "reports/offline-rebuild-proof/ai-errands-step7/generate_proof_aggregates.py"
JSON_REL = "reports/offline-rebuild-proof.json"
EVIDENCE_REL = "reports/offline-rebuild-proof/ai-errands-step7"
README_REL = EVIDENCE_REL + "/README.md"
SESSIONS_REL = EVIDENCE_REL + "/proof/sessions.log"
OPTIM_REL = "OPTIM_LOG.md"
PROOF_REL = EVIDENCE_REL + "/proof"
JSON_KEY = "aiErrandsStep7"

ERRAND_KINDS = ("start", "move", "use", "done", "idle", "home",
                "return_timeout", "return_cut", "abort", "skip")
COUNTS_MAP = {
    "start": "starts", "use": "uses", "done": "done", "abort": "aborts",
    "idle": "idle", "home": "home", "return_timeout": "returnTimeouts",
    "return_cut": "returnCuts", "skip": "skips", "move": "moves",
}
BRANCH_KEYS = [
    "UseToilet_Toilet", "UseATM_ATMMachine", "UseATM_PawnShopMachine",
    "UseATM_AmmoDispenser", "UseATM_CloneMachine", "UseATM_SlotMachine",
    "UseATM_CapsuleMachine", "UseATM_LoadoutMachine", "UseATM_AugmentationBooth",
    "GetDrink_Bartender", "GetSupplies_Shopkeeper", "GetDrugs_DrugDealer",
]
STALE_PATTERNS = [
    (r"39/39", "ancien total de courses 39/39"),
    (r"\b217\s+fichiers\b", "ancien total de 217 fichiers"),
    (r"\b164\s+(?:à|a)\s+la\s+racine\b", "ancien total de 164 fichiers a la racine"),
    (r"3b04dfdf", "ancien hash de harnais"),
    (r"Ligne 5 de la page IA\s*:\s*non\s+rejou", "ligne 5 encore dite non rejouee"),
    (r"non\s+rejou[ée]e?\s+dans\s+ce\s+run", "ligne 5 encore dite non rejouee"),
    (r"sans\s+g[ée]n[ée]rateur", "ancienne dette de generateur non resolue"),
    (r"non\s+observ[ée]e?\s+en\s+jeu", "branche !on encore dite non observable en jeu"),
    (r"aucune\s+preuve\s+en\s+jeu\s+de\s+la\s+branche", "preuve !on encore annoncee absente"),
]


# ---------------------------------------------------------------- helpers

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def md5_bytes(data):
    return hashlib.md5(data).hexdigest()


def sha256_file(path):
    return sha256_bytes(Path(path).read_bytes())


def md5_file(path):
    return md5_bytes(Path(path).read_bytes())


def read_text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def md_para(text, width=140):
    return textwrap.fill(str(text), width=width, break_long_words=False, break_on_hyphens=False)


def md_label(label, text, width=140):
    return textwrap.fill(str(text), width=width, initial_indent=label, subsequent_indent="  ",
                         break_long_words=False, break_on_hyphens=False)


def md_bullet(text, width=140, indent=""):
    return textwrap.fill(str(text), width=width, initial_indent=indent + "- ",
                         subsequent_indent=indent + "  ", break_long_words=False,
                         break_on_hyphens=False)


def md_sub_bullet(text, width=140):
    return textwrap.fill(str(text), width=width, initial_indent="  - ",
                         subsequent_indent="    ", break_long_words=False,
                         break_on_hyphens=False)


def log_wrap(label, text, width=160):
    return textwrap.fill(str(text), width=width, initial_indent=label,
                         subsequent_indent="  ", break_long_words=False, break_on_hyphens=False)


def load_json(path):
    return json.loads(read_text(path))


def short(value, n=8):
    value = value or ""
    return value[:n] + "…" if len(value) > n else value


def f2(value):
    return f"{float(value):.2f}".replace(".", ",")


def f3(value):
    return f"{float(value):.3f}".replace(".", ",")


def fmt_int(value):
    return f"{int(value):,}".replace(",", " ")


def values_equal(a, b, tol=1e-5):
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b or a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= tol
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(values_equal(x, y, tol) for x, y in zip(a, b))
    return a == b


def parse_pair(text):
    if not isinstance(text, str) or "," not in text:
        return None
    try:
        x, y = text.split(",", 1)
        return [float(x), float(y)]
    except ValueError:
        return None


def distance(a, b):
    if not a or not b:
        return None
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def parse_kv(rest):
    return {m.group(1): m.group(2) for m in re.finditer(r"(\w+)=(\S*)", rest)}


def parse_errands(text):
    events = []
    rx = re.compile(r"\[OfflineErrands\] (" + "|".join(ERRAND_KINDS) + r")\s+(.*)$")
    for idx, line in enumerate(text.splitlines()):
        m = rx.search(line)
        if not m:
            continue
        ev = {"kind": m.group(1), "line_index": idx, "raw": line.strip()}
        for key, val in parse_kv(m.group(2)).items():
            if key in ("t", "sinceLoad", "d", "dHome", "count", "starts", "uses",
                       "aborts", "bestDist"):
                try:
                    ev[key] = float(val)
                except ValueError:
                    ev[key] = val
            elif key == "pathing":
                try:
                    ev[key] = int(val)
                except ValueError:
                    ev[key] = val
            else:
                ev[key] = val
        events.append(ev)
    return events


def parse_states(text):
    states = []
    rx = re.compile(r"\[OfflineCam\] state\s+(.*)$")
    for idx, line in enumerate(text.splitlines()):
        m = rx.search(line)
        if not m:
            continue
        st = {"line_index": idx, "raw": line.strip()}
        for key, val in parse_kv(m.group(1)).items():
            if key in ("t", "sinceLoad", "dHome"):
                try:
                    st[key] = float(val)
                except ValueError:
                    st[key] = val
            elif key in ("pathing", "agentActive", "brain", "errands", "inCombat", "dead"):
                try:
                    st[key] = int(val)
                except ValueError:
                    st[key] = val
            else:
                st[key] = val
        states.append(st)
    return states


def parse_toggles(text):
    out = []
    rx = re.compile(r"\[OfflineOptions\] sor\.ai\.errands=(\d+)")
    for idx, line in enumerate(text.splitlines()):
        m = rx.search(line)
        if m:
            out.append({"line_index": idx, "value": m.group(1), "raw": line.strip()})
    return out


def parse_out_file(path):
    lines = read_text(path).splitlines()
    result_line = next((line for line in lines if line.startswith("RESULT ")), None)
    if result_line is None:
        raise ValueError("ligne RESULT absente")
    data = json.loads(result_line[len("RESULT "):])
    rc = None
    for line in lines:
        if line is result_line:
            continue
        m = re.fullmatch(r"rc=(-?\d+)", line.strip())
        if m:
            rc = int(m.group(1))
    return data, rc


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


def derive_branch_bools(episodes):
    seen = {branch_key(ep) for ep in episodes if ep.get("job") and ep.get("target")}
    return {key: key in seen for key in BRANCH_KEYS}


def derive_episodes(events):
    current = {}
    episodes = []
    for ev in events:
        kind = ev["kind"]
        agent = ev.get("agent")
        if kind == "start":
            if agent in current and current[agent].get("homeT") is None:
                raise ValueError(f"start sans fin pour {agent}")
            ep = {
                "agent": agent, "job": ev.get("job"), "target": ev.get("target"),
                "startT": round(ev.get("t", 0.0), 3), "startD": round(ev.get("d", 0.0), 2),
                "startPos": parse_pair(ev.get("pos")), "targetPos": parse_pair(ev.get("targetPos")),
                "useT": None, "useD": None, "usePos": None, "moved": None,
                "doneT": None, "doneD": None, "moves": [], "dDrop": None,
                "idleT": None, "idleDHome": None, "homeT": None, "homeDHome": None,
                "homePathing": None, "returnTimedOut": False, "returnCutT": None,
                "returnCutReason": None, "abortT": None, "abortReason": None,
            }
            current[agent] = ep
            episodes.append(ep)
        elif kind == "move":
            ep = current.get(agent)
            if ep is not None:
                ep["moves"].append({"t": round(ev.get("t", 0.0), 3),
                                    "d": round(ev.get("d", 0.0), 2),
                                    "pos": parse_pair(ev.get("pos"))})
        elif kind == "use":
            ep = current.get(agent)
            if ep is None:
                raise ValueError(f"use sans start pour {agent}")
            ep["useT"] = round(ev.get("t", 0.0), 3)
            ep["useD"] = round(ev.get("d", 0.0), 2)
            ep["usePos"] = parse_pair(ev.get("pos"))
            moved = distance(ep.get("startPos"), ep.get("usePos"))
            if moved is not None:
                ep["moved"] = round(moved, 3)
            ep["dDrop"] = round(ep["startD"] - ep["useD"], 2)
        elif kind == "done":
            ep = current.get(agent)
            if ep is None:
                raise ValueError(f"done sans start pour {agent}")
            ep["doneT"] = round(ev.get("t", 0.0), 3)
            ep["doneD"] = round(ev.get("d", 0.0), 2) if "d" in ev else None
        elif kind == "idle":
            ep = current.get(agent)
            if ep is None:
                raise ValueError(f"idle sans start pour {agent}")
            ep["idleT"] = round(ev.get("t", 0.0), 3)
            ep["idleDHome"] = round(ev.get("dHome", 0.0), 2)
        elif kind == "home":
            ep = current.get(agent)
            if ep is None:
                raise ValueError(f"home sans start pour {agent}")
            ep["homeT"] = round(ev.get("t", 0.0), 3)
            ep["homeDHome"] = round(ev.get("dHome", 0.0), 2)
            ep["homePathing"] = int(ev.get("pathing", 0))
            current.pop(agent, None)
        elif kind == "return_timeout":
            ep = current.get(agent)
            if ep is not None:
                ep["returnTimedOut"] = True
        elif kind == "return_cut":
            ep = current.get(agent)
            if ep is not None:
                ep["returnCutT"] = round(ev.get("t", 0.0), 3)
                ep["returnCutReason"] = ev.get("reason")
            current.pop(agent, None)
        elif kind == "abort":
            ep = current.get(agent)
            if ep is not None:
                ep["abortT"] = round(ev.get("t", 0.0), 3)
                ep["abortReason"] = ev.get("reason")
            current.pop(agent, None)
    return episodes


def derive_counts(events):
    counts = {v: 0 for v in COUNTS_MAP.values()}
    for ev in events:
        key = COUNTS_MAP.get(ev["kind"])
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


def format_skip(ev):
    return (f"skip t={f3(ev.get('t', 0))}, agent={ev.get('agent')} reason={ev.get('reason')} "
            f"bestJob={ev.get('bestJob')} bestDist={f2(ev.get('bestDist', 0))}")


def derive_use_checks(episodes):
    details = []
    near_ok = moved_ok = time_ok = True
    for ep in episodes:
        if ep.get("useT") is None:
            continue
        use_d = ep.get("useD") if ep.get("useD") is not None else 0.0
        moved = ep.get("moved") if ep.get("moved") is not None else 0.0
        near = use_d <= 1.45
        enough = moved >= 0.20
        timing = (ep.get("doneT") or 0) > (ep.get("useT") or 0) + 1.5
        near_ok &= near
        moved_ok &= enough
        time_ok &= timing
        details.append({
            "agent": ep.get("agent"), "job": ep.get("job"), "startD": ep.get("startD"),
            "useD": ep.get("useD"), "moved": ep.get("moved"), "dDrop": ep.get("dDrop"),
            "useNear": near, "movedEnough": enough, "timingOk": timing,
        })
    n = len(details)
    if n == 0:
        return False, "aucune course", details
    use_ds = [d["useD"] for d in details]
    moveds = [d["moved"] for d in details]
    text = (f"{sum(d['useNear'] for d in details)}/{n} useD <= 1,45 "
            f"({f2(min(use_ds))}-{f2(max(use_ds))}) ; "
            f"{sum(d['movedEnough'] for d in details)}/{n} moved >= 0,20 "
            f"({f3(min(moveds))}-{f3(max(moveds))}) ; "
            f"{sum(d['timingOk'] for d in details)}/{n} done > use + 1,5 s")
    return (near_ok and moved_ok and time_ok), text, details


def md5_groups(rel_files, md5map):
    groups = []
    index = {}
    for rel in rel_files:
        md5 = md5map.get(rel)
        if md5 is None:
            continue
        if md5 not in index:
            index[md5] = len(groups)
            groups.append((md5, []))
        groups[index[md5]][1].append(Path(rel).name)
    return groups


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
        parts.append(f"{short(md5)} ×{len(names)}")
    return f"{total} fichier{'s' if total > 1 else ''}, {len(groups)} md5 : " + ", ".join(parts)


def md5_block(groups):
    lines = []
    for md5, names in groups:
        suffix = f" x{len(names)}" if len(names) > 1 else ""
        lines.append(f"  {md5}{suffix} : " + ", ".join(names))
    return lines


# ---------------------------------------------------------------- manifest

def refresh_proof_manifest(step, root):
    proof_dir = root / PROOF_REL
    generated = step.get("proofManifest", {}).get("generatedFiles", ["sessions.log"])
    if not generated:
        generated = ["sessions.log"]
    actual = sorted(p.relative_to(proof_dir).as_posix()
                    for p in proof_dir.rglob("*") if p.is_file())
    hashed = [rel for rel in actual if rel not in generated]
    files = {}
    for rel in hashed:
        data = (proof_dir / rel).read_bytes()
        files[rel] = {
            "sha256": sha256_bytes(data),
            "md5": md5_bytes(data),
            "bytes": len(data),
        }
    return {
        "root": PROOF_REL,
        "hashAlgorithm": "sha256 + md5 + bytes",
        "generatedFiles": list(generated),
        "generatedNote": ("sessions.log est reconstruit par generate_docs.py ; il n'est pas hache dans le "
                          "manifeste (auto-reference) et son contenu est verifie par regeneration (--check)."),
        "hashedFiles": len(files),
        "rootFiles": sum("/" not in rel for rel in actual),
        "regressionFiles": sum(rel.startswith("regression/") for rel in actual),
        "totalFiles": len(actual),
        "files": files,
    }


# ---------------------------------------------------------------- comparaisons

def compare_dict(r, label, target, computed):
    if not isinstance(target, dict):
        r.check(False, f"{label}: objet attendu")
        return
    for key, val in target.items():
        if key not in computed:
            r.check(False, f"{label}.{key}: cle absente du calcul")
        elif not values_equal(val, computed[key]):
            r.check(False, f"{label}.{key}: JSON {val!r} != calcule {computed[key]!r}")


def compare_episodes(r, label, target, derived):
    if not isinstance(target, list):
        r.check(False, f"{label}: liste attendue")
        return
    if len(target) != len(derived):
        r.check(False, f"{label}: {len(target)} episodes JSON != {len(derived)} dans le log")
        return
    for idx, (te, de) in enumerate(zip(target, derived)):
        for key, val in te.items():
            if key not in de:
                r.check(False, f"{label}[{idx}].{key}: champ absent du log")
            elif not values_equal(val, de[key]):
                r.check(False, f"{label}[{idx}].{key}: JSON {val!r} != log {de[key]!r}")


def compare_episode(r, label, target, derived):
    if not isinstance(target, dict):
        r.check(False, f"{label}: objet attendu")
        return
    for key, val in target.items():
        if key not in derived:
            r.check(False, f"{label}.{key}: champ absent du log")
        elif not values_equal(val, derived[key]):
            r.check(False, f"{label}.{key}: JSON {val!r} != log {derived[key]!r}")


def compare_state_summary(r, label, summary_state, raw_state):
    if not isinstance(summary_state, dict):
        r.check(False, f"{label}: objet attendu")
        return
    for key, val in summary_state.items():
        if key not in raw_state:
            r.check(False, f"{label}.{key}: absent du log")
        elif not values_equal(val, raw_state[key]):
            r.check(False, f"{label}.{key}: resume {val!r} != log {raw_state[key]!r}")


def analyze_session(r, label, proof_dir, base, summary, facts):
    sf = {"name": base, "summary": summary, "proof_name": base}
    p_json = proof_dir / f"{base}.json"
    p_log = proof_dir / f"{base}.game.log"
    p_out = proof_dir / f"{base}.out"
    p_gs = proof_dir / f"{base}.gamescope.log"
    for path in (p_json, p_log, p_out, p_gs):
        r.check(path.exists(), f"{label}: fichier manquant {path.name}")
    if not p_json.exists() or not p_log.exists():
        return sf
    proof = load_json(p_json)
    sf["proof"] = proof

    if p_out.exists():
        try:
            out_data, out_rc = parse_out_file(p_out)
            sf["out_data"] = out_data
            r.check(out_data == proof, f"{label}: .out JSON different de {base}.json")
            if out_rc is not None:
                r.check(out_rc == summary.get("rc", 0) == 0, f"{label}: rc du .out {out_rc} != 0")
        except Exception as exc:
            r.check(False, f"{label}: .out illisible ({exc})")

    text = read_text(p_log)
    sf["log_text"] = text
    log_sha = sha256_file(p_log)
    sf["log_sha256"] = log_sha
    r.check(log_sha == summary.get("logSha256"), f"{label}: logSha256 du JSON different du log")
    r.check(log_sha == proof.get("log_sha256"), f"{label}: log_sha256 du JSON de session different du log")
    if summary.get("logOrig") and proof.get("log"):
        r.check(summary["logOrig"] == proof["log"], f"{label}: logOrig != champ log du JSON de session")

    checks = proof.get("checks")
    if isinstance(checks, dict):
        bad = [k for k, v in checks.items() if v is not True]
        r.check(not bad, f"{label}: checks faux ou non booleens {bad}")
        n = len(checks)
        sf["checks"] = n
        r.check(summary.get("checksPassed") == n,
                f"{label}: checksPassed {summary.get('checksPassed')} != {n}")
        r.check(summary.get("checksTotal") == n,
                f"{label}: checksTotal {summary.get('checksTotal')} != {n}")
        r.check(summary.get("rc") == 0, f"{label}: rc {summary.get('rc')} != 0")
        r.check(not summary.get("failedChecks"), f"{label}: failedChecks non vide")
        if isinstance(summary.get("checks"), dict):
            for key, val in summary["checks"].items():
                r.check(checks.get(key) is True and val is True,
                        f"{label}: check resume {key} incoherent")
    else:
        r.check(False, f"{label}: checks absents du JSON de session")

    for key in ("prefsLine", "prefs", "prefsBoot"):
        if isinstance(summary.get(key), str):
            r.check(summary[key] == proof.get("boot_prefs_line"),
                    f"{label}: {key} different de boot_prefs_line")
    for sk, pk in (("level", "level"), ("seed", "seed"), ("waitSeconds", "waitSeconds"),
                   ("levelLine", "level_line"), ("themeLine", "theme_line")):
        if sk in summary and pk in proof and summary[sk] is not None and proof[pk] is not None:
            r.check(values_equal(summary[sk], proof[pk]), f"{label}: {sk} different du JSON de session")
    if summary.get("theme") is not None and proof.get("theme") is not None:
        r.check(values_equal(summary["theme"], proof.get("theme")), f"{label}: theme different")
    if isinstance(summary.get("build"), str) and len(summary["build"]) < 20:
        r.check(summary["build"] == proof.get("build"), f"{label}: build different")
    if summary.get("proofName"):
        r.check(summary["proofName"] == base, f"{label}: proofName {summary['proofName']} != {base}")
    for key in ("savePatchOffset", "saveSeedOffset"):
        if key in summary and key in proof:
            r.check(summary[key] == proof[key], f"{label}: {key} different")

    events = parse_errands(text)
    derived = derive_episodes(events)
    counts = derive_counts(events)
    gaps, agent_gaps = derive_gaps(derived)
    sf.update({"events": events, "episodes": derived, "counts": counts,
               "globalGaps": gaps, "agentGaps": agent_gaps})
    sf["jobs"] = sorted({ep["job"] for ep in derived if ep.get("job")})
    sf["targets"] = sorted({ep["target"] for ep in derived if ep.get("target")})
    sf["agents"] = sorted({ep["agent"] for ep in derived if ep.get("agent")})

    for tgt_name, tgt in (("proof", proof), ("summary", summary)):
        if isinstance(tgt.get("counts"), dict):
            compare_dict(r, f"{label}: counts {tgt_name}", tgt["counts"], counts)
        if "completedEpisodes" in tgt:
            r.check(tgt["completedEpisodes"] == counts["done"],
                    f"{label}: completedEpisodes {tgt['completedEpisodes']} != {counts['done']}")
        if isinstance(tgt.get("globalGaps"), list):
            r.check(values_equal(tgt["globalGaps"], gaps), f"{label}: globalGaps {tgt_name} differents")
        if isinstance(tgt.get("agentGaps"), dict):
            compare_dict(r, f"{label}: agentGaps {tgt_name}", tgt["agentGaps"], agent_gaps)
        for key, computed in (("jobs", sf["jobs"]), ("targets", sf["targets"]), ("agents", sf["agents"])):
            if isinstance(tgt.get(key), list):
                r.check(sorted(tgt[key]) == computed, f"{label}: {key} {tgt_name} differents")
    if "episodes" in proof:
        compare_episodes(r, f"{label}: episodes proof", proof["episodes"], derived)
    if "episodes" in summary:
        compare_episodes(r, f"{label}: episodes JSON", summary["episodes"], derived)
    if "episode" in summary and derived:
        compare_episode(r, f"{label}: episode JSON", summary["episode"], derived[0])

    derived_skips = [format_skip(ev) for ev in events if ev["kind"] == "skip"]
    sf["skips"] = derived_skips
    if isinstance(summary.get("skips"), list):
        r.check(summary["skips"] == derived_skips, f"{label}: skips du resume differents du log")
    if isinstance(summary.get("skip"), list):
        r.check(summary["skip"] == derived_skips, f"{label}: skip du resume different du log")
    if isinstance(summary.get("skip"), dict) and derived_skips:
        ev = next(e for e in events if e["kind"] == "skip")
        for key in ("t", "agent", "reason", "bestJob", "bestDist"):
            if key in summary["skip"]:
                r.check(values_equal(summary["skip"][key], ev.get(key)),
                        f"{label}: skip.{key} different du log")

    bools = derive_branch_bools(derived)
    sf["branchesAll"] = bools
    sf["branchesTrue"] = [k for k in BRANCH_KEYS if bools[k]]
    if "branchesTrue" in summary:
        r.check(summary["branchesTrue"] == sf["branchesTrue"], f"{label}: branchesTrue differents")
    if isinstance(summary.get("branchesAll"), dict):
        compare_dict(r, f"{label}: branchesAll", summary["branchesAll"], bools)
    if isinstance(proof.get("branches"), dict):
        compare_dict(r, f"{label}: branches proof", proof["branches"], bools)

    use_ok, use_text, use_details = derive_use_checks(derived)
    sf.update({"use_ok": use_ok, "use_text": use_text, "use_details": use_details})
    if isinstance(summary.get("useChecks"), str):
        r.check(summary["useChecks"] == use_text, f"{label}: useChecks du resume different")
    if "useChecksAllOk" in summary:
        r.check(summary["useChecksAllOk"] is use_ok, f"{label}: useChecksAllOk incoherent")
    if isinstance(proof.get("useChecks"), list):
        r.check(len(proof["useChecks"]) == len(use_details), f"{label}: useChecks proof longueur")
        if len(proof["useChecks"]) == len(use_details):
            for idx, (tp, dp) in enumerate(zip(proof["useChecks"], use_details)):
                for key, val in tp.items():
                    if key in dp and not values_equal(val, dp[key]):
                        r.check(False, f"{label}: useChecks[{idx}].{key} incoherent")
                for key in ("useNear", "movedEnough", "timingOk"):
                    if key in tp:
                        r.check(tp[key] is True, f"{label}: useChecks[{idx}].{key} faux")

    rc_events = [e for e in events if e["kind"] == "return_cut"]
    ab_events = [e for e in events if e["kind"] == "abort"]
    rt_events = [e for e in events if e["kind"] == "return_timeout"]
    sf.update({"return_cuts": rc_events, "abort_count": len(ab_events),
               "return_timeouts": len(rt_events)})
    if isinstance(proof.get("returnCuts"), list):
        r.check(len(proof["returnCuts"]) == len(rc_events), f"{label}: returnCuts proof != log")
    if isinstance(summary.get("returnCuts"), list):
        r.check(len(summary["returnCuts"]) == len(rc_events), f"{label}: returnCuts resume != log")
    if isinstance(proof.get("abortReasons"), list):
        r.check(len(proof["abortReasons"]) == len(ab_events), f"{label}: abortReasons proof != log")
    if isinstance(summary.get("abortReasons"), list):
        r.check(len(summary["abortReasons"]) == len(ab_events), f"{label}: abortReasons resume != log")
    for key in ("strayEvents",):
        if key in proof:
            r.check(proof[key] == 0, f"{label}: proof {key} != 0")
        if key in summary:
            r.check(summary[key] == 0, f"{label}: resume {key} != 0")
    if "overlaps" in proof:
        r.check(proof["overlaps"] == [], f"{label}: proof overlaps non vide")
    if "overlaps" in summary:
        r.check(summary["overlaps"] == [], f"{label}: resume overlaps non vide")

    for sk, pk, expected in (("playerDead", "player_dead", False), ("playerAlive", "player_dead", True),
                             ("ssvsaveIntact", "ssvsave_intact", True),
                             ("ssvsaveNoSorAi", "ssvsave_no_sor_ai", True)):
        if sk in summary:
            r.check(summary[sk] is expected, f"{label}: {sk} != {expected}")
        if pk in proof:
            proof_expected = False if sk == "playerAlive" else expected
            r.check(proof[pk] is proof_expected, f"{label}: proof {pk} != {proof_expected}")
    for key in ("exceptionCount", "exceptions"):
        if key in summary:
            r.check(summary[key] == 0, f"{label}: {key} != 0")
    if "exception_count" in proof:
        r.check(proof["exception_count"] == 0, f"{label}: proof exception_count != 0")

    for tgt_name, tgt in (("proof", proof), ("summary", summary)):
        if "errandLines" in tgt:
            val = tgt["errandLines"]
            if isinstance(val, list):
                r.check(len(val) == len(events), f"{label}: errandLines {tgt_name} != log")
            elif isinstance(val, int):
                r.check(val == len(events), f"{label}: errandLines {tgt_name} != log")
        for key in ("homeReturns", "idleReturns"):
            if isinstance(tgt.get(key), list) and key == "homeReturns":
                r.check(len(tgt[key]) == len(derived), f"{label}: {key} {tgt_name} longueur")

    shots = proof.get("shots")
    if isinstance(shots, list):
        sf["proof_shots"] = shots
        if isinstance(summary.get("screenshots"), int):
            r.check(len(shots) == summary["screenshots"], f"{label}: shots proof != screenshots resume")
        if "screenshotsCount" in summary:
            r.check(len(shots) == summary["screenshotsCount"], f"{label}: shots proof != screenshotsCount")
    return sf


# ---------------------------------------------------------------- verification

def verify_all(step, root):
    errors = []
    facts = {}

    class R:
        def check(self, cond, msg):
            if not cond:
                errors.append(msg)
            return bool(cond)

    r = R()

    def block(label, fn):
        try:
            fn()
        except Exception as exc:
            errors.append(f"{label}: exception {type(exc).__name__}: {exc}")

    proof_dir = root / PROOF_REL
    facts["proof_dir"] = proof_dir

    def verify_manifest():
        man = step["proofManifest"]
        r.check(man.get("root") == PROOF_REL, "manifeste: root different")
        generated = man.get("generatedFiles", [])
        r.check(generated == ["sessions.log"], "manifeste: generatedFiles doit valoir [sessions.log]")
        actual = sorted(p.relative_to(proof_dir).as_posix()
                        for p in proof_dir.rglob("*") if p.is_file())
        for rel in actual:
            if "/" in rel and not rel.startswith("regression/"):
                r.check(False, f"manifeste: sous-dossier inattendu {rel}")
        listed = set(man.get("files", {})) | set(generated)
        for rel in sorted(listed - set(actual)):
            r.check(False, f"manifeste: fichier liste absent du disque {rel}")
        for rel in sorted(set(actual) - listed):
            r.check(False, f"manifeste: fichier present non liste {rel}")
        bad = []
        for rel, meta in man.get("files", {}).items():
            path = proof_dir / rel
            if not path.exists():
                continue
            data = path.read_bytes()
            if len(data) == 0:
                errors.append(f"preuve vide: {rel}")
            if len(data) != meta.get("bytes"):
                bad.append(f"{rel}: taille {len(data)} != {meta.get('bytes')}")
            if sha256_bytes(data) != meta.get("sha256"):
                bad.append(f"{rel}: sha256 different")
            if md5_bytes(data) != meta.get("md5"):
                bad.append(f"{rel}: md5 different")
        for msg in bad[:20]:
            errors.append("manifeste: " + msg)
        if len(bad) > 20:
            errors.append(f"manifeste: {len(bad) - 20} autres incoherences hash/taille")
        root_count = sum("/" not in rel for rel in actual)
        reg_count = sum(rel.startswith("regression/") for rel in actual)
        r.check(man.get("hashedFiles") == len(man.get("files", {})) == len(actual) - len(generated),
                f"manifeste: hashedFiles JSON {man.get('hashedFiles')} / manifeste "
                f"{len(man.get('files', {}))} / disque hors generes {len(actual) - len(generated)}")
        r.check(man.get("rootFiles") == root_count,
                f"manifeste: rootFiles JSON {man.get('rootFiles')} / disque {root_count}")
        r.check(man.get("regressionFiles") == reg_count,
                f"manifeste: regressionFiles JSON {man.get('regressionFiles')} / disque {reg_count}")
        r.check(man.get("totalFiles") == len(actual),
                f"manifeste: totalFiles JSON {man.get('totalFiles')} / disque {len(actual)}")
        r.check(step.get("evidenceFiles") == len(actual), "manifeste: evidenceFiles != fichiers reels")
        r.check(all(not (proof_dir / rel).is_symlink() for rel in actual), "manifeste: lien symbolique dans proof/")
        md5map = {rel: md5_bytes((proof_dir / rel).read_bytes()) for rel in actual}
        exts = Counter(Path(rel).suffix for rel in actual)
        facts.update({
            "manifest": man, "actual_files": actual, "actual_md5": md5map,
            "root_files": root_count, "regression_files": reg_count, "ext_counts": dict(exts),
            "proof_bytes": sum(meta["bytes"] for meta in man.get("files", {}).values()),
            "hashed_files": len(man.get("files", {})), "generated_files": generated,
        })

    def verify_sources_and_builds():
        src = step["sourceSha256"]
        files = {
            "scripts/offline_rebuild/OfflineAI.cs": src["OfflineAI.cs"],
            "scripts/offline_rebuild/OfflineErrands.cs": src["OfflineErrands.cs"],
            "scripts/offline_rebuild/patches.json": src["patches.json"],
        }
        for rel, expected in files.items():
            path = root / rel
            r.check(path.exists(), f"source absente: {rel}")
            if path.exists():
                r.check(sha256_file(path) == expected, f"sha256 source different: {rel}")
        patch_path = root / "scripts/offline_rebuild/patches.json"
        patches = load_json(patch_path) if patch_path.exists() else []
        names = [p.get("name") for p in patches]
        r.check(isinstance(patches, list) and len(patches) == 132 == step["builds"]["patchesAtBuild"],
                f"patches.json: {len(patches)} patches != 132")
        r.check(len(names) == len(set(names)), "patches.json: noms de patches dupliques")
        step_patch_names = [k for k in step.get("patches", {}) if k != "reachNote"]
        r.check(len(step_patch_names) == 5, "patches Etape 17: 5 patches attendus dans le JSON")
        for name in step_patch_names:
            r.check(names.count(name) == 1, f"patch {name} absent ou duplique dans patches.json")

        harness = step["harness"]
        hp = root / harness["errands"]
        r.check(hp.exists(), f"harnais absent: {harness['errands']}")
        if hp.exists():
            r.check(sha256_file(hp) == harness["errandsSha256"], "sha256 harnais different")
            r.check("--cut-on-return" in read_text(hp), "harnais: option --cut-on-return absente")
        pc = step["errandsOnFollow"]["profileCam"]
        cam_src = root / pc["source"]
        r.check(cam_src.exists(), f"source cam absente: {pc['source']}")
        if cam_src.exists():
            r.check(sha256_file(cam_src) == pc["sha256Current"], "sha256 OfflineCam.cs actuel different")
        r.check(pc["sha256"] == step["builds"]["cam"]["previousBuild"]["sourceSha256"],
                "profileCam.sha256 != source du cam precedent")
        r.check(pc["sha256Current"] == pc["sha256"], "profileCam: source OfflineCam.cs modifiee entre les deux passes")

        build_facts = {}
        for profile in ("final", "measurement", "cam"):
            bd = step["builds"][profile]
            report_path = root / bd["report"]
            proof_copy = proof_dir / Path(bd["report"]).name
            r.check(report_path.exists(), f"rapport build absent: {bd['report']}")
            r.check(proof_copy.exists(), f"copie proof absente: {proof_copy.name}")
            if report_path.exists() and proof_copy.exists():
                r.check(report_path.read_bytes() == proof_copy.read_bytes(),
                        f"copie proof differente du rapport racine: {proof_copy.name}")
            rep = load_json(report_path) if report_path.exists() else {}
            r.check(rep.get("status") == "passed" == bd["status"], f"build {profile}: statut")
            r.check(rep.get("build_profile") == profile, f"build {profile}: build_profile")
            r.check(rep.get("generated_at_utc") == bd["generatedAtUtc"], f"build {profile}: date")
            r.check(rep.get("total_errors") == bd["totalErrors"], f"build {profile}: erreurs")
            r.check(rep.get("total_warnings") == bd["totalWarnings"], f"build {profile}: avertissements")
            r.check(rep.get("total_size_bytes") == bd["treeBytes"], f"build {profile}: taille arbre")
            build_dirs = {"final": "linux-build", "measurement": "linux-build-measure", "cam": "linux-build-cam"}
            data_dir = rep.get("data_directory")
            if data_dir:
                r.check(Path(data_dir).name == "StreetsOfRogueLinux_Data"
                        and Path(data_dir).parent.name == build_dirs[profile],
                        f"build {profile}: data_directory {data_dir} hors profil attendu")
            dll_path = (root / "runtime/unity-project" / build_dirs[profile]
                        / "StreetsOfRogueLinux_Data" / "Managed" / "Assembly-CSharp.dll")
            r.check(dll_path.exists(), f"build {profile}: DLL absente {dll_path.relative_to(root)}")
            if dll_path.exists():
                r.check(sha256_file(dll_path) == bd["dllSha256"], f"build {profile}: sha256 DLL")
                r.check(dll_path.stat().st_size == bd["dllBytes"], f"build {profile}: taille DLL")
            if profile == "cam" and "instrumentation" in bd:
                r.check(rep.get("instrumentation") == bd["instrumentation"],
                        "build cam: instrumentation differente du JSON")
            build_facts[profile] = {
                "generatedAtUtc": bd["generatedAtUtc"], "dllSha256": bd["dllSha256"],
                "dllBytes": bd["dllBytes"], "treeBytes": bd["treeBytes"],
                "totalErrors": bd["totalErrors"], "totalWarnings": bd["totalWarnings"],
                "report": bd["report"], "status": rep.get("status"),
            }
        facts["builds"] = build_facts

        launch_rel = step["builds"]["cam"]["launchReport"]
        b_launch = step["builds"].get("launch", {})
        launch_path = root / launch_rel
        launch_copy = proof_dir / Path(launch_rel).name
        r.check(b_launch.get("report") == launch_rel, "lancement cam: builds.launch.report != launchReport")
        r.check(b_launch.get("proofCopy") == f"proof/{launch_copy.name}", "lancement cam: proofCopy")
        r.check(launch_path.exists() and launch_copy.exists(), "rapport de lancement cam absent")
        if launch_path.exists() and launch_copy.exists():
            r.check(launch_path.read_bytes() == launch_copy.read_bytes(),
                    "copie proof du lancement cam differente")
            launch = load_json(launch_path)
            r.check(launch.get("status") == b_launch.get("status") == "passed", "lancement cam: statut")
            r.check(launch.get("generated_at_utc") == b_launch.get("generatedAtUtc"), "lancement cam: date")
            r.check(launch.get("build_profile") == b_launch.get("buildProfile") == "cam", "lancement cam: profil")
            r.check(launch.get("errors") == b_launch.get("errors") == [], "lancement cam: erreurs")
            log_rel = b_launch.get("log", "")
            log_path = (root / log_rel) if log_rel else None
            r.check(bool(log_path and log_path.exists()), f"lancement cam: log absent {log_rel}")
            if log_path and log_path.exists():
                data = log_path.read_bytes()
                r.check(sha256_bytes(data) == b_launch.get("logSha256") == launch.get("log_sha256"),
                        "lancement cam: sha256 du log")
                r.check(len(data) == b_launch.get("logBytes") == launch.get("log_bytes"),
                        "lancement cam: taille du log")
                nlines = len(data.decode("utf-8", errors="replace").splitlines())
                r.check(nlines == b_launch.get("logLineCount") == launch.get("log_line_count"),
                        f"lancement cam: {nlines} lignes du log != JSON")
            r.check(launch.get("log_exists") is True and b_launch.get("logExists") is True,
                    "lancement cam: log_exists")
            exe_rel = b_launch.get("executable", "")
            exe = (root / exe_rel) if exe_rel else None
            r.check(exe_rel == launch.get("executable"), "lancement cam: chemin executable")
            r.check(bool(exe and exe.exists()), "lancement cam: executable absent")
            if exe and exe.exists():
                r.check(sha256_file(exe) == b_launch.get("executableSha256") == launch.get("executable_sha256"),
                        "lancement cam: sha256 executable")

        repairs_proof = proof_dir / "unity-repairs-cam.json"
        repairs_root = root / "reports/unity-repairs-cam.json"
        r.check(repairs_proof.exists() and repairs_root.exists(), "rapport unity-repairs-cam absent")
        if repairs_proof.exists() and repairs_root.exists():
            r.check(repairs_proof.read_bytes() == repairs_root.read_bytes(),
                    "reports/unity-repairs-cam.json different de proof/unity-repairs-cam.json")
            rj = load_json(repairs_proof)
            orb = rj.get("offline_rebuild", {})
            rcam = step["builds"].get("repairs", {}).get("cam", {})
            r.check(rcam.get("report") == "reports/unity-repairs-cam.json"
                    and rcam.get("proofCopy") == "proof/unity-repairs-cam.json",
                    "unity-repairs-cam: chemins de builds.repairs")
            r.check(rj.get("status") == rcam.get("status") == "passed", "unity-repairs-cam: statut")
            r.check(rj.get("build_profile") == rcam.get("buildProfile") == orb.get("build_profile") == "cam",
                    "unity-repairs-cam: profil")
            r.check(orb.get("status") == rcam.get("offlineStatus") == "applied",
                    "unity-repairs-cam: statut applied")
            r.check(orb.get("file_count") == rcam.get("fileCount") == 10
                    and orb.get("patch_count") == rcam.get("patchCount") == 132,
                    "unity-repairs-cam: 10 fichiers / 132 patches attendus")
            ts = rj.get("generated_at_utc")
            r.check(ts == rcam.get("generatedAtUtc")
                    and ts in step["builds"]["completeUnityProject"]
                    and ts in step["builds"]["cam"]["completeUnityProject"],
                    "unity-repairs-cam: timestamp")

        back_proof = proof_dir / "unity-repairs-back-final-cam.json"
        r.check(back_proof.exists(), "rapport unity-repairs-back-final-cam absent")
        if back_proof.exists():
            bj = load_json(back_proof)
            orb = bj.get("offline_rebuild", {})
            b_rep = step["builds"].get("repairs", {}).get("backFinalCam", {})
            r.check(b_rep.get("report") == "reports/unity-repairs-back-final-cam.json"
                    and b_rep.get("proofCopy") == "proof/unity-repairs-back-final-cam.json",
                    "unity-repairs-back: chemins de builds.repairs")
            r.check(bj.get("status") == b_rep.get("status") == "passed", "unity-repairs-back: statut")
            r.check(bj.get("build_profile") == b_rep.get("buildProfile") == orb.get("build_profile") == "final",
                    "unity-repairs-back: profil")
            r.check(orb.get("status") == b_rep.get("offlineStatus") == "applied", "unity-repairs-back: statut applied")
            r.check(orb.get("file_count") == b_rep.get("fileCount") == 9
                    and orb.get("patch_count") == b_rep.get("patchCount") == 132,
                    "unity-repairs-back: 9 fichiers / 132 patches attendus")
            stale = orb.get("stale_profile_files_removed", [])
            r.check("Assets/Scripts/Assembly-CSharp/OfflineCam.cs" in stale
                    and "Assets/Scripts/Assembly-CSharp/OfflineCam.cs.meta" in stale,
                    "unity-repairs-back: OfflineCam.cs non retire")
            ts = bj.get("generated_at_utc")
            r.check(ts == b_rep.get("generatedAtUtc")
                    and ts in step["builds"]["completeUnityProject"],
                    "unity-repairs-back: timestamp")
        for log_name, needle in (("complete-cam.log", "files=10/10 patches=132/132"),
                                 ("complete-back-final-cam.log", "files=9/9 patches=132/132")):
            lp = proof_dir / log_name
            r.check(lp.exists() and needle in read_text(lp), f"{log_name}: {needle} absent")
        prev = step["builds"]["cam"]["previousBuild"]
        r.check(prev.get("dllSha256") != step["builds"]["cam"]["dllSha256"],
                "cam precedent: DLL identique au cam courant")
        facts["prevCam"] = prev

    def capture_files(pattern):
        rx = re.compile(pattern)
        return sorted(f for f in facts["actual_files"] if "/" not in f and rx.fullmatch(f))

    def verify_errands_on():
        summary = step["errandsOn"]
        base = summary.get("proofName", "errands-on")
        sf = analyze_session(r, "errandsOn", proof_dir, base, summary, facts)
        facts["errandsOn"] = sf
        r.check(base == "errands-on", "errandsOn: proofName doit valoir errands-on")
        if not sf.get("proof"):
            return
        captures = capture_files(r"errands-on-\d{2}-[a-z]+\.png")
        groups = md5_groups(captures, facts["actual_md5"])
        sf.update({"captures": captures, "capture_groups": groups})
        r.check(len(captures) == summary["screenshots"],
                f"errandsOn: {len(captures)} captures != {summary['screenshots']}")
        computed = {md5: sorted(names) for md5, names in groups}
        stored = {k: sorted(v) for k, v in summary["screenshotsMd5"].items()}
        r.check(computed == stored, "errandsOn: screenshotsMd5 different du disque")
        r.check(summary["screenshotsIdentical"] is (len(groups) == 1),
                "errandsOn: screenshotsIdentical incoherent")
        shots = sorted(Path(s["path"]).name for s in sf.get("proof_shots", []))
        r.check(shots == captures, "errandsOn: shots du JSON de session != fichiers PNG")

    def verify_errands_off():
        summary = step["errandsOff"]
        base = summary.get("proofName", "errands-off")
        sf = analyze_session(r, "errandsOff", proof_dir, base, summary, facts)
        facts["errandsOff"] = sf
        r.check(base == "errands-off", "errandsOff: proofName doit valoir errands-off")
        if not sf.get("proof"):
            return
        r.check(summary.get("boot") == "errands=0", "errandsOff: boot")
        r.check("errands=0" in sf["proof"].get("boot_prefs_line", ""), "errandsOff: prefs boot")
        r.check(len(sf["events"]) == 0, "errandsOff: evenements [OfflineErrands] presents")
        r.check("[OfflineErrands]" not in sf["log_text"], "errandsOff: trace [OfflineErrands] presente")
        r.check(summary.get("errandLines") == 0 and summary.get("courses") == 0,
                "errandsOff: compteurs resume non nuls")
        val = sf["proof"].get("errandLines")
        r.check(val in (None, 0, []) or (isinstance(val, list) and len(val) == 0),
                "errandsOff: errandLines proof non nul")

    def verify_branches():
        b = step["errandsOnBranches"]
        r.check(isinstance(b.get("command"), str) and bool(b["command"].strip()),
                "branches: commande absente")
        vm = b.get("vendingMachine", {})
        r.check(isinstance(vm, dict) and vm.get("supported") is True,
                "branches.vendingMachine.support")
        for key in ("code", "observed", "harnessNote"):
            r.check(isinstance(vm.get(key), str) and bool(vm[key].strip()),
                    f"branches.vendingMachine.{key} absent")
        r.check(isinstance(vm.get("facts"), list) and len(vm["facts"]) >= 6
                and all(isinstance(x, str) and x.strip() for x in vm.get("facts", [])),
                "branches.vendingMachine.facts incomplet")
        ui = step.get("uiRow5", "")
        r.check(isinstance(ui, str) and bool(ui.strip()), "uiRow5 absent")
        if isinstance(ui, str):
            for tok in ("errands-off-on-return-01-ia-on.png",
                        "-02-ia-off.png", "sor.ai.errands=0"):
                r.check(tok in ui, f"uiRow5: jeton {tok} absent")
        fb = step.get("rules", {}).get("feedback", "")
        use_caps = sorted(f for f in facts["actual_files"]
                          if re.fullmatch(r"errands-on-follow-\d{2}-use\.png", f))
        r.check(isinstance(fb, str) and "Aucun message ni bulle propre" in fb
                and "-use" in fb and bool(use_caps),
                "rules.feedback absent ou incomplet")
        sessions = []
        for x in b["sessions"]:
            base = x["proofName"]
            sf = analyze_session(r, f"branches[{base}]", proof_dir, base, x, facts)
            sessions.append(sf)
            if not sf.get("proof"):
                continue
            r.check(x["session"] == base, f"{base}: session != proofName")
            r.check(x["seedStored"] == x["seed"] - 1, f"{base}: seedStored != seed-1")
            r.check(x["level"] == 10, f"{base}: niveau != 10")
            captures = capture_files(re.escape(base) + r"-\d{2}-[a-z]+\.png")
            groups = md5_groups(captures, facts["actual_md5"])
            sf.update({"captures": captures, "capture_groups": groups})
            r.check(len(captures) == x["screenshots"], f"{base}: captures {len(captures)} != JSON")
            computed = {md5: sorted(names) for md5, names in groups}
            stored = {k: sorted(v) for k, v in x["screenshotsMd5"].items()}
            r.check(computed == stored, f"{base}: screenshotsMd5 different du disque")
            shots = sorted(Path(s["path"]).name for s in sf.get("proof_shots", []))
            r.check(shots == captures, f"{base}: shots proof != fichiers PNG")
        facts["branches"] = sessions
        cov = Counter()
        for sf in [facts.get("errandsOn")] + sessions:
            if not sf or not sf.get("proof"):
                continue
            for ep in sf["episodes"]:
                cov[coverage_key(ep)] += 1
        r.check(dict(cov) == b["coverage"], "branches: couverture differente du calcul")
        expected_cov = step["errandsOn"]["completedEpisodes"] + sum(x["completedEpisodes"] for x in b["sessions"])
        r.check(sum(cov.values()) == expected_cov,
                f"branches: {sum(cov.values())} courses != {expected_cov} (errandsOn + branches)")
        facts["branchesCoverage"] = dict(cov)

    def verify_follow():
        f = step["errandsOnFollow"]
        base = f["session"]
        sf = analyze_session(r, "follow", proof_dir, base, f, facts)
        facts["follow"] = sf
        if not sf.get("proof"):
            return
        captures = capture_files(r"errands-on-follow-\d{2}-[a-z]+\.png")
        r.check(len(captures) == f["screenshotsCount"], "follow: captures != screenshotsCount")
        listed = [s["file"] for s in f["screenshots"]]
        r.check(len(listed) == f["screenshotsCount"], "follow: screenshots du resume != screenshotsCount")
        for frag in listed:
            r.check(frag.startswith("proof/") and (proof_dir / frag[len("proof/"):]).exists(),
                    f"follow: capture listee absente {frag}")
        r.check(sorted(x[len("proof/"):] if x.startswith("proof/") else x for x in listed) == captures,
                "follow: liste des captures differente du disque")
        for shot in f["screenshots"]:
            m = re.search(r"-\d{2}-([a-z]+)\.png$", shot["file"])
            r.check(bool(m) and shot["kind"] == m.group(1), f"follow: kind incoherent {shot['file']}")
        groups = md5_groups(captures, facts["actual_md5"])
        computed = {md5: sorted(names) for md5, names in groups}
        stored = {k: sorted(v) for k, v in f.get("screenshotsMd5", {}).items()}
        r.check(computed == stored, "follow: screenshotsMd5 different du disque")
        r.check(len(groups) == len(f.get("screenshotsMd5", {})),
                f"follow: {len(groups)} md5 distincts != JSON")
        sf.update({"captures": captures, "capture_groups": groups})
        shots = sorted(Path(s["path"]).name for s in sf.get("proof_shots", []))
        r.check(shots == captures, "follow: shots proof != fichiers PNG")
        pc = f["profileCam"]
        for line in pc.get("logs", []):
            r.check(line in sf["log_text"], f"follow: ligne log absente {line}")
        r.check(f"[OfflineCam] follow agent={f['followedAgent']}" in sf["log_text"],
                "follow: ligne follow du civil absent")
        r.check("[OfflineCam] error" not in sf["log_text"], "follow: erreur OfflineCam dans le log")
        r.check(pc.get("sha256Current") == sha256_file(root / pc["source"]),
                "follow: sha256 OfflineCam.cs actuel")
        r.check(pc.get("sha256") == step["builds"]["cam"]["previousBuild"]["sourceSha256"],
                "follow: sha256 OfflineCam.cs historique")

    block("manifeste", verify_manifest)
    block("sources/builds", verify_sources_and_builds)
    block("errandsOn", verify_errands_on)
    block("errandsOff", verify_errands_off)
    block("branches", verify_branches)
    block("follow", verify_follow)

    def verify_off_return():
        o = step["errandsOffOnReturn"]
        base = o["session"]
        sf = analyze_session(r, "offReturn", proof_dir, base, o, facts)
        facts["offReturn"] = sf
        if not sf.get("proof"):
            return
        text = sf["log_text"]
        events = sf["events"]
        out_data, out_rc = parse_out_file(proof_dir / f"{base}.out")
        r.check(out_data == sf["proof"], "offReturn: .out JSON != JSON de session")
        r.check(o.get("outHasRcLine") is True, "offReturn: outHasRcLine doit valoir true")
        r.check(out_rc == o.get("rc") == 0, f"offReturn: rc du .out {out_rc} != 0")
        states = parse_states(text)
        toggles = parse_toggles(text)
        r.check(len(toggles) == 1 and toggles[0]["value"] == "0", "offReturn: bascule unique vers 0 attendue")
        r.check(o.get("toggleCount") == len(toggles) == 1, "offReturn: toggleCount != 1")
        r.check(o.get("optionsLogLine") == "[OfflineOptions] sor.ai.errands=0", "offReturn: optionsLogLine")
        if toggles:
            toggle_idx = toggles[0]["line_index"]
            r.check(toggles[0]["raw"] == o["optionsLogLine"], "offReturn: ligne de bascule != optionsLogLine")
        else:
            toggle_idx = 10 ** 12
        before_events = [e for e in events if e["line_index"] < toggle_idx]
        after_events = [e for e in events if e["line_index"] > toggle_idx]
        r.check(len(events) > 0 and len(events) == o.get("errandLinesTotal"),
                "offReturn: errandLinesTotal != lignes du log")
        r.check(len(before_events) == len(events), "offReturn: trace [OfflineErrands] apres la coupure")
        r.check(len(after_events) == 0 == o.get("traceAfterCut"), "offReturn: traceAfterCut != 0")
        r.check(o.get("traceKindsAfterCut") == [], "offReturn: traceKindsAfterCut non vide")
        kinds = Counter(e["kind"] for e in events)
        r.check(kinds.get("start") == 1 and kinds.get("use") == 1 and kinds.get("done") == 1
                and set(kinds) <= {"start", "move", "use", "done"},
                f"offReturn: kinds {dict(kinds)} != start/move/use/done attendus")
        r.check(dict(kinds) == o.get("errandKindsTotal"), "offReturn: errandKindsTotal != kinds du log")
        for kind in ("idle", "home", "return_timeout", "return_cut", "abort", "skip"):
            r.check(kind not in kinds, f"offReturn: evenement {kind} present")
        for flag in ("idleTraceBeforeToggle", "homeTrace", "returnTimeoutTrace", "returnCutTrace"):
            r.check(o.get(flag) is False, f"offReturn: {flag} doit valoir false")
        states_before = [s for s in states if s["line_index"] < toggle_idx]
        states_after = [s for s in states if s["line_index"] > toggle_idx]
        r.check(bool(states_before), "offReturn: aucun etat avant la bascule")
        r.check(bool(states_after), "offReturn: aucun etat apres la bascule")
        if not states_before or not states_after:
            return
        before = states_before[-1]
        first_after = states_after[0]
        last_state = states_after[-1]
        cut = o["cut"]
        goal = o["goalIdle"]
        compare_state_summary(r, "offReturn.cut.stateBeforeToggle", cut["stateBeforeToggle"], before)
        compare_state_summary(r, "offReturn.cut.stateFirstAfterToggle", cut["stateFirstAfterToggle"], first_after)
        done_ev = next((e for e in events if e["kind"] == "done"), None)
        r.check(done_ev is not None, "offReturn: evenement done absent")
        if done_ev is not None:
            r.check(values_equal(cut["doneT"], done_ev["t"]), "offReturn: cut.doneT != done du log")
            r.check(toggle_idx > done_ev["line_index"], "offReturn: bascule avant done")
        r.check(before["agentActive"] == 1 and before["brain"] == 1 and before["errands"] == 1,
                "offReturn: etat avant bascule non actif")
        r.check(first_after["errands"] == 0, "offReturn: errands != 0 apres bascule")
        r.check(cut.get("activeReturn") is True, "offReturn: cut.activeReturn")
        r.check(cut.get("toggleAfterDone") is True, "offReturn: cut.toggleAfterDone")
        r.check(before["agentActive"] == 1 and (before["dHome"] > 0.6 or before["pathing"] != 0),
                "offReturn: retour non actif avant la bascule")
        walks = [s for s in states_after if s.get("goal") == "Idle"]
        r.check(bool(walks), "offReturn: aucun etat goal=Idle apres la bascule")
        if walks:
            walk = walks[0]
            compare_state_summary(r, "offReturn.goalIdle.walkFirstState", goal["walkFirstState"], walk)
            r.check(walk["pathing"] == 1 and walk["brain"] == 1 and walk["agentActive"] == 0,
                    "offReturn: GoalIdle ne marche pas avec brain=1")
        r.check(any(s.get("goal") == "Idle" and s.get("pathing") == 1 and s.get("brain") == 1
                    for s in states_after), "offReturn: aucun etat de marche GoalIdle (brain=1)")
        terms = [s for s in states_after if s.get("goal") == "Idle" and s.get("pathing") == 0
                 and s.get("agentActive") == 0 and s.get("brain") == 0 and s.get("dHome", 9) <= 0.75]
        r.check(bool(terms), "offReturn: etat terminal GoalIdle absent")
        if terms:
            term = terms[0]
            compare_state_summary(r, "offReturn.goalIdle.terminal", goal["terminal"], term)
            stable = all(s.get("goal") == "Idle" and s.get("pathing") == 0 and s.get("agentActive") == 0
                         and s.get("brain") == 0 and s.get("dHome", 9) <= 0.75
                         for s in states_after if s["line_index"] >= term["line_index"])
            r.check(stable and goal.get("stableDwell") is True, "offReturn: dwell non stable")
            dwell = round(last_state["t"] - term["t"], 2)
            r.check(values_equal(goal.get("dwellSeconds"), dwell),
                    f"offReturn: dwellSeconds {goal.get('dwellSeconds')} != {dwell}")
        r.check(goal.get("stateAfterCount") == len(states_after),
                f"offReturn: stateAfterCount {goal.get('stateAfterCount')} != {len(states_after)}")
        compare_state_summary(r, "offReturn.goalIdle.finalState", goal["finalState"], last_state)
        ep = sf["episodes"][0] if sf["episodes"] else {}
        r.check(bool(ep), "offReturn: episode derive absent")
        if ep:
            r.check(values_equal(ep["doneT"], cut["doneT"]), "offReturn: doneT episode")
            r.check(ep["agent"] == o.get("agent"), "offReturn: agent episode != resume")
            r.check(o.get("agent") == sf["proof"].get("camFollow") == sf["proof"].get("cutAgent"),
                    "offReturn: agent != camFollow/cutAgent")
        proof_off = sf["proof"].get("offcut", {})
        r.check(proof_off.get("toggleCount") == 1 and proof_off.get("toggleLogged") is True,
                "offReturn: offcut proof toggle")
        r.check(proof_off.get("traceAfterToggle") == 0, "offReturn: offcut proof trace apres")
        r.check(proof_off.get("traceKindsAfterToggle") == [], "offReturn: offcut proof kinds apres")
        r.check(proof_off.get("stateBeforeToggle") == cut["stateBeforeToggle"],
                "offReturn: etat avant bascule proof != resume")
        r.check(proof_off.get("stateFirstAfterToggle") == cut["stateFirstAfterToggle"],
                "offReturn: etat apres bascule proof != resume")
        r.check(sf["proof"].get("prefs_after_cut") == o.get("prefsAfterCut"),
                "offReturn: prefs_after_cut proof != resume")
        r.check(sf["proof"].get("log") == o.get("logOrig"), "offReturn: logOrig != log proof")
        r.check(sha256_file(proof_dir / f"{base}.out") == o.get("outSha256"), "offReturn: outSha256")
        r.check(sha256_file(proof_dir / f"{base}.gamescope.log") == o.get("gamescopeLogSha256"),
                "offReturn: gamescopeLogSha256")
        captures = capture_files(r"errands-off-on-return-\d{2}-[a-z-]+\.png")
        r.check(len(captures) == 4 == len(o["screenshots"]), "offReturn: 4 captures attendues")
        names = []
        for item in o["screenshots"]:
            fp = proof_dir / item["file"]
            r.check(fp.exists(), f"offReturn: capture absente {item['file']}")
            if fp.exists():
                data = fp.read_bytes()
                r.check(len(data) == item["bytes"] and sha256_bytes(data) == item["sha256"]
                        and md5_bytes(data) == item["md5"], f"offReturn: hash capture {item['file']}")
                r.check(facts["actual_md5"].get(item["file"]) == item["md5"],
                        f"offReturn: md5 manifeste {item['file']}")
                m = re.match(r"errands-off-on-return-\d{2}-([a-z-]+)\.png$", item["file"])
                r.check(bool(m) and item["kind"] == m.group(1), f"offReturn: kind {item['file']}")
            names.append(item["file"])
        r.check(sorted(names) == captures, "offReturn: captures du resume != disque")
        shots = [Path(s["path"]).name for s in sf.get("proof_shots", [])]
        r.check(shots == names, "offReturn: shots proof != captures du resume")
        r.check(isinstance(o.get("failedAttempts"), list) and o["failedAttempts"],
                "offReturn: failedAttempts manquant")
        sf.update({"captures": captures, "capture_groups": md5_groups(captures, facts["actual_md5"])})

    def verify_probes():
        perf = step["perfProbe"]
        probe_facts = {}
        for mode in ("off", "on"):
            pm = perf[mode]
            base = pm["name"]
            paths = {ext: proof_dir / f"{base}{ext}" for ext in
                     (".game.log", ".json", ".result.json", ".out", ".gamescope.log")}
            for ext, path in paths.items():
                r.check(path.exists(), f"probe {mode}: fichier manquant {base}{ext}")
            if not paths[".game.log"].exists() or not paths[".json"].exists():
                continue
            text = read_text(paths[".game.log"])
            log_sha = sha256_file(paths[".game.log"])
            r.check(log_sha == pm.get("logSha256"), f"probe {mode}: logSha256 different")
            r.check("[OfflineErrands]" not in text, f"probe {mode}: trace [OfflineErrands] presente")
            probej = load_json(paths[".json"])
            r.check(probej.get("build") == "measurement", f"probe {mode}: build != measurement")
            r.check(probej.get("durationSeconds", 0) > 14.9, f"probe {mode}: duree < 15 s")
            r.check(probej.get("sceneStable") is True, f"probe {mode}: scene non stable")
            r.check(probej.get("gcPauseCount") == 0, f"probe {mode}: pause GC")
            r.check(all(v == 0 for v in probej.get("gcCollections", {}).values()),
                    f"probe {mode}: collecte GC")
            for key in ("frames", "fpsAvg", "fps1Low", "frameMsAvg", "frameMsP50", "frameMsP95",
                        "frameMsP99", "frameMsWorst", "gcAllocBytesPerFrame", "gcAllocFrames",
                        "gcAllocMaxBytesInFrame", "gcCollections", "gcPauseCount", "sceneStable",
                        "readyRealtime", "titleExitToReadyMs"):
                if key in pm and key in probej:
                    r.check(values_equal(pm[key], probej[key]), f"probe {mode}: {key} different")
            if not paths[".result.json"].exists() or not paths[".out"].exists():
                continue
            result = load_json(paths[".result.json"])
            out_data, out_rc = parse_out_file(paths[".out"])
            r.check(out_data == result, f"probe {mode}: .out JSON != .result.json")
            r.check(out_rc == 0, f"probe {mode}: rc .out != 0")
            checks = result.get("checks", {})
            r.check(bool(checks) and all(v is True for v in checks.values()),
                    f"probe {mode}: checks faux")
            r.check(result.get("exceptions") == 0, f"probe {mode}: exceptions")
            r.check(result.get("errandLines") == 0, f"probe {mode}: errandLines != 0")
            r.check(result.get("log_sha256") == log_sha, f"probe {mode}: log_sha256 result")
            r.check(values_equal(result.get("loadStart"), pm.get("loadStart")),
                    f"probe {mode}: loadStart")
            r.check(values_equal(result.get("loadEnd"), pm.get("loadEnd")), f"probe {mode}: loadEnd")
            prefs = result.get("prefs", {})
            if mode == "on":
                r.check(prefs.get("sor.ai.errands") == "1", "probe on: prefs errands != 1")
            else:
                r.check(prefs.get("sor.ai.errands", "0") == "0", "probe off: prefs errands != 0")
            game = result.get("game", {})
            if game:
                gstart, gend = game.get("start", {}), game.get("end", {})
                r.check(gstart.get("playerHealth") == 74 and gend.get("playerHealth") == 74,
                        f"probe {mode}: sante joueur != 74")
                r.check(pm.get("playerHP") == [gstart.get("playerHealth"), gend.get("playerHealth")],
                        f"probe {mode}: playerHP != sante du result")
                r.check(values_equal(pm.get("level"), [gstart.get("curLevel"), gend.get("curLevel")]),
                        f"probe {mode}: level != niveau du result")
            probe_facts[mode] = {
                "name": base, "logSha256": log_sha, "fpsAvg": pm["fpsAvg"],
                "fps1Low": pm["fps1Low"], "frames": pm["frames"],
                "log": f"proof/{base}.game.log",
            }
        delta = (perf["on"]["fpsAvg"] / perf["off"]["fpsAvg"] - 1.0) * 100.0
        r.check(f"{delta:.2f} %" in perf.get("note", ""), "perfProbe.note: ecart absent")
        r.check(f"{perf['off']['fpsAvg']:.3f} -> {perf['on']['fpsAvg']:.3f}" in perf.get("note", ""),
                "perfProbe.note: FPS OFF -> ON absents")
        probe_facts["deltaPct"] = round(delta, 2)
        facts["probes"] = probe_facts

    def verify_regression():
        reg = step["regression"]
        mapping = [
            ("step6", "ui", "ui"), ("step6", "legacy", "legacy"),
            ("step6", "greetOn", "greet-on"), ("step6", "greetOff", "greet-off"),
            ("step6", "ambianceOn", "ambiance-on"), ("step6", "ambianceOff", "ambiance-off"),
            ("step5", "corridorOn", "corridor-on"), ("step5", "corridorOff", "corridor-off"),
        ]
        rows = []
        for group, key, base in mapping:
            label = reg[group][key]
            m = re.fullmatch(r"(\d+)/(\d+) rc=(\d+)", label)
            r.check(bool(m), f"regression {base}: libelle {label!r} invalide")
            rp = proof_dir / "regression" / f"{base}.json"
            lp = proof_dir / "regression" / f"{base}.game.log"
            op = proof_dir / "regression" / f"{base}.out"
            for path in (rp, lp, op):
                r.check(path.exists(), f"regression {base}: fichier manquant {path.name}")
            if not rp.exists() or not lp.exists():
                continue
            pj = load_json(rp)
            if op.exists():
                try:
                    out_data, out_rc = parse_out_file(op)
                    r.check(out_data == pj, f"regression {base}: .out JSON != {base}.json")
                    r.check(out_rc == 0, f"regression {base}: rc .out {out_rc} != 0")
                except Exception as exc:
                    r.check(False, f"regression {base}: .out illisible ({exc})")
            checks = pj.get("checks", {})
            passed, total = len([v for v in checks.values() if v is True]), len(checks)
            r.check(all(v is True for v in checks.values()), f"regression {base}: check faux")
            if m:
                r.check((passed, total, int(m.group(3))) == (int(m.group(1)), int(m.group(2)), 0),
                        f"regression {base}: {label} != {passed}/{total} rc=0")
            log_sha = sha256_file(lp)
            r.check(log_sha == reg["logSha256"].get(base), f"regression {base}: logSha256 resume")
            r.check(log_sha == pj.get("log_sha256"), f"regression {base}: log_sha256 JSON")
            exc = pj.get("exception_count", pj.get("exceptionCount", 0))
            r.check(exc == 0, f"regression {base}: exceptions {exc}")
            rows.append({"group": group, "key": key, "name": base, "passed": passed,
                         "total": total, "logSha256": log_sha,
                         "rc": int(m.group(3)) if m else None})
        r.check(reg.get("exceptions") == 0, "regression: exceptions resume")
        r.check(short(step["builds"]["final"]["dllSha256"]) in reg.get("build", ""),
                "regression: build ne cite pas la DLL final")
        facts["regression"] = rows

    def verify_totals():
        sessions = [facts.get("errandsOn"), facts.get("errandsOff")] + facts.get("branches", [])
        sessions += [facts.get("follow"), facts.get("offReturn")]
        sessions = [sf for sf in sessions if sf and sf.get("proof")]
        done = sum(sf["counts"]["done"] for sf in sessions)
        with_home = sum(1 for sf in sessions for ep in sf["episodes"] if ep.get("homeT") is not None)
        timeouts = sum(sf["return_timeouts"] for sf in sessions)
        cuts = sum(len(sf["return_cuts"]) for sf in sessions)
        aborts = sum(sf["abort_count"] for sf in sessions)
        checks_total = sum(sf.get("checks", 0) for sf in sessions)
        r.check(timeouts == 0, f"totaux: {timeouts} return_timeout != 0")
        r.check(cuts == 0, f"totaux: {cuts} return_cut != 0")
        r.check(aborts == 0, f"totaux: {aborts} abort != 0")
        r.check(all("completedEpisodes" in sf["summary"] for sf in sessions),
                "totaux: completedEpisodes absent d'un resume de session")
        r.check(done == sum(sf["summary"].get("completedEpisodes", 0) for sf in sessions),
                f"totaux: {done} courses terminees != somme des resumes")
        r.check(with_home == done - 1, f"totaux: {with_home} retours home != {done - 1} (seule la course !on n'a pas de trace home)")
        r.check(checks_total == sum(sf["summary"].get("checksTotal", 0) for sf in sessions),
                f"totaux: {checks_total} checks errands != somme des resumes")
        on_sessions = [sf for sf in sessions if sf["name"] != "errands-off"]
        full_cov = Counter()
        for sf in on_sessions:
            for ep in sf["episodes"]:
                full_cov[coverage_key(ep)] += 1
        r.check(sum(full_cov.values()) == done, "totaux: couverture complete != courses des sessions ON")
        caps = sum(len(sf.get("captures", [])) for sf in on_sessions)
        reg_png = sum(1 for f in facts["actual_files"]
                      if f.startswith("regression/") and f.endswith(".png"))
        r.check(reg_png == 21, f"totaux: {reg_png} captures regression != 21")
        r.check(caps + reg_png == facts["ext_counts"].get(".png", 0),
                "totaux: PNG sessions + regression != total png")
        r.check(all(facts["ext_counts"].get(ext, 0) > 0 for ext in (".png", ".log", ".json", ".out")),
                f"totaux: extensions {facts['ext_counts']} incompletes")
        reg_checks = sum(row["passed"] for row in facts.get("regression", []))
        r.check(reg_checks == sum(row["total"] for row in facts.get("regression", [])),
                f"totaux: {reg_checks} checks regression != somme des sessions")
        expected_sessions = 4 + len(step["errandsOnBranches"]["sessions"])
        r.check(len(sessions) == expected_sessions,
                f"totaux: {len(sessions)} sessions errands != {expected_sessions}")
        r.check(len(facts.get("regression", [])) == 8, "totaux: 8 sessions regression attendues")
        facts.update({"sessions": sessions, "totals": {
            "courses": done, "withHome": with_home, "returnTimeouts": timeouts,
            "returnCuts": cuts, "aborts": aborts, "checksErrands": checks_total,
            "checksRegression": reg_checks, "capturesSessions": caps,
            "capturesRegression": reg_png, "coverage": dict(sorted(full_cov.items())),
            "branchesCoverage": facts.get("branches") and step["errandsOnBranches"].get("coverage"),
        }})

    def verify_prose_consistency():
        limits = step.get("limits", [])
        r.check(len(limits) == 19, f"limites: {len(limits)} != 19")
        cov_note = step["errandsOnBranches"].get("coverageNote", "")
        tot = facts["totals"]
        branch_total = sum(step["errandsOnBranches"]["coverage"].values())
        follow_done = step["errandsOnFollow"]["completedEpisodes"]
        offret = step["errandsOffOnReturn"]
        offret_s = f"{offret['checksPassed']}/{offret['checksTotal']}"
        r.check(bool(re.search(rf"=\s*{branch_total}\b", cov_note))
                and bool(re.search(rf"total\s+{branch_total + follow_done}\b", cov_note))
                and bool(re.search(rf"=\s*{tot['courses']}\b", cov_note))
                and f"dont {tot['withHome']}" in cov_note,
                "coverageNote: compteurs non recoupes")
        atm_whitelist = ["ATMMachine", "PawnShopMachine", "AmmoDispenser", "CloneMachine",
                         "SlotMachine", "CapsuleMachine", "LoadoutMachine", "AugmentationBooth"]
        on_atm = Counter()
        on_sources = [facts.get("errandsOn")] + list(facts.get("branches", []))
        on_sources += [facts.get("follow", {}), facts.get("offReturn", {})]
        for sf in on_sources:
            if not sf or not sf.get("proof"):
                continue
            for ep in sf.get("episodes", []):
                if ep.get("job") == "UseATM" and ep.get("target"):
                    on_atm[ep["target"].split("#")[0]] += 1
        r.check(set(on_atm) == set(atm_whitelist),
                f"couverture UseATM: {sorted(on_atm)} != liste blanche")
        vm_obs = step["errandsOnBranches"].get("vendingMachine", {}).get("observed", "")
        for tok in atm_whitelist:
            r.check(tok in cov_note, f"coverageNote: cible UseATM {tok} absente")
            r.check(tok in vm_obs, f"vendingMachine.observed: cible UseATM {tok} absente")
        r.check("non observee" not in cov_note and "non observee" not in vm_obs,
                "coverageNote/vendingMachine.observed: cible encore dite non observee")
        b_scope = step["errandsOnBranches"].get("scope", "")
        r.check("#-154970" not in b_scope, "branches.scope: cible de la passe precedente")
        for sf in facts.get("branches", []):
            short = sf["name"].replace("errands-on-branches-", "")
            r.check(short in b_scope, f"branches.scope: session {short} absente")
            for ep in sf.get("episodes", []):
                job = ep.get("job") or ""
                tgt = ep.get("target") or ""
                tname = tgt.split("#")[0]
                r.check(job in b_scope, f"branches.scope: metier {job} absent")
                if job == "GetSupplies":
                    r.check(tgt in b_scope, f"branches.scope: cible GetSupplies {tgt} absente")
                else:
                    r.check(tname in b_scope, f"branches.scope: cible {tname} absente")
        for item in step["errandsOffOnReturn"].get("failedAttempts", []):
            r.check(item.startswith("passe precedente"),
                    "offReturn.failedAttempts: essai anterieur non etiquete")
        lb = step.get("harness", {}).get("levelBranch", "")
        for seed in ("13572468", "13572474", "123456789", "5008", "5048", "5031"):
            r.check(seed in lb, f"harness.levelBranch: graine {seed} absente")
        if len(limits) < 19:
            return
        l2 = limits[2]
        r.check(f"{tot['courses'] - 1} courses terminees hors preuve branche !on" in l2
                and f"dont {tot['withHome']} avec trace home" in l2
                and f"= {tot['courses']} courses terminees" in l2,
                "limits[2]: compteurs de courses non recoupes")
        fore = facts.get("offReturn", {})
        goal = step["errandsOffOnReturn"]["goalIdle"]
        if fore.get("proof"):
            l4 = limits[4]
            for tok in (offret_s, f2(goal["dwellSeconds"]), str(goal["stateAfterCount"]),
                        f2(goal["terminal"]["dHome"])):
                r.check(tok in l4, f"limits[4]: valeur calculee {tok} absente")
        l12 = limits[12]
        for tok in ("errands-off-on-return", "28 dec", "ligne 5", "Petites envies des civils"):
            r.check(tok in l12, f"limits[12]: jeton {tok} absent")
        perf = step["perfProbe"]
        off_fps, on_fps = perf["off"]["fpsAvg"], perf["on"]["fpsAvg"]
        delta = (on_fps / off_fps - 1.0) * 100.0
        l13 = limits[13]
        for tok in ("0 GC", "0 pause", f2(delta),
                    f"{off_fps:.3f}".replace(".", ","), f"{on_fps:.3f}".replace(".", ",")):
            r.check(tok in l13, f"limits[13]: valeur PerfProbe {tok} absente")
        pnote = perf.get("note", "")
        for tok in (f"{delta:.2f}", f"{off_fps:.3f}", f"{on_fps:.3f}"):
            r.check(tok in pnote, f"perfProbe.note: valeur {tok} absente")
        l17 = limits[17]
        for profile, label in (("final", "final"), ("measurement", "mesure"), ("cam", "cam")):
            tok = f"{step['builds'][profile]['totalWarnings']} ({label}"
            r.check(tok in l17, f"limits[17]: avertissements {tok} absents")
        prev_tok = f"cam precedent {step['builds']['cam']['previousBuild']['totalWarnings']}"
        r.check(prev_tok in l17, f"limits[17]: {prev_tok} absent")
        f = facts.get("follow", {})
        if f.get("proof"):
            fnote = f["summary"].get("note", "")
            r.check(f"{len(f['capture_groups'])} md5 distincts" in fnote,
                    "follow.note: nombre de md5 absent")
            for md5, names in f["capture_groups"]:
                if len(names) > 1:
                    tok = f"{md5[:8]}... x{len(names)}"
                    r.check(tok in fnote, f"follow.note: {tok} absent")
        l1 = limits[1]
        all_groups = list(facts.get("errandsOn", {}).get("capture_groups", []))
        for sf in facts.get("branches", []):
            all_groups += list(sf.get("capture_groups", []))
        for md5, names in all_groups:
            if len(names) > 1:
                tok = f"{md5[:8]}... x{len(names)}"
                r.check(tok in l1, f"limits[1]: groupe md5 {tok} absent")
        l18 = limits[18]
        for tok in ("errands-off-on-return", ".out", "rc=0", f"{offret['checksPassed']}/{offret['checksTotal']}"):
            r.check(tok in l18, f"limits[18]: jeton {tok} absent")

    def verify_metadata_and_stale_json():
        gen = step["docsGenerator"]
        r.check(gen.get("script") == SCRIPT_REL, "docsGenerator.script different")
        r.check(gen.get("jsonSource") == JSON_REL and gen.get("jsonKey") == JSON_KEY,
                "docsGenerator.jsonSource/jsonKey")
        r.check((root / SCRIPT_REL).exists(), "docsGenerator: script absent")
        r.check(" --check" in gen.get("commandCheck", "") and SCRIPT_REL in gen.get("commandCheck", ""),
                "docsGenerator.commandCheck")
        r.check(" --refresh-manifest" in gen.get("commandRefresh", ""), "docsGenerator.commandRefresh")
        r.check(gen.get("generatedMarker") == "generate_docs.py", "docsGenerator.generatedMarker")
        r.check((root / AGGREGATES_REL).exists(), "agregats derives: script absent")
        r.check(any("generate_proof_aggregates.py" in c and "--check" in c
                    for c in gen.get("checks", [])),
                "docsGenerator.checks: generate_proof_aggregates.py --check absent")
        r.check(step["harness"].get("errands") == EVIDENCE_REL + "/errands_harness.py",
                "harness.errands: chemin")

        def walk(obj, path=""):
            if isinstance(obj, dict):
                for key, val in obj.items():
                    yield from walk(val, f"{path}.{key}" if path else key)
            elif isinstance(obj, list):
                for idx, val in enumerate(obj):
                    yield from walk(val, f"{path}[{idx}]")
            elif isinstance(obj, str):
                yield path, obj

        for path, text in walk(step):
            for pat, desc in STALE_PATTERNS:
                if re.search(pat, text, re.I):
                    errors.append(f"JSON {path}: mention perimee ({desc}): {text[:160]!r}")
                    break

    def verify_derived_aggregates():
        path = root / AGGREGATES_REL
        r.check(path.exists(), f"agregats derives: script absent ({AGGREGATES_REL})")
        if not path.exists():
            return
        import importlib.util
        old = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            spec = importlib.util.spec_from_file_location("generate_proof_aggregates", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        finally:
            sys.dont_write_bytecode = old
        errs, _ = mod.verify_aggregates(step, root)
        for msg in errs:
            r.check(False, "agregats derives: " + msg)

    block("offReturn", verify_off_return)
    block("probes", verify_probes)
    block("regression", verify_regression)
    block("totaux", verify_totals)
    block("prose", verify_prose_consistency)
    block("metadata/stale JSON", verify_metadata_and_stale_json)
    block("agregats derives", verify_derived_aggregates)
    return errors, facts


# ---------------------------------------------------------------- rendu : briques

def episode_table(episodes):
    lines = [
        "| # | Civil | Course | Cible | start (s) | d (u) | use (s) | useD (u) | done (s) | idle (s) | home (s) / dHome / pathing | avance (u) |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for idx, ep in enumerate(episodes, 1):
        idle = f3(ep["idleT"]) if ep.get("idleT") is not None else "—"
        if ep.get("homeT") is not None:
            home = f"{f3(ep['homeT'])} / {f2(ep['homeDHome'])} u / pathing {ep['homePathing']}"
        elif ep.get("idleT") is not None:
            home = "— (retour coupé)"
        else:
            home = "— (GoalIdle)"
        moved = f3(ep["moved"]) if ep.get("moved") is not None else "—"
        lines.append(
            f"| {idx} | `{ep['agent']}` | `{ep['job']}` | `{ep['target']}` | "
            f"{f3(ep['startT'])} | {f2(ep['startD'])} | "
            f"{f3(ep['useT']) if ep.get('useT') is not None else '—'} | "
            f"{f2(ep['useD']) if ep.get('useD') is not None else '—'} | "
            f"{f3(ep['doneT']) if ep.get('doneT') is not None else '—'} | {idle} | {home} | {moved} |")
    return "\n".join(lines)


def episode_log_line(ep, idx, offcut=False):
    line = (f"  {idx}. {ep['agent']} {ep['job']} -> {ep['target']} : "
            f"start {f3(ep['startT'])} d {f2(ep['startD'])}")
    parts = []
    if ep.get("useT") is not None:
        parts.append(f"use {f3(ep['useT'])} d {f2(ep['useD'])}")
    if ep.get("doneT") is not None:
        parts.append(f"done {f3(ep['doneT'])}")
    if ep.get("idleT") is not None:
        parts.append(f"idle {f3(ep['idleT'])} dHome {f2(ep['idleDHome'])}")
    if ep.get("homeT") is not None:
        parts.append(f"home {f3(ep['homeT'])} dHome {f2(ep['homeDHome'])} pathing {ep['homePathing']}")
    elif offcut:
        parts.append("retour GoalIdle apres coupure (pas de trace idle/home)")
    if parts:
        line += " ; " + " ; ".join(parts)
    if ep.get("moved") is not None:
        line += f" ; avance {f3(ep['moved'])}"
    return line


def counts_text(counts):
    return (f"starts={counts['starts']} uses={counts['uses']} done={counts['done']} "
            f"aborts={counts['aborts']} idle={counts['idle']} home={counts['home']} "
            f"return_timeout={counts['returnTimeouts']} return_cut={counts['returnCuts']} "
            f"skip={counts['skips']} move={counts['moves']} lastCount={counts['lastCount']}")


def gaps_lines(sf):
    if not sf.get("episodes"):
        return ["ecarts globaux entre start : aucun (0 course)", "cooldown meme civil : aucun (0 course)"]
    gaps = sf.get("globalGaps", [])
    if gaps:
        g = " / ".join(f3(x) for x in gaps) + " s"
    else:
        g = "aucun (une seule course)"
    ag = sf.get("agentGaps", {})
    if ag:
        c = " ; ".join(f"{agent} " + " / ".join(f3(x) for x in vals) + " s" for agent, vals in ag.items())
    else:
        c = "aucun (un seul episode par civil)"
    return [f"ecarts globaux entre start : {g}", f"cooldown meme civil : {c}"]


def skip_lines(sf):
    skips = sf.get("skips", [])
    if not skips:
        return ["skip : aucun"]
    return [f"skip : {s}" for s in skips]


def branch_line(facts):
    b = facts.get("branchesCoverage") or facts.get("totals", {}).get("branchesCoverage") or {}
    order = ["UseToilet", "GetDrink", "GetSupplies", "GetDrugs", "UseATM_ATMMachine",
             "UseATM_PawnShopMachine", "UseATM_AmmoDispenser", "UseATM_CloneMachine",
             "UseATM_SlotMachine", "UseATM_CapsuleMachine", "UseATM_LoadoutMachine",
             "UseATM_AugmentationBooth"]
    parts = [f"{k} {b[k]}" for k in order if k in b]
    return ", ".join(parts)


def branch_fidelity_bullets(step):
    b = step["errandsOnBranches"]
    vm = b["vendingMachine"]
    out = [
        f"**Commande des branches** : `{b['command']}`.",
        f"**Ligne 5 de la page IA** : {step['uiRow5']}.",
        f"**Distributeurs (`VendingMachine`)** : supported=`{str(vm['supported']).lower()}` ; {vm['code']}.",
    ]
    for idx, fact in enumerate(vm["facts"], 1):
        out.append(f"**Distributeurs — fait {idx}** : {fact}.")
    out.append(f"**Distributeurs — observé en jeu** : {vm['observed']}.")
    out.append(f"**Distributeurs — harnais** : {vm['harnessNote']}.")
    return out


def sessions_log_session_block(sf, desc, command=None, note_keys=(), offcut=False):
    s = sf["summary"]
    proof = sf["proof"]
    name = sf["name"]
    lines = [f"=== {name} ({desc})",
             f"rc={s.get('rc', 0)} {name} ({sf.get('checks')}/{sf.get('checks')})"]
    if command:
        lines.append(f"commande : {command}")
    level_line = proof.get("level_line") or s.get("levelLine") or ""
    theme_line = proof.get("theme_line") or s.get("themeLine") or ""
    lines.append(f"niveau : {level_line} ; theme : {theme_line} ; "
                 f"savePatchOffset : {proof.get('savePatchOffset', s.get('savePatchOffset', 'n/a'))} ; "
                 f"loadAtStart : {proof.get('loadAtStart', 'n/a')}")
    prefs = proof.get("boot_prefs_line") or s.get("prefs") or s.get("prefsLine") or s.get("prefsBoot") or "n/a"
    lines.append(f"prefs : {prefs}")
    if "boot" in s:
        lines.append(f"boot : {s['boot']} ; errandLines : {s.get('errandLines', 0)} ; courses : {s.get('courses', 0)}")
    lines.append(f"counts : {counts_text(sf['counts'])}")
    if sf["episodes"]:
        lines.append(f"courses ({len(sf['episodes'])}) :")
        lines.extend(episode_log_line(ep, i, offcut=offcut) for i, ep in enumerate(sf["episodes"], 1))
    else:
        lines.append("courses (0) : aucune")
    lines.extend(gaps_lines(sf))
    lines.append(f"useChecks : {sf['use_text']}")
    lines.extend(skip_lines(sf))
    lines.append(f"branches observees : {', '.join(sf['branchesTrue']) if sf['branchesTrue'] else 'aucune'}")
    groups = sf.get("capture_groups", [])
    if groups:
        lines.append(f"captures : {sum(len(n) for _, n in groups)} (md5) :")
        lines.extend(md5_block(groups))
    else:
        lines.append("captures : 0")
    for key in note_keys:
        val = s.get(key) or proof.get(key)
        if isinstance(val, str) and val:
            lines.append(log_wrap(f"{key} : ", val))
    lines.append(f"log : proof/{name}.game.log sha256 {sf['log_sha256']}")
    return lines


def sessions_log_off_return(sf, o):
    lines = [
        f"=== errands-off-on-return (profil cam avec sonde SOR_CAM_STATE, niveau {o['level']}, graine {o['seed']}, {int(sf['proof'].get('waitSeconds', 70))} s ; {o['levelLine']} ; {o['themeLine']} ; coupure F1 ligne 5 pendant le retour actif)",
        f"commande : {o['command']}",
        f"build : {o['build']}",
        f"rc={o['rc']} errands-off-on-return ({o['checksPassed']}/{o['checksTotal']})",
        f"prefs boot : {o['prefsBoot']}",
        f"prefs apres coupure : sor.ai.classic={o['prefsAfterCut'].get('sor.ai.classic')} sor.ai.errands={o['prefsAfterCut'].get('sor.ai.errands')} ; ligne log : {o['optionsLogLine']} (occurrences : {o['toggleCount']})",
        f"counts proof : {counts_text(sf['counts'])}",
        episode_log_line(sf["episodes"][0], 1, offcut=True),
        f"etat avant bascule : t={f3(o['cut']['stateBeforeToggle']['t'])} pos={o['cut']['stateBeforeToggle']['pos']} dHome={f2(o['cut']['stateBeforeToggle']['dHome'])} u goal={o['cut']['stateBeforeToggle']['goal']} pathing={o['cut']['stateBeforeToggle']['pathing']} agentActive={o['cut']['stateBeforeToggle']['agentActive']} brain={o['cut']['stateBeforeToggle']['brain']} errands={o['cut']['stateBeforeToggle']['errands']}",
        f"premier etat apres bascule : t={f3(o['cut']['stateFirstAfterToggle']['t'])} pos={o['cut']['stateFirstAfterToggle']['pos']} dHome={f2(o['cut']['stateFirstAfterToggle']['dHome'])} u goal={o['cut']['stateFirstAfterToggle']['goal']} pathing={o['cut']['stateFirstAfterToggle']['pathing']} agentActive={o['cut']['stateFirstAfterToggle']['agentActive']} brain={o['cut']['stateFirstAfterToggle']['brain']} errands={o['cut']['stateFirstAfterToggle']['errands']}",
        f"GoalIdle marche : t={f3(o['goalIdle']['walkFirstState']['t'])} pos={o['goalIdle']['walkFirstState']['pos']} dHome={f2(o['goalIdle']['walkFirstState']['dHome'])} u goal={o['goalIdle']['walkFirstState']['goal']} pathing={o['goalIdle']['walkFirstState']['pathing']} agentActive={o['goalIdle']['walkFirstState']['agentActive']} brain={o['goalIdle']['walkFirstState']['brain']} errands={o['goalIdle']['walkFirstState']['errands']}",
        f"GoalIdle terminal : t={f3(o['goalIdle']['terminal']['t'])} pos={o['goalIdle']['terminal']['pos']} dHome={f2(o['goalIdle']['terminal']['dHome'])} u goal={o['goalIdle']['terminal']['goal']} pathing={o['goalIdle']['terminal']['pathing']} agentActive={o['goalIdle']['terminal']['agentActive']} brain={o['goalIdle']['terminal']['brain']} errands={o['goalIdle']['terminal']['errands']}",
        f"etat final : t={f3(o['goalIdle']['finalState']['t'])} dHome={f2(o['goalIdle']['finalState']['dHome'])} u goal={o['goalIdle']['finalState']['goal']} pathing={o['goalIdle']['finalState']['pathing']} agentActive={o['goalIdle']['finalState']['agentActive']} brain={o['goalIdle']['finalState']['brain']} errands={o['goalIdle']['finalState']['errands']} ; stable {f2(o['goalIdle']['dwellSeconds'])} s ({o['goalIdle']['stateAfterCount']} etats apres bascule)",
        f"trace apres coupure : {o['traceAfterCut']} ligne [OfflineErrands] ; kinds apres : {o['traceKindsAfterCut']} ; total lignes : {o['errandLinesTotal']}",
        f"idle avant bascule : {o['idleTraceBeforeToggle']} ; home : {o['homeTrace']} ; return_timeout : {o['returnTimeoutTrace']} ; return_cut : {o['returnCutTrace']}",
        log_wrap("checks offcut : ", ", ".join(f"{k}=true" for k in o["checks"])),
        f"captures : {len(o['screenshots'])} (sha256 + md5 + taille dans le JSON) :",
    ]
    for item in o["screenshots"]:
        lines.append(f"  {item['sha256']}  md5 {item['md5']}  {item['bytes']} o  {item['file']}")
    lines.append(f"log : proof/errands-off-on-return.game.log sha256 {o['logSha256']}")
    lines.append(f"out : proof/errands-off-on-return.out sha256 {o['outSha256']} ; gamescope : proof/errands-off-on-return.gamescope.log sha256 {o['gamescopeLogSha256']}")
    lines.append(f"rc : {o['rc']} ; .out avec ligne rc=0 (outHasRcLine={str(o.get('outHasRcLine')).lower()}) ; {o['checksPassed']}/{o['checksTotal']} checks du JSON de session tous vrais")
    for item in o.get("failedAttempts", []):
        lines.append(log_wrap("essai ecarte : ", item))
    lines.append(log_wrap("note : ", o['note']))
    return lines


def sessions_log_probes(step, facts):
    perf = step["perfProbe"]
    lines = ["=== PerfProbe (build measurement, 15 s par mode)"]
    for mode, label in (("off", "OFF"), ("on", "ON")):
        pm = perf[mode]
        lsha = facts["probes"][mode]["logSha256"]
        lines.append(
            f"{label} {pm['name']} : fpsAvg {pm['fpsAvg']:.3f} ; fps1Low {pm['fps1Low']:.3f} ; "
            f"frames {pm['frames']} ; frameMsAvg {pm['frameMsAvg']} p50 {pm['frameMsP50']} "
            f"p95 {pm['frameMsP95']} p99 {pm['frameMsP99']} worst {pm['frameMsWorst']} ; "
            f"gcAllocBytesPerFrame {pm['gcAllocBytesPerFrame']} ; gcPauseCount {pm['gcPauseCount']} ; "
            f"sceneStable {pm['sceneStable']} ; errandLines {pm['errandLines']} ; "
            f"log proof/{pm['name']}.game.log sha256 {lsha}")
        lines.append(f"  loadStart {pm['loadStart']} ; loadEnd {pm['loadEnd']} ; prefs off/on verifies")
        lines.append(f"  readyRealtime {pm['readyRealtime']:.3f} s ; titleExitToReadyMs {pm['titleExitToReadyMs']:.3f} ms ; playerHP {pm['playerHP']} ; level {pm['level']}")
    delta = facts["probes"]["deltaPct"]
    lines.append(f"ecart ON/OFF : {f2(delta)} % ({perf['off']['fpsAvg']:.3f} -> {perf['on']['fpsAvg']:.3f} FPS) ; 0 GC et 0 pause dans les deux modes")
    lines.append(log_wrap("note : ", perf['note']))
    return lines


def sessions_log_regression(step, facts):
    reg = step["regression"]
    lines = [f"=== Regression etapes 6 et 5 (build final 132 patches, DLL {short(step['builds']['final']['dllSha256'])} ; {reg['build']})"]
    for row in facts["regression"]:
        lines.append(
            f"{row['group']} {row['key']} ({row['name']}) : {row['passed']}/{row['total']} rc={row['rc']} ; "
            f"log proof/regression/{row['name']}.game.log sha256 {row['logSha256']}")
    lines.append(f"exceptions : {reg['exceptions']} ; note : {reg['note']}")
    return lines


def sessions_log_branch_section(step):
    o = step["errandsOffOnReturn"]
    lines = [
        "=== Branche !on (code et preuve en jeu, 27-28 dec. 2026)",
        log_wrap("code : ", "logique errands extraite dans scripts/offline_rebuild/OfflineErrands.cs (classe statique, etat encapsule dans une instance privee State) ; unique methode d annulation du cas !on : CancelForDisabled() (course active abandonnee disabled, retour relache, ReturnLogged = false, sans toucher agentActive ni tracer) ; GoalIdle termine le retour (brain=1, goal Idle, pathing=1), BrainUpdate vanilla passe agentActive a 0 avec le goal Idle ; etat final pathing=0, agentActive=0, brain=0."),
        log_wrap("preuve en jeu : ", f"errands-off-on-return (28 dec. 2026) ; 1 clic ligne 5 Oui -> Non a t={f3(o['cut']['stateBeforeToggle']['t'])} pendant un retour actif (dHome={f2(o['cut']['stateBeforeToggle']['dHome'])} u, agentActive=1, brain=1, errands=1) ; 0 ligne [OfflineErrands] apres la coupure ; GoalIdle marche des t={f3(o['goalIdle']['walkFirstState']['t'])} (pathing=1, brain=1, agentActive=0) ; terminal t={f3(o['goalIdle']['terminal']['t'])} dHome={f2(o['goalIdle']['terminal']['dHome'])} u pathing=0 agentActive=0 brain=0 ; stable {f2(o['goalIdle']['dwellSeconds'])} s ({o['goalIdle']['stateAfterCount']} etats) ; {o['checksPassed']}/{o['checksTotal']} checks, rc={o['rc']}."),
        log_wrap("comportement OFF et !on : ", step["offBehaviour"]),
        log_wrap("retour joueur : ", step["rules"]["feedback"]),
    ]
    for item in branch_fidelity_bullets(step):
        lines.append(log_wrap("info : ", item.replace("**", "")))
    for item in o.get("failedAttempts", []):
        lines.append(log_wrap("essai ecarte : ", item))
    return lines


def sessions_log_generator(step, facts):
    gen = step["docsGenerator"]
    man = facts["manifest"]
    tot = facts["totals"]
    lines = [
        "=== Generateur de documents (generate_docs.py)",
        f"source : {gen['jsonSource']} (cle {gen['jsonKey']}) ; script : {gen['script']}",
        f"commandes : ecriture = {gen['commandWrite']} ; verification = {gen['commandCheck']} ; manifeste = {gen['commandRefresh']}",
        "sorties : " + " ; ".join(gen["outputs"]),
        f"manifeste proof/ : {man['hashedFiles']} fichiers haches (SHA256 + MD5 + taille) + {', '.join(man['generatedFiles'])} genere ; total {man['totalFiles']} fichiers ({man['rootFiles']} racine + {man['regressionFiles']} regression) ; {facts['ext_counts'].get('.png', 0)} png, {facts['ext_counts'].get('.log', 0)} log, {facts['ext_counts'].get('.json', 0)} json, {facts['ext_counts'].get('.out', 0)} out ; {fmt_int(facts['proof_bytes'])} octets",
        f"verification : 0 erreur ; {len(facts['sessions'])} sessions errands ({tot['checksErrands']}/{tot['checksErrands']} checks), {len(facts.get('regression', []))} sessions regression ({tot['checksRegression']}/{tot['checksRegression']} checks), {tot['courses']} courses terminees dont {tot['withHome']} avec trace home, 0 return_timeout, 0 return_cut, 0 abort",
        "controles :",
    ]
    lines.extend(md_sub_bullet(c, width=160) for c in gen["checks"])
    lines.append(f"marqueur de generation : {gen['generatedMarker']}")
    return lines


def render_sessions_log(step, facts):
    tot = facts["totals"]
    man = facts["manifest"]
    b = step["builds"]
    branch_total = sum(step["errandsOnBranches"]["coverage"].values())
    follow_done = len(facts["follow"]["episodes"])
    lines = [
        "Etape 7 - petites envies des civils (sor.ai.errands) - DOCUMENT GENERE depuis reports/offline-rebuild-proof.json (cle aiErrandsStep7) par reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py ; ne pas modifier a la main ; controle : python3 reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py --check",
        f"Date : {step['date']} ; manifeste : {man['hashedFiles']} fichiers haches SHA256+MD5+taille + sessions.log genere ; {man['totalFiles']} preuves ({man['rootFiles']} racine + {man['regressionFiles']} regression)",
        f"Source de jeu : scripts/offline_rebuild/OfflineAI.cs sha256 {step['sourceSha256']['OfflineAI.cs']} ; scripts/offline_rebuild/OfflineErrands.cs sha256 {step['sourceSha256']['OfflineErrands.cs']} (module extrait, etat encapsule, CancelForDisabled) ; scripts/offline_rebuild/patches.json sha256 {step['sourceSha256']['patches.json']} ({b['patchesAtBuild']} patches, 5 patches errands adaptes vers OfflineErrands)",
        f"Harnais : {step['harness']['errands']} sha256 {step['harness']['errandsSha256']} (option --cut-on-return ; passe 28 dec. 2026)",
        f"Builds : final {b['final']['generatedAtUtc']} DLL {b['final']['dllSha256']} ({b['final']['totalErrors']} err / {b['final']['totalWarnings']} warn)",
        f"         mesure {b['measurement']['generatedAtUtc']} DLL {b['measurement']['dllSha256']} ({b['measurement']['totalErrors']} err / {b['measurement']['totalWarnings']} warn)",
        f"         cam {b['cam']['generatedAtUtc']} DLL {b['cam']['dllSha256']} ({b['cam']['totalErrors']} err / {b['cam']['totalWarnings']} warn ; sonde SOR_CAM_STATE, source OfflineCam.cs {short(step['errandsOnFollow']['profileCam']['sha256Current'])})",
        f"         cam precedent {b['cam']['previousBuild']['generatedAtUtc']} DLL {b['cam']['previousBuild']['dllSha256']} ({b['cam']['previousBuild']['totalWarnings']} warn, source {short(b['cam']['previousBuild']['sourceSha256'])} : passe precedente, remplace par le cam courant, meme source OfflineCam.cs)",
        "Sessions enregistrees dans /tmp/errands17/proof ; sandbox supprime apres copie dans proof/ ; les champs log des JSON et .out gardent ce chemin.",
        f"Build des sessions errands-on / off / branches / regression : final ({short(b['final']['dllSha256'])}). Build de errands-on-follow : cam courant ({short(b['cam']['dllSha256'])}). Build de errands-off-on-return : cam courant avec sonde ({short(b['cam']['dllSha256'])}). Builds final, mesure et cam refaits le 28 dec. 2026 ; source OfflineAI.cs extraite vers OfflineErrands.cs et patches.json adapte (5 patches, 132).",
        f"Couverture : {tot['courses']} courses terminees (dont {tot['withHome']} avec trace home ; errands-off-on-return terminee par GoalIdle apres coupure, sans trace home) ; 0 return_timeout, 0 return_cut, 0 abort ; couverture details : {branch_line(facts)} ; {branch_total} courses errandsOn + branches, +{follow_done} follow, +1 preuve !on = {tot['courses']}.",
        "",
    ]
    on = facts["errandsOn"]
    lines += sessions_log_session_block(
        on, "niveau 2 patche, triple curLevel 6->1, 150 s",
        note_keys=("screenshotsNote", "playerNote"))
    lines.append(f"session : {on['summary'].get('session', 'n/a')} ; run : {on['summary'].get('run', 'n/a')}")
    lines.append("")
    off = facts["errandsOff"]
    lines += sessions_log_session_block(off, "niveau 2 patche, 45 s",
                                       note_keys=("note",))
    lines.append(f"run : {off['summary'].get('run', 'n/a')}")
    lines.append("")
    for sf in facts["branches"]:
        s = sf["summary"]
        desc = f"niveau {s['level']}, theme 3 Downtown, graine {s['seed']}, {int(s['waitSeconds'])} s, build final"
        lines += sessions_log_session_block(sf, desc)
        lines.append(f"options : run --mode on --level {s['level']} --seed {s['seed']} --wait {int(s['waitSeconds'])} --name {sf['name']}")
        lines.append("")
    follow = facts["follow"]
    sf_sum = follow["summary"]
    lines += sessions_log_session_block(
        follow, f"profil cam (Hobo suivi), niveau {sf_sum['level']}, graine {sf_sum['seed']}, 170 s, build cam courant",
        command=sf_sum.get("command"), note_keys=("note",))
    lines.append(f"profil cam : source {step['errandsOnFollow']['profileCam']['source']} sha256 {step['errandsOnFollow']['profileCam']['sha256Current']} (meme source que la passe precedente, sha256 {step['errandsOnFollow']['profileCam']['sha256']}) ; build cam courant DLL {short(b['cam']['dllSha256'])} ; suivi {follow['summary']['followedAgent']} ; {follow['summary']['profileCam'].get('mechanism', '')}")
    lines.append("")
    lines += sessions_log_off_return(facts["offReturn"], step["errandsOffOnReturn"])
    lines.append("")
    lines += sessions_log_probes(step, facts)
    lines.append("")
    lines += sessions_log_regression(step, facts)
    lines.append("")
    lines += sessions_log_branch_section(step)
    lines.append("")
    lines += sessions_log_generator(step, facts)
    lines.append("")
    lines.append("=== Divers")
    lines.append(log_wrap("Audit : ", step['audit']))
    for item in step["filesChanged"]:
        lines.append(log_wrap("Fichier modifie : ", item))
    for item in step["limits"]:
        lines.append(log_wrap("Limite : ", item))
    lines.append("FIN DU JOURNAL GENERE - generate_docs.py --check doit renvoyer 0")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- rendu : README

def readme_session_section(sf, title_level, title, note_keys=(), intro=None, extra=()):
    s = sf["summary"]
    proof = sf["proof"]
    name = sf["name"]
    lines = [f"{'#' * title_level} {title}", ""]
    if intro:
        lines.append(intro)
        lines.append("")
    level = proof.get("level", s.get("level", "n/a"))
    seed = proof.get("seed", s.get("seed"))
    wait = proof.get("waitSeconds", s.get("waitSeconds", "n/a"))
    build = proof.get("build", s.get("build", "n/a"))
    n_ep = len(sf["episodes"])
    ep_txt = f"{n_ep} course{'s' if n_ep > 1 else ''} terminée{'s' if n_ep > 1 else ''}"
    lines.append(
        f"- **Bilan** : rc={s.get('rc', 0)} ; checks **{sf.get('checks')}/{sf.get('checks')}** ; "
        f"**{ep_txt}** ; niveau {level} ; "
        f"graine {seed if seed is not None else '—'} ; {int(wait) if isinstance(wait, (int, float)) else wait} s ; build `{build}`.")
    lines.append(f"- **Compteurs** : `{counts_text(sf['counts'])}`.")
    if s.get("boot"):
        lines.append(f"- **Boot** : `{s['boot']}` ; 0 ligne `[OfflineErrands]` ; 0 course.")
    lines.append("")
    if sf["episodes"]:
        lines.append(episode_table(sf["episodes"]))
        lines.append("")
        lines.append(md_bullet("**Écarts** : " + (" / ".join(f3(x) + " s" for x in sf["globalGaps"]) or "aucun (une seule course)") + "."))
        ag = sf.get("agentGaps", {})
        if ag:
            lines.append(md_bullet("**Cooldown par civil** : " + " ; ".join(f"`{a}` " + " / ".join(f3(x) for x in v) + " s" for a, v in ag.items()) + "."))
        lines.append(md_bullet(f"**useChecks** : {sf['use_text']}."))
        if sf["branchesTrue"]:
            lines.append(md_bullet("**Branches observées** : " + ", ".join(f"`{b}`" for b in sf["branchesTrue"]) + "."))
    if sf.get("skips"):
        lines.append("- **Skips** :")
        for sk in sf["skips"]:
            lines.append(f"  - `{sk}`")
    elif sf["episodes"]:
        lines.append("- **Skips** : aucun.")
    for line in extra:
        lines.append(line)
    groups = sf.get("capture_groups", [])
    if groups:
        lines.append(md_bullet(f"**Captures** : {md5_brief(groups)}."))
    else:
        lines.append(md_bullet("**Captures** : 0."))
    for key in note_keys:
        val = s.get(key) or proof.get(key)
        if isinstance(val, str) and val:
            lines.append(md_bullet(f"**{key}** : {val}"))
    lines.append(md_bullet(f"**Log** : `proof/{name}.game.log` sha256 `{sf['log_sha256']}` ; JSON de session et `.out` identiques (vérifié)."))
    lines.append("")
    return lines


def readme_off_return_section(step, facts):
    o = step["errandsOffOnReturn"]
    sf = facts["offReturn"]
    lines = [
        "### Preuve en jeu de la branche `!on` — `errands-off-on-return` (28 déc. 2026)",
        "",
        md_para(o["scope"]),
        "",
        "```bash",
        o["command"],
        "```",
        "",
        md_bullet(f"**Build** : {o['build']}."),
        md_bullet(f"**Bilan** : rc={o['rc']} ; checks **{o['checksPassed']}/{o['checksTotal']}** ; profil cam avec sonde `SOR_CAM_STATE=1` (non livrée) ; "
                  f"civil suivi `{o['agent']}` ; `{o['optionsLogLine']}` (occurrence : {o['toggleCount']}) ; prefs après coupure : "
                  f"`sor.ai.classic={o['prefsAfterCut'].get('sor.ai.classic')}`, `sor.ai.errands={o['prefsAfterCut'].get('sor.ai.errands')}`."),
        md_bullet(f"**Log** : `proof/errands-off-on-return.game.log` sha256 `{o['logSha256']}` ; `.out` sha256 `{o['outSha256']}` ; "
                  f"`.gamescope.log` sha256 `{o['gamescopeLogSha256']}`."),
        md_bullet(f"**rc** : {o['rc']} (`outHasRcLine={str(o.get('outHasRcLine')).lower()}` : le `.out` porte la ligne `rc=0` et son JSON est identique à celui de la session) ; "
                  f"les {o['checksPassed']}/{o['checksTotal']} checks du JSON de session sont tous vrais."),
        "",
        "| Étape | t (s) | goal | pathing | agentActive | brain | errands | dHome (u) | pos |",
        "|---|---:|---|---:|---:|---:|---:|---:|---|",
    ]
    before = o["cut"]["stateBeforeToggle"]
    first = o["cut"]["stateFirstAfterToggle"]
    walk = o["goalIdle"]["walkFirstState"]
    term = o["goalIdle"]["terminal"]
    final = o["goalIdle"]["finalState"]
    def state_row(label, st):
        pos = st.get("pos", "—")
        return (f"| {label} | {f3(st['t'])} | `{st.get('goal', '—')}` | {st.get('pathing', '—')} | "
                f"{st.get('agentActive', '—')} | {st.get('brain', '—')} | {st.get('errands', '—')} | "
                f"{f2(st['dHome']) if 'dHome' in st else '—'} | {pos} |")
    lines.append(f"| `done` | {f3(o['cut']['doneT'])} | — | — | — | — | — | — | — |")
    lines.append(state_row("État avant bascule", before))
    lines.append("| Clic F1 ligne 5 Oui → Non | — | — | — | — | — | 1 → 0 | — | ligne `[OfflineOptions] sor.ai.errands=0` |")
    for label, st in (("Premier état après bascule", first), ("`GoalIdle` marche", walk),
                      ("`GoalIdle` terminal", term), ("Dernier état", final)):
        lines.append(state_row(label, st))
    kinds_txt = ", ".join(f"{n} `{k}`" for k, n in sorted(o.get("errandKindsTotal", {}).items()))
    lines.extend([
        "",
        episode_table(sf["episodes"]),
        "",
        md_bullet(f"**Trace** : {o['errandLinesTotal']} lignes `[OfflineErrands]` avant la coupure ({kinds_txt}) ; "
                  f"**{o['traceAfterCut']} ligne après la coupure** ; kinds après : `{o['traceKindsAfterCut']}` ; "
                  f"`idle` avant bascule={o['idleTraceBeforeToggle']}, `home`={o['homeTrace']}, `return_timeout`={o['returnTimeoutTrace']}, `return_cut`={o['returnCutTrace']}."),
        md_bullet(f"**Retour `GoalIdle`** : marche dès t={f3(walk['t'])} (`pathing=1`, `brain=1`, `agentActive=0`, dHome {f2(walk['dHome'])} u) ; "
                  f"terminal t={f3(term['t'])} (dHome {f2(term['dHome'])} u, `goal=Idle`, `pathing=0`, `agentActive=0`, `brain=0`) ; "
                  f"stable **{f2(o['goalIdle']['dwellSeconds'])} s** ({o['goalIdle']['stateAfterCount']} états après bascule) jusqu'à t={f3(final['t'])}."),
        md_bullet(f"**Épisode** : `{o['episode']['job']}` sur `{o['episode']['target']}` — start {f3(o['episode']['startT'])} d {f2(o['episode']['startD'])} u ; "
                  f"use {f3(o['episode']['useT'])} d {f2(o['episode']['useD'])} u ; done {f3(o['episode']['doneT'])} d {f2(o['episode']['doneD'])} u ; "
                  f"dDrop {f2(o['episode']['dDrop'])} u ; avance {f3(o['episode']['moved'])} u ; civil `{o['agent']}`."),
        md_bullet(f"**Checks `offcut` (tous vrais, inclus dans les {o['checksPassed']}/{o['checksTotal']})** : " + ", ".join(f"`{k}`" for k in o["checks"]) + "."),
        "",
        "| Capture | Type | Octets | SHA256 | MD5 |",
        "|---|---|---:|---|---|",
    ])
    for item in o["screenshots"]:
        lines.append(f"| `proof/{item['file']}` | `{item['kind']}` | {fmt_int(item['bytes'])} | `{item['sha256']}` | `{item['md5']}` |")
    lines.append("")
    for item in o.get("failedAttempts", []):
        lines.append(md_bullet(f"**Essai écarté** : {item}"))
    lines.append(md_bullet(f"**Note** : {o['note']}"))
    lines.append("")
    return lines


def readme_header_builds(step, facts):
    b = step["builds"]
    sw = step["switch"]["sor.ai.errands"]
    tot = facts["totals"]
    man = facts["manifest"]
    lines = [
        "# Étape 7 — Idée 5 : petites envies des civils (`sor.ai.errands`)",
        "",
        "> Document **généré** depuis `reports/offline-rebuild-proof.json` (clé `aiErrandsStep7`) par "
        "`reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py`. Ne pas modifier à la main : "
        "modifier le JSON puis relancer le générateur ; `--check` vérifie SHA256, MD5, compteurs et mentions périmées.",
        "",
        "## Résumé",
        "",
        f"- **Interrupteur** : `sor.ai.errands`, ligne {sw['row']}, défaut {sw['default']}, miroir désactivé, inchangé depuis l'étape 1.",
        f"- **Preuves en jeu** : {len(facts['sessions'])} sessions errands ({tot['checksErrands']}/{tot['checksErrands']} checks) + {len(facts.get('regression', []))} sessions de régression ({tot['checksRegression']}/{tot['checksRegression']} checks) ; "
        f"**{tot['courses']} courses terminées**, dont **{tot['withHome']} avec trace `home`** ; la course de `errands-off-on-return` se termine par `GoalIdle` après coupure (sans trace `home`). "
        f"**0 `return_timeout`, 0 `return_cut`, 0 `abort`** sur les runs retenus.",
        f"- **Preuves (fichiers)** : **{man['totalFiles']} fichiers** dans `proof/` = {man['rootFiles']} à la racine + {man['regressionFiles']} dans `regression/` ; "
        f"manifeste : {man['hashedFiles']} fichiers hachés (SHA256 + MD5 + taille) + `sessions.log` généré et comparé par régénération.",
        f"- **Builds** : final `{short(b['final']['dllSha256'])}` ({b['final']['totalErrors']} err / {b['final']['totalWarnings']} warn, {b['final']['generatedAtUtc']}) ; "
        f"mesure `{short(b['measurement']['dllSha256'])}` ({b['measurement']['totalErrors']} err / {b['measurement']['totalWarnings']} warn, {b['measurement']['generatedAtUtc']}) ; "
        f"cam `{short(b['cam']['dllSha256'])}` ({b['cam']['totalErrors']} err / {b['cam']['totalWarnings']} warn, {b['cam']['generatedAtUtc']}, source `OfflineCam.cs` `{short(step['errandsOnFollow']['profileCam']['sha256Current'])}`).",
        f"- **Code** : `OfflineAI.cs` sha256 `{step['sourceSha256']['OfflineAI.cs']}` (logique errands extraite) ; `OfflineErrands.cs` sha256 `{step['sourceSha256']['OfflineErrands.cs']}` (module extrait, etat encapsule, `CancelForDisabled()`) ; `patches.json` sha256 `{step['sourceSha256']['patches.json']}` ({b['patchesAtBuild']} patches, 5 patches errands adaptés vers `OfflineErrands`) ; "
        f"harnais `errands_harness.py` sha256 `{step['harness']['errandsSha256']}`.",
        "",
        "## Périmètre",
        "",
        md_para(step["scope"]),
        "",
        "## Interrupteur et comportement OFF / branche `!on`",
        "",
        md_para(step["offBehaviour"]),
        "",
        "## Code, patches et règles",
        "",
        f"- `scripts/offline_rebuild/OfflineErrands.cs` — sha256 `{step['sourceSha256']['OfflineErrands.cs']}` (module extrait : classe statique, état privé encapsulé dans `State`, API `Tick(caller, enabled)`, `IsActive(agent)`, `Finished(agent)`, `CancelForDisabled()`).",
        f"- `scripts/offline_rebuild/OfflineAI.cs` — sha256 `{step['sourceSha256']['OfflineAI.cs']}` (logique errands retirée ; garde `PrefErrands`, `Errands`, `Reload`).",
        f"- `scripts/offline_rebuild/patches.json` — sha256 `{step['sourceSha256']['patches.json']}`, {b['patchesAtBuild']} patches (5 patches errands adaptés vers `OfflineErrands`) ; "
        f"5 patches pour l'étape 7 : " + ", ".join(f"`{k}`" for k in step["patches"] if k != "reachNote") + ".",
        "",
    ]
    for name, desc in step["patches"].items():
        if name == "reachNote":
            continue
        lines.append(md_bullet(f"**`{name}`** : {desc}"))
    if "reachNote" in step["patches"]:
        lines.append(md_bullet(f"**Portée / IA lente** : {step['patches']['reachNote']}"))
    lines += ["", "### Règles", ""]
    labels = (("eligibility", "Éligibilité"), ("targets", "Cibles"), ("director", "Directeur"),
              ("timing", "Temporisation"), ("return", "Retour et coupe"), ("aborts", "Abandons"),
              ("trace", "Trace"), ("feedback", "Retour joueur"))
    for key, label in labels:
        lines.append(md_bullet(f"**{label} ({key})** : {step['rules'][key]}"))
    lines += [
        "",
        "## Builds et profils",
        "",
        "| Profil | Rapport | Date UTC | DLL SHA256 | DLL (o) | Arbre (o) | Err | Warn | Statut |",
        "|---|---|---|---|---:|---:|---:|---:|---|",
    ]
    for profile in ("final", "measurement", "cam"):
        bd = b[profile]
        lines.append(
            f"| {profile} | `{bd['report']}` | {bd['generatedAtUtc']} | `{bd['dllSha256']}` | "
            f"{fmt_int(bd['dllBytes'])} | {fmt_int(bd['treeBytes'])} | {bd['totalErrors']} | "
            f"{bd['totalWarnings']} | {bd['status']} |")
    prev = b["cam"]["previousBuild"]
    launch = b["launch"]
    rep = b["repairs"]
    lines += [
        "",
        md_bullet(f"**Cam précédent (passe précédente)** : {prev['generatedAtUtc']} ; DLL `{prev['dllSha256']}` "
                  f"({fmt_int(prev['dllBytes'])} o, arbre {fmt_int(prev['treeBytes'])} o, {prev['totalWarnings']} avertissements) ; "
                  f"source `OfflineCam.cs` `{prev['sourceSha256']}`. Le profil cam n'est pas livré ; la DLL cam actuelle est reconstruite le 28 déc. 2026 avec `OfflineErrands.cs` et sert à `errands-on-follow` et `errands-off-on-return`."),
        md_bullet(f"**Source cam actuelle** : `{b['cam']['source']}`."),
        md_bullet(f"**Commande cam** : `{b['cam']['command']}` ; lancement vérifié : rapport `{launch['report']}` "
                  f"({launch['status']}, {launch['generatedAtUtc']}) ; log `{launch['log']}` sha256 `{launch['logSha256']}` "
                  f"({fmt_int(launch['logBytes'])} o, {launch['logLineCount']} lignes) ; copie dans `{launch['proofCopy']}` identique."),
        md_bullet(f"**Note cam** : {b['cam']['note']}."),
        md_bullet(f"**Profil cam / complétion** : {b['cam']['completeUnityProject']}."),
        md_bullet(f"**Complétion des profils** : {b['completeUnityProject']}."),
        md_bullet(f"**Copies vérifiées** : `{rep['cam']['proofCopy']}` et `{rep['cam']['report']}` identiques "
                  f"({rep['cam']['generatedAtUtc']}, {rep['cam']['fileCount']} fichiers / {rep['cam']['patchCount']} patches) ; "
                  f"`{rep['backFinalCam']['proofCopy']}` ({rep['backFinalCam']['generatedAtUtc']}, {rep['backFinalCam']['fileCount']} fichiers / "
                  f"{rep['backFinalCam']['patchCount']} patches) confirme le retour au profil final et le retrait de `OfflineCam.cs` + `.meta`."),
        "",
    ]
    return lines


def readme_errands_sections(step, facts):
    lines = ["## Preuves en jeu", ""]
    on = facts["errandsOn"]
    n_on = len(on["episodes"])
    first_cap = on["captures"][0] if on.get("captures") else ""
    last_cap = on["captures"][-1] if on.get("captures") else ""
    lines += readme_session_section(
        on, 3, f"`errands-on` — {n_on} courses (niveau 2 patché, 150 s, build final)",
        note_keys=("screenshotsNote", "playerNote"),
        intro=(f"Session de référence de l'étape 7 : {n_on} courses sur le niveau 2 patché (triple `curLevel` 6→1), "
               f"build final ; {len(on['captures'])} captures `proof/{first_cap}` à `proof/{last_cap}`."))
    off = facts["errandsOff"]
    lines += readme_session_section(
        off, 3, "`errands-off` — session OFF (niveau 2 patché, 45 s, build final)",
        note_keys=("note",),
        intro=("Option `sor.ai.errands=0` : aucune ligne `[OfflineErrands]`, aucune course, comportement vanilla."))

    br = step["errandsOnBranches"]
    branch_total = sum(br["coverage"].values())
    lines += [
        f"### Branches rares et distributeurs — {len(facts['branches'])} sessions ON (niveau 10, thème 3 Downtown)",
        "",
        md_para(br["scope"]),
        "",
        md_bullet(f"**Build** : {br['build']}."),
        md_bullet(f"**Mécanisme** : {br['mechanism']}."),
        md_bullet(f"**Couverture `errandsOn` + branches** : {branch_total} courses terminées — {branch_line(facts)}."),
    ]
    lines += [md_bullet(x) for x in branch_fidelity_bullets(step)]
    lines.append("")
    focus_done = False
    for sf in facts["branches"]:
        s = sf["summary"]
        desc = f"niveau 10, thème 3 Downtown, graine {s['seed']}, {int(s['waitSeconds'])} s, build final"
        lines += readme_session_section(sf, 4, f"`{sf['name']}` — {desc}")
        for ep in sf["episodes"]:
            if branch_key(ep) == "GetSupplies_Shopkeeper" and not focus_done:
                focus_done = True
                lines += [
                    f"#### Focus `GetSupplies` sur `Shopkeeper` — session `{sf['name']}`",
                    "",
                    md_bullet(f"**Course observée** : `{ep['agent']} GetSupplies -> {ep['target']}` — "
                              f"start {f3(ep['startT'])} s (d {f2(ep['startD'])} u) ; use {f3(ep['useT'])} s (d {f2(ep['useD'])} u) ; "
                              f"done {f3(ep['doneT'])} s ; idle {f3(ep['idleT'])} s (dHome {f2(ep['idleDHome'])} u) ; "
                              f"home {f3(ep['homeT'])} s (dHome {f2(ep['homeDHome'])} u, pathing {ep['homePathing']}) ; avance {f3(ep['moved'])} u."),
                    md_bullet(f"**Bilan** : `GetSupplies_Shopkeeper=true` ; checks {sf['checks']}/{sf['checks']} ; rc={s['rc']} ; "
                              f"joueur vivant, `.ssvsave` intact et sans clé `sor.ai`, 0 Exception ; {len(sf['captures'])} captures ; "
                              f"log `proof/{sf['name']}.game.log` sha256 `{sf['log_sha256']}`."),
                    "",
                ]
                break

    follow = facts["follow"]
    fs = follow["summary"]
    lines += [
        "### Preuve visuelle `errands-on-follow` — caméra sur le civil Hobo (profil cam, niveau 10)",
        "",
        md_para(fs["scope"]),
        "",
        md_bullet(f"**Commande** : `{fs['command']}`."),
        md_bullet(f"**Build de la session** : {fs['build']}."),
        md_bullet(f"**Profil cam** : source `{fs['profileCam']['source']}` sha256 `{fs['profileCam']['sha256Current']}` (inchangée depuis la passe précédente : sha256 `{fs['profileCam']['sha256']}`) ; "
                  f"DLL cam courante `{short(step['builds']['cam']['dllSha256'])}`."),
        "",
    ]
    lines += readme_session_section(
        follow, 4, "Bilan de `errands-on-follow`",
        note_keys=("note",), intro=None)
    lines += [
        "",
        "| Plage de captures | Description |",
        "|---|---|",
    ]
    for key, val in fs["capturesSummary"].items():
        lines.append(f"| `{key}` | {str(val).replace('|', '\\|')} |")
    lines += [
        "",
        md_bullet(f"**Captures** : {len(follow['captures'])} fichiers `proof/{follow['captures'][0]}` à `proof/{follow['captures'][-1]}` ; {md5_brief(follow['capture_groups'])}."),
        md_bullet(f"**Mécanisme cam** : {fs['profileCam']['mechanism']}."),
        md_bullet(f"**Faits caméra** : {fs['profileCam']['cameraFacts']}."),
        md_bullet("**Logs cam attendus** : " + " ; ".join(f"`{x}`" for x in fs["profileCam"].get("logs", [])) + "."),
        "",
    ]
    return lines


def readme_probes_regression_coverage(step, facts):
    perf = step["perfProbe"]
    lines = [
        "## PerfProbe et régression",
        "",
        "### PerfProbe — build mesure, 15 s par mode",
        "",
        "| Métrique | OFF (`probe7-errands-off`) | ON (`probe7-errands-on`) |",
        "|---|---:|---:|",
    ]
    rows = (("fpsAvg", "FPS moyens", "{:.3f}"), ("fps1Low", "FPS 1 % bas", "{:.3f}"),
            ("frames", "Images", "{}"), ("frameMsAvg", "ms/image moyen", "{}"),
            ("frameMsP50", "ms/image p50", "{}"), ("frameMsP95", "ms/image p95", "{}"),
            ("frameMsP99", "ms/image p99", "{}"), ("frameMsWorst", "ms/image pire", "{}"),
            ("gcAllocBytesPerFrame", "Alloc GC/image (o)", "{}"),
            ("gcAllocFrames", "Images avec alloc GC", "{}"),
            ("gcAllocMaxBytesInFrame", "Alloc GC max/image (o)", "{}"),
            ("gcPauseCount", "Pauses GC", "{}"), ("sceneStable", "Scène stable", "{}"),
            ("exceptions", "Exceptions", "{}"), ("errandLines", "Lignes [OfflineErrands]", "{}"),
            ("readyRealtime", "Realtime prêt `readyRealtime` (s)", "{:.3f}"),
            ("titleExitToReadyMs", "Titre → prêt `titleExitToReadyMs` (ms)", "{:.3f}"),
            ("playerHP", "PV joueur `playerHP` (début/fin)", "{}"),
            ("level", "Niveau `level` (début/fin)", "{}"))
    for key, label, fmt in rows:
        off_v = perf["off"].get(key, "n/a")
        on_v = perf["on"].get(key, "n/a")
        if isinstance(off_v, bool):
            off_s, on_s = str(off_v).lower(), str(on_v).lower()
        elif isinstance(off_v, (int, float)):
            off_s, on_s = fmt.format(off_v), fmt.format(on_v)
        else:
            off_s, on_s = str(off_v), str(on_v)
        lines.append(f"| {label} | {off_s} | {on_s} |")
    for key, label in (("gcCollections", "Collectes GC (gen0/gen1/gen2)"),):
        def gc_txt(pm):
            gc = pm.get("gcCollections", {})
            return f"{gc.get('gen0', 'n/a')}/{gc.get('gen1', 'n/a')}/{gc.get('gen2', 'n/a')}"
        lines.append(f"| {label} | {gc_txt(perf['off'])} | {gc_txt(perf['on'])} |")
    def load_txt(mode):
        pm = perf[mode]
        return "[" + ", ".join(f2(x) for x in pm["loadStart"]) + "] → [" + ", ".join(f2(x) for x in pm["loadEnd"]) + "]"
    lines.append(f"| Chargement start → end (moy. 1/5/15 min) | {load_txt('off')} | {load_txt('on')} |")
    lines.append(f"| Log sha256 | `{facts['probes']['off']['logSha256']}` | `{facts['probes']['on']['logSha256']}` |")
    lines += [
        "",
        md_bullet(f"**Écart ON/OFF** : **{f2(facts['probes']['deltaPct'])} %** ({perf['off']['fpsAvg']:.3f} → {perf['on']['fpsAvg']:.3f} FPS) ; 0 GC et 0 pause dans les deux modes."),
        md_bullet(f"**Note PerfProbe** : {perf['note']}."),
        "",
        "### Régression étapes 5 et 6 — build final 132 patches",
        "",
        "| Groupe | Session | Checks | rc | Log sha256 |",
        "|---|---|---:|---:|---|",
    ]
    for row in facts["regression"]:
        lines.append(f"| {row['group']} | `{row['name']}` | {row['passed']}/{row['total']} | {row['rc']} | `{row['logSha256']}` |")
    reg = step["regression"]
    lines += [
        "",
        md_bullet(f"**Build** : {reg['build']} ; exceptions : {reg['exceptions']}."),
        md_bullet(f"**Note** : {reg['note']}."),
        "",
        "## Couverture et compteurs",
        "",
        "| Branche | Courses terminées |",
        "|---|---:|",
    ]
    order = ["UseToilet", "GetDrink", "GetSupplies", "GetDrugs", "UseATM_ATMMachine",
             "UseATM_PawnShopMachine", "UseATM_AmmoDispenser", "UseATM_CloneMachine",
             "UseATM_SlotMachine", "UseATM_CapsuleMachine", "UseATM_LoadoutMachine",
             "UseATM_AugmentationBooth"]
    cov = facts["totals"]["coverage"]
    for key in order:
        if key in cov:
            lines.append(f"| `{key}` | {cov[key]} |")
    lines += [
        f"| **Total** | **{facts['totals']['courses']}** (dont {facts['totals']['withHome']} avec trace `home`) |",
        "",
        md_bullet(f"**Détail couverture** : {step['errandsOnBranches']['coverageNote']}"),
        "",
        "| Session | Niveau | Build | Checks | Courses | Retours `home` | Captures | Log sha256 |",
        "|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for sf in facts["sessions"]:
        proof = sf["proof"]
        home = sum(1 for ep in sf["episodes"] if ep.get("homeT") is not None)
        level = proof.get("level", "n/a")
        build = proof.get("build", "n/a")
        lines.append(
            f"| `{sf['name']}` | {level} | {build} | {sf.get('checks')}/{sf.get('checks')} | "
            f"{len(sf['episodes'])} | {home} | {len(sf.get('captures', []))} | `{sf['log_sha256']}` |")
    lines += [
        "",
        md_bullet(f"**Totaux** : {len(facts['sessions'])} sessions errands ({facts['totals']['checksErrands']}/{facts['totals']['checksErrands']} checks), {len(facts.get('regression', []))} sessions de régression ({facts['totals']['checksRegression']}/{facts['totals']['checksRegression']} checks), "
                  f"{facts['totals']['capturesSessions']} captures de sessions + {facts['totals']['capturesRegression']} captures de régression = "
                  f"{facts['ext_counts'].get('.png', 0)} PNG ; 0 `return_timeout`, 0 `return_cut`, 0 `abort`."),
        "",
    ]
    return lines


def readme_limits_audit_manifest(step, facts):
    man = facts["manifest"]
    gen = step["docsGenerator"]
    lines = [
        "## Harnais et générateur",
        "",
        f"- **Harnais** : `{step['harness']['errands']}` sha256 `{step['harness']['errandsSha256']}`.",
    ]
    for key, val in step["harness"].items():
        if key in ("errands", "errandsSha256"):
            continue
        if isinstance(val, (list, dict)):
            val = json.dumps(val, ensure_ascii=False)
        lines.append(md_bullet(f"**{key}** : {val}"))
    lines += [
        "",
        md_bullet(f"**Générateur** : `{gen['script']}` ; source `{gen['jsonSource']}` (clé `{gen['jsonKey']}`)."),
        md_bullet(f"**Écriture** : `{gen['commandWrite']}` ; **vérification** : `{gen['commandCheck']}` ; **manifeste** : `{gen['commandRefresh']}`."),
        md_bullet("**Sorties** : " + " ; ".join(f"`{x}`" for x in gen["outputs"]) + "."),
        md_bullet("**Contrôles du générateur** :"),
    ]
    for item in gen["checks"]:
        lines.append(md_sub_bullet(item))
    lines += [
        "",
        "## Limites et essais écartés",
        "",
    ]
    for item in step["limits"]:
        lines.append(md_bullet(item))
    failed = list(step["errandsOnBranches"].get("failedAttempts", []))
    failed += list(step["errandsOffOnReturn"].get("failedAttempts", []))
    if failed:
        lines += ["", "### Essais écartés (détail)", ""]
        for item in failed:
            lines.append(md_bullet(item))
    lines += [
        "",
        "## Audit et fichiers modifiés",
        "",
        md_para(step["audit"]),
        "",
    ]
    for item in step["filesChanged"]:
        lines.append(md_bullet(item))
    lines += [
        "",
        "## Manifeste, preuves et vérification",
        "",
        md_bullet(f"**Dossier de preuves** : `{step['evidenceDir']}/proof/` — **{man['totalFiles']} fichiers** "
                  f"({man['rootFiles']} à la racine + {man['regressionFiles']} dans `regression/`) ; "
                  f"{fmt_int(facts['proof_bytes'])} octets pour les {man['hashedFiles']} fichiers hachés (hors `sessions.log` généré)."),
        md_bullet(f"**Manifeste** : `{man['hashAlgorithm']}` pour **{man['hashedFiles']} fichiers** ; "
                  f"`sessions.log` est le seul fichier généré non haché. {man['generatedNote']}"),
        md_bullet("**Répartition par extension** : " + ", ".join(f"`{k}` {v}" for k, v in sorted(facts["ext_counts"].items())) + "."),
        md_bullet("**Fichiers de preuve principaux** : `proof/errands-on.json`, `proof/errands-off.json`, `proof/errands-on-branches-shopkeeper.json`, "
                  "`proof/errands-on-follow.json`, `proof/errands-off-on-return.json`, `proof/regression/ui.json`, `proof/sessions.log` ; "
                  f"chaque session a son `.json`, son `.game.log`, son `.gamescope.log` et son `.out` (`.out` identique au `.json` de session pour les {len(facts['sessions'])} sessions errands)."),
        md_bullet(f"**Vérification complète** : `--check` ré-analyse les logs, recalcule SHA256/MD5/tailles, vérifie les sources (dont `OfflineErrands.cs`), les DLL, les rapports de build et de lancement, le log de lancement, les {len(facts['sessions'])} sessions errands, les 2 probes, les {len(facts.get('regression', []))} sessions de régression et leurs `.out`, les agrégats ({facts['totals']['courses']} courses, {facts['totals']['withHome']} retours `home`, 0 `return_timeout`/`return_cut`/`abort`), les compteurs en prose et références de fichiers, et l'absence de mentions périmées. Le générateur n'écrit aucun document si une vérification échoue."),
        "",
    ]
    return lines


def render_readme(step, facts):
    lines = readme_header_builds(step, facts)
    lines += readme_errands_sections(step, facts)
    lines += readme_off_return_section(step, facts)
    lines += readme_probes_regression_coverage(step, facts)
    lines += readme_limits_audit_manifest(step, facts)
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------- rendu : OPTIM_LOG

OPTIM_HEADING_PREFIX = "## ÉTAPE 17 —"


def render_optim_section(step, facts):
    b = step["builds"]
    tot = facts["totals"]
    man = facts["manifest"]
    gen = step["docsGenerator"]
    o = step["errandsOffOnReturn"]
    off = facts["offReturn"]
    perf = step["perfProbe"]
    lines = [
        "## ÉTAPE 17 — Idée 5 : petites envies des civils (26 déc. 2026, étendue le 27 déc. 2026 ; preuve `!on` en jeu le 28 déc. 2026 ; extraction `OfflineErrands` le 28 déc. 2026)",
        "",
        "> Section **générée** depuis `reports/offline-rebuild-proof.json` (clé `aiErrandsStep7`) par "
        "`reports/offline-rebuild-proof/ai-errands-step7/generate_docs.py` ; ne pas modifier à la main ; "
        "vérifier avec `--check`. Détail complet, tableaux d'épisodes et captures : "
        "`reports/offline-rebuild-proof/ai-errands-step7/README.md` et `proof/sessions.log`.",
        "",
        md_label("**Périmètre** : ", step["scope"]),
        "",
        md_label("**Interrupteur et comportement OFF / branche `!on`** : ", step["offBehaviour"]),
        "",
        md_label("**Code et règles** : ", f"`scripts/offline_rebuild/OfflineAI.cs` sha256 `{step['sourceSha256']['OfflineAI.cs']}` (logique errands extraite vers `OfflineErrands.cs`) ; "
                 f"`scripts/offline_rebuild/OfflineErrands.cs` sha256 `{step['sourceSha256']['OfflineErrands.cs']}` (état encapsulé, `CancelForDisabled()`) ; "
                 f"`scripts/offline_rebuild/patches.json` sha256 `{step['sourceSha256']['patches.json']}` ({b['patchesAtBuild']} patches, 5 patches adaptés vers `OfflineErrands`) ; "
                 f"5 patches de l'étape : " + ", ".join(f"`{k}`" for k in step["patches"] if k != "reachNote") + ". "
                 f"Harnais `{step['harness']['errands']}` sha256 `{step['harness']['errandsSha256']}` (option `--cut-on-return`)."),
        "",
    ]
    for name, desc in step["patches"].items():
        if name == "reachNote":
            continue
        lines.append(md_bullet(f"`{name}` : {desc}"))
    lines.append(md_bullet(f"Portée / IA lente : {step['patches'].get('reachNote', '')}"))
    lines += ["", "**Règles** :", ""]
    for key, label in (("eligibility", "Éligibilité"), ("targets", "Cibles"), ("director", "Directeur"),
                       ("timing", "Temporisation"), ("return", "Retour et coupe"), ("aborts", "Abandons"),
                       ("trace", "Trace"), ("feedback", "Retour joueur")):
        lines.append(md_bullet(f"**{label}** : {step['rules'][key]}"))
    lines += ["", "**Preuves en jeu** :", ""]
    on = facts["errandsOn"]
    lines.append(md_bullet(
        f"`errands-on` (niveau 2 patché, 150 s, build final) : {on['checks']}/{on['checks']} checks, rc=0, "
        f"{len(on['episodes'])} courses terminées, {len(on['captures'])} captures ({len(on['capture_groups'])} md5), log `proof/errands-on.game.log` sha256 `{short(on['log_sha256'])}` ; "
        f"counts `{counts_text(on['counts'])}`."))
    eoff = facts["errandsOff"]
    lines.append(md_bullet(
        f"`errands-off` (niveau 2 patché, 45 s, build final) : {eoff['checks']}/{eoff['checks']} checks, rc=0, "
        f"0 ligne `[OfflineErrands]` et 0 course (`boot {eoff['summary'].get('boot')}`), log `proof/errands-off.game.log` sha256 `{short(eoff['log_sha256'])}`."))
    for sf in facts["branches"]:
        s = sf["summary"]
        lines.append(md_bullet(
            f"`{sf['name']}` (niveau 10, graine {s['seed']}, {int(s['waitSeconds'])} s, build final) : "
            f"{sf['checks']}/{sf['checks']} checks, rc=0, {len(sf['episodes'])} courses, branches "
            + ", ".join(f"`{x}`" for x in sf["branchesTrue"]) +
            f" ; {len(sf.get('captures', []))} captures ; log sha256 `{short(sf['log_sha256'])}`."))
    f = facts["follow"]
    fs = f["summary"]
    lines.append(md_bullet(
        f"`errands-on-follow` (profil cam, niveau 10, graine {fs['seed']}, 170 s) : {f['checks']}/{f['checks']} checks, rc=0, "
        f"{len(f['episodes'])} courses, {len(f['captures'])} captures ({len(f['capture_groups'])} md5), caméra sur {fs['followedAgent']} ; build cam courant DLL `{short(b['cam']['dllSha256'])}` "
        f"(source `OfflineCam.cs` `{short(fs['profileCam']['sha256Current'])}`) ; log sha256 `{short(f['log_sha256'])}`."))
    okinds = ", ".join(f"{n} {k}" for k, n in sorted(o.get("errandKindsTotal", {}).items()))
    lines.append(md_bullet(
        f"`errands-off-on-return` (preuve en jeu de la branche `!on`, profil cam avec sonde, niveau 10, graine 5048, 70 s) : "
        f"{o['checksPassed']}/{o['checksTotal']} checks, rc={o['rc']} (`outHasRcLine={str(o.get('outHasRcLine')).lower()}`, ligne `rc=0` dans le `.out`) ; "
        f"1 clic F1 ligne 5 Oui → Non à t={f3(o['cut']['stateBeforeToggle']['t'])} "
        f"pendant un retour actif (dHome {f2(o['cut']['stateBeforeToggle']['dHome'])} u, agentActive=1, brain=1, errands=1, done t={f3(o['cut']['doneT'])}), "
        f"0 ligne `[OfflineErrands]` après ({o['errandLinesTotal']} avant : {okinds}), aucun `home`/`return_timeout`/`return_cut` ; "
        f"`GoalIdle` marche dès t={f3(o['goalIdle']['walkFirstState']['t'])} (pathing=1, brain=1, agentActive=0), terminal "
        f"t={f3(o['goalIdle']['terminal']['t'])} (dHome {f2(o['goalIdle']['terminal']['dHome'])} u, pathing=0, agentActive=0, brain=0), "
        f"stable {f2(o['goalIdle']['dwellSeconds'])} s ({o['goalIdle']['stateAfterCount']} états) ; "
        f"civil `{o['agent']}`, 4 captures, log sha256 `{short(o['logSha256'])}`, out `{short(o['outSha256'])}`."))
    for item in branch_fidelity_bullets(step):
        lines.append(md_bullet(item))
    lines += [
        "",
        "**Builds** :", "",
        md_bullet(f"final {b['final']['generatedAtUtc']} — DLL `{b['final']['dllSha256']}` ({fmt_int(b['final']['dllBytes'])} o, arbre {fmt_int(b['final']['treeBytes'])} o, "
                  f"{b['final']['totalErrors']} err / {b['final']['totalWarnings']} warn) — `{b['final']['report']}`."),
        md_bullet(f"mesure {b['measurement']['generatedAtUtc']} — DLL `{b['measurement']['dllSha256']}` ({fmt_int(b['measurement']['dllBytes'])} o, arbre {fmt_int(b['measurement']['treeBytes'])} o, "
                  f"{b['measurement']['totalErrors']} err / {b['measurement']['totalWarnings']} warn) — `{b['measurement']['report']}`."),
        md_bullet(f"cam {b['cam']['generatedAtUtc']} — DLL `{b['cam']['dllSha256']}` ({fmt_int(b['cam']['dllBytes'])} o, arbre {fmt_int(b['cam']['treeBytes'])} o, "
                  f"{b['cam']['totalErrors']} err / {b['cam']['totalWarnings']} warn ; sonde `SOR_CAM_STATE`, source `OfflineCam.cs` `{step['errandsOnFollow']['profileCam']['sha256Current']}`) — `{b['cam']['report']}` ; "
                  f"lancement `{b['launch']['report']}` vérifié ({b['launch']['status']}, {b['launch']['generatedAtUtc']}, log `{b['launch']['log']}` sha256 `{short(b['launch']['logSha256'])}`, "
                  f"{b['launch']['logBytes']} o, {b['launch']['logLineCount']} lignes)."),
        md_bullet(f"cam précédent (passe précédente, remplacé par le cam courant) {b['cam']['previousBuild']['generatedAtUtc']} — DLL `{b['cam']['previousBuild']['dllSha256']}` "
                  f"({b['cam']['previousBuild']['totalWarnings']} warn, source `{b['cam']['previousBuild']['sourceSha256']}`)."),
        md_bullet(f"Complétion : {b['completeUnityProject']}"),
        md_bullet(f"Copie racine `{b['repairs']['cam']['report']}` identique à `{b['repairs']['cam']['proofCopy']}` "
                  f"({b['repairs']['cam']['generatedAtUtc']}, {b['repairs']['cam']['fileCount']} fichiers / {b['repairs']['cam']['patchCount']} patches) ; "
                  f"retour final `{b['repairs']['backFinalCam']['proofCopy']}` ({b['repairs']['backFinalCam']['generatedAtUtc']}, "
                  f"{b['repairs']['backFinalCam']['fileCount']} fichiers / {b['repairs']['backFinalCam']['patchCount']} patches) ; builds final, mesure et cam refaits le 28 déc. 2026."),
        "",
        "**PerfProbe et régression** :", "",
        md_bullet(f"PerfProbe (build mesure, 15 s par mode) : OFF {fact_fps(step, 'off')} FPS, ON {fact_fps(step, 'on')} FPS, écart ON/OFF **{f2(facts['probes']['deltaPct'])} %**, "
                  f"0 GC et 0 pause dans les deux modes, 0 ligne `[OfflineErrands]` ; readyRealtime OFF {perf['off']['readyRealtime']:.3f} s / ON {perf['on']['readyRealtime']:.3f} s ; "
                  f"titleExitToReadyMs OFF {perf['off']['titleExitToReadyMs']:.3f} / ON {perf['on']['titleExitToReadyMs']:.3f} ms ; "
                  f"playerHP OFF {perf['off']['playerHP']} / ON {perf['on']['playerHP']} ; level OFF {perf['off']['level']} / ON {perf['on']['level']} ; "
                  f"logs `proof/probe7-errands-off.game.log` sha256 `{facts['probes']['off']['logSha256']}` et `proof/probe7-errands-on.game.log` sha256 `{facts['probes']['on']['logSha256']}`."),
        md_bullet("Régression étapes 5 et 6 sur le build final (même DLL `" + short(b['final']['dllSha256']) + "`) : "
                  + " ; ".join(f"`{r['name']}` {r['passed']}/{r['total']} rc={r['rc']}" for r in facts["regression"]) + "."),
        "",
        md_label("**Couverture et compteurs** : ", f"{tot['courses']} courses terminées (dont {tot['withHome']} avec trace `home` ; `errands-off-on-return` termine par `GoalIdle` sans trace home) ; "
                 f"0 `return_timeout`, 0 `return_cut`, 0 `abort` ; {len(facts['sessions'])} sessions errands ({tot['checksErrands']}/{tot['checksErrands']} checks) + {len(facts.get('regression', []))} sessions de régression ({tot['checksRegression']}/{tot['checksRegression']} checks) ; "
                 f"couverture `errandsOn` + branches = {sum(step['errandsOnBranches']['coverage'].values())} courses ({branch_line(facts)}) ; +{len(facts['follow']['episodes'])} follow +1 preuve `!on` = {tot['courses']}."),
        "",
        "**Harnais et générateur** :", "",
        md_bullet(f"Harnais : options `{step['harness']['options']}` ; niveau branches : {step['harness']['levelBranch']} ; "
                  f"`--cut-on-return` : {step['harness']['offcutCheck']}"),
        md_bullet(f"Générateur : `{gen['script']}` — écriture `{gen['commandWrite']}` ; vérification `{gen['commandCheck']}` ; manifeste `{gen['commandRefresh']}` ; "
                  f"sorties : " + " ; ".join(f"`{x}`" for x in gen["outputs"]) + "."),
        md_bullet("Contrôles : " + " ; ".join(gen["checks"]) + "."),
        "",
        "**Limites** :", "",
    ]
    for item in step["limits"]:
        lines.append(md_bullet(item))
    failed = list(step["errandsOnBranches"].get("failedAttempts", [])) + list(o.get("failedAttempts", []))
    if failed:
        lines += ["", "**Essais écartés** :", ""]
        for item in failed:
            lines.append(md_bullet(item))
    lines += [
        "",
        md_label("**Audit et livrables** : ", step["audit"]),
        "",
    ]
    for item in step["filesChanged"]:
        lines.append(md_bullet(item))
    lines += [
        "",
        md_label("**Preuves** : ", f"`{step['evidenceDir']}/proof/` — **{man['totalFiles']} fichiers** = {man['rootFiles']} à la racine + "
                 f"{man['regressionFiles']} dans `regression/` ; manifeste {man['hashedFiles']} fichiers hachés SHA256+MD5+taille + `sessions.log` généré ; "
                 f"{facts['ext_counts'].get('.png', 0)} PNG, {facts['ext_counts'].get('.log', 0)} logs, {facts['ext_counts'].get('.json', 0)} JSON, {facts['ext_counts'].get('.out', 0)} `.out` ; `README.md` et `sessions.log` régénérés par le même script. "
                 f"Détail chiffré : `reports/offline-rebuild-proof.json` → `aiErrandsStep7` (dont `errandsOnBranches`, `errandsOnFollow`, `errandsOffOnReturn`, `proofManifest`, `docsGenerator`)."),
    ]
    return "\n".join(lines).rstrip() + "\n"


def fact_fps(step, mode):
    return f"{step['perfProbe'][mode]['fpsAvg']:.3f}"


def split_optim(existing_text):
    lines = existing_text.splitlines()
    hits = [i for i, line in enumerate(lines) if line.startswith(OPTIM_HEADING_PREFIX)]
    if len(hits) != 1:
        return None, len(hits)
    prefix_lines = lines[:hits[0]]
    while prefix_lines and not prefix_lines[-1].strip():
        prefix_lines.pop()
    return "\n".join(prefix_lines), 1


def apply_optim_section(existing_text, section):
    prefix, count = split_optim(existing_text)
    if count != 1 or prefix is None:
        raise ValueError(f"OPTIM_LOG.md: {count} sections Etape 17 trouvees (1 attendue)")
    return (prefix + "\n\n" if prefix else "") + section


# ---------------------------------------------------------------- controles des documents

def validate_docs(docs, step, facts, root):
    errors = []
    full_hashes = [
        step["sourceSha256"]["OfflineAI.cs"], step["sourceSha256"]["OfflineErrands.cs"],
        step["sourceSha256"]["patches.json"], step["harness"]["errandsSha256"],
        step["builds"]["final"]["dllSha256"], step["builds"]["measurement"]["dllSha256"],
        step["builds"]["cam"]["dllSha256"], step["errandsOnFollow"]["profileCam"]["sha256Current"],
    ]
    prefixes = [h[:8] for h in full_hashes]
    for name, text in docs.items():
        flat = re.sub(r"\s+", " ", text)
        for prefix in prefixes:
            if prefix not in text:
                errors.append(f"{name}: hash courant {prefix} absent")
        man = step["proofManifest"]
        offret = step["errandsOffOnReturn"]
        shop_target = next((ep["target"] for sf in facts.get("branches", [])
                            for ep in sf.get("episodes", []) if ep.get("job") == "GetSupplies"), None)
        tokens = ["generate_docs.py", "errands-off-on-return", "errands-on-follow",
                  "OfflineErrands.cs", "CancelForDisabled",
                  str(man["totalFiles"]), str(man["rootFiles"]), str(man["regressionFiles"]),
                  "GetSupplies",
                  f"{offret['checksPassed']}/{offret['checksTotal']}",
                  f"{facts['follow']['checks']}/{facts['follow']['checks']}",
                  f"{facts['errandsOff']['checks']}/{facts['errandsOff']['checks']}",
                  "VendingMachine", "Petites envies des civils", "readyRealtime",
                  "titleExitToReadyMs", "playerHP", "Aucun message ni bulle propre"]
        if shop_target:
            tokens.append(shop_target)
        shop_files = [sf for sf in facts.get("branches", []) if sf["name"] == "errands-on-branches-shopkeeper"]
        if shop_files:
            tokens.append(f"{shop_files[0]['checks']}/{shop_files[0]['checks']}")
        for token in tokens:
            if token not in flat:
                errors.append(f"{name}: jeton requis absent: {token}")
        if str(man["totalFiles"]) not in text or "fichiers" not in text:
            errors.append(f"{name}: total de fichiers absent")
        if not re.search(rf"{facts['totals']['courses']}\s+courses", text, re.I | re.U):
            errors.append(f"{name}: total {facts['totals']['courses']} courses absent")
        if name in (README_REL, SESSIONS_REL):
            for token in ("GetSupplies_Shopkeeper", "errands-off"):
                if token not in text:
                    errors.append(f"{name}: jeton requis absent: {token}")
        for pat, desc in STALE_PATTERNS:
            m = re.search(pat, text, re.I)
            if m:
                errors.append(f"{name}: mention perimee ({desc}): {m.group(0)!r}")
        ref_text = text
        if name == OPTIM_REL and OPTIM_HEADING_PREFIX in text:
            ref_text = text.split(OPTIM_HEADING_PREFIX, 1)[1]
        for m in re.finditer(r"(?<![A-Za-z0-9_-])proof/([A-Za-z0-9_./-]+\.(?:png|log|json|out))", ref_text):
            rel = m.group(1)
            target = root / EVIDENCE_REL / "proof" / rel
            if not target.exists():
                errors.append(f"{name}: reference proof/ introuvable: proof/{rel}")
        for m in re.finditer(r"(?<![A-Za-z0-9_./-])((?:reports|scripts)/[A-Za-z0-9_./-]+\.(?:json|py|cs|md|log|png))", ref_text):
            rel = m.group(1)
            if not (root / rel).exists():
                errors.append(f"{name}: reference de fichier introuvable: {rel}")
    optim = docs.get(OPTIM_REL, "")
    hits = [line for line in optim.splitlines() if line.startswith(OPTIM_HEADING_PREFIX)]
    if len(hits) != 1:
        errors.append(f"OPTIM_LOG.md: {len(hits)} titres Etape 17 dans le document genere")
    tail = optim.split("**Preuves**", 1)[-1] if "**Preuves**" in optim else ""
    if "docsGenerator" not in tail or "proofManifest" not in tail:
        errors.append("OPTIM_LOG.md: bloc Preuves final inattendu")
    return errors


# ---------------------------------------------------------------- main

def print_errors(errors):
    print(f"ECHEC: {len(errors)} erreur(s) de verification", file=sys.stderr)
    for msg in errors[:80]:
        print(f"ERREUR: {msg}", file=sys.stderr)
    if len(errors) > 80:
        print(f"ERREUR: ... {len(errors) - 80} autres erreurs", file=sys.stderr)


def show_diff(name, current_text, new_text):
    diff = list(difflib.unified_diff(current_text.splitlines(), new_text.splitlines(),
                                     fromfile=name + " (actuel)", tofile=name + " (genere)",
                                     lineterm="", n=2))
    print(f"DIFFERENCE: {name} ({len(diff)} lignes de diff)", file=sys.stderr)
    for line in diff[:60]:
        print(line, file=sys.stderr)
    if len(diff) > 60:
        print(f"... {len(diff) - 60} lignes de diff supplementaires", file=sys.stderr)


def run(argv=None, root=None):
    parser = argparse.ArgumentParser(description="Genere README.md, OPTIM_LOG.md (Etape 17) et proof/sessions.log depuis le JSON.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--check", action="store_true", help="verifie sans ecrire ; code retour 1 si ecart")
    group.add_argument("--refresh-manifest", action="store_true", help="recalcule proofManifest puis ecrit JSON + documents")
    args = parser.parse_args(argv)
    root = Path(root).resolve() if root else Path(__file__).resolve().parents[3]
    json_path = root / JSON_REL
    if not json_path.exists():
        print(f"ERREUR: JSON introuvable: {json_path}", file=sys.stderr)
        return 1
    data = load_json(json_path)
    if JSON_KEY not in data:
        print(f"ERREUR: cle {JSON_KEY} absente du JSON", file=sys.stderr)
        return 1
    step = data[JSON_KEY]

    if args.refresh_manifest:
        step["proofManifest"] = refresh_proof_manifest(step, root)

    errors, facts = verify_all(step, root)
    if errors:
        print_errors(errors)
        return 1

    optim_path = root / OPTIM_REL
    existing_optim = read_text(optim_path) if optim_path.exists() else ""
    try:
        optim_section = render_optim_section(step, facts)
        optim_text = apply_optim_section(existing_optim, optim_section)
    except Exception as exc:
        print(f"ERREUR: {exc}", file=sys.stderr)
        return 1

    docs = {
        README_REL: render_readme(step, facts),
        OPTIM_REL: optim_text,
        SESSIONS_REL: render_sessions_log(step, facts),
    }
    doc_errors = validate_docs(docs, step, facts, root)
    if doc_errors:
        print_errors(doc_errors)
        return 1

    if args.check:
        diffs = 0
        for rel, new_text in docs.items():
            path = root / rel
            current = read_text(path) if path.exists() else ""
            if current != new_text:
                diffs += 1
                show_diff(rel, current, new_text)
        if diffs:
            print(f"ECHEC: {diffs} document(s) divergent(s) ; relancer sans --check", file=sys.stderr)
            return 1
        print("OK: verification complete et 3 documents a jour (README.md, OPTIM_LOG.md Etape 17, proof/sessions.log)")
        return 0

    if args.refresh_manifest:
        json_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for rel, text in docs.items():
        (root / rel).write_text(text, encoding="utf-8")
    man = facts["manifest"]
    tot = facts["totals"]
    print(f"OK: {man['hashedFiles']} fichiers haches verifies (SHA256+MD5+taille), {man['totalFiles']} preuves "
          f"({man['rootFiles']} racine + {man['regressionFiles']} regression), {len(facts['sessions'])} sessions errands + {len(facts.get('regression', []))} regression, "
          f"{tot['courses']} courses ({tot['withHome']} avec home), 0 return_timeout/return_cut/abort.")
    if args.refresh_manifest:
        print(f"JSON mis a jour: {JSON_REL} (proofManifest)")
    for rel, text in docs.items():
        label = rel
        if rel == OPTIM_REL:
            label = "OPTIM_LOG.md (section Etape 17)"
        print(f"ecrit: {label} ({len(text.splitlines())} lignes)")
    return 0


if __name__ == "__main__":
    sys.exit(run())
