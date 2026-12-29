import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route53'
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
def blobs(pred, box, minsz, maxsz):
    raw=ui.win.get_image(0,0,H.W,H.H,ui.X.ZPixmap,0xFFFFFFFF).data
    im=Image.frombytes('RGB',(H.W,H.H),raw,'raw','BGRX')
    px=im.load(); mask=set()
    x0,y0,x1,y1=box
    for y in range(y0,y1):
        for x in range(x0,x1):
            r,g,b=px[x,y]
            if pred(r,g,b):
                mask.add((x,y))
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
def player():
    cs=blobs(lambda r,g,b: g>235 and r>170 and 145<b<205 and g-r>18, (360,240,900,640), 30, 400)
    best=None; bd=1e9
    for c in cs:
        if c[1]<560 or c[1]>760: continue
        d=(c[1]-640)**2+(c[2]-400)**2
        if d<bd: bd=d; best=c
    return best
def computer(guessx, guessy):
    cs=blobs(lambda r,g,b: g>55 and g>r+18 and g>b+18, (380,120,900,520), 800, 1500)
    print('  greenblobs', [(c[0],c[1],c[2]) for c in cs[:5]], flush=True)
    if not cs:
        cs=blobs(lambda r,g,b: g>55 and g>r+18 and g>b+18, (380,120,900,520), 400, 4000)
    best=None; bd=1e9
    for c in cs:
        d=(c[1]-guessx)**2+(c[2]-guessy)**2
        if d<bd: bd=d; best=c
    return best
def recent_reacts(tmin=15.0):
    try: txt=open(ctx['log'],errors='replace').read()
    except: return []
    out=[]
    for l in txt.splitlines():
        if 'OfflineCuriosite] react' in l:
            try: t=float(l.split(' t=')[1].split()[0])
            except: t=0
            if t>=tmin: out.append(l)
    return out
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
    ui.key('q', pause=0.45)
    ui.click(137,557, pause=0.30, button=3)
    ui.key('q', pause=0.35)
    ui.hold(H.KC_A,0.10); time.sleep(0.08)
    ui.hold(H.KC_W,0.85); time.sleep(0.12)
    ui.hold(H.KC_W,0.55); time.sleep(0.25)
    ui.hold(H.KC_D,0.45); time.sleep(0.25)
    ui.move(640,400); time.sleep(0.85)
    def geo():
        pl=player(); comp=computer(px_guess(), 260)
        if pl:
            px=pl[1]; feet=pl[6]
        else:
            px=626; feet=400
        if comp: cx,cy=comp[1],comp[2]
        else: cx,cy=px+11,feet-150
        band=feet-42.0
        xcross=px+(cx-px)*(feet-band)/(feet-cy)
        return pl,comp,px,feet,cx,cy,int(round(xcross)),int(round(band))
    def px_guess():
        pl0=player()
        return pl0[1] if pl0 else 626
    pl0=player(); print('player0',pl0, flush=True)
    if pl0: ax,ay=pl0[1],pl0[2]-25
    else: ax,ay=640,375
    pr=None; cx,cy=637,277
    for it in range(4):
        ui.move(int(ax),int(ay)); time.sleep(0.55)
        pl=player(); comp=computer(640,270)
        if pl: hx,hy=pl[1],pl[2]
        else: hx,hy=641,400
        if comp: cx,cy=comp[1],comp[2]
        band=hy-25.0
        xcross=hx+(cx-hx)*0.237
        nx,ny=int(round(xcross)),int(round(band))
        print('it',it,'helmet',pl,'comp',cx,cy,'aim',nx,ny, flush=True)
        if abs(nx-ax)<=2 and abs(ny-ay)<=2 and pr and abs(cx-pr[0])<=2:
            ax,ay=nx,ny; pr=(cx,cy); break
        ax,ay=nx,ny; pr=(cx,cy)
    ui.move(int(ax),int(ay)); time.sleep(0.30)
    pl=player(); comp=computer(cx,cy)
    if pl: hx,hy=pl[1],pl[2]
    if comp: cx,cy=comp[1],comp[2]
    ax=int(round(hx+(cx-hx)*0.237)); ay=int(round(hy-25.0))
    print('FINAL helmet',hx,hy,'comp',cx,cy,'aim',ax,ay, flush=True)
    shot('1-aim')
    t_break=time.time()
    ui.click(ax,ay, pause=0.0)
    print('shot1 break clicked at',ax,ay, flush=True)
    time.sleep(0.15)
    ui.move(int(cx),int(cy)); time.sleep(0.10)
    ui.click(int(cx),int(cy), pause=0.0)
    print('shot2 pc clicked at',cx,cy,'dt=%.2f'%(time.time()-t_break), flush=True)
    shot('2-shot2')
    for j,d in enumerate([0.15,0.20,0.25,0.30,0.35,0.45,0.55,0.70,0.90]):
        time.sleep(d); shot('3-after%d'%(j+1))
    tr=H.parse_trace(ctx['log'], None)
    print('reacts',len(tr['react']),'decides',len(tr['decide']), flush=True)
    seenr=set()
    for x in tr['react']:
        if x['t']>=15.0:
            k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('type'),x.get('vol'),x.get('los'),x.get('curious'))
            if k not in seenr:
                seenr.add(k); print('R', x['raw'])
    seenD=set()
    for x in tr['decide']:
        if x['t']>=15.0:
            k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('los'),x.get('close'),x.get('action'))
            if k not in seenD:
                seenD.add(k); print('D', x['raw'])
    for s in tr['samples']:
        if s['t']>=20.0 and s['agent'].startswith('DrugDealer'):
            print('S', s['raw'])
    txt=H.read_text(ctx['log'])
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in txt)
    for l in txt.splitlines():
        if any(k in l for k in ('SETRELHATE','ADDRELHATE','SetupDeath')):
            print('E', l[:200])
finally:
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
