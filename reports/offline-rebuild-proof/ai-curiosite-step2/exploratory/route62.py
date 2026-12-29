import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route62'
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
def grab():
    raw=ui.win.get_image(0,0,H.W,H.H,ui.X.ZPixmap,0xFFFFFFFF).data
    return Image.frombytes('RGB',(H.W,H.H),raw,'raw','BGRX')
def shot(s):
    p=os.path.join(H.PROOF,name+'-'+s+'.png'); ui.shot(p); print('SHOT',p, flush=True)
def blobs_img(im, pred, box, minsz, maxsz):
    px=im.load(); mask=set()
    for y in range(box[1],box[3]):
        for x in range(box[0],box[2]):
            r,g,b=px[x,y]
            if pred(r,g,b): mask.add((x,y))
    out=[]
    while mask:
        s=mask.pop(); q=deque([s]); pts=[s]
        while q:
            cx,cy=q.popleft()
            for nx,ny in ((cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)):
                if (nx,ny) in mask:
                    mask.remove((nx,ny)); q.append((nx,ny)); pts.append((nx,ny))
        if minsz<=len(pts)<=maxsz:
            xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
            out.append((len(pts), sum(xs)//len(pts), sum(ys)//len(pts), min(xs),min(ys),max(xs),max(ys)))
    out.sort(reverse=True)
    return out
def player(im):
    cs=blobs_img(im, lambda r,g,b: g>235 and r>170 and 145<b<205 and g-r>18, (360,240,900,640), 30, 500)
    best=None; bd=1e9
    for c in cs:
        if c[1]<560 or c[1]>760: continue
        d=(c[1]-640)**2+(c[2]-420)**2
        if d<bd: bd=d; best=c
    return best
def computer(im, gx, gy):
    cs=blobs_img(im, lambda r,g,b: g>55 and g>r+18 and g>b+18, (500,120,780,420), 400, 4000)
    best=None; bd=1e9
    for c in cs:
        d=(c[1]-gx)**2+(c[2]-gy)**2
        if d<bd: bd=d; best=c
    return best, cs[:4]
def txt():
    try: return H.read_text(ctx['log'])
    except: return ''
def reacts_at():
    return [l for l in txt().splitlines() if 'OfflineCuriosite] react' in l and 'noise=(48.76,28.24)' in l]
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
    print('unlock', seen, done, '%.2f'%(time.time()-t0), flush=True)
    time.sleep(0.75)
    ui.key('q', pause=0.45)
    ui.click(137,557, pause=0.30, button=3)
    ui.key('q', pause=0.35)
    ui.hold(H.KC_A,0.10); time.sleep(0.08)
    ui.hold(H.KC_W,0.85); time.sleep(0.12)
    ui.hold(H.KC_W,0.55); time.sleep(0.25)
    ui.hold(H.KC_D,0.45); time.sleep(0.25)
    ui.hold(H.KC_W,0.30); time.sleep(0.40)
    ui.move(640,376); time.sleep(0.8)
    im=grab(); pl=player(im); comp,cs=computer(im,636,260)
    print('st0 helmet', pl, 'comp', comp, 'cands', [(c[0],c[1],c[2]) for c in cs], flush=True)
    cx,cy=(comp[1],comp[2]) if comp else (636,260)
    for it in range(4):
        ui.move(cx,cy); time.sleep(0.55)
        im=grab(); pl2=player(im); comp2,cs=computer(im,cx,cy)
        if comp2: cx,cy=comp2[1],comp2[2]
        print('aim it',it,'helmet',pl2,'comp',(cx,cy), flush=True)
    shot('1-aim')
    got=False; hit=False
    for k in range(3):
        im=grab(); comp2,cs=computer(im,cx,cy)
        if comp2: cx,cy=comp2[1],comp2[2]
        ui.move(cx,cy); time.sleep(0.30)
        n0=len(reacts_at())
        ui.click(cx,cy, pause=0.15, button=1)
        print('shot',k,'at',(cx,cy),'t=%.2f'%(time.time()-t0), flush=True)
        for w in range(16):
            time.sleep(0.16)
            if w==2: shot('2-shot%d-a'%(k+1))
            if len(reacts_at())>n0: break
        r=reacts_at()
        for l in r[n0:]: print('  REACT', l[:230], flush=True)
        if len(r)>n0:
            got=True
            hit=any('curious=1' in l for l in r[n0:])
            break
    if got:
        shot('3-react')
        for j,d in enumerate([0.4,0.6,0.8,1.0,1.2,1.5,1.8]):
            time.sleep(d); shot('4-after%d'%(j+1))
        tr=H.parse_trace(ctx['log'], None)
        print('--- trace t>=24 ---', flush=True)
        seenr=set()
        for x in tr['react']:
            if x['t']>=24.0:
                key=(x['agent'],tuple(x['noise']),x.get('type'),x.get('vol'),x.get('los'),x.get('curious'))
                if key not in seenr: seenr.add(key); print('R', x['raw'], flush=True)
        seenD=set()
        for x in tr['decide']:
            if x['t']>=24.0:
                key=(x['agent'],tuple(x['noise']),x.get('los'),x.get('close'),x.get('action'))
                if key not in seenD: seenD.add(key); print('D', x['raw'], flush=True)
        seenS=set(); ns=0
        for s in tr['samples']:
            if s['t']>=24.0 and (s['agent'].startswith('Guard') or s['agent'].startswith('DrugDealer') or s['agent'].startswith('Thief')):
                key=(s['agent'],s.get('phase'),s.get('pathing'),s.get('goal'),round(s.get('dist',0),2))
                if key not in seenS:
                    seenS.add(key); ns+=1
                    if ns<=70: print('S', s['raw'], flush=True)
    else:
        shot('3-nonoise')
        tr=H.parse_trace(ctx['log'], None)
        print('NO REACT at computer; total reacts', len(tr['react']), flush=True)
        for x in tr['react'][-8:]:
            print('  R', x['raw'][:220], flush=True)
    t=txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
    for l in t.splitlines():
        if any(k in l for k in ('ADDRELHATE','SETRELHATE','deathMethod','SetupDeath','Trespassing')):
            print('E', l[:200], flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-9-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
