import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route58'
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
    cs=blobs_img(im, lambda r,g,b: g>55 and g>r+18 and g>b+18, (380,120,900,520), 400, 4000)
    best=None; bd=1e9
    for c in cs:
        d=(c[1]-gx)**2+(c[2]-gy)**2
        if d<bd: bd=d; best=c
    return best, cs[:4]
def trace_txt():
    try: return H.read_text(ctx['log'])
    except: return ''
def react_lines(tmin=0.0, key='noise=(48.76,28.24)'):
    out=[]
    for l in trace_txt().splitlines():
        if 'OfflineCuriosite] react' in l and key in l:
            try: t=float(l.split(' t=')[1].split()[0])
            except: t=0.0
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
    print('unlock', seen, done, '%.2f'%(time.time()-t0), flush=True)
    time.sleep(0.75)
    ui.hold(H.KC_A,0.10); time.sleep(0.08)
    ui.hold(H.KC_W,0.85); time.sleep(0.12)
    ui.hold(H.KC_W,0.55); time.sleep(0.25)
    ui.hold(H.KC_D,0.45); time.sleep(0.25)
    ui.move(640,400); time.sleep(1.0)
    im=grab(); pl=player(im); comp,cs=computer(im,640,275)
    print('start helmet', pl, 'comp', comp, 'cands', [(c[0],c[1],c[2]) for c in cs], flush=True)
    if not comp:
        ui.move(640,300); time.sleep(0.6); im=grab(); comp,cs=computer(im,640,270)
        print('retry comp', comp, [(c[0],c[1],c[2]) for c in cs], flush=True)
    cx,cy=(comp[1],comp[2]) if comp else (637,277)
    for it in range(4):
        ui.move(cx,cy); time.sleep(0.55)
        im=grab(); pl=player(im); comp2,cs=computer(im,cx,cy)
        if comp2: cx,cy=comp2[1],comp2[2]
        print('aim it',it,'helmet',pl,'comp',(cx,cy), flush=True)
    shot('1-aim')
    t_enter=time.time()
    noise=None
    for k in range(10):
        # ensure cursor on computer (camera may have moved)
        im=grab(); comp2,cs=computer(im,cx,cy)
        if comp2: cx,cy=comp2[1],comp2[2]
        ui.move(cx,cy); time.sleep(0.30)
        # right click: special ability Laptop -> ShowTarget
        ui.click(cx,cy, pause=0.55, button=3)
        if k==0: shot('2-target')
        # re-check computer pos then left click: TargetObject combine -> LaptopHack (50% noise)
        im=grab(); comp2,cs=computer(im,cx,cy)
        if comp2: cx,cy=comp2[1],comp2[2]
        ui.move(cx,cy); time.sleep(0.25)
        ui.click(cx,cy, pause=0.70, button=1)
        if k==0: shot('3-hack1')
        lines=react_lines(tmin=15.0)
        print('try',k,'at',(cx,cy),'t=%.2f'%(time.time()-t_enter),'reacts48.76',len(lines), flush=True)
        if lines:
            noise=lines[0]; break
    if noise:
        shot('4-react')
        for j,d in enumerate([0.35,0.55,0.75,0.95,1.2,1.5]):
            time.sleep(d); shot('5-after%d'%(j+1))
        tr=H.parse_trace(ctx['log'], None)
        seen=set()
        for x in tr['react']:
            if x['t']>=15.0:
                k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('type'),x.get('los'),x.get('curious'))
                if k not in seen: seen.add(k); print('R', x['raw'], flush=True)
        seenD=set()
        for x in tr['decide']:
            if x['t']>=15.0:
                k=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('los'),x.get('close'),x.get('action'))
                if k not in seenD: seenD.add(k); print('D', x['raw'], flush=True)
        for s in tr['samples']:
            if s['t']>=15.0 and (s['agent'].startswith('Guard') or s['agent'].startswith('DrugDealer') or s['agent'].startswith('Thief')):
                print('S', s['raw'], flush=True)
    else:
        shot('4-nonoise')
        print('NO NOISE after 10 tries', flush=True)
    txt=trace_txt()
    print('exc', sum(1 for l in txt.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in txt, flush=True)
    for l in txt.splitlines():
        if any(k in l for k in ('SetupDeath','deathMethod','Hack','BeginCombine','TargetObject')):
            print('E', l[:220], flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-9-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
