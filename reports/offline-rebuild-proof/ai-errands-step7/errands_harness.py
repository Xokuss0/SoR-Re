#!/usr/bin/env python3
"""Step 7 "Petites envies des civils" harness (sor.ai.errands).

Sessions (headless gamescope 1280x800, isolated HOME seeded from samples/saves):
  run --mode on|off [--wait 150|45] [--level N] [--seed S] [--theme T] [--name NAME]
                  resume, SOR_AI_TRACE=1, stand still and collect [OfflineErrands] lines.
                  The sample save is patched to level 2 (curLevel triple 6->1, defaut) : the sample level 7 has no
                  open idle civilian (only 4 hidden cannibals, goal None), level 2 has open idle Hobos at
                  (56.96,42.24) / (59.52,44.8) with a DrugDealer (4.0 / 6.5 u) and UseATM targets ATMMachine
                  (10.0 / 7.8 u) and AmmoDispenser (7.5 u from the second Hobo) inside the errand radius. The
                  player stays at the level start (56.96,15.44).
                  ON  : prefs classic=0 + errands=1 -> idle civilians take a rare errand
                        (start -> move -> use -> done -> idle), one at a time. Le retour vers le
                        point de depart est coupe si l'etat du civil change (trace return_cut
                        reason=state|combat|quest|job) ; l'analyse accepte ce cas a la place de home.
                  OFF : prefs classic=0 (vanilla) -> no [OfflineErrands] line at all, 0 errand.
                  Screenshot at each start / use / done / idle event.
                  Options de ciblage (preuve des branches rares) :
                    --level N  remplace les 3 entiers curLevel de la sauvegarde par N-1 (defaut 2) ;
                    --seed S   remplace randomSeedNum (offset i+8 de la lettre de graine ; stocke S-1) ;
                    --theme T  remplace SaveGameData.levelTheme (offset i+13 du triple) ; utile seulement
                               pour un niveau hors 1/4/7/10/13 (niveau 10 = Downtown theme 3 par le code).
  probe --mode on|off --name NAME [--seconds 15] : PerfProbe on the measurement build,
                  ON = classic=0 + errands=1, OFF = classic=0.
  run ... --build cam --cam-agent NAME [--cam-home X,Y] --kinds start,move,use,done,idle,home --max-shots N
                  [--pre-shot S] : preuve visuelle sur le build "cam" (132 patches + scripts/offline_rebuild/cam/
                  OfflineCam.cs, profil non livre) : la camera suit le civil NAME (SOR_CAM_AGENT / SOR_CAM_HOME),
                  le joueur ne bouge pas ; capture "post" apres S secondes puis captures aux evenements choisis.
  run --mode on --build cam --cam-agent NAME --cut-on-return [--wait W] [--level N] [--seed S] :
                  preuve de la branche !on de sor.ai.errands : le harnais ouvre la page IA du menu F1 (ligne 5
                  "Petites envies des civils" = Oui), attend le "done" du civil suivi puis clique la ligne 5
                  (Oui -> Non) pendant que le retour est actif, verifie la preference a 0 et le log
                  [OfflineOptions] sor.ai.errands=0, puis attend la fin du retour. Le profil cam porte la sonde
                  SOR_CAM_STATE=1 ([OfflineCam] state ... : goal, pathing, agentActive, job, dHome, errands)
                  qui montre GoalIdle terminer seul (pathing=0, agentActive=false) sans trace [OfflineErrands]
                  apres la coupure et sans return_timeout. Captures ia-on, ia-off, return, home.
"""
import argparse
import json
import os
import re
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
PROOF = os.environ.get('SOR_ERRANDS_PROOF', '/tmp/sor-errands-proof')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
os.environ['SOR_CURIO_PROOF'] = PROOF
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S6  # noqa: E402

H = S6.H
DEATH_MARK = S6.DEATH_MARK
ALLOWED_JOBS = ('UseToilet', 'GetDrink', 'UseATM', 'GetSupplies', 'GetDrugs')
VENDING_MACHINES = ('PawnShopMachine', 'AmmoDispenser', 'CloneMachine', 'SlotMachine',
                    'CapsuleMachine', 'LoadoutMachine', 'AugmentationBooth')
JOB_TARGETS = {
    'UseToilet': ('Toilet',),
    'UseATM': ('ATMMachine',) + VENDING_MACHINES,
    'GetSupplies': ('Shopkeeper',),
    'GetDrugs': ('DrugDealer',),
    'GetDrink': ('Bartender',),
}
RADIUS = 10.0
MIN_DIST = 2.5
GLOBAL_GAP_MIN = 18.0
COOLDOWN_MIN = 70.0
EVIDENCE_KINDS = ('start', 'use', 'done', 'idle')
RETURN_CUT_REASONS = ('state', 'combat', 'quest', 'job')
# Profil de build "cam" (scripts/offline_rebuild/cam/OfflineCam.cs, non livre) : camera sur un civil.
CAM_BUILD = os.path.join(H.ROOT, 'runtime/unity-project/linux-build-cam')
IA_TAB_XY = (577, 212)
ERRANDS_ROW5_XY = (868, 328)
LEVEL = 2
SAVE_TRIPLE = struct.pack('<iii', 6, 6, 6) + b'\x00' + struct.pack('<i', 1) + b'\x00'


def patch_save_level(home, level, theme=None):
    """Rewrite the curLevel triple of the sample save (6 -> level-1) so the game loads the given level.

    theme (optional) rewrites SaveGameData.levelTheme (offset i+13) : pour un niveau hors 1/4/7/10/13
    (flag7 dans LoadLevel.SetLevelTheme), le theme du niveau vient de ce champ (0 Slums, 1 Industrial,
    2 Park, 3 Downtown, 4 Uptown).
    """
    p = os.path.join(home, '.config/unity3d/Streets of Rogue/Streets of Rogue/CloudData/SavedGame.dat')
    b = bytearray(open(p, 'rb').read())
    i = b.find(SAVE_TRIPLE)
    if i < 0 or b.find(SAVE_TRIPLE, i + 1) >= 0:
        raise RuntimeError('save triple curLevel not found / not unique')
    b[i:i + 12] = struct.pack('<iii', level, level, level)
    if theme is not None:
        b[i + 13:i + 17] = struct.pack('<i', int(theme))
    with open(p, 'wb') as f:
        f.write(b)
    return i


def patch_save_seed(home, seed_num):
    """Rewrite the stored random seed of the sample save (stored value = logged seed - 1, the game adds 1)."""
    p = os.path.join(home, '.config/unity3d/Streets of Rogue/Streets of Rogue/CloudData/SavedGame.dat')
    b = bytearray(open(p, 'rb').read())
    i = b.find(b'xhbwcmkz')
    if i < 0 or b.find(b'xhbwcmkz', i + 1) >= 0:
        raise RuntimeError('save seed letter not found / not unique')
    b[i + 8:i + 12] = struct.pack('<i', seed_num - 1)
    with open(p, 'wb') as f:
        f.write(b)
    return i + 8



def log_lines(ctx):
    return H.read_text(ctx['log']).splitlines()


def errand_lines(ctx):
    return [l.strip() for l in log_lines(ctx) if l.startswith('[OfflineErrands]')]


def parse_pair(txt):
    try:
        a, b = txt.split(',')
        return float(a), float(b)
    except Exception:
        return None, None


def fields(line):
    out = {}
    body = line
    if ' reason=' in line:
        body, out['reason'] = line.split(' reason=', 1)
    m = re.match(r'\[OfflineErrands\] (\S+)', line)
    out['kind'] = m.group(1) if m else ''
    for k in ('t', 'sinceLoad', 'agent', 'job', 'target', 'pos', 'targetPos', 'd',
              'count', 'starts', 'uses', 'aborts', 'bestJob', 'bestDist', 'home', 'dHome', 'pathing'):
        m = re.search(r' ' + k + r'=(\S+)', body)
        if m:
            out[k] = m.group(1)
    for k in ('t', 'sinceLoad', 'd', 'bestDist', 'dHome'):
        if k in out:
            try:
                out[k] = float(out[k])
            except Exception:
                out[k] = None
    for k in ('count', 'starts', 'uses', 'aborts', 'pathing'):
        if k in out:
            try:
                out[k] = int(out[k])
            except Exception:
                out[k] = None
    for k in ('pos', 'targetPos', 'home'):
        if k in out:
            out[k + '_x'], out[k + '_y'] = parse_pair(out[k])
    return out


def parse_events(ctx):
    return [fields(l) for l in errand_lines(ctx)]


CAM_STATE_FIELDS = ('t', 'sinceLoad', 'agent', 'pos', 'home', 'dHome', 'goal', 'pathing',
                    'agentActive', 'brain', 'job', 'jobCode', 'errands', 'inCombat', 'dead')


def parse_cam_state(line):
    out = {}
    for k in CAM_STATE_FIELDS:
        m = re.search(r' ' + k + r'=(\S*)', line)
        if m:
            out[k] = m.group(1)
    for k in ('t', 'sinceLoad', 'dHome'):
        if k in out:
            try:
                out[k] = float(out[k])
            except Exception:
                out[k] = None
    for k in ('pathing', 'agentActive', 'brain', 'errands', 'inCombat', 'dead'):
        if k in out:
            try:
                out[k] = int(out[k])
            except Exception:
                out[k] = None
    for k in ('pos', 'home'):
        if k in out:
            out[k + '_x'], out[k + '_y'] = parse_pair(out[k])
    return out


def cam_follow_agent(ctx):
    for line in log_lines(ctx):
        if line.startswith('[OfflineCam] follow '):
            m = re.search(r' follow agent=(\S+)', line)
            if m:
                return m.group(1)
    return None


def offcut_result(ctx, agent, prefs_after_cut):
    """Branche !on : coupure de sor.ai.errands pendant un retour actif.

    Ordre du journal : [OfflineErrands] done -> [OfflineOptions] sor.ai.errands=0 (clic F1 ligne 5)
    -> plus aucune ligne [OfflineErrands] ; la sonde [OfflineCam] state du profil cam suit le civil
    (goal Idle, pathing=1 puis 0, agentActive=1 puis 0, dHome -> <= 0,75 u stable).
    """
    lines = log_lines(ctx)
    opt_lines = [i for i, l in enumerate(lines) if l.strip() == '[OfflineOptions] sor.ai.errands=0']
    opt_idx = opt_lines[0] if opt_lines else None
    errand_entries = [(i, fields(l)) for i, l in enumerate(lines) if l.startswith('[OfflineErrands]')]
    state_entries = [(i, parse_cam_state(l)) for i, l in enumerate(lines) if l.startswith('[OfflineCam] state ')]
    follower = [(i, s) for i, s in state_entries if agent is not None and s.get('agent') == agent]
    before = [(i, s) for i, s in follower if opt_idx is not None and i < opt_idx]
    after = [(i, s) for i, s in follower if opt_idx is not None and i > opt_idx]
    after_errands = [(i, f) for i, f in errand_entries if opt_idx is not None and i > opt_idx]
    done_idx = next((i for i, f in errand_entries if f.get('kind') == 'done' and f.get('agent') == agent), None)
    last_before = before[-1][1] if before else None
    first_after = after[0][1] if after else None
    term_pair = next(((i, s) for i, s in after
                      if s.get('goal') == 'Idle' and s.get('pathing') == 0 and s.get('agentActive') == 0
                      and s.get('dHome') is not None and s['dHome'] <= 0.75), None)
    term = term_pair[1] if term_pair else None
    last_after = after[-1][1] if after else None
    dwell = None
    if term is not None and last_after is not None and term.get('t') is not None and last_after.get('t') is not None:
        dwell = round(last_after['t'] - term['t'], 2)
    walked = any(s.get('goal') == 'Idle' and s.get('pathing') == 1 and s.get('brain') == 1 for _, s in after)
    home_trace = any(f.get('kind') == 'home' and f.get('agent') == agent for _, f in errand_entries)
    timeout_trace = any(f.get('kind') == 'return_timeout' for _, f in errand_entries)
    cut_trace = any(f.get('kind') == 'return_cut' for _, f in errand_entries)
    idle_before = any(f.get('kind') == 'idle' and f.get('agent') == agent and opt_idx is not None and i < opt_idx
                      for i, f in errand_entries)
    keys = ('t', 'pos', 'home', 'dHome', 'goal', 'pathing', 'agentActive', 'brain', 'job', 'jobCode', 'errands')
    short = ('t', 'pos', 'dHome', 'goal', 'pathing', 'agentActive', 'brain', 'job', 'errands')
    state_before = {k: last_before.get(k) for k in keys} if last_before else None
    state_first = {k: first_after.get(k) for k in short} if first_after else None
    state_final = {k: last_after.get(k) for k in short} if last_after else None
    terminal = {k: term.get(k) for k in short} if term else None
    stable = bool(term is not None and last_after is not None and dwell is not None and dwell >= 2.0
                  and last_after.get('goal') == 'Idle' and last_after.get('pathing') == 0
                  and last_after.get('agentActive') == 0 and last_after.get('dHome') is not None
                  and last_after['dHome'] <= 0.75)
    active_return = bool(last_before is not None and last_before.get('agentActive') == 1
                         and (last_before.get('pathing') != 0
                              or (last_before.get('dHome') is not None and last_before['dHome'] > 0.6))
                         and not home_trace and not timeout_trace and not cut_trace)
    out = {
        'agent': agent,
        'toggleCount': len(opt_lines),
        'toggleLogged': opt_idx is not None,
        'toggleAfterDone': bool(opt_idx is not None and done_idx is not None and opt_idx > done_idx),
        'traceAfterToggle': len(after_errands),
        'traceKindsAfterToggle': sorted(set(f.get('kind') for _, f in after_errands if f.get('kind'))),
        'idleTraceBeforeToggle': idle_before,
        'homeTrace': home_trace,
        'returnTimeoutTrace': timeout_trace,
        'returnCutTrace': cut_trace,
        'stateBeforeToggle': state_before,
        'stateFirstAfterToggle': state_first,
        'stateFinal': state_final,
        'terminal': terminal,
        'goalIdleWalked': walked,
        'dwellSeconds': dwell,
        'stableDwell': stable,
        'stateAfterCount': len(after),
        'prefsAfterCut': prefs_after_cut,
    }
    checks = {
        'offcut_toggle_logged': bool(out['toggleLogged'] and out['toggleCount'] == 1),
        'offcut_pref_off': bool(prefs_after_cut) and prefs_after_cut.get('sor.ai.errands') == '0' and prefs_after_cut.get('sor.ai.classic') == '0',
        'offcut_after_done': bool(out['toggleAfterDone']),
        'offcut_during_active_return': active_return,
        'offcut_no_trace_after': len(after_errands) == 0,
        'offcut_goal_idle_walks': walked,
        'offcut_goal_idle_pathing_0_agent_inactive': bool(term is not None and term.get('pathing') == 0 and term.get('agentActive') == 0),
        'offcut_stable_at_home': stable,
        'offcut_agent_alive': bool(last_after is not None and last_after.get('dead') == 0),
    }
    out['checks'] = checks
    out['valid'] = all(checks.values())
    return out


def target_ok(job, target):
    prefixes = JOB_TARGETS.get(job, ())
    return any(target.startswith(p + '#') for p in prefixes)


def analyse(events, res, offcut=None):
    starts = [e for e in events if e['kind'] == 'start']
    uses = [e for e in events if e['kind'] == 'use']
    dones = [e for e in events if e['kind'] == 'done']
    aborts = [e for e in events if e['kind'] == 'abort']
    idles = [e for e in events if e['kind'] == 'idle']
    homes = [e for e in events if e['kind'] == 'home']
    return_timeouts = [e for e in events if e['kind'] == 'return_timeout']
    return_cuts = [e for e in events if e['kind'] == 'return_cut']
    skips = [e for e in events if e['kind'] == 'skip']
    moves = [e for e in events if e['kind'] == 'move']
    res['counts'] = {
        'starts': len(starts), 'uses': len(uses), 'done': len(dones), 'aborts': len(aborts),
        'idle': len(idles), 'home': len(homes), 'returnTimeouts': len(return_timeouts),
        'returnCuts': len(return_cuts), 'skips': len(skips), 'moves': len(moves),
        'lastCount': (starts[-1].get('count') if starts else 0),
    }
    # episodes: start -> (move/use)* -> done|abort
    episodes = []
    stray = []
    overlaps = []
    cur = None
    for e in events:
        k = e['kind']
        if k == 'start':
            if cur is not None:
                overlaps.append({'active': cur['start'].get('agent'), 'new': e.get('agent'), 't': e.get('t')})
            cur = {'start': e, 'use': None, 'done': None, 'abort': None, 'moves': []}
            episodes.append(cur)
        elif k in ('move', 'use', 'done', 'abort'):
            if cur is None:
                stray.append(e)
                continue
            if e.get('agent') != cur['start'].get('agent'):
                stray.append(e)
                continue
            if k == 'move':
                cur['moves'].append(e)
            elif k == 'use' and cur['use'] is None:
                cur['use'] = e
            elif k == 'done':
                cur['done'] = e
                cur = None
            elif k == 'abort':
                cur['abort'] = e
                cur = None
    res['overlaps'] = overlaps
    res['strayEvents'] = len(stray)
    res['episodes'] = []
    completed = [ep for ep in episodes if ep['done'] is not None and ep['use'] is not None]
    for ep in episodes:
        s = ep['start']
        u = ep['use']
        dn = ep['done']
        ab = ep['abort']
        item = {
            'agent': s.get('agent'), 'job': s.get('job'), 'target': s.get('target'),
            'startT': s.get('t'), 'startD': s.get('d'),
            'startPos': [s.get('pos_x'), s.get('pos_y')],
            'targetPos': [s.get('targetPos_x'), s.get('targetPos_y')],
            'useT': u.get('t') if u else None, 'useD': u.get('d') if u else None,
            'usePos': [u.get('pos_x'), u.get('pos_y')] if u else None,
            'doneT': dn.get('t') if dn else None, 'doneD': dn.get('d') if dn else None,
            'abortT': ab.get('t') if ab else None, 'abortReason': ab.get('reason') if ab else None,
            'moves': [{'t': m.get('t'), 'd': m.get('d'), 'pos': [m.get('pos_x'), m.get('pos_y')]} for m in ep['moves']],
        }
        if u and s.get('pos_x') is not None and u.get('pos_x') is not None:
            item['moved'] = round(((u['pos_x'] - s['pos_x']) ** 2 + (u['pos_y'] - s['pos_y']) ** 2) ** 0.5, 3)
            item['dDrop'] = round((s.get('d') or 0.0) - (u.get('d') or 0.0), 3)
        else:
            item['moved'] = None
            item['dDrop'] = None
        idle = None
        if dn is not None:
            for idle_ev in idles:
                if idle_ev.get('agent') == s.get('agent') and (idle_ev.get('t') or 0.0) >= (dn.get('t') or 0.0):
                    idle = idle_ev
                    break
        item['idleT'] = idle.get('t') if idle else None
        item['idleDHome'] = idle.get('dHome') if idle else None
        home = None
        timed_out = False
        cut = None
        if dn is not None:
            doneT = dn.get('t') or 0.0
            later = [st.get('t') for st in starts if st.get('agent') == s.get('agent') and (st.get('t') or 0.0) > doneT]
            horizon = min(later) if later else float('inf')
            for home_ev in homes:
                if home_ev.get('agent') == s.get('agent') and doneT <= (home_ev.get('t') or 0.0) < horizon:
                    home = home_ev
                    break
            timed_out = any(to.get('agent') == s.get('agent') and doneT <= (to.get('t') or 0.0) < horizon
                            for to in return_timeouts)
            for cut_ev in return_cuts:
                if cut_ev.get('agent') == s.get('agent') and doneT <= (cut_ev.get('t') or 0.0) < horizon:
                    cut = cut_ev
                    break
        item['homeT'] = home.get('t') if home else None
        item['homeDHome'] = home.get('dHome') if home else None
        item['homePathing'] = home.get('pathing') if home else None
        item['returnTimedOut'] = timed_out
        item['returnCutT'] = cut.get('t') if cut else None
        item['returnCutReason'] = cut.get('reason') if cut else None
        res['episodes'].append(item)
    res['completedEpisodes'] = len(completed)
    # rate checks from the trace timestamps
    ts = sorted(s['t'] for s in starts if s.get('t') is not None)
    gaps = [round(b - a, 3) for a, b in zip(ts, ts[1:])]
    res['globalGaps'] = gaps
    per = {}
    for s in starts:
        per.setdefault(s.get('agent'), []).append(s.get('t'))
    agent_gaps = {}
    for ag, tlist in per.items():
        tlist = sorted(t for t in tlist if t is not None)
        g = [round(b - a, 3) for a, b in zip(tlist, tlist[1:])]
        if g:
            agent_gaps[ag] = g
    res['agentGaps'] = agent_gaps
    res['jobs'] = sorted(set(s.get('job') for s in starts if s.get('job')))
    res['targets'] = sorted(set(s.get('target') for s in starts if s.get('target')))
    res['agents'] = sorted(set(s.get('agent') for s in starts if s.get('agent')))
    branches = {
        'UseToilet_Toilet': any(s.get('job') == 'UseToilet' and (s.get('target') or '').startswith('Toilet#') for s in starts),
        'UseATM_ATMMachine': any(s.get('job') == 'UseATM' and (s.get('target') or '').startswith('ATMMachine#') for s in starts),
    }
    for vm in VENDING_MACHINES:
        branches['UseATM_' + vm] = any(s.get('job') == 'UseATM' and (s.get('target') or '').startswith(vm + '#') for s in starts)
    branches['GetDrink_Bartender'] = any(s.get('job') == 'GetDrink' and (s.get('target') or '').startswith('Bartender#') for s in starts)
    branches['GetSupplies_Shopkeeper'] = any(s.get('job') == 'GetSupplies' and (s.get('target') or '').startswith('Shopkeeper#') for s in starts)
    branches['GetDrugs_DrugDealer'] = any(s.get('job') == 'GetDrugs' and (s.get('target') or '').startswith('DrugDealer#') for s in starts)
    res['branches'] = branches
    res['abortReasons'] = sorted(set(a.get('reason') for a in aborts if a.get('reason')))
    bad_jobs = [s for s in starts if s.get('job') not in ALLOWED_JOBS]
    bad_targets = [s for s in starts if not target_ok(s.get('job'), s.get('target') or '')]
    bad_radius = [s for s in starts if s.get('d') is None or s['d'] < MIN_DIST - 0.05 or s['d'] > RADIUS + 0.05]
    res['badJobs'] = bad_jobs
    res['badTargets'] = bad_targets
    res['badRadius'] = bad_radius
    done_eps = [ep for ep in res['episodes'] if ep['doneT'] is not None and ep['useT'] is not None]
    res['useChecks'] = []
    use_ok = True
    moved_ok = True
    timing_ok = True
    for ep in done_eps:
        near = ep['useD'] is not None and ep['useD'] <= 1.45
        moved = ep['moved'] is not None and ep['moved'] >= 0.20
        timing = (ep['startT'] is not None and ep['useT'] is not None and ep['doneT'] is not None
                  and ep['useT'] >= ep['startT'] and ep['doneT'] > ep['useT'] + 1.5)
        res['useChecks'].append({
            'agent': ep['agent'], 'job': ep['job'], 'startD': ep['startD'], 'useD': ep['useD'],
            'moved': ep['moved'], 'dDrop': ep['dDrop'], 'useNear': near, 'movedEnough': moved,
            'timingOk': timing,
        })
        use_ok = use_ok and near
        moved_ok = moved_ok and moved
        timing_ok = timing_ok and timing
    res['returnCuts'] = [{'agent': c.get('agent'), 't': c.get('t'), 'reason': c.get('reason'), 'job': c.get('job'),
                          'dHome': c.get('dHome'), 'pathing': c.get('pathing')} for c in return_cuts]

    def cut_valid(ep):
        return ep['returnCutT'] is not None and ep['returnCutReason'] in RETURN_CUT_REASONS

    def off_valid(ep):
        return (offcut is not None and offcut.get('valid')
                and ep['agent'] == offcut.get('agent') and ep['doneT'] is not None)

    res['idleReturns'] = [ep for ep in done_eps if ep['idleT'] is not None]
    idle_ok = len(done_eps) > 0 and all(ep['idleT'] is not None or cut_valid(ep) or off_valid(ep) for ep in done_eps)
    res['homeReturns'] = [{
        'agent': ep['agent'], 'job': ep['job'], 'doneT': ep['doneT'], 'idleT': ep['idleT'],
        'homeT': ep['homeT'], 'homeDHome': ep['homeDHome'], 'homePathing': ep['homePathing'],
        'returnTimedOut': ep['returnTimedOut'],
        'returnCutT': ep['returnCutT'], 'returnCutReason': ep['returnCutReason'],
    } for ep in done_eps]
    home_ok = len(done_eps) > 0 and all(
        (cut_valid(ep) and not ep['returnTimedOut'])
        or (off_valid(ep) and ep['returnCutT'] is None and not ep['returnTimedOut']) or (
            ep['returnCutT'] is None and ep['homeT'] is not None and ep['homeDHome'] is not None
            and ep['homeDHome'] <= 0.75 and ep['homePathing'] == 0 and not ep['returnTimedOut']
            and ep['idleT'] is not None and ep['homeT'] >= ep['idleT'])
        for ep in done_eps)
    no_timeout = not return_timeouts
    checks = {
        'errand_started': len(starts) >= 1,
        'errand_used': len(uses) >= 1,
        'errand_done': len(dones) >= 1,
        'course_count_ge_1': res['completedEpisodes'] >= 1,
        'vanilla_jobs_only': not bad_jobs,
        'vanilla_targets_only': not bad_targets,
        'start_distance_in_radius': not bad_radius,
        'single_errand_at_a_time': not overlaps,
        'no_stray_events': not stray,
        'use_near_target': use_ok,
        'civilian_moved_to_target': moved_ok,
        'use_then_business_then_done': timing_ok,
        'returned_to_idle': idle_ok,
        'returned_home_before_sleep': home_ok,
        'no_return_timeout': no_timeout,
        'global_gap_ge_18s': all(g >= GLOBAL_GAP_MIN - 0.15 for g in gaps),
        'same_agent_cooldown_ge_70s': all(v >= COOLDOWN_MIN - 0.15 for gs in agent_gaps.values() for v in gs),
    }
    return checks


def collect(name, ctx, ui, res, until, kinds=EVIDENCE_KINDS, max_shots=12):
    seen = 0
    while time.time() < until:
        lines = errand_lines(ctx)
        if len(lines) > seen:
            for line in lines[seen:]:
                ev = fields(line)
                if ev['kind'] in kinds and len(res['shots']) < max_shots:
                    time.sleep(0.08)
                    shot = os.path.join(PROOF, '%s-%02d-%s.png' % (name, len(res['shots']) + 1, ev['kind']))
                    ui.shot(shot)
                    res['shots'].append({'n': len(res['shots']) + 1, 'kind': ev['kind'],
                                         'path': shot, 'line': line})
            seen = len(lines)
        time.sleep(0.12)


def save_result(name, res):
    with open(os.path.join(PROOF, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')


def offcut_loop(name, ctx, ui, res, home, until):
    """Ouvre la page IA du menu F1, attend le done du civil suivi, coupe la ligne 5, attend la fin."""
    ui.key('F1'); time.sleep(0.6)
    ui.click(IA_TAB_XY[0], IA_TAB_XY[1]); time.sleep(0.5)
    shot = os.path.join(PROOF, '%s-%02d-ia-on.png' % (name, len(res['shots']) + 1))
    res['shots'].append({'n': len(res['shots']) + 1, 'kind': 'ia-on', 'path': shot, 'line': ''})
    ui.shot(shot)
    ui.move(ERRANDS_ROW5_XY[0], ERRANDS_ROW5_XY[1])
    followed = cam_follow_agent(ctx)
    res['camFollow'] = followed
    done_line = None
    seen = 0
    while time.time() < until and done_line is None:
        lines = errand_lines(ctx)
        for line in lines[seen:]:
            ev = fields(line)
            if ev['kind'] == 'done' and (followed is None or ev.get('agent') == followed):
                done_line = line
                break
        seen = len(lines)
        if done_line is None:
            time.sleep(0.05)
    res['cutDoneLine'] = done_line
    if done_line is None:
        return {'doneAgent': None}
    done_agent = fields(done_line).get('agent')
    res['cutAgent'] = done_agent
    txt = H.read_text(ctx['log'])
    before_opts = txt.count('[OfflineOptions] sor.ai.errands=')
    for attempt in range(3):
        ui.click(ERRANDS_ROW5_XY[0], ERRANDS_ROW5_XY[1], pause=0.05)
        end = time.time() + 0.6
        while time.time() < end:
            if H.read_text(ctx['log']).count('[OfflineOptions] sor.ai.errands=') > before_opts:
                break
            time.sleep(0.05)
        if H.read_text(ctx['log']).count('[OfflineOptions] sor.ai.errands=') > before_opts:
            break
    txt = H.read_text(ctx['log'])
    res['cutOptionsLineFound'] = '[OfflineOptions] sor.ai.errands=0' in txt
    res['prefs_after_cut'] = H.sor_prefs(home)
    shot = os.path.join(PROOF, '%s-%02d-ia-off.png' % (name, len(res['shots']) + 1))
    res['shots'].append({'n': len(res['shots']) + 1, 'kind': 'ia-off', 'path': shot, 'line': ''})
    ui.shot(shot)
    ui.key('F1'); time.sleep(0.25)
    shot = os.path.join(PROOF, '%s-%02d-return.png' % (name, len(res['shots']) + 1))
    res['shots'].append({'n': len(res['shots']) + 1, 'kind': 'return', 'path': shot, 'line': ''})
    ui.shot(shot)
    home_shot = False
    while time.time() < until:
        states = [parse_cam_state(l) for l in log_lines(ctx) if l.startswith('[OfflineCam] state ')]
        after = [s for s in states if s.get('agent') == done_agent and s.get('errands') == 0]
        term = next((s for s in after
                     if s.get('goal') == 'Idle' and s.get('pathing') == 0 and s.get('agentActive') == 0
                     and s.get('dHome') is not None and s['dHome'] <= 0.75), None)
        if not home_shot and term is not None and after and after[-1].get('t') is not None \
                and term.get('t') is not None and after[-1]['t'] - term['t'] >= 2.0:
            shot = os.path.join(PROOF, '%s-%02d-home.png' % (name, len(res['shots']) + 1))
            res['shots'].append({'n': len(res['shots']) + 1, 'kind': 'home', 'path': shot, 'line': ''})
            ui.shot(shot)
            home_shot = True
        time.sleep(0.1)
    if not home_shot:
        shot = os.path.join(PROOF, '%s-%02d-home.png' % (name, len(res['shots']) + 1))
        res['shots'].append({'n': len(res['shots']) + 1, 'kind': 'home', 'path': shot, 'line': ''})
        ui.shot(shot)
    return {'doneAgent': done_agent}


def session_run(mode, wait_s, level=None, name='', seed=None, theme=None, build='final', cam_agent=None,
                cam_home=None, kinds=None, max_shots=12, pre_shot=0.0, cut_on_return=False):
    on = (mode == 'on')
    if cut_on_return and (not on or build != 'cam' or not cam_agent):
        raise ValueError('--cut-on-return exige --mode on --build cam --cam-agent NAME')
    lvl = LEVEL if level is None else int(level)
    name = name or ('errands-' + mode)
    kinds = tuple(kinds) if kinds else EVIDENCE_KINDS
    home = os.path.join(PROOF, 'home-' + name)
    if on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.errands': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    res = {'session': name, 'mode': mode, 'level': lvl, 'seed': seed, 'theme': theme, 'build': build,
           'waitSeconds': wait_s, 'kinds': list(kinds), 'maxShots': max_shots, 'camAgent': cam_agent,
           'camHome': cam_home, 'cutOnReturn': cut_on_return, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    res['savePatchOffset'] = patch_save_level(home, lvl - 1, theme)
    if seed is not None:
        res['saveSeedOffset'] = patch_save_seed(home, int(seed))
    env = {'SOR_AI_TRACE': '1'}
    if cam_agent:
        env['SOR_CAM_AGENT'] = cam_agent
        if cam_home:
            env['SOR_CAM_HOME'] = cam_home
        if cut_on_return:
            env['SOR_CAM_STATE'] = '1'
    ctx = H.launch(CAM_BUILD if build == 'cam' else H.BUILD_FINAL, home, name, env)
    ui = None
    try:
        ui = S6.boot_level7(ctx)
        res['boot_prefs_line'] = next((l.strip() for l in log_lines(ctx) if '[OfflineAI] prefs' in l), None)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        res['entered'] = None
        t0 = time.time()
        cut_ctx = None
        if cut_on_return:
            cut_ctx = offcut_loop(name, ctx, ui, res, home, t0 + wait_s)
        else:
            if pre_shot > 0:
                time.sleep(pre_shot)
                shot = os.path.join(PROOF, '%s-%02d-post.png' % (name, len(res['shots']) + 1))
                ui.shot(shot)
                res['shots'].append({'n': len(res['shots']) + 1, 'kind': 'post', 'path': shot, 'line': ''})
            collect(name, ctx, ui, res, t0 + wait_s, kinds, max_shots)
        events = parse_events(ctx)
        offcut = None
        if cut_on_return:
            done_agent = (cut_ctx or {}).get('doneAgent')
            offcut = offcut_result(ctx, done_agent, res.get('prefs_after_cut'))
            res['offcut'] = offcut
        res['errandLines'] = errand_lines(ctx)[:300]
        res['events'] = events[:300]
        res['player_dead'] = DEATH_MARK in H.read_text(ctx['log'])
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        txt = H.read_text(ctx['log'])
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['theme_line'] = next((l.strip() for l in txt.splitlines() if l.strip().startswith('Set Level Theme:')), None)
        res['level_line'] = next((l.strip() for l in txt.splitlines() if l.strip().startswith('LEVEL NUM:')), None)
        checks = {
            'level_loaded_' + str(lvl): ('LEVEL NUM: %d - %d (Endless)' % (lvl, lvl)) in txt,
            'boot_errands_' + ('1' if on else '0'): res['boot_prefs_line'] is not None and ('errands=' + ('1' if on else '0')) in res['boot_prefs_line'],
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
            'zero_exceptions': res['exception_count'] == 0,
            'player_alive': not res['player_dead'],
        }
        if on:
            checks.update(analyse(events, res, offcut=offcut))
            if cut_on_return:
                checks['screenshots_ia_return_home'] = all(
                    sum(1 for s in res['shots'] if s['kind'] == k) >= 1 for k in ('ia-on', 'ia-off', 'return', 'home'))
                if offcut:
                    checks.update(offcut.get('checks', {}))
            else:
                checks['screenshots_start_use_done'] = all(
                    sum(1 for s in res['shots'] if s['kind'] == k) >= 1 for k in ('start', 'use', 'done') if k in kinds)
            if cam_agent:
                checks['cam_boot'] = '[OfflineCam] boot' in txt
                checks['cam_follow'] = '[OfflineCam] follow' in txt
                checks['cam_errors_0'] = '[OfflineCam] error' not in txt
                if pre_shot > 0:
                    checks['screenshot_post'] = any(s['kind'] == 'post' for s in res['shots'])
        else:
            checks['vanilla_off_no_line'] = len(res['errandLines']) == 0
            checks['vanilla_off_zero_course'] = len(events) == 0
        res['checks'] = checks
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    save_result(name, res)
    return res


def session_probe(mode, name, seconds=15.0, settle=2.0):
    home = os.path.join(PROOF, 'home-probe-' + name)
    if mode == 'on':
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.errands': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    out = os.path.join(PROOF, name + '.json')
    for pth in (out, out + '.tmp'):
        if os.path.exists(pth):
            os.remove(pth)
    load_start = list(os.getloadavg())
    env = {
        'SOR_BENCH_OUT': out,
        'SOR_BENCH_SECONDS': str(seconds),
        'SOR_BENCH_SETTLE': str(settle),
        'SOR_BENCH_ALLOC': '1',
        'SOR_BENCH_LABEL': name,
        'SOR_BENCH_BUILD': 'measurement',
        'SOR_BENCH_SCENE': 'resume_save_level_7_step7_errands_15s',
    }
    ctx = H.launch(H.BUILD_MEASURE, home, name, env)
    res = {'name': name, 'on': mode == 'on', 'loadStart': load_start, 'prefs': H.sor_prefs(home)}
    ui = None
    try:
        if not H.wait_log(ctx['log'], 'Window Gain Focus', 40):
            raise RuntimeError('main menu marker missing')
        time.sleep(4.5)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)
        ui.click(640, 414, pause=0.5)
        if not H.wait_log(ctx['log'], '[PerfProbe] START', 14):
            ui.click(640, 414, pause=0.5)
            if not H.wait_log(ctx['log'], '[PerfProbe] START', 40):
                raise RuntimeError('PerfProbe START missing')
        if not H.wait_log(ctx['log'], '[PerfProbe] DONE', 45):
            raise RuntimeError('PerfProbe DONE missing')
        end = time.time() + 10
        while time.time() < end and not (os.path.isfile(out) and os.path.getsize(out) > 100):
            time.sleep(0.2)
        time.sleep(0.5)
        data = json.load(open(out, encoding='utf-8'))
        res['loadEnd'] = list(os.getloadavg())
        data['driver'] = {
            'name': name, 'home': home, 'sourceLog': ctx['log'], 'sourceLogSha256': H.sha_file(ctx['log']),
            'buildDir': os.path.relpath(H.BUILD_MEASURE, H.ROOT),
            'prefs': H.sor_prefs(home), 'loadStart': load_start, 'loadEnd': res['loadEnd'],
            'env': {'SOR_BENCH_SECONDS': str(seconds), 'SOR_BENCH_SETTLE': str(settle), 'SOR_BENCH_ALLOC': '1'},
        }
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write('\n')
        res['data'] = {k: data.get(k) for k in ('frames', 'fpsAvg', 'fps1Low', 'frameMsAvg', 'frameMsP50', 'frameMsP95',
                                                'frameMsP99', 'frameMsWorst', 'gcAllocBytesPerFrame', 'gcAllocFrames',
                                                'gcCollections', 'gcPauseCount', 'gcPauseMsTotal', 'durationSeconds',
                                                'sceneStable')}
        res['game'] = data.get('game')
        txt = H.read_text(ctx['log'])
        res['exceptions'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['prefs_boot_line'] = next((l.strip() for l in txt.splitlines() if '[OfflineAI] prefs' in l), None)
        res['errandLines'] = len(errand_lines(ctx))
        res['checks'] = {
            'probe_done': True,
            'zero_exceptions': res['exceptions'] == 0,
            'prefs_on' if mode == 'on' else 'prefs_off': res['prefs_boot_line'] is not None and ('errands=' + ('1' if mode == 'on' else '0')) in res['prefs_boot_line'],
        }
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    with open(os.path.join(PROOF, name + '.result.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True, choices=['run', 'probe'])
    ap.add_argument('--mode', choices=['on', 'off'], default='on')
    ap.add_argument('--name', default='')
    ap.add_argument('--seconds', type=float, default=15.0)
    ap.add_argument('--wait', type=float, default=0.0)
    ap.add_argument('--level', type=int, default=0, help='niveau a charger (defaut 2 ; triple curLevel = niveau - 1)')
    ap.add_argument('--seed', type=int, default=0, help='graine de niveau (randomSeedNum enregistre dans la sauvegarde ; defaut = sauvegarde inchangee)')
    ap.add_argument('--theme', type=int, default=None, help='force SaveGameData.levelTheme (0 Slums, 1 Industrial, 2 Park, 3 Downtown, 4 Uptown)')
    ap.add_argument('--build', choices=['final', 'cam'], default='final', help='build utilise (defaut final ; cam = linux-build-cam avec OfflineCam, preuve visuelle)')
    ap.add_argument('--cam-agent', default='', help='nom du civil suivi par la camera (profil cam, SOR_CAM_AGENT)')
    ap.add_argument('--cam-home', default='', help='position de depart du civil suivi x,y (profil cam, SOR_CAM_HOME)')
    ap.add_argument('--kinds', default='', help='types de captures separes par des virgules (defaut start,use,done,idle)')
    ap.add_argument('--max-shots', type=int, default=12, help='plafond de captures (defaut 12)')
    ap.add_argument('--pre-shot', type=float, default=0.0, help='capture post apres ce delai (s) apres le chargement, avant les evenements')
    ap.add_argument('--cut-on-return', action='store_true',
                    help='branche !on : coupe sor.ai.errands via F1 page IA ligne 5 pendant un retour actif, puis suit GoalIdle (exige --mode on --build cam --cam-agent)')
    a = ap.parse_args()
    if a.cut_on_return and (a.session != 'run' or a.mode != 'on' or a.build != 'cam' or not a.cam_agent):
        ap.error('--cut-on-return exige --session run --mode on --build cam --cam-agent NAME')
    if a.session == 'run':
        r = session_run(a.mode, a.wait or (150.0 if a.mode == 'on' else 45.0), level=(a.level or None), name=a.name,
                        seed=(a.seed or None), theme=a.theme, build=a.build,
                        cam_agent=(a.cam_agent or None), cam_home=(a.cam_home or None),
                        kinds=(tuple(k for k in a.kinds.split(',') if k) if a.kinds else None),
                        max_shots=a.max_shots, pre_shot=a.pre_shot, cut_on_return=a.cut_on_return)
    else:
        r = session_probe(a.mode, a.name or ('probe-errands-' + a.mode), a.seconds)
    print('RESULT ' + json.dumps(r, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': True}).values())
    sys.exit(0 if ok else 2)
