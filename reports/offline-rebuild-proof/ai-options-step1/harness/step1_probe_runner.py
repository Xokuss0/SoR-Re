#!/usr/bin/env python3
"""PerfProbe runner for step 1 (measurement build, 15 s, settle 2, --alloc)."""
import argparse, hashlib, json, os, re, shutil, signal, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import step1_ui_harness as H

ROOT = H.ROOT
MEASURE = os.path.join(ROOT, 'runtime/unity-project/linux-build-measure')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--name', required=True)
    ap.add_argument('--seconds', type=float, default=15.0)
    ap.add_argument('--settle', type=float, default=2.0)
    ap.add_argument('--label', default='')
    a = ap.parse_args()
    home = os.path.join(H.PROOF, 'home-probe-' + a.name)
    H.seed_home(home)
    out = os.path.join(H.PROOF, a.name + '.json')
    for p in (out, out + '.tmp'):
        if os.path.exists(p):
            os.remove(p)
    env = {
        'SOR_BENCH_OUT': out,
        'SOR_BENCH_SECONDS': str(a.seconds),
        'SOR_BENCH_SETTLE': str(a.settle),
        'SOR_BENCH_ALLOC': '1',
        'SOR_BENCH_LABEL': a.label or a.name,
        'SOR_BENCH_BUILD': 'measurement',
        'SOR_BENCH_SCENE': 'resume_save_level_7_step1_15s',
    }
    ctx = H.launch(home, a.name, extra_env=env, build_dir=MEASURE)
    res = {'name': a.name}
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
        data['driver'] = {
            'name': a.name, 'home': home, 'sourceLog': ctx['log'], 'sourceLogSha256': H.sha_file(ctx['log']),
            'buildDir': os.path.relpath(MEASURE, ROOT),
            'env': {'SOR_BENCH_SECONDS': str(a.seconds), 'SOR_BENCH_SETTLE': str(a.settle), 'SOR_BENCH_ALLOC': '1'},
        }
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.write('\n')
        res['data'] = {k: data.get(k) for k in ('frames', 'fpsAvg', 'fps1Low', 'frameMsAvg', 'frameMsP50', 'frameMsP95', 'frameMsP99', 'frameMsWorst',
                                                'gcAllocBytesPerFrame', 'gcAllocFrames', 'gcCollections', 'gcPauseCount', 'gcPauseMsTotal',
                                                'durationSeconds', 'sceneStable')}
        res['game'] = data.get('game')
        res['load'] = data.get('load')
    except Exception as e:
        res['error'] = '%s: %s' % (type(e).__name__, e)
    if ui:
        ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
    res['log'] = ctx['log']; res['log_sha256'] = H.sha_file(ctx['log']) if os.path.isfile(ctx['log']) else None
    with open(os.path.join(H.PROOF, a.name + '.result.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print(json.dumps(res, ensure_ascii=False))

if __name__ == '__main__':
    main()
