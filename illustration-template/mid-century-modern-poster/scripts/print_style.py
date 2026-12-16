"""Bundled type and vector ink layers for short commercial posters."""
import base64,random
from pathlib import Path
from reportlab.lib.colors import HexColor

# Font weight in the actual TTF, not the perceived weight of the drawing.
faces={
 'swiss-modernism':(('Inter-Regular',400),('Inter-Regular',400)),
 'bauhaus':(('Poppins-ExtraBold',800),('Poppins-Regular',400)),
 'brutalist-design':(('Anton-Regular',400),('Anton-Regular',400)),
 'risograph':(('ArchivoBlack-Regular',400),('Inter-Regular',400)),
 'art-deco':(('Limelight-Regular',400),('Poppins-Regular',400)),
 'mid-century-modern':(('Righteous-Regular',400),('Poppins-MediumItalic',500))}
def bundled(style,key):
    face,weight=faces[style][key!='headline']
    local=Path(__file__).resolve().parent.parent
    candidates=[local,local.parent/(style+'-poster'),local/'skills'/(style+'-poster')]
    for base in candidates:
        path=base/'assets'/'fonts'/(face+'.ttf')
        if path.is_file():return path,weight
    raise ValueError('Keep the '+style+'-poster/assets/fonts directory beside its scripts or supply a font map.')
def embed(page,path,font):
    # Only ship the redistributable faces that this package explicitly bundles.
    _,_,family,wt,slant=font
    if not hasattr(page,'font_files'):page.font_files=set()
    if path.name in page.font_files:return
    page.font_files.add(path.name)
    data=base64.b64encode(path.read_bytes()).decode('ascii')
    page.svg.append('<defs><style type="text/css">@font-face{font-family:"%s";font-weight:%s;font-style:%s;src:url(data:font/ttf;base64,%s) format("truetype")}</style></defs>'%(family,wt,slant,data))

def proof(page,layout):
    margin=float(layout.get('min_type_margin',0))
    protected=layout.get('type_keepout',[])
    for r in page.rows:
        a,b,c,d=r['bounds']
        if min(a,b,page.w-c,page.h-d)<margin-.01:
            raise ValueError(f"{r['key']} too close to trim. Move ink inside {margin:g} units or revise min_type_margin intentionally.")
        for x,y,w,h in protected:
            if min(x+w,c)>max(x,a) and min(y+h,d)>max(y,b):
                raise ValueError(f"{r['key']} touches protected art. Reflow text away from {(x,y,w,h)}")

def grain(page,amount):
    """Separate repeatable vector flecks, measured relative to trim. No photo resampling."""
    if not isinstance(amount,(int,float)) or not 0<=amount<=1.6:raise ValueError('ink_grain must be 0..1.6')
    if not amount:return 0
    rng=random.Random(34053)
    w,h=page.w,page.h
    # Keep fine copy and supplied marks clean. The code is always drawn last.
    protected=[r['bounds'] for r in page.rows if r['key']!='headline']
    protected.extend(bb for key,bb in page.used if key=='logo')
    page.svg.append('<g id="ink-grain" pointer-events="none">')
    count=0
    for color,opacity,density,lo,hi in [('#fff4eb',.62,.021,.58,1.61),('#203fb5',.32,.006,.51,1.18),('#eb2b86',.30,.006,.57,1.19)]:
        page.doc.saveState()
        page.doc.setFillColor(HexColor(color))
        page.doc.setFillAlpha(opacity)
        path=page.doc.beginPath()
        data=[]
        for _ in range(round(w*h*density*amount)):
            x=rng.uniform(-page.b,w+page.b);y=rng.uniform(-page.b,h+page.b)
            if any(l-4<x<r+4 and t-4<y<b+4 for l,t,r,b in protected):continue
            radius=rng.uniform(lo,hi)
            a,b,c,d=round(x,1),round(y,1),round(radius*rng.uniform(.75,1.7),1),round(radius,1)
            path.rect(a,page.h-b-d,c,d)
            data.append(f'M{a} {b}h{c}v{d}h-{c}Z')
            count+=1
        page.doc.drawPath(path,stroke=0,fill=1,fillMode=1)
        page.doc.restoreState()
        page.svg.append('<path fill="'+color+'" fill-opacity="'+str(opacity)+'" d="'+''.join(data)+'"/>')
    page.svg.append('</g>')
    return count

