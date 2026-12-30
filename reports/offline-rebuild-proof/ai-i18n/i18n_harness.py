#!/usr/bin/env python3
"""I18n harness (idea 7-9, F1 menu + repliques.txt in all 8 game languages).

Reuses step6_harness.py / ai_curio_harness.py helpers (headless gamescope 1280x800,
isolated HOME, level 7 save). The game language is set by patching the serialized
GameSettings.dat in the isolated home (gameLanguage string "english" -> target).

Per language session:
  1. resume level 7 with sor.ai.classic=0 + sor.ai.ambiance=1, SOR_AI_TRACE=1
  2. screenshot the level (game text in that language)
  3. open F1, screenshot Display / AI / Ambiance tabs
  4. wait for [OfflineAmbiance] say lines, screenshot bubbles
  5. checks: textes log langue=<lang> lignes=40; every say text is a line of that
     language in repliques.txt; zero exceptions; .ssvsave intact, no sor.ai.
"""
import argparse
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROOF = os.environ.get('SOR_I18N_PROOF', '/tmp/sor-i18n')
os.environ['SOR_AMBIANCE_PROOF'] = PROOF
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'reports/offline-rebuild-proof/ai-salutations-step6'))
import step6_harness as S  # noqa: E402
import ai_curio_harness as H  # noqa: E402
H.PROOF = PROOF

LANGS = ['english', 'french', 'german', 'spanish', 'brazilian', 'russian', 'schinese', 'koreana']
REPLIQUES = os.path.abspath(os.path.join(ROOT, 'scripts/offline_rebuild/StreamingAssets/OfflineAI/repliques.txt'))
SETTINGS_REL = '.config/unity3d/Streets of Rogue/Streets of Rogue/CloudData/GameSettings.dat'
TAB_AI = (577, 212)
TAB_AMB = (735, 212)


def load_repliques():
    """lang -> set of texts (default/English lines apply to english and as fallback)."""
    by_lang = {lang: set() for lang in LANGS}
    with open(REPLIQUES, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            left, text = line.split('|', 1)
            if '@' in left:
                _, lang = left.split('@', 1)
            else:
                lang = 'english'
            by_lang.setdefault(lang, set()).add(text)
    return by_lang


def patch_language(home, lang):
    path = os.path.join(home, SETTINGS_REL)
    data = open(path, 'rb').read()
    old = b'\x07english'
    n = data.count(old)
    if n != 1:
        raise RuntimeError('GameSettings.dat: expected 1 english string, found %d' % n)
    enc = lang.encode('utf-8')
    if len(enc) >= 128:
        raise RuntimeError('language string too long')
    data = data.replace(old, bytes([len(enc)]) + enc, 1)
    with open(path, 'wb') as f:
        f.write(data)
    back = open(path, 'rb').read()
    if bytes([len(enc)]) + enc not in back:
        raise RuntimeError('language patch failed')


def session(lang, wait_s=42.0, lines=None):
    all_lines = lines or load_repliques()
    name = 'i18n-' + lang
    home = os.path.join(PROOF, 'home-' + name)
    H.make_home(home, ai={'sor.ai.classic': 0, 'sor.ai.ambiance': 1})
    patch_language(home, lang)
    ctx = H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE': '1'})
    ui = None
    res = {'session': name, 'language': lang, 'shots': [], 'loadAtStart': list(os.getloadavg())}
    try:
        ui = S.boot_level7(ctx)
        res['ssvsave_after_load'] = H.ssvsave_snapshot(home)
        time.sleep(0.6)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-00-level.png')))
        t0 = time.time()
        ui.key('F1')
        time.sleep(0.7)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-01-display.png')))
        ui.click(TAB_AI[0], TAB_AI[1])
        time.sleep(0.5)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-02-ai.png')))
        ui.click(TAB_AMB[0], TAB_AMB[1])
        time.sleep(0.5)
        res['shots'].append(ui.shot(os.path.join(PROOF, name + '-03-ambiance.png')))
        ui.key('F1')
        time.sleep(0.4)
        S.collect(name, ctx, ui, res, t0 + wait_s)
        say_lines = S.say_lines(ctx)
        says = [S.say_fields(l) for l in say_lines]
        res['sayLines'] = say_lines
        res['says'] = says
        res['sayCount'] = len(says)
        res['cats'] = sorted(set(s.get('cat') for s in says if s.get('cat')))
        expected = all_lines.get(lang, set())
        res['foreignTexts'] = [s.get('text') for s in says if s.get('text') not in expected]
        res['ownTexts'] = sorted(set(s.get('text') for s in says if s.get('text') in expected))
        txt = H.read_text(ctx['log'])
        textes_line = next((l.strip() for l in txt.splitlines() if '[OfflineAI] textes:' in l), None)
        lang_line = next((l.strip() for l in txt.splitlines() if '[OfflineAI] langue active=' in l), None)
        res['textesLine'] = textes_line
        res['langLine'] = lang_line
        res['ssvsave_after'] = H.ssvsave_snapshot(home)
        res['ssvsave_intact'] = res['ssvsave_after'] == res['ssvsave_after_load']
        res['ssvsave_no_sor_ai'] = not any(v['contains_sor_ai'] for v in res['ssvsave_after'].values())
        res['exception_count'] = sum(1 for l in txt.splitlines() if 'Exception' in l)
        checks = {
            'textes_line_lang': textes_line is not None and 'total=320' in textes_line,
            'active_lang_40': lang_line is not None and ('langue active=' + lang + ' lignes=40') in lang_line,
            'say_lines_present': len(says) > 0,
            'say_texts_in_language': len(res['ownTexts']) > 0 and len(res['foreignTexts']) == 0,
            'zero_exceptions': res['exception_count'] == 0,
            'ssvsave_intact': bool(res['ssvsave_intact']),
            'ssvsave_no_sor_ai': bool(res['ssvsave_no_sor_ai']),
        }
        res['checks'] = checks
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
    ap.add_argument('--langs', default=','.join(LANGS))
    ap.add_argument('--wait', type=float, default=42.0)
    a = ap.parse_args()
    lines = load_repliques()
    ok_all = True
    for lang in [x.strip() for x in a.langs.split(',') if x.strip()]:
        r = session(lang, a.wait, lines)
        print('RESULT ' + json.dumps({k: v for k, v in r.items() if k not in ('shots', 'sayLines', 'says')}, ensure_ascii=False))
        ok = 'error' not in r and all(r.get('checks', {'x': False}).values())
        ok_all = ok_all and ok
    sys.exit(0 if ok_all else 2)
