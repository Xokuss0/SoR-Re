import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route54'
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
    x0,y0,x1,y1=box
    for y in range(y0,y1):
        for x in range(x0,x1):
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
    cs=blobs_img(im, lambda r,g,b: g>235 and r>170 and 145<b<205 and g-r>18, (360,240,900,640), 30, 400)
    best=None; bd=1e9
    for c in cs:
        if c[1]<560 or c[1]>760: continue
        d=(c[1]-640)**2+(c[2]-400)**2
        if d<bd: bd=d; best=c
    return best
def glass(im, pl):
    px=im.load()
    if pl: hx,hy=pl[1],pl[2]
    else: hx,hy=640,401
    n=0; tot=0
    for y in range(hy-24,hy-4):
        for x in range(hx-110,hx-25):
            r,g,b=px[x,y]; tot+=1
            if g>r+12 and b>100 and g>110: n+=1
    return n, tot
def trace_lines(tmin=15.0):
    try: txt=open(ctx['log'],errors='replace').read()
    except: return []
    out=[]
    for l in txt.splitlines():
        if ('OfflineCuriosite] react' in l) or ('OfflineCuriosite] decide' in l):
            try: t=float(l.split(' t=')[1].split()[0])
            except: t=0
            if t>=tmin: out.append(l)
    return out
def show_trace(tag):
    rl=trace_lines()
    print(tag,'lines',len(rl), flush=True)
    seen=set()
    for l in rl:
        k=l.split('] ',1)[1][:140]
        if k in seen: continue
        seen.add(k); print('  T', l[:260], flush=True)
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
    ui.move(640,400); time.sleep(1.1)
    im=grab(); pl=player(im); shot('0-center')
    print('center helmet', pl, 'glass', glass(im,pl), flush=True)
    ui.move(640,340); time.sleep(1.6)
    im=grab(); pl=player(im); shot('1-aim')
    g1=glass(im,pl)
    print('aim helmet', pl, 'glass', g1, flush=True)
    t_shot=time.time()
    ui.click(640,340, pause=0.0)
    print('shot1 clicked', flush=True)
    time.sleep(0.08); shot('2-shot1a')
    time.sleep(0.16); shot('3-shot1b')
    time.sleep(0.40); im=grab(); pl1=player(im); shot('4-after1')
    g2=glass(im,pl1)
    print('after1 %.2f helmet'%(time.time()-t_shot), pl1, 'glass', g2, flush=True)
    broken = bool(g1[0]>40 and g2[0] < 0.55*g1[0])
    print('BROKEN?', broken, 'g1',g1,'g2',g2, flush=True)
    if broken:
        ui.move(631,294); time.sleep(1.15)
        t_pc=time.time()
        ui.click(631,294, pause=0.0)
        print('pc clicked %.2f after shot1'%(t_pc-t_shot), flush=True)
        time.sleep(0.10); shot('5-pc-a')
        time.sleep(0.35); shot('6-pc-b')
        time.sleep(0.6); shot('7-pc-c')
        time.sleep(0.6); im=grab(); shot('8-pc-d')
        print('pc hel', player(im), flush=True)
    else:
        for l in trace_lines()[:6]: print('  R1', l[:250], flush=True)
        ui.click(640,340, pause=0.0)
        print('shot2 clicked %.2f after shot1'%(time.time()-t_shot), flush=True)
        time.sleep(0.10); shot('5-shot2a')
        time.sleep(0.50); im=grab(); pl2=player(im); shot('6-after2')
        print('after2 helmet', pl2, 'glass', glass(im,pl2), flush=True)
        time.sleep(0.6)
        ui.move(600,330); time.sleep(1.2)
        im=grab(); p3=player(im); shot('7-aim2')
        print('aim2 helmet', p3, 'glass', glass(im,p3), flush=True)
        ui.click(600,330, pause=0.0)
        time.sleep(0.12); shot('8-shot3a')
        time.sleep(0.5); im=grab(); p4=player(im); shot('9-after3')
        print('after3 helmet', p4, 'glass', glass(im,p4), flush=True)
        time.sleep(0.8)
    show_trace('TRACE')
    txt=H.read_text(ctx['log'])
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in txt, flush=True)
    for l in txt.splitlines():
        if any(k in l for k in ('SetupDeath','Window','ItemHitbox DestroyMe True')):
            pass
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-9-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
