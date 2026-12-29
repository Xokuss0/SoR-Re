import sys, time, os
from PIL import Image
from collections import deque
sys.path.insert(0, 'reports/offline-rebuild-proof/ai-curiosite-step2/harness')
import ai_curio_harness as H
name='route63'
home=os.path.join(H.PROOF,'home-'+name)
H.make_home(home, ai={'sor.ai.classic':0,'sor.ai.curiosite':1})
ctx=H.launch(H.BUILD_FINAL, home, name, {'SOR_AI_TRACE':'1'})
ui=None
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
def comp_xy(im):
    # Computer green screen: bbox ~28x43, area 500..800
    cs=blobs_img(im, lambda r,g,b: g>90 and g>r+25 and g>b+25, (0,40,1280,800), 450, 850)
    best=None
    for c in cs:
        w=c[5]-c[3]; h=c[6]-c[4]
        if 18<=w<=42 and 30<=h<=55:
            best=c; break
    if not best: return None
    bx,by=best[1],best[2]
    # root = blob minus 14px in y ; camera C = comp - offset ; player P = C - (0,0.55)
    cxx=48.76-(bx-640)/60.0; cyy=28.24+((by-14)-400)/60.0
    return (round(cxx,2), round(cyy-0.55,2), (bx,by))
def txt():
    try: return H.read_text(ctx['log'])
    except: return ''
def danger():
    out=[]
    for l in txt().splitlines():
        if any(k in l for k in ('Trespassing','ADDRELHATE','SETRELHATE','SetupDeath: Playerr')):
            out.append(l[:180])
    return out
def react_lines():
    return [l for l in txt().splitlines() if 'OfflineCuriosite] react' in l]
try:
    H.boot(ctx); ui=H.Ui(ctx['xdisp']); time.sleep(1.0); H.resume(ui, ctx['log'])
    ui.move(640,400); time.sleep(0.3)
    shot('00-spawn')
    im=grab(); c=comp_xy(im)
    print('spawn comp->player', c, flush=True)
    # equip silent pistol
    ui.key('q', pause=0.45)
    ui.click(137,557, pause=0.30, button=3)
    ui.key('q', pause=0.35)
    # known approach to south keypad door
    for kc,sec in [(H.KC_W,1.2),(H.KC_D,0.78),(H.KC_W,0.35),(H.KC_A,0.12),(H.KC_W,0.15)]:
        ui.hold(kc,sec); time.sleep(0.12)
    time.sleep(0.4)
    shot('01-southdoor')
    im=grab(); print('at southdoor comp->player', comp_xy(im), 'reacts', len(react_lines()), 'danger', len(danger()), flush=True)
    # do NOT unlock: go east into the plaza
    moves=[('east', H.KC_D, 1.00), ('north1', H.KC_W, 1.00), ('north2', H.KC_W, 1.00),
           ('north3', H.KC_W, 1.00), ('north4', H.KC_W, 1.00), ('north5', H.KC_W, 0.40),
           ('west1', H.KC_A, 1.00), ('west2', H.KC_A, 0.70)]
    for i,(nm,kc,sec) in enumerate(moves):
        ui.hold(kc,sec); time.sleep(0.25)
        ui.move(640,400); time.sleep(0.35)
        im=grab()
        print('move',nm,'comp->player', comp_xy(im), 'reacts', len(react_lines()), flush=True)
        shot('02-%d-%s'%(i+1,nm))
        d=danger()
        if d:
            print('DANGER after', nm, flush=True)
            for l in d[-6:]: print('  !', l, flush=True)
            break
    for l in txt().splitlines():
        if 'OfflineCuriosite] react' in l:
            print('R', l[:220], flush=True)
    t=txt()
    print('exc', sum(1 for l in t.splitlines() if 'Exception' in l), 'dead', 'SetupDeath: Playerr' in t, flush=True)
finally:
    if ui: ui.shot(os.path.join(H.PROOF,name+'-9-final.png'))
    if ui: ui.close()
    H.stop(ctx['proc'], ctx['gsf'])
