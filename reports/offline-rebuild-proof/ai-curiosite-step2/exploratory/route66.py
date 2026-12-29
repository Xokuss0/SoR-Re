import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route66'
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
    cs=blobs_img(im, lambda r,g,b: g>90 and g>r+25 and g>b+25, (40,40,1240,700), 450, 850)
    for c in cs:
        w=c[5]-c[3]; h=c[6]-c[4]
        if 18<=w<=42 and 40<=h<=56:
            return c
    return None
def txt():
    try: return H.read_text(ctx['log'])
    except: return ''
def react_lines():
    return [l for l in txt().splitlines() if 'OfflineCuriosite] react' in l]
def reacts_comp():
    return [l for l in react_lines() if 'noise=(48.76,28.24)' in l]
def bad():
    out=[]
    for l in txt().splitlines():
        if any(k in l for k in ('Trespassing','ADDRELHATE','SETRELHATE','SetupDeath: Playerr')):
            out.append(l[:195])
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
    ui.hold(H.KC_W,0.30); time.sleep(0.40)
    # equip silenced pistol
    ui.key('q', pause=0.38)
    ui.click(137,557, pause=0.20, button=3)
    ui.key('q', pause=0.30)
    # aim cursor on Computer blob, iterate with camera look-ahead
    cx,cy=640,300
    ui.move(cx,cy); time.sleep(0.72)
    for it in range(6):
        im=grab(); c=find_comp(im)
        if not c:
            print('aim no comp', flush=True); break
        nx,ny=c[1],c[2]
        print('aim it',it,'comp',(nx,ny),'t=%.2f'%(time.time()-t0), flush=True)
        if abs(nx-cx)<=2 and abs(ny-cy)<=2:
            cx,cy=nx,ny; break
        cx,cy=nx,ny
        ui.move(cx,cy); time.sleep(0.42)
    ui.move(cx,cy); time.sleep(0.25)
    shot('1-aim')
    nsh=len(react_lines())
    got=[]; t_shot=time.time()
    for k in range(5):
        im=grab(); c=find_comp(im)
        if not c:
            print('no comp blob at shot',k, flush=True); break
        ax,ay=c[1],c[2]
        ui.move(ax,ay); time.sleep(0.24)
        im2=grab(); c2=find_comp(im2)
        if c2:
            ax,ay=c2[1],c2[2]; ui.move(ax,ay); time.sleep(0.12)
        n0=len(reacts_comp())
        ui.click(ax,ay, pause=0.10, button=1)
        print('shot',k,'at',(ax,ay),'dt=%.2f'%(time.time()-t_shot), flush=True)
        for w in range(18):
            time.sleep(0.10)
            if len(reacts_comp())>n0: break
            nl2=react_lines()[nsh:]
            if nl2 and w>=3 and any('25.88' in l or '28.24' in l for l in nl2): break
        nl=react_lines()[nsh:]
        for l in nl[:6]: print('  R', l[:225], flush=True)
        if len(reacts_comp())>n0:
            got=reacts_comp()[n0:]; break
        nsh=len(react_lines())
        if k==1: shot('2-shot1')
    if got:
        shot('3-hit')
        for j,d in enumerate([0.45,0.9,1.0,1.0,1.0]):
            time.sleep(d)
            shot('4-t%d'%(j+1))
        tr=H.parse_trace(ctx['log'], None)
        print('--- trace t>=20 ---', flush=True)
        for x in tr['react']:
            if x['t']>=20.0 and (tuple(x['noise'])==(48.76,28.24) or tuple(x['noise'])==(48.56,25.88) or x['los']==1):
                print('R', x['raw'][:225], flush=True)
        for x in tr['decide']:
            if x['t']>=20.0 and tuple(x['noise'])==(48.76,28.24):
                print('D', x['raw'][:225], flush=True)
        seenS=set()
        for s in tr['samples']:
            if s['t']>=20.0 and tuple(s['noise'])==(48.76,28.24):
                key=(s['agent'],s['goal'],s['phase'],s['pathing'],round(s['dist'],2))
                if key not in seenS:
                    seenS.add(key); print('S', s['raw'][:225], flush=True)
    else:
        shot('3-nonoise')
        tr=H.parse_trace(ctx['log'], None)
        print('NO REACT at computer; reacts total', len(tr['react']), flush=True)
        for x in tr['react'][-8:]:
            print('  R', x['raw'][:220], flush=True)
    t=txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
    for l in bad():
        print('E', l[:200], flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-9-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
