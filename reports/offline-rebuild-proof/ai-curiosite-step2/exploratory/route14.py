import sys, time, os
from PIL import Image
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route14'
home=os.path.join(H.PROOF,'home-'+name)
H.make_home(home, ai={'sor.ai.classic':0,'sor.ai.curiosite':1})
ctx=H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE':'1'})
ui=None
def barfrac():
    raw=ui.win.get_image(520,495,240,35,ui.X.ZPixmap,0xFFFFFFFF).data
    im=Image.frombytes('RGB',(240,35),raw,'raw','BGRX')
    px=im.load(); n=0
    for y in range(0,35,2):
        for x in range(0,240,2):
            r,g,b=px[x,y]
            if (r+g+b)/3.0>110: n+=1
    return n/(18*120.0)
try:
    H.boot(ctx); ui=H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640,400); time.sleep(0.3)
    for kc,sec in [(H.KC_W,1.2),(H.KC_D,0.78),(H.KC_W,0.35),(H.KC_A,0.12),(H.KC_W,0.15)]:
        ui.hold(kc,sec); time.sleep(0.12)
    ui.key('e', pause=0.6)
    t0=time.time(); ui.click(600,521, pause=0.0)
    seen=False; done=False
    while time.time()-t0 < 3.5:
        f=barfrac()
        if f>0.08: seen=True
        if seen and f<0.05:
            done=True; break
        time.sleep(0.04)
    print('bar done t=%.2f'%(time.time()-t0))
    time.sleep(0.75)
    ui.hold(H.KC_A,0.10); time.sleep(0.1)
    ui.hold(H.KC_W,0.85); time.sleep(0.15)
    ui.shot(os.path.join(H.PROOF,name+'-in.png'))
    ui.hold(H.KC_S,0.15); time.sleep(0.1)
    ui.hold(H.KC_A,0.55); time.sleep(0.15)
    ui.key('e', pause=0.45)
    ui.hold(H.KC_A,1.0); time.sleep(0.1)
    ui.hold(H.KC_A,0.35); time.sleep(0.1)
    ui.shot(os.path.join(H.PROOF,name+'-stairs0.png'))
    ui.hold(H.KC_W,0.75); time.sleep(0.1)
    ui.hold(H.KC_D,0.55); time.sleep(0.1)
    ui.hold(H.KC_W,0.55); time.sleep(0.1)
    ui.shot(os.path.join(H.PROOF,name+'-pos0.png'))
    time.sleep(2.0)
    ui.shot(os.path.join(H.PROOF,name+'-pos.png'))
    tr=H.parse_trace(ctx['log'])
    print('at pos: reacts', len(tr['react']), 'lastR', [x['raw'] for x in tr['react'][-2:]])
    ui.key('q', pause=0.5); ui.click(207,587, pause=0.35, button=3); ui.key('q', pause=0.4)
    for (x,y) in [(500,470),(640,300),(500,300),(780,470)]:
        ui.move(x,y); time.sleep(0.08); ui.click(x,y, pause=0.3); time.sleep(0.2)
    time.sleep(0.8)
    ui.shot(os.path.join(H.PROOF,name+'-swing.png'))
    time.sleep(2.5)
    ui.shot(os.path.join(H.PROOF,name+'-end.png'))
    tr=H.parse_trace(ctx['log'])
    print('total reacts', len(tr['react']), 'decides', len(tr['decide']), 'samples', len(tr['samples']))
    seen=set()
    for x in tr['react']:
        k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('type'),x.get('los'))
        if k not in seen: seen.add(k); print('R', x['raw'])
    for x in tr['decide'][-8:]: print('D', x['raw'])
    for s in tr['samples'][-12:]: print('S', s['raw'])
    txt=H.read_text(ctx['log'])
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in txt)
finally:
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
