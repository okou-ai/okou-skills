"""Write a portable short-copy poster brief. No network or rendering side effects."""
import argparse, json
from pathlib import Path
from typeset import STYLES, CJK

# block = x, y, width, height, cap, tracking, gap, align, ink. y and height in 3:4 trim units.
profiles={
 'swiss-modernism':(
    (46,187,630,348,156,-.065,.045,'left','#121211'),
    (49,62,720,72,31,-.026,.10,'left','#151510')),
 'bauhaus':(
    (60,83,445,340,115,-.042,.028,'left','#13120e'),
    (64,1050,290,206,40,-.025,.06,'left','#13120e')),
 'brutalist-design':(
    (44,51,886,672,234,-.026,.022,'left','#0d0d0d'),
    (742,62,214,185,42,.005,.05,'right','#131210')),
 'risograph':(
    (52,67,635,349,148,-.052,.025,'left','#1648ce'),
    (740,78,218,184,36,-.026,.075,'left','#d61c70')),
 'art-deco':(
    (94,114,812,394,155,.01,.074,'center','#efc36a'),
    (185,1172,630,86,35,.085,.1,'center','#e8c17d')),
 'mid-century-modern':(
    (67,87,556,371,150,-.043,.043,'left','#242220'),
    (708,597,230,185,34,-.014,.085,'left','#30251d'))
}
def make(style,headline,sub,fmt='social',caps=False):
    if fmt not in ('social','square','print','portrait'):raise ValueError('Choose a portrait or square edition')
    if fmt=='social':
        from autotype import eligible, plan
        if eligible(headline,sub):
            cp={'headline':headline.upper() if caps else headline}
            if sub:cp['subheadline']=sub
            return plan(style,cp)
    factor={'square':.75,'social':1,'print':1.125,'portrait':.9375}[fmt]
    blocks={}
    for key,spec,text in zip(('headline','subheadline'),profiles[style],(headline,sub)):
        if not text:continue
        x,y,w,h,size,tr,gap,align,color=spec
        b=dict(box=[x,round(y*factor,2),w,round(h*factor,2)],size=size,tracking=tr,
               gap=gap,align=align,color=color)
        if key=='headline':
            if style=='art-deco':b['valign']='middle'
            words=text.strip().split()
            if len(words)==2 and not CJK.search(text) and text==' '.join(words):
                b['lines']=[a.upper() for a in words] if caps else words
                if style=='brutalist-design':b['line_scale']=[1.33,1]
                if style=='art-deco':b['line_scale']=[1.08,1]
        if key=='subheadline' and style in ('brutalist-design','bauhaus','risograph','mid-century-modern'):
            if len(text.split())==4 and text==' '.join(text.split()):
                a,b1,c,d=text.split()
                b['lines']=[a,b1+' '+c,d] if style in ('brutalist-design','risograph') else [a+' '+b1,c+' '+d]
            if style=='bauhaus':b['valign']='end'
        blocks[key]=b
    layout={'blocks':blocks,'fit':'cover','min_type_margin':30}
    if style=='risograph':layout['ink_grain']=1.0
    if style=='brutalist-design' and sub and not CJK.search(headline+sub) and (headline+sub).isascii():
        # Retain the full-width second line when the upper-right note fits.
        # For wide first words, fit that line independently before narrowing the column.
        from print_style import bundled
        from typeset import compose,lookup
        path,weight=bundled(style,'headline')
        face=lookup('brutal-proof',str(path),weight)
        title=blocks['headline'];note=blocks['subheadline']
        def measure(t,s):
            return compose(t,s['box'],s,face,0,s['size'])
        letters=headline.upper() if caps else headline
        small=measure(sub,note)
        stop=min(r['bounds'][0] for r in small)-28
        bottom=max(r['bounds'][3] for r in small)+24
        def hits(rows):return any(r['bounds'][1]<bottom and r['bounds'][2]>stop for r in rows)
        rows=measure(letters,title)
        if hits(rows) and 'line_scale' in title:
            a,b,c,d=rows[0]['bounds']
            title['line_scale'][0]*=min(1,(stop-a-2)/(c-a))
            rows=measure(letters,title)
        if hits(rows):
            title['box'][2]=round(stop-title['box'][0]-1,1)
            if 'line_scale' in title:title['line_scale']=[1.0,1.0]
    return layout

def write(folder,headline,sub,selected,fmt,caps=False,subject=None):
    copies={'headline':headline}
    if sub:copies['subheadline']=sub
    b=dict(version=3,edition='3.6',render=[fmt],copy_blocks=copies,styles={})
    for k in selected:
        if k not in profiles:raise ValueError(k)
        uc=caps and k in ('art-deco','brutalist-design') and headline.isascii()
        item=dict(file='originals/'+k+'.png',layouts={fmt:make(k,headline,sub,fmt,uc)})
        if uc:item['headline_case']='upper'
        if subject is not None:
            from plates import plate
            if 'auto_type' not in item['layouts'][fmt]:
                raise ValueError('Measured image direction needs a short English social edition. Omit --subject for other formats.')
            item['plate']=plate(k,subject,item['layouts'][fmt])
        b['styles'][k]=item
    folder.mkdir(exist_ok=True,parents=True)
    with (folder/'brief.json').open('x',encoding='utf8') as f:
        json.dump(b,f,indent=2,ensure_ascii=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('headline')
    p.add_argument('subheadline',nargs='?',default='')
    p.add_argument('--styles',default=Path(__file__).resolve().parent.parent.name.removesuffix('-poster'))
    p.add_argument('--format',choices=['square','portrait','social','print'],default='social')
    p.add_argument('--display-caps',action='store_true',help='Set Brutalist and Deco headings in capitals only if appropriate for this copy.')
    p.add_argument('--subject',help='Describe the visible subject without style, palette or copy. Adds an independent plate prompt for each short social layout.')
    a=p.parse_args()
    write(a.folder,a.headline,a.subheadline,list(profiles) if a.styles=='all' else a.styles.split(','),a.format,a.display_caps,a.subject)

