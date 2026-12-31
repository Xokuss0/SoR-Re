#!/usr/bin/env python3
"""Workshop chunk pack in game harness (M08).

Headless gamescope 1280x800, isolated HOME (the 15 bundled workshop chunk packs are
copied at boot by IntegratedWorkshopContent), XTest clicks. Steps follow the flow
found in attempt 1:
  title -> START GAME -> Custom Content -> Load Chunk Packs -> Chunkmania + E ->
  Exclude standard chunks On -> Start Game -> Quick-Start -> char select -> E.
Records a screenshot after each step, every [ChunkPacks] trace line, and decodes the
offline autosave (SavedGame.ssvsave) to check chunkPackNames.
"""
import argparse
import base64
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROOF = os.environ.get('SOR_CHUNK_PROOF', '/tmp/sor-chunk')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S  # noqa: E402
import ai_curio_harness as H  # noqa: E402
H.PROOF = PROOF


def decode_saved_game(home):
    """Return info about SavedGame.ssvsave: bytes, chunkPackNames found in BinaryFormatter data."""
    root = os.path.join(home, '.local/share/StreetsOfRogue-Rebuild/saves/game')
    out = {'found': False}
    if not os.path.isdir(root):
        return out
    for f in sorted(os.listdir(root)):
        if f.endswith('.ssvsave'):
            p = os.path.join(root, f)
            raw = open(p, 'rb').read()
            info = {'file': f, 'bytes': len(raw), 'has_chunkmania': False, 'has_chunkpacks_marker': b'Chunkmania' in raw}
            if b'\n{' in raw:
                try:
                    payload = json.loads(raw.split(b'\n', 2)[2].decode('utf-8'))
                    info['summary'] = payload.get('summary')
                    data = base64.b64decode(payload.get('data', ''))
                    info['has_chunkmania'] = b'Chunkmania' in data
                    info['data_bytes'] = len(data)
                    info['has_useCustom'] = b'useCustomLevelChunks' in data
                    # chunkPackNames is a List<string>; look for ASCII strings near the field name
                except Exception as e:
                    info['decode_error'] = str(e)
            if f == 'SavedGame.ssvsave':
                out = info
                out['found'] = True
    return out


def trace_lines(txt):
    return [l.strip() for l in txt.splitlines() if '[ChunkPacks]' in l]


def session(name='chunkpack', select_pack=True):
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home)
    ctx = H.launch(H.BUILD_FINAL, home, name, {})
    ui = None
    res = {'session': name, 'steps': [], 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        H.boot(ctx)
        ui = H.Ui(ctx['xdisp'])
        time.sleep(1.0)

        def step(label, fn, wait=0.8):
            t0 = time.time()
            fn()
            time.sleep(wait)
            p = os.path.join(PROOF, '%s-%02d-%s.png' % (name, len(res['shots']) + 1, label))
            res['shots'].append(ui.shot(p)['file'])
            txt = H.read_text(ctx['log'])
            res['steps'].append({'step': label, 'trace': trace_lines(txt), 'log_bytes': len(txt)})

        step('title', lambda: None, 0.3)
        step('start-menu', lambda: ui.click(640, 458), 1.0)
        step('custom-content', lambda: ui.click(640, 480), 1.0)
        step('chunk-packs', lambda: ui.click(640, 376), 1.2)
        if select_pack:
            step('chunkmania-click', lambda: ui.click(640, 222), 0.6)
            step('chunkmania-select', lambda: ui.key('e'), 0.8)
            step('exclude-on', lambda: ui.click(915, 481), 0.8)
        step('gametype-modal', lambda: ui.click(390, 450), 1.0)
        step('quickstart-click', lambda: ui.click(640, 357), 1.2)
        step('one-player-click', lambda: ui.click(640, 314), 1.2)

        # wait for the start marker (HomeBase start) then char select, then accept
        H.wait_log(ctx['log'], 'STARTING GAME', 20)
        time.sleep(0.8)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-11-after-starting.png'))['file'])
        H.wait_log(ctx['log'], 'InitialCharacterSelect3 HomeBase', 30)
        time.sleep(2.5)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-12-charselect.png'))['file'])
        res['steps'].append({'step': 'charselect-ready', 'trace': trace_lines(H.read_text(ctx['log']))})
        ui.key('e', pause=1.5)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-13-after-accept.png'))['file'])
        H.wait_log(ctx['log'], 'LEVEL NUM: 1 - 1', 35)
        time.sleep(3.0)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-14-level1.png'))['file'])

        txt = H.read_text(ctx['log'])
        res['trace'] = trace_lines(txt)
        res['log_has_start'] = 'STARTING GAME' in txt
        res['log_level1'] = 'LEVEL NUM: 1 - 1' in txt
        res['used_chunks_lines'] = [l.strip() for l in txt.splitlines() if 'UsedChunks' in l]
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        res['exception_lines'] = [l.strip() for l in txt.splitlines() if 'Exception' in l][:10]
        res['saved_game'] = decode_saved_game(home)
        # The SavedGame.ssvsave written at this point is the game's "invalidate" save
        # (CreateSavedGameData with invalidate=true, curLevel 0) from Invalidate2, not the
        # real game save; chunkPackNames is therefore expected to be empty there.
        res['saved_game_is_invalidate'] = bool((res['saved_game'].get('summary') or {}).get('invalidate'))
        tr = res['trace']
        res['checks'] = {
            'trace_has_startoffline': any('StartOffline' in l for l in tr),
            'trace_has_loadchunklist': any('LoadChunkListBasic' in l for l in tr),
            'trace_has_restart': any('RestartGame' in l for l in tr),
            'log_level1': bool(res['log_level1']),
            'zero_exceptions': res['exception_count'] == 0,
        }
        if select_pack:
            res['checks'].update({
                'pack_added_1': any('StartOffline' in l and ' cur=1 ' in l and ' chunkPacks=1 ' in l for l in tr),
                'exclude_standard_only_pack_chunks': any('LoadChunkListBasic chunkPacks=1 chunkListBasic=46 useCustom=True useOnly=True' in l for l in tr),
                'restart_level1_keeps_pack': any('RestartGame level=1 chunkPacks=1 useCustom=True useOnly=True' in l for l in tr),
            })
        else:
            res['checks'].update({
                'control_no_pack': any('StartOffline' in l and ' cur=0 ' in l and ' chunkPacks=0 ' in l for l in tr),
                'control_standard_chunks_255': any('LoadChunkListBasic chunkPacks=0 chunkListBasic=255 useCustom=True useOnly=False' in l for l in tr),
                'control_restart_level1': any('RestartGame level=1 chunkPacks=0 useCustom=True useOnly=False' in l for l in tr),
            })
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    with open(os.path.join(PROOF, name + '.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', default='chunkpack')
    ap.add_argument('--control', action='store_true', help='skip chunk pack selection (standard chunks control run)')
    a = ap.parse_args()
    r = session(name=a.name, select_pack=not a.control)
    print('RESULT ' + json.dumps({k: v for k, v in r.items() if k not in ('steps',)}, ensure_ascii=False))
    ok = 'error' not in r and all(r.get('checks', {'x': False}).values())
    sys.exit(0 if ok else 2)
