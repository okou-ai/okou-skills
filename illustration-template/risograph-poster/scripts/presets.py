"""Commercial presets. Coordinates are in units of the shorter trim edge."""
from typeset import STYLES

PRESETS={'square':(1440,1440),'portrait':(1440,1800),'wide':(2160,1440),
         'print':(2048,3072),'social':(1440,1920),'story':(1080,1920),
         'screen':(1920,1080),'a4':(210,297),'a3':(297,420)}

def geometry(fmt,settings):
    f=settings.get('formats',{}).get(fmt,{})
    dpi=float(f.get('dpi',settings.get('dpi',300)))
    mm=f.get('trim_mm',PRESETS.get(fmt) if fmt in ('a4','a3') else None)
    if mm:
        if 'pixels' in f:raise ValueError('Use trim_mm or pixels, not both')
        pw,ph=[q*72/25.4 for q in mm]
        phys=True
    else:
        px=f.get('pixels',PRESETS.get(fmt))
        if not px: raise ValueError('Unknown format. Define formats.'+fmt+'.pixels')
        if len(px)!=2 or not all(isinstance(p,int) and p>0 for p in px):raise ValueError('Expected integer pixels')
        dpi=float(f.get('dpi',settings.get('dpi',256 if fmt=='print' else 144)))
        pw,ph=[p*72/dpi for p in px]
        phys=fmt=='print'
    if min(pw,ph,dpi)<=0:raise ValueError('Invalid physical size')
    pt=min(pw,ph)/1000
    bleed=f.get('bleed_mm',0)*72/25.4/pt
    safe=f.get('safe_mm',5 if mm else 0)*72/25.4/pt
    if safe<0 or bleed<0 or safe>=500:raise ValueError('Invalid print margins')
    return dict(w=pw/pt,h=ph/pt,pt=pt,bleed=bleed,safe=safe,dpi=dpi,
                physical=phys,pixels=[round((v+2*pt*bleed)*dpi/72) for v in [pw,ph]])

def draft(g,style,cp,qr,logo):
    """A spare automatic layout when no hand-placed blocks are supplied."""
    W,H=g['w'],g['h']
    m=max(54,g['safe']+3)
    wide=W>H
    deco=style=='art-deco'
    align='center' if deco else 'left'
    narrow=style=='brutalist-design'
    riso=style=='risograph'
    blocks={}
    def put(k,x,y,w,h,n,**opts):
        if k in cp:
            blocks[k]=dict(box=[x,y,w,h],size=n,align=align,**opts)
    details=[k for k in ('date','location','brand_name','cta','action','credit') if k in cp]
    details.extend(k for k in cp if k not in details+['headline','subheadline','body_copy'])
    bottom=H-m
    size=168 if qr else 0
    mark=132 if logo else 0
    side=W*.48 if wide else W-m
    area=side-m
    if wide:
        zone=[side+30,0,W-side-30,H]
    else:
        zone=None
    tail=max(180 if qr else 0,105 if logo else 0,len(details)*38)
    footer=bottom-tail
    dstart=m+size+(26 if qr else 0)
    dw=side-dstart-mark-(24 if logo else 0)
    if details:
        dh=min(41,tail/len(details))
        for idx,k in enumerate(details):
            put(k,dstart,footer+(tail-dh*len(details))/2+idx*dh,dw,dh*.93,
                34 if k=='cta' else 26,valign='middle')
    if wide:
        limit=footer-40
        put('headline',m,m,area,limit*.50,200)
        put('subheadline',m,m+limit*.54,area,limit*.13,48)
        put('body_copy',m,m+limit*.70,area,limit*.20,28)
    else:
        split=narrow or riso or style=='bauhaus'
        start=m+20 if deco else m
        end=min(H*(.46 if narrow else .39),footer-42)
        hh=end-start
        left=(area*.61 if split and ('subheadline' in cp or 'body_copy' in cp) else area)
        put('headline',m,start,left,hh*(1 if split else .60),252 if narrow else 181)
        if split:
            x=m+left+26
            subopt={'color':'#b6124f'} if riso else {}
            put('subheadline',x,start,side-x,hh*.32,40,**subopt)
            put('body_copy',x,start+hh*.37,side-x,hh*.63,25)
        else:
            put('subheadline',m,start+hh*.64,area,hh*.14,43)
            put('body_copy',m,start+hh*.81,area,hh*.19,26)
    layout=dict(blocks=blocks)
    if zone:layout['image_box']=zone
    if qr:layout['qr']={'box':[m,footer,size,size]}
    if logo:layout['logo']={'box':[side-mark,footer+(tail-90)/2,mark,90]}
    return layout

