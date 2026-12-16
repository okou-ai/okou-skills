"""Measured type and safe, copy-preserving line breaks for Okou V3."""
from functools import lru_cache
from pathlib import Path
import re
from PIL import ImageFont
from reportlab import rl_config
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# name, local file, CSS weight, style
FONT = {
    'regular': ('Inter-Regular.ttf',400), 'medium': ('Inter-SemiBold.ttf',600),
    'geometric': ('Poppins-ExtraBold.ttf',800), 'heavy': ('Poppins-Black.ttf',900),
    'bold': ('Poppins-Bold.ttf',700), 'condensed': ('Impact.ttf',400),
    'deco': ('Bodoni 72 Smallcaps Book.ttf',400), 'soft': ('Fraunces-SemiBold.ttf',600),
    'italic': ('Fraunces-SemiBoldItalic.ttf',600), 'grotesk': ('Arial Bold.ttf',700),
    'han': ('NotoSansSC-Regular.ttf',400), 'han-bold': ('NotoSansSC-SemiBold.ttf',600),
    'han-serif': ('NotoSerifSC-SemiBold.ttf',600),
}
STYLES = {
  # display font, tracking (em), ink, paper
  'swiss-modernism': ('medium',-.05,'#101010','#f7f3e9'),
  'bauhaus': ('geometric',-.035,'#131415','#f7edcf'),
  'brutalist-design': ('condensed',-.018,'#0a0a09','#efede6'),
  'risograph': ('heavy',-.03,'#143cb0','#f9eae4'),
  'art-deco': ('deco',.055,'#efc574','#090804'),
  'mid-century-modern': ('soft',-.027,'#133936','#ffedc0'),
}
CJK=re.compile(r'[\u3000-\u9fff\uff00-\uffef]')
def default_font(style,key,s):
    head=key=='headline'
    if CJK.search(s):
        if head and style in ('art-deco','mid-century-modern'): return 'han-serif'
        return 'han' if key in ('body_copy','credit') else 'han-bold'
    return STYLES[style][0] if head else ('regular' if key in ('body_copy','credit') else 'medium')

@lru_cache(maxsize=None)
def lookup(name,custom=None,weight=None):
    if custom:
        path=Path(custom)
    else:
        filename,weight=FONT[name]
        roots=[Path.home()/'Library/Fonts',Path('/System/Library/Fonts/Supplemental'),
               Path('/Library/Fonts'),Path('/usr/share/fonts'),Path.home()/'.local/share/fonts',
               Path('C:/Windows/Fonts')]+[Path(d) for d in rl_config.TTFSearchPath]
        path=next((p for root in roots if root.is_dir() for p in sorted(root.rglob(filename))),None)
        if not path: raise ValueError(f'No {filename}. Set fonts.{name}.file in the brief to a compatible local TTF.')
    tag='okou'+str(lookup.cache_info().misses)
    pdfmetrics.registerFont(TTFont(tag,str(path)))
    face=ImageFont.truetype(str(path),1000)
    family,variant=face.getname()
    return tag,face,family,weight or 400,'italic' if 'italic' in variant.lower() else 'normal'

def matches(lines,source):
    pos=0
    for i,row in enumerate(lines):
        if not row or not isinstance(row,str): return False
        if i:
            while pos<len(source) and source[pos].isspace() and not source.startswith(row,pos):
                pos+=1
        if not source.startswith(row,pos):return False
        pos+=len(row)
    return pos==len(source)

def advance(s,tag,track):
    return pdfmetrics.stringWidth(s,tag,1)+max(len(s)-1,0)*track

def wrap_at(text,limit,tag,track):
    out=[]
    for s in text.split('\n'):
        # Break Latin runs at spaces, keep closing Chinese punctuation with the preceding glyph.
        tokens=re.findall(r'(?:[（《「“]?(?:[^\s\u3000-\u9fff\uff00-\uffef]+|[\u3000-\u9fff\uff00-\uffef])[。！？，：、；”）》」]*[ \t]*|[ \t]+)',s)
        line=''
        for tok in tokens:
            if line.strip() and advance((line+tok).rstrip(),tag,track)>limit:
                out.append(line.rstrip())
                line=''
            line+=tok
        if line:
            if len(line)==1 and CJK.search(line) and out and len(out[-1])>2 and CJK.search(out[-1][-1]) and out[-1][-1].isalnum():
                line=out[-1][-1]+line
                out[-1]=out[-1][:-1]
            out.append(line)
    return out

@lru_cache(maxsize=4096)
def glyph(face,char):
    return face.getbbox(char,anchor='ls')
def ink_bounds(s,tag,face,track):
    pen=0; l=t=r=b=0
    for ch in s:
        x,y,a,d=glyph(face,ch)
        l=min(l,pen+x/1000); t=min(t,y/1000); r=max(r,pen+a/1000); b=max(b,d/1000)
        pen+=advance(ch,tag,track)+track
    return (l,t,max(r,pen-track),b)

def compose(s,box,conf,font,tracking,cap):
    x,y,w,h=box
    tag,face,family,wt,style=font
    bad=set(ch for ch in s if ch!='\n' and not pdfmetrics.getFont(tag).face.charToGlyph.get(ord(ch)))
    if bad: raise ValueError(f'{family} missing glyph(s) {sorted(bad)}')
    tr=conf.get('tracking',tracking)
    n=conf.get('size',cap)
    gap=conf.get('gap',.105)
    if min(n,w,h)<=0 or gap<0 or tr<-.12: raise ValueError('Invalid type dimensions, tracking or gap')
    explicit=conf.get('lines')
    if explicit and not matches(explicit,s): raise ValueError('Explicit lines differ from copy. Update lines or remove them for auto-wrap.')
    scales=conf.get('line_scale')
    if scales is not None and (not explicit or len(scales)!=len(explicit) or not all(isinstance(v,(int,float)) and .25<=v<=3 for v in scales)):
        raise ValueError('line_scale needs one multiplier from .25 to 3 per explicit line')
    options=[]
    choices=[explicit] if explicit else [wrap_at(s,w/(n*k),tag,tr) for k in (1,.88,.74,.6,.45,.3,.2,.1)]
    if not explicit and '\n' not in s: choices.append([s])
    for lines in choices:
        if not lines or not matches(lines,s):continue
        bb=[ink_bounds(row,tag,face,tr) for row in lines]
        if scales:bb=[tuple(k*p for p in bounds) for k,bounds in zip(scales,bb)]
        total=sum(b-t for l,t,r,b in bb)+(len(bb)-1)*gap
        span=max(r-l for l,t,r,b in bb)
        size=min(n,w/max(.001,span),h/max(.001,total))
        score=size*(1-.04*(1-min(r-l for l,t,r,b in bb)/max(.001,span)))
        options.append((score,size,lines,bb,total))
    if not options: raise ValueError('Cannot preserve this copy while wrapping. Supply lines explicitly.')
    _,size,lines,bb,total=max(options,key=lambda o:o[0])
    top=y+{'start':0,'middle':.5,'end':1}[conf.get('valign','start')]*(h-total*size)
    align={'left':0,'center':.5,'right':1}[conf.get('align','left')]
    rows=[]
    for line,(l,t,r,b) in zip(lines,bb):
        left=x+(w-(r-l)*size)*align
        bottom=top+(b-t)*size
        nrow=size*(scales[len(rows)] if scales else 1)
        rows.append(dict(text=line, x=left-l*size,y=top-t*size,size=nrow,
                         spacing=tr*nrow, width=advance(line,tag,tr)*nrow,
                         bounds=[left,top,left+(r-l)*size,bottom],family=family,
                         weight=wt,style=style))
        top=bottom+gap*size
    return rows

