import sys, time, os
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route57'
home=os.path.join(H.PROOF,'home-'+name)
H.make_home(home, ai={'sor.ai.classic':0,'sor.ai.curiosite':1})
ctx=H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE':'1'})
ui=None
def shot(s):
    p=os.path.join(H.PROOF,name+'-'+s+'.png'); ui.shot(p); print('SHOT',p, flush=True)
try:
    H.boot(ctx); ui=H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640,400); time.sleep(0.8)
    ui.key('q', pause=0.5)
    ui.click(137,557, pause=0.30, button=3)
    ui.key('q', pause=0.4)
    shot('0-armed')
    ui.move(640,560); time.sleep(1.4)
    shot('1-aim')
    ui.click(640,560, pause=0.0)
    time.sleep(0.05); shot('2-shot-a')
    time.sleep(0.20); shot('3-shot-b')
    time.sleep(0.5); shot('4-after')
    time.sleep(0.6); shot('5-later')
    txt=H.read_text(ctx['log'])
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), 'lines', len(txt.splitlines()), flush=True)
    for l in txt.splitlines():
        if 'OfflineCuriosite' in l: print('T', l[:220], flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-6-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
