import sys, time, os
from PIL import Image
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route56'
home=os.path.join(H.PROOF,'home-'+name)
H.make_home(home, ai={'sor.ai.classic':0,'sor.ai.curiosite':1})
ctx=H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE':'1'})
ui=None
def shot(s):
    p=os.path.join(H.PROOF,name+'-'+s+'.png'); ui.shot(p); print('SHOT',p, flush=True)
try:
    H.boot(ctx); ui=H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640,400); time.sleep(1.0)
    shot('0-start')
    ui.key('q', pause=0.5); shot('1-inv')
    ui.click(137,557, pause=0.30, button=3)
    ui.key('q', pause=0.4)
    shot('2-armed')
    ui.move(640,300); time.sleep(1.4)
    shot('3-aim')
    t0=time.time()
    ui.click(640,300, pause=0.0)
    time.sleep(0.10); shot('4-shot-a')
    time.sleep(0.25); shot('5-shot-b')
    time.sleep(0.5); shot('6-after')
    time.sleep(0.5); shot('7-later')
    txt=H.read_text(ctx['log'])
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), flush=True)
    for l in txt.splitlines():
        if 'OfflineCuriosite' in l: print('T', l[:220], flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-8-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
