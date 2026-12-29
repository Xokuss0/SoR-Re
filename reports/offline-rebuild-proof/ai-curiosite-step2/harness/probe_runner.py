#!/usr/bin/env python3
"""PerfProbe runner for step 2 (measurement build, 15 s, settle 2 s, --alloc).

Runs the same level-7 resume scene with sor.ai.curiosite=0 (off) or =1 (on).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ai_curio_harness as H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', required=True)
    ap.add_argument('--on', action='store_true')
    ap.add_argument('--seconds', type=float, default=15.0)
    ap.add_argument('--settle', type=float, default=2.0)
    ap.add_argument('--label', default='')
    a = ap.parse_args()
    home = os.path.join(H.PROOF, 'home-probe-' + a.name)
    if a.on:
        H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.curiosite': 1})
    else:
        H.make_home(home, ai={'sor.ai.classic': 0})
    out = os.path.join(H.PROOF, a.name + '.json')
    for p in (out, out + '.tmp'):
        if os.path.exists(p):
            os.remove(p)
    load_start = list(os.getloadavg())
    env = {
        'SOR_BENCH_OUT': out,
        'SOR_BENCH_SECONDS': str(a.seconds),
        'SOR_BENCH_SETTLE': str(a.settle),
        'SOR_BENCH_ALLOC': '1',
        'SOR_BENCH_LABEL': a.label or a.name,
        'SOR_BENCH_BUILD': 'measurement',
        'SOR_BENCH_SCENE': 'resume_save_level_7_step2_15s',
    }
    ctx = H.launch(H.BUILD_MEASURE, home, a.name, extra_env=env)
    res = {'name': a.name, 'on': a.on, 'loadStart': load_start, 'prefs': H.sor_prefs(home)}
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
            'name': a.name, 'home': home, 'sourceLog': ctx['log'], 'sourceLogSha256': H.sha_file(ctx['log']),
            'buildDir': os.path.relpath(H.BUILD_MEASURE, H.ROOT),
            'prefs': H.sor_prefs(home),
            'loadStart': load_start, 'loadEnd': res['loadEnd'],
            'env': {'SOR_BENCH_SECONDS': str(a.seconds), 'SOR_BENCH_SETTLE': str(a.settle), 'SOR_BENCH_ALLOC': '1'},
        }
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write('\n')
        res['data'] = {k: data.get(k) for k in ('frames', 'fpsAvg', 'fps1Low', 'frameMsAvg', 'frameMsP50', 'frameMsP95', 'frameMsP99', 'frameMsWorst',
                                                'gcAllocBytesPerFrame', 'gcAllocFrames', 'gcCollections', 'gcPauseCount', 'gcPauseMsTotal',
                                                'durationSeconds', 'sceneStable')}
        res['game'] = data.get('game')
        res['exceptions'] = sum(1 for l in H.read_text(ctx['log']).splitlines() if 'Exception' in l)
        res['prefs_boot_line'] = next((l.strip() for l in H.read_text(ctx['log']).splitlines() if '[OfflineAI] prefs' in l), None)
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']
    res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    with open(os.path.join(H.PROOF, a.name + '.result.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
        f.write('\n')
    print(json.dumps(res, ensure_ascii=False))


if __name__ == '__main__':
    main()
