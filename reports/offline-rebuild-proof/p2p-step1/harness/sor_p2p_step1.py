#!/usr/bin/env python3
"""Step 1 final build P2P replay: join, mod refusal, timeout (two headless gamescope instances)."""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, '/tmp')
import sor_p2p_lib as L

ROOT = L.ROOT
WORK = L.WORK
OUT = os.path.join(WORK, 'out')
FINAL_BUILD = os.path.join(ROOT, 'runtime/unity-project/linux-build')
EXPECT_EXE = '0bfe51325720c950b4ad75ce7c3b65595fd7e939908520ec33600919919327a8'
EXPECT_DLL = 'af091d7a692006d118c23c8566ec7b5a7c0449f196aabf6e9b4206c7c4d2e896'
EXPECT_TXT = '107f75d6221d55b15ce1ee86fb62bee1e49d71f7b46941ef558a295990de3ad2'
MODS_HOST = 'mods-v1:a05bfda85ae77868f1a6eafa3d0e5cfb2c72cd07d5fbf2628a7a0caaeecf1c35'
MODS_CLIENT = 'mods-v1:7fc225dd3f1ef22abc86662236bbbdd8409b72892fc62dda7f61181901dc561d'

def exc_count(log):
    return sum(1 for ln in L.read_text(log).splitlines() if 'Exception' in ln)

def goto_lan(ui):
    ui.click(640, 462); time.sleep(0.7)
    ui.click(640, 376); time.sleep(0.7)
    ui.click(640, 402); time.sleep(0.9)

def set_name_ip_port(ui, name, ip=None, port=None):
    ui.set_field(760, 200, name)
    if ip is not None:
        ui.set_field(760, 466, ip)
    if port is not None:
        ui.set_field(760, 520, port)

def ss_ports():
    try:
        r = subprocess.run(['ss', '-lunp'], capture_output=True, text=True, timeout=10)
        return [ln.strip() for ln in r.stdout.splitlines() if '27015' in ln or '27026' in ln]
    except Exception as e:
        return ['ss error: %s' % e]

def main():
    res = {'date': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'build': {}, 'join': {}, 'modRefusal': {}, 'timeout': {}}
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)
    # fresh copies of the delivered final build
    hb = os.path.join(WORK, 'host-build'); cb = os.path.join(WORK, 'client-build')
    for d in (hb, cb):
        if os.path.isdir(d):
            shutil.rmtree(d)
        shutil.copytree(FINAL_BUILD, d, symlinks=True)
    for label, d in (('host', hb), ('client', cb)):
        res['build'][label] = {
            'dir': d,
            'exeSha256': L.sha_file(os.path.join(d, 'StreetsOfRogueLinux.x86_64')),
            'dllSha256': L.sha_file(os.path.join(d, 'StreetsOfRogueLinux_Data/Managed/Assembly-CSharp.dll')),
            'txtSha256': L.sha_file(os.path.join(d, 'StreetsOfRogueLinux_Data/StreamingAssets/OfflineAI/repliques.txt')),
        }
    res['build']['matchesFinal'] = all(
        res['build'][k]['exeSha256'] == EXPECT_EXE and res['build'][k]['dllSha256'] == EXPECT_DLL and res['build'][k]['txtSha256'] == EXPECT_TXT
        for k in ('host', 'client'))
    res['build']['finalDllSha256'] = L.sha_file(os.path.join(FINAL_BUILD, 'StreetsOfRogueLinux_Data/Managed/Assembly-CSharp.dll'))
    res['build']['finalExeSha256'] = L.sha_file(os.path.join(FINAL_BUILD, 'StreetsOfRogueLinux.x86_64'))
    res['build']['finalTxtSha256'] = L.sha_file(os.path.join(FINAL_BUILD, 'StreetsOfRogueLinux_Data/StreamingAssets/OfflineAI/repliques.txt'))

    # ---------- JOIN ----------
    h = os.path.join(WORK, 'h'); c = os.path.join(WORK, 'c')
    L.seed_home(h); L.seed_home(c)
    host = client = None
    uih = uic = None
    try:
        host = L.launch(hb, h, 'join-host')
        if not L.wait_log(host['log'], 'Window Gain Focus', 40):
            raise RuntimeError('host main menu missing')
        res['join']['hostListenerBeforeClientLaunch'] = L.wait_log(host['log'], '[P2P] LAN discovery ready on UDP broadcast port 27016', 10)
        time.sleep(4.5)
        uih = L.Ui(host['xdisp'])
        time.sleep(1.0)
        goto_lan(uih)
        set_name_ip_port(uih, 'hotetest')
        uih.click(640, 400); time.sleep(1.0)
        if not L.wait_log(host['log'], '[P2P] Host ready', 12):
            raise RuntimeError('host ready missing')
        if not L.wait_log(host['log'], 'InitialCharacterSelect3 Normal', 20):
            raise RuntimeError('host character select missing')
        res['join']['ssWhileHosting'] = ss_ports()
        # launch the client only once the host is already hosting and beaconing
        client = L.launch(cb, c, 'join-client')
        if not L.wait_log(client['log'], 'Window Gain Focus', 40):
            raise RuntimeError('client main menu missing')
        time.sleep(4.5)
        uic = L.Ui(client['xdisp'])
        time.sleep(1.0)
        res['join']['displays'] = {'host': host['xdisp'], 'client': client['xdisp']}
        goto_lan(uic)
        set_name_ip_port(uic, 'clienttest', '127.0.0.1', '27015')
        L.wait_log(client['log'], '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)', 6)
        uic.click(640, 573); time.sleep(0.8)
        if not L.wait_log(client['log'], '[P2P] Handshake OK; joining match', 15):
            raise RuntimeError('client handshake OK missing')
        if not L.wait_log(host['log'], '[P2P] Handshake accepted: clienttest from 127.0.0.1 (version=v99i)', 10):
            raise RuntimeError('host handshake accepted missing')
        if not (L.wait_log(host['log'], 'InitialCharacterSelect3 Normal', 20) and L.wait_log(client['log'], 'InitialCharacterSelect3 Normal', 20)):
            raise RuntimeError('character select missing')
        time.sleep(1.5)
        res['join']['shots'] = {}
        res['join']['shots']['select-host'] = uih.shot(os.path.join(OUT, 'step1-p2p-select-host.png'))
        res['join']['shots']['select-client'] = uic.shot(os.path.join(OUT, 'step1-p2p-select-client.png'))
        # choose Slum Dweller on both: slot is pre-selected, one click accepts (a 2nd click toggles off)
        for ui, ctx in ((uih, host), (uic, client)):
            ui.click(456, 334); time.sleep(0.8)
            if not L.wait_log(ctx['log'], 'Character Accepted: 0', 4):
                ui.click(456, 334); time.sleep(0.8)
        time.sleep(0.6)
        res['join']['shots']['select-accepted-host'] = uih.shot(os.path.join(OUT, 'step1-p2p-select-accepted-host.png'))
        res['join']['shots']['select-accepted-client'] = uic.shot(os.path.join(OUT, 'step1-p2p-select-accepted-client.png'))
        if not (L.wait_log(host['log'], 'FADE11', 25) and L.wait_log(client['log'], 'FADE11', 25)):
            raise RuntimeError('FADE11 missing in join')
        time.sleep(4.0)
        res['join']['shots']['join-host'] = uih.shot(os.path.join(OUT, 'step1-p2p-join-host.png'))
        res['join']['shots']['join-client'] = uic.shot(os.path.join(OUT, 'step1-p2p-join-client.png'))
        htxt = L.read_text(host['log']); ctxt = L.read_text(client['log'])
        res['join']['hostLog'] = [ln for ln in htxt.splitlines() if any(k in ln for k in ('[P2P] Host ready', '[P2P] Handshake accepted', 'OnServerAddPlayer', 'InitialCharacterSelect3 Normal', 'Player verified', 'FADE11', '[OfflineAI] prefs', '[OfflineAI] textes', 'Mods/custom content hash'))][:20]
        res['join']['clientLog'] = [ln for ln in ctxt.splitlines() if any(k in ln for k in ('[P2P] LAN discovery found host', '[P2P] Handshake result', '[P2P] Handshake OK', 'InitialCharacterSelect3 Normal', 'FADE11', '[OfflineAI] prefs', '[OfflineAI] textes', 'Mods/custom content hash'))][:20]
        res['join']['checks'] = {
            'hostReady': '[P2P] Host ready: UDP port 27015, version=v99i, mods=' + MODS_HOST in htxt,
            'hostAccepted': '[P2P] Handshake accepted: clienttest from 127.0.0.1 (version=v99i)' in htxt,
            'clientHandshakeOk': '[P2P] Handshake result: accepted=True, reason=OK, hostVersion=v99i' in ctxt and '[P2P] Handshake OK; joining match' in ctxt,
            'bothCharacterSelect': 'InitialCharacterSelect3 Normal' in htxt and 'InitialCharacterSelect3 Normal' in ctxt,
            'bothFade11': 'FADE11' in htxt and 'FADE11' in ctxt,
            'bothAccepted': htxt.count('Character Accepted: 0') >= 1 and ctxt.count('Character Accepted: 0') >= 1,
            'bothChoseSlumDweller': 'chose</color><color=white> "Slum Dweller"' in htxt and 'chose</color><color=white> "Slum Dweller"' in ctxt,
            'hostVerifiedClient': 'Player verified: PlayerrX (Agent) - 1' in htxt and 'Player verified (list): 1' in htxt,
            'hostMods37': '(37 file(s))' in htxt and MODS_HOST in htxt,
            'clientMods37': '(37 file(s))' in ctxt and MODS_HOST in ctxt,
            'offlineAiInitBoth': '[OfflineAI] prefs classic=1 curiosity=0 yield=0 errands=0 gangAlert=0 greetings=0 chatter=0 ambient=0' in htxt and '[OfflineAI] prefs classic=1 curiosity=0 yield=0 errands=0 gangAlert=0 greetings=0 chatter=0 ambient=0' in ctxt,
            'textsLoadedBoth': '[OfflineAI] textes: 24 repliques, 8 categories' in htxt and '[OfflineAI] textes: 24 repliques, 8 categories' in ctxt,
            'noExceptionHost': exc_count(host['log']) == 0,
            'noExceptionClient': exc_count(client['log']) == 0,
        }
        res['join']['observed'] = {
            'clientDiscoveredHost': '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)' in ctxt,
            'hostSelfDiscovered': '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)' in htxt,
        }
        res['join']['exceptionCount'] = {'host': exc_count(host['log']), 'client': exc_count(client['log'])}
    except Exception as e:
        res['join']['error'] = '%s: %s' % (type(e).__name__, e)
    finally:
        if uih: uih.close()
        if uic: uic.close()
        if host: L.stop(host['proc'], host['gsf'])
        if client: L.stop(client['proc'], client['gsf'])
        time.sleep(1.0)

    # ---------- MOD REFUSAL + TIMEOUT ----------
    h2 = os.path.join(WORK, 'h2'); c2 = os.path.join(WORK, 'c2')
    L.seed_home(h2); L.seed_home(c2)
    extra_dir = os.path.join(c2, '.local/share/StreetsOfRogue-Rebuild/ChunkPackDownloads')
    os.makedirs(extra_dir, exist_ok=True)
    with open(os.path.join(extra_dir, 'TestModCharacter.txt'), 'w', encoding='utf-8') as f:
        f.write('test mod character for step 1 P2P refusal test\n')
    host2 = client2 = None
    uih2 = uic2 = None
    try:
        host2 = L.launch(hb, h2, 'modref-host')
        if not L.wait_log(host2['log'], 'Window Gain Focus', 40):
            raise RuntimeError('host2 main menu missing')
        res['modRefusal']['hostListenerBeforeClientLaunch'] = L.wait_log(host2['log'], '[P2P] LAN discovery ready on UDP broadcast port 27016', 10)
        time.sleep(4.5)
        uih2 = L.Ui(host2['xdisp'])
        time.sleep(1.0)
        goto_lan(uih2)
        set_name_ip_port(uih2, 'hotetest')
        uih2.click(640, 400); time.sleep(1.0)
        if not L.wait_log(host2['log'], '[P2P] Host ready', 12):
            raise RuntimeError('host2 ready missing')
        if not L.wait_log(host2['log'], 'InitialCharacterSelect3 Normal', 20):
            raise RuntimeError('host2 character select missing')
        res['modRefusal']['ssWhileHosting'] = ss_ports()
        # launch the client only once the host is already hosting and beaconing
        client2 = L.launch(cb, c2, 'modref-client')
        if not L.wait_log(client2['log'], 'Window Gain Focus', 40):
            raise RuntimeError('client2 main menu missing')
        time.sleep(4.5)
        uic2 = L.Ui(client2['xdisp'])
        time.sleep(1.0)
        res['modRefusal']['displays'] = {'host': host2['xdisp'], 'client': client2['xdisp']}
        goto_lan(uic2)
        set_name_ip_port(uic2, 'clienttest', '127.0.0.1', '27015')
        L.wait_log(client2['log'], '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i (incompatible), compatible=False)', 6)
        uic2.click(640, 573); time.sleep(0.8)
        if not L.wait_log(client2['log'], '[P2P] Join failed -> Connexion impossible: Refuse par l\'hote', 15):
            raise RuntimeError('mod refusal missing on client')
        if not L.wait_log(host2['log'], '[P2P] Handshake rejected from 127.0.0.1: liste de mods differente', 10):
            raise RuntimeError('mod rejection missing on host')
        time.sleep(1.5)
        res['modRefusal']['shots'] = {}
        res['modRefusal']['shots']['mod-refused-client'] = uic2.shot(os.path.join(OUT, 'step1-p2p-mod-refused.png'))
        res['modRefusal']['shots']['mod-refused-host'] = uih2.shot(os.path.join(OUT, 'step1-p2p-mod-refused-host.png'))
        htxt = L.read_text(host2['log']); ctxt = L.read_text(client2['log'])
        res['modRefusal']['hostLog'] = [ln for ln in htxt.splitlines() if any(k in ln for k in ('[P2P] Host ready', '[P2P] Handshake rejected', 'Mods/custom content hash', '[OfflineAI] prefs'))][:10]
        res['modRefusal']['clientLog'] = [ln for ln in ctxt.splitlines() if any(k in ln for k in ('[P2P] LAN discovery found host', '[P2P] Handshake result', '[P2P] Join refused by host', '[P2P] Join failed', 'Mods/custom content hash', '[OfflineAI] prefs'))][:12]
        res['modRefusal']['checks'] = {
            'hostMods37': MODS_HOST in htxt and '(37 file(s))' in htxt,
            'clientMods38': MODS_CLIENT in ctxt and '(38 file(s))' in ctxt,
            'hostRejected': '[P2P] Handshake rejected from 127.0.0.1: liste de mods differente' in htxt and 'client=mods-v1:7fc225dd3f1ef22a...' in htxt,
            'clientRefused': '[P2P] Handshake result: accepted=False, reason=liste de mods differente' in ctxt and '[P2P] Join refused by host: liste de mods differente' in ctxt,
            'clientJoinFailed': "[P2P] Join failed -> Connexion impossible: Refuse par l'hote: liste de mods differente" in ctxt,
            'noExceptionHost': exc_count(host2['log']) == 0,
            'noExceptionClient': exc_count(client2['log']) == 0,
        }
        res['modRefusal']['observed'] = {
            'clientDiscoveredIncompatible': '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i (incompatible), compatible=False)' in ctxt,
            'hostSelfDiscovered': '[P2P] LAN discovery found host 127.0.0.1:27015 (hotetest - v99i, compatible=True)' in htxt,
        }
        res['modRefusal']['exceptionCount'] = {'host': exc_count(host2['log']), 'client': exc_count(client2['log'])}

        # ---------- TIMEOUT (same host on 27015, client joins closed port 27026) ----------
        uic2.set_field(760, 520, '27026')
        time.sleep(0.3)
        t0 = time.time()
        uic2.click(640, 573); time.sleep(0.5)
        if not L.wait_log(client2['log'], '[P2P] Join timeout after 12s', 20):
            raise RuntimeError('timeout line missing')
        t1 = time.time()
        if not L.wait_log(client2['log'], '[P2P] Join failed -> Connexion impossible: Delai depasse (hote injoignable ou port ferme)', 6):
            raise RuntimeError('timeout join failed line missing')
        time.sleep(1.5)
        res['timeout']['measuredSeconds'] = round(t1 - t0, 2)
        res['timeout']['shots'] = {'timeout-client': uic2.shot(os.path.join(OUT, 'step1-p2p-timeout.png'))}
        res['timeout']['ssWhileHosting'] = ss_ports()
        ctxt = L.read_text(client2['log'])
        res['timeout']['clientLog'] = [ln for ln in ctxt.splitlines() if any(k in ln for k in ('[P2P] Join requested: 127.0.0.1:27026', 'Remembered P2P address 127.0.0.1:27026', '[P2P] Joining host at 127.0.0.1:27026', '[P2P] Join timeout after 12s', '[P2P] Join failed -> Connexion impossible: Delai depasse'))][:10]
        addr_file = os.path.join(c2, '.local/share/StreetsOfRogue-Rebuild/p2p_addresses.ssvsave')
        addr_txt = L.read_text(addr_file)
        res['timeout']['recentAddressesFile'] = addr_txt[:1200]
        res['timeout']['checks'] = {
            'joinRequested27026': '[P2P] Join requested: 127.0.0.1:27026' in ctxt,
            'remembered27026': 'Remembered P2P address 127.0.0.1:27026' in ctxt,
            'timeout12s': '[P2P] Join timeout after 12s' in ctxt,
            'joinFailedTimeout': '[P2P] Join failed -> Connexion impossible: Delai depasse (hote injoignable ou port ferme)' in ctxt,
            'recentHas27026And27015': '127.0.0.1:27026' in addr_txt and '127.0.0.1:27015' in addr_txt,
            'noExceptionClient': exc_count(client2['log']) == 0,
            'noExceptionHost': exc_count(host2['log']) == 0,
        }
        res['timeout']['exceptionCount'] = {'host': exc_count(host2['log']), 'client': exc_count(client2['log'])}
    except Exception as e:
        res['modRefusal']['error'] = res['modRefusal'].get('error') or ('%s: %s' % (type(e).__name__, e))
    finally:
        if uih2: uih2.close()
        if uic2: uic2.close()
        if host2: L.stop(host2['proc'], host2['gsf'])
        if client2: L.stop(client2['proc'], client2['gsf'])
        time.sleep(1.0)

    # copy logs
    for n in ('join-host', 'join-client', 'modref-host', 'modref-client'):
        src = os.path.join(WORK, n + '.game.log')
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(OUT, 'step1-p2p-' + n + '.game.log'))
        gs = os.path.join(WORK, n + '.gamescope.log')
        if os.path.isfile(gs):
            shutil.copy2(gs, os.path.join(OUT, 'step1-p2p-' + n + '.gamescope.log'))
    with open(os.path.join(OUT, 'result.json'), 'w', encoding='utf-8') as f:
        json.dump(res, f, indent=2, ensure_ascii=False); f.write('\n')
    print('RESULT ' + json.dumps(res, ensure_ascii=False))

if __name__ == '__main__':
    main()
