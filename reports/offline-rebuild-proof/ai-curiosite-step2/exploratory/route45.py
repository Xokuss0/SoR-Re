import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route45'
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
def shot(s):
    p=os.path.join(H.PROOF,name+'-'+s+'.png'); ui.shot(p); print('SHOT',p, flush=True)
def helmet():
    raw=ui.win.get_image(0,0,H.W,H.H,ui.X.ZPixmap,0xFFFFFFFF).data
    im=Image.frombytes('RGB',(H.W,H.H),raw,'raw','BGRX')
    px=im.load(); mask=set()
    for y in range(120,680):
        for x in range(380,900):
            r,g,b=px[x,y]
            if g>235 and 110<r<215 and 130<b<220 and g-r>50:
                mask.add((x,y))
    best=None
    while mask:
        s=mask.pop(); q=deque([s]); pts=[s]
        while q:
            cx,cy=q.popleft()
            for nx,ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                if (nx,ny) in mask:
                    mask.remove((nx,ny)); q.append((nx,ny)); pts.append((nx,ny))
        if best is None or len(pts)>best[0]:
            xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
            best=(len(pts),sum(xs)//len(pts),sum(ys)//len(pts))
    return best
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
    time.sleep(0.75)
    # equip axe
    ui.key('q', pause=0.45); ui.click(207,587, pause=0.3, button=3); ui.key('q', pause=0.35)
    ui.hold(H.KC_A,0.10); time.sleep(0.08)
    ui.hold(H.KC_W,0.85); time.sleep(0.12)
    ui.hold(H.KC_W,0.55); time.sleep(0.3)
    shot('0-under')
    tx,ty=640,300
    for it in range(6):
        h=helmet(); print('helmet',it,h, flush=True)
        if not h: break
        tx,ty=h[1],h[2]-24
        if it>0 and abs(h[1]-tx)<4 and abs((h[2]-24)-ty)<4:
            pass
        ui.move(tx,ty); time.sleep(0.5)
    h=helmet(); print('final helmet',h,'target',tx,ty, flush=True)
    shot('1-aimed')
    import re
    # single voluntary window hit to attract DrugDealer
    ui.move(640,390); time.sleep(0.08)
    ui.click(640,390, pause=0.40)
    print('hit0', flush=True)
    shot('2-hit0')
    # poll log for DrugDealer position; when he reaches the green door / right room, swing at window again
    t0=time.time(); triggered=False; clicks=0
    rx=re.compile(r'sample t=([0-9.]+) agent=DrugDealer#[^ ]* pos=\(([0-9.]+),([0-9.]+)\)')
    started=False
    while time.time()-t0 < 15.0 and clicks < 14:
        txt=H.read_text(ctx['log'])
        pos=None
        for m in rx.finditer(txt):
            pos=(float(m.group(1)),float(m.group(2)),float(m.group(3)))
        if pos and pos[0] > 25.5:
            print('DD t=%.2f pos=(%.2f,%.2f) click=%d'%(pos[0],pos[1],pos[2],clicks), flush=True)
            if not started and pos[1] > 45.2:
                started=True
                print('START burst', flush=True)
            if started:
                ui.move(640,390); time.sleep(0.06)
                ui.click(640,390, pause=0.28)
                clicks+=1
                print('SWING', clicks, flush=True)
                shot('3-near%d'%clicks)
                time.sleep(0.14)
                continue
        time.sleep(0.14)
    for j,d in enumerate([0.4,0.6,0.8,1.0,1.3,1.6]):
        time.sleep(d); shot('4-after%d'%(j+1))
    tr=H.parse_trace(ctx['log'], None)
    print('reacts',len(tr['react']),'decides',len(tr['decide']), flush=True)
    seenr=set()
    for x in tr['react']:
        if x['t']>=15.0:
            k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('type'),x.get('vol'),x.get('los'))
            if k not in seenr:
                seenr.add(k); print('R', x['raw'])
    seenD=set()
    for x in tr['decide']:
        if x['t']>=15.0:
            k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('los'),x.get('close'),x.get('action'))
            if k not in seenD:
                seenD.add(k); print('D', x['raw'])
    for s in tr['samples']:
        if s['t']>=20.0 and (s['agent'].startswith('DrugDealer') or s['agent'].startswith('Guard')):
            print('S', s['raw'])
    txt=H.read_text(ctx['log'])
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in txt)
    for l in txt.splitlines():
        if any(k in l for k in ('SETRELHATE','ADDRELHATE','SetupDeath')):
            print('E', l[:200])
finally:
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
