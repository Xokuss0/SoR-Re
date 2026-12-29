#!/usr/bin/env python3
"""Mini-run découverte LAN (build final étape 1) : client compatible puis incompatible, hôte relancé si besoin."""
import sys, os, time, json, shutil, hashlib
sys.path.insert(0, '/home/dadounipattate/SoR-RE/reports/offline-rebuild-proof/p2p-step1/harness')
import sor_p2p_lib as L
W = '/tmp/sor-p2p-disc'; OUT = os.path.join(W, 'out')
L.WORK = W
hb = os.path.join(W, 'host-build'); cb = os.path.join(W, 'client-build')
for d in (hb, cb):
    if os.path.isdir(d): shutil.rmtree(d)
    shutil.copytree(L.SRC_BUILD, d, symlinks=True)
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for c in iter(lambda: f.read(1<<20), b''): h.update(c)
    return h.hexdigest()
def goto_lan(ui):
    ui.click(640, 462); time.sleep(0.7)
    ui.click(640, 376); time.sleep(0.7)
    ui.click(640, 402); time.sleep(0.9)
res = {'date': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
       'build': {'exeSha256': sha(os.path.join(hb, 'StreetsOfRogueLinux.x86_64')),
                 'dllSha256': sha(os.path.join(hb, 'StreetsOfRogueLinux_Data/Managed/Assembly-CSharp.dll')),
                 'txtSha256': sha(os.path.join(hb, 'StreetsOfRogueLinux_Data/StreamingAssets/OfflineAI/repliques.txt'))},
       'compatible': {}, 'incompatible': {}}
def try_client(tag, with_mod, expect_line):
    out = {'attempts': []}
    home = os.path.join(W, 'client-' + tag); L.seed_home(home)
    if with_mod:
        ed = os.path.join(home, '.local/share/StreetsOfRogue-Rebuild/ChunkPackDownloads')
        os.makedirs(ed, exist_ok=True)
        with open(os.path.join(ed, 'TestModCharacter.txt'), 'w', encoding='utf-8') as f:
            f.write('test mod character for step 1 P2P refusal test\n')
    client = None; uic = None; keep_host = None; keep_uih = None
    try:
        client = L.launch(cb, home, 'disc-client-' + tag)
        if not L.wait_log(client['log'], 'Window Gain Focus', 40):
            out['error'] = 'client main menu missing'; return out
        out['clientDisplay'] = client['xdisp']
        for attempt in range(1, 7):
            h = os.path.join(W, 'host-home-' + tag + '-' + str(attempt)); L.seed_home(h)
            host = None; uih = None
            try:
                host = L.launch(hb, h, 'disc-host-' + tag + '-a' + str(attempt))
                if not L.wait_log(host['log'], 'Window Gain Focus', 40):
                    out['attempts'].append({'attempt': attempt, 'error': 'host menu missing'}); continue
                time.sleep(4.5)
                uih = L.Ui(host['xdisp']); time.sleep(1.0)
                goto_lan(uih)
                uih.set_field(760, 200, 'hotetest')
                uih.click(640, 400); time.sleep(1.0)
                ready = L.wait_log(host['log'], '[P2P] Host ready', 12)
                got = ready and L.wait_log(client['log'], expect_line, 7)
                out['attempts'].append({'attempt': attempt, 'hostReady': ready, 'discovered': got, 'hostDisplay': host['xdisp']})
                if got:
                    out['attempt'] = attempt
                    out['discoveredLine'] = [ln.strip() for ln in L.read_text(client['log']).splitlines() if 'LAN discovery found host' in ln][:3]
                    out['modsLine'] = [ln.strip() for ln in L.read_text(client['log']).splitlines() if 'Mods/custom content hash' in ln][:1]
                    out['hostSelfDiscovered'] = 'LAN discovery found host' in L.read_text(host['log'])
                    keep_host, keep_uih = host, uih
                    host = None; uih = None
                    out['hostLog'] = os.path.join(OUT, 'step1-p2p-disc-' + tag + '-host.game.log')
                    shutil.copy2(keep_host['log'], out['hostLog'])
                    break
            finally:
                if uih: uih.close()
                if host: L.stop(host['proc'], host['gsf'])
                time.sleep(1.0)
        if out.get('attempt'):
            time.sleep(4.5)
            uic = L.Ui(client['xdisp']); time.sleep(1.0)
            goto_lan(uic); time.sleep(1.0)
            out['log'] = os.path.join(OUT, 'step1-p2p-disc-' + tag + '.game.log')
            shutil.copy2(client['log'], out['log'])
            out['shot'] = uic.shot(os.path.join(OUT, 'step1-p2p-disc-' + tag + '.png'))
        return out
    finally:
        if uic: uic.close()
        if keep_uih: keep_uih.close()
        if keep_host: L.stop(keep_host['proc'], keep_host['gsf'])
        if client: L.stop(client['proc'], client['gsf'])
        time.sleep(1.0)
try:
    res['compatible'] = try_client('compatible', False, '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)')
    res['incompatible'] = try_client('incompatible', True, '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i (incompatible), compatible=False)')
finally:
    with open(os.path.join(OUT, 'disc-result.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False); f.write('\n')
    print('RESULT ' + json.dumps(res, ensure_ascii=False))
