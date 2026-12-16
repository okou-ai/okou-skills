"""Measured first-pass placement for short Latin social editions, with no pixel edits."""
from itertools import combinations
from pathlib import Path
import hashlib,json
from functools import lru_cache
from PIL import Image
from typeset import compose,lookup,default_font
from print_style import bundled
from surface import tone,inspect_rows,needs_review

# x, y, measure, depth, cap, tracking, leading, alignment. Units per 1000 of trim width.
SW,BA,BR,RI,AD,MC=('swiss-modernism','bauhaus','brutalist-design','risograph','art-deco','mid-century-modern')
H,S='headline','subheadline'
heads={
 SW:(46,154,640,515,181,-.065,.037,'left'),
 BA:(60,81,437,395,124,-.042,.026,'left'),
 BR:(44,50,631,628,229,-.026,.023,'left'),
 RI:(51,64,614,323,146,-.052,.026,'left'),
 AD:(118,86,764,223,150,.012,.057,'center'),
 MC:(69,89,536,387,148,-.043,.041,'left')}
inks={SW:('#121211','#151510'),BA:('#13120e','#13120e'),BR:('#0d0d0d','#131210'),
      RI:('#1648ce','#d61c70'),AD:('#efc36a','#e8c17d'),MC:('#242220','#30251d')}

def eligible(title,note):
    return all(s.isascii() and s==' '.join(s.split()) and len(s)<=length and len(s.split())<=count
               for s,length,count in [(title,32,5),(note or '',58,9)]) and bool(title.strip())

def stamp(blocks):
    return hashlib.sha256(json.dumps(blocks,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def set_lines(k,key,text,box,size,tracking,gap,align,limit):
    """Choose breaks using the advances of the actual bundled face."""
    path,weight=bundled(k,key)
    face=lookup(default_font(k,key,text),str(path),weight)
    words=text.split()
    choices=[]
    for count in range(1,min(limit,len(words))+1):
        for breaks in combinations(range(1,len(words)),count-1):
            ends=(0,*breaks,len(words))
            lines=[' '.join(words[i:j]) for i,j in zip(ends,ends[1:])]
            b=dict(box=box,lines=lines,size=size,tracking=tracking,gap=gap,align=align,color=inks[k][key==S])
            if k==AD and key==H:b['valign']='middle'
            if key==H and count>1 and k in (AD,BR):
                ratio=len(lines[0])/max(1,len(lines[1]))
                if k==BR:b['line_scale']=[1.31 if ratio<.77 else 1.02]+[1]*(count-1)
                else:b['line_scale']=[.78 if ratio<.45 else 1.04,1.12 if ratio>1.48 else 1]+[1]*(count-2)
            rows=compose(text,box,b,face,0,size)
            lengths=[r['bounds'][2]-r['bounds'][0] for r in rows]
            strength=min(r['size'] for r in rows)/size
            balance=min(lengths)/max(lengths)
            if key==H:
                strength=sum(r['size'] for r in rows)/(size*count)
                score=strength+.11*balance-.09*abs(count-2)
                if len(words)>1 and count==1:score-=.42
                if count==3 and len(words)==3 and k in (SW,BA,MC,BR):score+=.095
                if k!=BA and any(t.lower() in ('a','an','the','in','at','on','of','to') for t in lines[1:-1]):
                    score-=.24
            else:
                score=strength+.083*balance-.085*(count-1)
                if count>1 and len(lines[-1])<=2:score-=.28
                if any(t.split()[-1].lower() in ('a','an','of','the','in','on','for','and','to') for t in lines[:-1]):
                    score-=.11
            choices.append((score,b,rows))
    _,block,rows=max(choices,key=lambda v:v[0])
    return block,[dict(r,key=key,color=block['color']) for r in rows]

def separate(a,b,pad=21):
    l,t,r,d=a; x,y,u,v=b
    return r+pad<=x or u+pad<=l or d+pad<=y or v+pad<=t

def options(k,cp,keep=(),margin=30,edge_note=False):
    x,y,w,h,cap,tr,gap,align=heads[k]
    keep=[(a,b,a+c,b+d) for a,b,c,d in keep]
    def safe(rows):
        for r in rows:
            l,t,u,b=r['bounds']
            if min(l,t,1000-u,4000/3-b)<margin-.005:return False
            if any(not separate(r['bounds'],z,6) for z in keep):return False
        return True
    make=lru_cache(None)(set_lines_local)
    for dx,dy,scale in [(0,0,1),(0,-23,1),(0,26,1),(0,0,.88),(0,-22,.79),(24,0,.90),(0,50,.86),(0,-16,.67)]:
        if k==AD and dx:continue
        if k==RI and dx:continue
        a=x+dx; top=y+dy
        width=round(w*scale)
        if k==AD:a=(1000-width)/2
        title=make(k,H,cp[H],(a,top,width,round(h*scale)),round(cap*scale),tr,gap,align,2 if k==AD else 3)
        block,rows=title
        if not safe(rows):continue
        end=max(r['bounds'][3] for r in rows)
        right=max(r['bounds'][2] for r in rows)
        penalty=(1-scale)*22+abs(dy)*.037+abs(dx)*.044
        if S not in cp:
            yield penalty,'title',{H:block},rows
            continue
        # A high left caption stays aligned with the title on busy photographic plates.
        below=round(end)+46
        side=round(right)+42
        notes={
          SW:[(a+3,59,745,55,31,-.026,'left',1,'kicker'),
              (a+3,below,485,107,34,-.026,'left',2,'under'),
              (a+3,43,645,58,30,-.026,'left',2,'kicker-high')],
          BA:[(a+4,below,325,140,39,-.025,'left',3,'under'),
              (a+4,below-19,356,136,37,-.025,'left',3,'close'),
              (a+4,1050,288,174,39,-.025,'left',4,'foot')],
          BR:[(min(705,side),top+11,242,180,43,.004,'left',4,'side'),
              (680,top+11,267,180,42,.004,'right',4,'edge'),
              (a+6,below-10,360,141,42,.004,'left',3,'under'),
              (a+6,below-23,274,172,40,.004,'left',4,'close')],
          RI:[(702,top+14,249,158,36,-.026,'left',4,'opposite'),
              (max(626,side),top+13,min(314,950-max(626,side)),155,35,-.026,'left',3,'inset'),
              (a+3,below-18,480,93,34,-.026,'left',2,'under')],
          AD:[(143,below-13,714,86,32,.072,'center',2,'deck'),
              (142,below-23,716,80,31,.075,'center',2,'close'),
              (173,1151,654,93,33,.075,'center',2,'foot')],
          MC:[(a+3,below,367,127,35,-.014,'left',3,'under'),
              (a+3,below-18,421,114,34,-.014,'left',3,'close'),
              (684,566,252,182,35,-.014,'left',4,'side')]}
        if k==RI and edge_note:
            notes[RI].append((a+3,below-24,310,124,35,-.026,'left',3,'left-column'))
        for n,(sx,sy,sw,sh,ss,st,sa,limit,name) in enumerate(notes[k]):
            if sw<100:continue
            sub,small=make(k,S,cp[S],(sx,sy,sw,sh),ss,st,.077,sa,limit)
            if not safe(small) or any(not separate(i['bounds'],j['bounds']) for i in rows for j in small):continue
            cost=penalty+[0,1.25,4.35,5.85][n]+max(0,ss-small[0]['size'])*.22
            if name=='side' and k==BR:cost+=max(0,side-705)*.02
            yield cost,name,{H:block,S:sub},rows+small

def set_lines_local(k,key,text,box,*args):
    return set_lines(k,key,text,list(box),*args)

def plan(k,cp):
    items=list(options(k,cp))
    if not items:raise ValueError('No safe measured edition, provide explicit blocks.')
    _,_,blocks,rows=min(items,key=lambda x:x[0])
    zones=[]
    for key in blocks:
        bounds=[r['bounds'] for r in rows if r['key']==key]
        l,t,r,b=zip(*bounds)
        zones.append(dict(key=key,rect_pct=[max(0,int((min(l)-29)/10)),max(0,int((min(t)-27)*.075)),
                                            min(100,1+int((max(r)+29)/10)),min(100,1+int((max(b)+27)*.075))]))
    layout=dict(blocks=blocks,fit='cover',min_type_margin=30,auto_type={'policy':'3.6','planned':stamp(blocks),'quiet_zones':zones})
    if k==RI:layout['ink_grain']=1.0
    return layout

def without_ink(blocks):
    return {key:{x:v for x,v in block.items() if x!='color'} for key,block in blocks.items()}

def ink_options(k,base):
    """Combine positions with the two inks independently. Prevent cross-style colour leaks."""
    from plates import PROFILES
    from itertools import product
    light_or_dark=PROFILES[k][-1]
    # Each alternative has a small cost to keep the original palette if already legible.
    pairs=[[(inks[k][0],0),(light_or_dark[0],2.4)],[(inks[k][1],0),(light_or_dark[1],1.6)]]
    if k==RI:
        pairs[0].append(('#102e85',1.4))
        pairs[1].append(('#a10c54',1.1))
    for bias,name,blocks,rows in base:
        keys=list(blocks)
        for combo in product(*(pairs[key==S] for key in keys)):
            colors=dict(zip(keys,[c for c,p in combo]))
            penalty=bias+sum(p for c,p in combo)
            if S in blocks and k!=RI and (colors[H]==inks[k][0])!=(colors[S]==inks[k][1]):
                penalty+=2.8
            b={key:dict(block,color=colors[key]) for key,block in blocks.items()}
            yield penalty,name,b,[dict(r,color=colors[r['key']]) for r in rows]

def select(k,cp,L,path,placed,clip,paper):
    """Rank type arrangements against one immutable plate. Score text and a narrow halo."""
    x0,y0,w,h=placed
    left,top,cw,ch=clip
    bg=bytes.fromhex(paper[1:])
    candidates=list(options(k,cp,L.get('type_keepout',()),L.get('min_type_margin',30),edge_note=L['auto_type']['policy']=='3.6'))
    if not candidates:raise ValueError('No placement clears protected details. Keep the plate and review the brief.')
    policy=L['auto_type']['policy']
    places=len(candidates)
    if policy=='3.6':
        candidates=list(ink_options(k,candidates))
    with Image.open(path) as art:
        if art.mode not in ('RGB','RGBA'):raise ValueError('Use an RGB or RGBA plate for measured first-pass type.')
        pixels=art.load()
        @lru_cache(None)
        def cost(box,color,small):
            a,b,c,d=box
            fg=tone(bytes.fromhex(color[1:]))
            poor=near=border=total=0
            surround=[]
            vals=[]
            for j in range(-1,16):
                y=b+(d-b)*(j+.5)/15 if 0<=j<15 else (b-15 if j<0 else d+15)
                for i in range(-1,49):
                    x=a+(c-a)*(i+.5)/48 if 0<=i<48 else (a-15 if i<0 else c+15)
                    rgb=bg
                    if left<=x<left+cw and top<=y<top+ch and x0<=x<x0+w and y0<=y<y0+h:
                        rgb=pixels[min(art.width-1,int((x-x0)*art.width/w)),min(art.height-1,int((y-y0)*art.height/h))]
                        if len(rgb)==4:rgb=[(p*rgb[3]+q*(255-rgb[3]))//255 for p,q in zip(rgb,bg)]
                    t=tone(rgb)
                    ratio=(max(fg,t)+.05)/(min(fg,t)+.05)
                    if i in (-1,48) or j in (-1,15):
                        border+=ratio<2.05
                        surround.append(t)
                        continue
                    vals.append(t);total+=1
                    poor+=ratio<1.85
                    near+=ratio<(2.45 if small else 2.3)
            vals.sort()
            spread=vals[int(total*.96)]-vals[int(total*.04)]
            median=vals[total//2]
            edge=sum(abs(t-median)>.25 for t in surround)
            intrusion=min(1,edge/9)*(4.0 if small else 2.7)
            # Optimise the lower end of the actual contrast range for small type.
            extra=0
            if policy=='3.6':
                contrast=sorted((max(fg,t)+.05)/(min(fg,t)+.05) for t in vals)
                extra=4.5*max(0,(4.3 if small else 3.0)-contrast[int(.08*total)])
            return (extra+230*poor/total+34*near/total+21*border/130+max(0,spread-.21)*(14 if small else 6)
                    +intrusion+max(0,(4.2 if small else 3.2)-(max(fg,median)+.05)/(min(fg,median)+.05))*2)
        def score(candidate):
            penalty,name,blocks,rows=candidate
            return penalty+sum(cost(tuple(r['bounds']),r['color'],r['key']==S) for r in rows)
        ranked=sorted(candidates,key=score)
    best=None
    # Dense sampling is independent of ink until the contrast calculation. Cache duplicate rows.
    @lru_cache(None)
    def verify(key,text,box,color):
        return inspect_rows(path,placed,clip,[dict(key=key,text=text,bounds=box,color=color)],paper)[0]
    for i,(penalty,name,blocks,rows) in enumerate(ranked):
        # Full-density check also used unchanged by the final renderer.
        checks=[verify(r['key'],r['text'],tuple(r['bounds']),r['color']) for r in rows]
        count=sum(needs_review(r) for r in checks)
        if best is None or count<best[0]:best=(count,i,name,blocks)
        if not count:break
    count,rank,name,blocks=best
    before={k:v['color'] for k,v in L['blocks'].items()}
    after={k:v['color'] for k,v in blocks.items()}
    log=dict(policy=policy,choice=name,candidates=len(candidates),checked=i+1,positions=places,
             position_changed=without_ink(blocks)!=without_ink(L['blocks']),
             ink_changed=before!=after,planned_inks=before,inks=after,
             ranked_choice=rank+1,
             changed=blocks!=L['blocks'],unresolved=count,blocks=blocks,
             plate_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
    return {**L,'blocks':blocks},log

