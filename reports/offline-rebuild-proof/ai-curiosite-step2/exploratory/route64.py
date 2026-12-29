import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route64'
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
def find_comp(im):
    # Computer green screen: bbox ~28x43, area 450..850
    cs=blobs_img(im, lambda r,g,b: g>90 and g>r+25 and g>b+25, (40,40,1240,700), 450, 850)
    for c in cs:
        w=c[5]-c[3]; h=c[6]-c[4]
        if 18<=w<=42 and 40<=h<=56:
            return c
    return None
def ppos(im):
    c=find_comp(im)
    if not c: return None
    bx,by=c[1],c[2]
    px=48.76-(bx-640)/60.0
    py=28.24+((by-14)-400)/60.0-0.55
    return (round(px,2),round(py,2))
def txt():
    try: return H.read_text(ctx['log'])
    except: return ''
def react_lines():
    return [l for l in txt().splitlines() if 'OfflineCuriosite] react' in l]
def reacts_comp():
    return [l for l in react_lines() if 'noise=(48.76,28.24)' in l]
def danger():
    out=[]
    for l in txt().splitlines():
        if any(k in l for k in ('Trespassing','ADDRELHATE','SETRELHATE','SetupDeath: Playerr')):
            out.append(l[:190])
    return out
def goto(tx,ty,label,maxit=10):
    for i in range(maxit):
        im=grab(); p=ppos(im)
        print(label,'pos',p, flush=True)
        if not p: break
        dx=p[0]-tx; dy=p[1]-ty
        if abs(dx)<=0.10 and abs(dy)<=0.12: break
        if dy>0.12:
            ui.hold(H.KC_S if ty<p[1] else H.KC_W, min(0.45, 0.08+abs(dy)/2.6)); time.sleep(0.06)
        if dx>0.10:
            ui.hold(H.KC_A, min(0.40, 0.08+(dx-0.05)/2.6)); time.sleep(0.06)
        elif dx<-0.10:
            ui.hold(H.KC_D, min(0.40, 0.08+(-dx-0.05)/2.6)); time.sleep(0.06)
    im=grab(); p=ppos(im); print(label,'final pos',p, flush=True); return p
try:
    H.boot(ctx); ui=H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640,400); time.sleep(0.3)
    # keypad door + unlock (same order as route61: no weapon equipped yet)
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
    # enter south room, approach window row in front of Computer
    ui.hold(H.KC_A,0.10); time.sleep(0.08)
    ui.hold(H.KC_W,0.85); time.sleep(0.12)
    ui.hold(H.KC_W,0.55); time.sleep(0.25)
    ui.hold(H.KC_D,0.45); time.sleep(0.25)
    ui.hold(H.KC_W,0.30); time.sleep(0.40)
    ui.move(640,400); time.sleep(0.4)
    # equip axe inside the south room
    ui.key('q', pause=0.40)
    ui.click(207,587, pause=0.28, button=3)
    ui.key('q', pause=0.32)
    ui.move(640,400); time.sleep(0.35)
    shot('0-entered')
    print('after enter ppos', ppos(grab()), flush=True)
    goto(48.80,25.72,'pre',maxit=8)
    shot('1-atwindow')
    print('reacts before swings', len(react_lines()), 'danger', len(danger()), flush=True)
    # break window with axe, north
    for k in range(5):
        ui.move(640,400); time.sleep(0.10)
        ui.click(640,400, pause=0.42)
        rl=[l for l in react_lines() if ',25.88)' in l]
        print('swing',k,'t=%.2f'%(time.time()-t0),'react@win',len(rl),'danger',len(danger()), flush=True)
        if k==0: shot('2-swing0')
        for l in rl[-2:]: print('  WR', l[:200], flush=True)
        if danger():
            for l in danger()[-3:]: print('  !', l, flush=True)
    shot('2b-after5')
    # retreat hidden behind intact glass, aligned with the hole for the shot line
    p=goto(48.35,23.50,'retreat',maxit=10)
    shot('3-back')
    im=grab(); print('back ppos', ppos(im), 'reacts', len(react_lines()), 'danger', len(danger()), flush=True)
    # equip silent pistol
    ui.key('q', pause=0.36)
    ui.click(137,557, pause=0.22, button=3)
    ui.key('q', pause=0.30)
    ui.move(640,400); time.sleep(0.25)
    # aim at Computer blob centroid
    cx,cy=640,200
    for it in range(4):
        im=grab(); c=find_comp(im)
        if c: cx,cy=c[1],c[2]
        ui.move(cx,cy); time.sleep(0.40)
        print('aim it',it,'comp',(cx,cy), flush=True)
    im=grab(); c=find_comp(im)
    if c: cx,cy=c[1],c[2]
    ui.move(cx,cy); time.sleep(0.30)
    print('FINAL aim comp',(cx,cy),'ppos',ppos(grab()),'t=%.2f'%(time.time()-t0), flush=True)
    shot('4-aim')
    got=[]; t_shot=time.time()
    for k,(ox,oy) in enumerate([(0,0),(0,-9),(0,9)]):
        im=grab(); c=find_comp(im)
        if not c:
            print('no comp blob at shot',k, flush=True); break
        ax,ay=c[1]+ox,c[2]+oy
        ui.move(ax,ay); time.sleep(0.30)
        n0=len(reacts_comp())
        ui.click(ax,ay, pause=0.15, button=1)
        print('shot',k,'at',(ax,ay),'dt=%.2f'%(time.time()-t_shot), flush=True)
        for w in range(14):
            time.sleep(0.15)
            if w==2: shot('5-shot%d-a'%(k+1))
            if len(reacts_comp())>n0: break
        r=reacts_comp()
        for l in r[n0:]: print('  REACT', l[:235], flush=True)
        if len(r)>n0:
            got=r[n0:]; break
    if got:
        shot('6-react')
        for j,d in enumerate([0.35,0.55,0.75,0.95,1.2,1.5,1.8]):
            time.sleep(d); shot('7-after%d'%(j+1))
        tr=H.parse_trace(ctx['log'], None)
        print('--- trace t>=20 ---', flush=True)
        seenr=set()
        for x in tr['react']:
            if x['t']>=20.0:
                key=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('type'),x.get('vol'),x.get('los'),x.get('curious'))
                if key not in seenr: seenr.add(key); print('R', x['raw'], flush=True)
        seenD=set()
        for x in tr['decide']:
            if x['t']>=20.0:
                key=(x['agent'],tuple(x['pos']),tuple(x['noise']),x.get('los'),x.get('close'),x.get('action'))
                if key not in seenD: seenD.add(key); print('D', x['raw'], flush=True)
        seenS=set(); ns=0
        for s in tr['samples']:
            if s['t']>=20.0 and (s['agent'].startswith('Guard') or s['agent'].startswith('DrugDealer') or s['agent'].startswith('Thief')):
                key=(s['agent'],s.get('phase'),s.get('pathing'),s.get('goal'),round(s.get('dist',0),2))
                if key not in seenS:
                    seenS.add(key); ns+=1
                    if ns<=90: print('S', s['raw'], flush=True)
    else:
        shot('5-nonoise')
        tr=H.parse_trace(ctx['log'], None)
        print('NO REACT at computer; reacts total', len(tr['react']), flush=True)
        for x in tr['react'][-10:]:
            print('  R', x['raw'][:220], flush=True)
    t=txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
    for l in danger():
        print('E', l[:200], flush=True)
    for l in [l for l in t.splitlines() if ',25.88)' in l and 'OfflineCuriosite] react' in l][:6]:
        print('W', l[:210], flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-9-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
