"""Draw the same layered page to PDF and editable SVG."""
import base64, io, re, math
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
from PIL import Image
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.graphics.barcode import qrencoder as encoder
from reportlab.lib.utils import ImageReader

def ink(col):
    if not re.fullmatch('#[0-9a-fA-F]{6}',col): raise ValueError(f'Expected #RRGGBB, got {col}')
    return HexColor(col)

def lum(value):
    c=ink(value)
    def linear(t):return t/12.92 if t<=.04045 else ((t+.055)/1.055)**2.4
    return sum(linear(t)*k for t,k in zip((c.red,c.green,c.blue),(.2126,.7152,.0722)))

def box_ok(vals):
    if len(vals)!=4 or not all(math.isfinite(v) for v in vals) or min(vals[2:])<=0:
        raise ValueError(f'Invalid box {vals}')
    return vals

def fit_box(box,aspect):
    x,y,w,h=box_ok(box)
    nw=min(w,h*aspect);nh=nw/aspect
    return x+(w-nw)/2,y+(h-nh)/2,nw,nh

def qr_box(cfg):
    """The entire opaque square, including all quiet modules."""
    x,y,w,h=box_ok(cfg['box'])
    size=min(w,h)
    return x+(w-size)/2,y+(h-size)/2,size,size

class Page:
    def __init__(self,out,g,title):
        self.out=out; self.g=g
        self.w,self.h,self.b,self.pt=(g[k] for k in ('w','h','bleed','pt'))
        w,h,b,s=self.w,self.h,self.b,self.pt
        mw=(w+2*b)*s; mh=(h+2*b)*s
        self.doc=Canvas(str(out.with_suffix('.pdf')) if out else None,pagesize=(mw,mh),pageCompression=1,
                        trimBox=(b*s,b*s,mw-b*s,mh-b*s),bleedBox=(0,0,mw,mh))
        self.doc.setTitle(title)
        self.doc.setAuthor('Okou')
        self.doc.translate(b*s,b*s);self.doc.scale(s,s)
        self.svg=[f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{mw}pt" height="{mh}pt" viewBox="{-b} {-b} {w+2*b} {h+2*b}"><title>{escape(title)}</title>']
        self.used=[];self.links=[];self.rows=[];self.warnings=[];self.images=[]
    def reserve(self,name,bounds):
        l,t,r,b=bounds
        if min(l,t,self.w-r,self.h-b)<self.g['safe']-.005:
            raise ValueError(f'{name} outside trim or safe area: {bounds}')
        for key,(x,y,X,Y) in self.used:
            if min(r,X)-max(l,x)>.03 and min(b,Y)-max(t,y)>.03:
                raise ValueError(f'Overlap: {key} / {name}')
        self.used.append((name,bounds))
    def rect(self,box,color):
        x,y,w,h=box_ok(box)
        self.doc.setFillColor(ink(color));self.doc.rect(x,self.h-y-h,w,h,fill=1,stroke=0)
        self.svg.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>')
    def shapes(self,items):
        for item in items:
            if 'rect' in item:
                self.rect(item['rect'],item['fill'])
            elif 'circle' in item:
                x,y,r=item['circle'];color=item['fill']
                self.doc.setFillColor(ink(color))
                self.doc.circle(x,self.h-y,r,fill=1,stroke=0)
                self.svg.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>')
            elif 'path' in item:
                d=item['path']; path=self.doc.beginPath()
                if not re.fullmatch(r'[MLCZ0-9 .\n-]+',d) or not d.startswith('M'):
                    raise ValueError('Use absolute M L C Z, explicit commands and space-separated coordinates')
                for seg in re.findall('[MLCZ][^MLCZ]*',d):
                    nums=[float(n) for n in seg[1:].split()]
                    nums[1::2]=[self.h-q for q in nums[1::2]]
                    {'M':path.moveTo,'L':path.lineTo,'C':path.curveTo,'Z':path.close}[seg[0]](*nums)
                line=item.get('stroke');sw=item.get('width',1)
                if line:
                    self.doc.setStrokeColor(ink(line));self.doc.setLineWidth(sw)
                fill=item.get('fill')
                if fill:self.doc.setFillColor(ink(fill))
                if not fill and not line:raise ValueError('Set fill or stroke on path')
                self.doc.drawPath(path,stroke=int(bool(line)),fill=int(bool(fill)),fillMode=1)
                self.svg.append(f'<path d="{d}" fill="{fill or "none"}" stroke="{line or "none"}" stroke-width="{sw}"/>')
            else:raise ValueError(f'Unknown shape {item.keys()}')
    def image(self,file,role,box=None,mode=None):
        binary=file.read_bytes()
        with Image.open(io.BytesIO(binary)) as im:
            iw,ih=im.size
            kind=im.format
            if kind not in ('PNG','JPEG') or im.mode=='CMYK':
                raise ValueError('Supply an RGB PNG or JPEG, or use native shapes')
            if im.getexif().get(274,1)!=1:raise ValueError('Supply image with normalized EXIF orientation')
        b=self.b
        area=box or [-b,-b,self.w+2*b,self.h+2*b]
        x,y,w,h=box_ok(area);aspect=iw/ih
        if mode=='contain' or role=='logo':
            x,y,w,h=fit_box(area,aspect)
        else:
            if abs(aspect/(w/h)-1)>.015 and mode!='cover':
                raise ValueError(f'Art ratio differs from area for {file.name}. Supply matching art, contain or review a cover crop.')
            nw=max(w,h*aspect);nh=nw/aspect
            x+=(w-nw)/2;y+=(h-nh)/2;w=nw;h=nh
        if role=='logo':self.reserve('logo',[x,y,x+w,y+h])
        dpi=iw*72/(self.pt*w)
        self.images.append(dict(role=role,file=file.name,ppi=round(dpi,1),box=[x,y,w,h]))
        if self.g['physical'] and dpi<self.g['dpi']*.98:
            self.warnings.append(f'{role} source {dpi:.0f} ppi at placed size, output {self.g["dpi"]:.0f} dpi')
        self.doc.saveState()
        a,c,d,e=area
        path=self.doc.beginPath();path.rect(a,self.h-c-e,d,e);self.doc.clipPath(path,stroke=0)
        self.doc.drawImage(ImageReader(io.BytesIO(binary)),x,self.h-y-h,w,h,mask='auto')
        self.doc.restoreState()
        if self.out is None:return
        encoded=base64.b64encode(binary).decode()
        self.svg.append(f'<clipPath id="clip-{role}"><rect x="{a}" y="{c}" width="{d}" height="{e}"/></clipPath><image id="{role}" x="{x}" y="{y}" width="{w}" height="{h}" clip-path="url(#clip-{role})" xlink:href="data:image/{kind.lower()};base64,{encoded}"/>')
    def link(self,url,bounds):
        l,t,r,b=bounds
        self.links.append(url)
        self.doc.linkURL(url,(l,self.h-b,r,self.h-t),relative=1,thickness=0)
        self.svg.append('<a xlink:href='+quoteattr(url)+'>')
    def qr(self,url,cfg):
        x,y,side,_=qr_box(cfg)
        fg=cfg.get('ink','#101115');bg=cfg.get('paper','#ffffff')
        contrast=(lum(bg)+.05)/(lum(fg)+.05)
        if contrast<4.5:raise ValueError('QR needs dark ink and a lighter solid backing (project contrast target 4.5)')
        quiet=cfg.get('quiet',5)
        if not isinstance(quiet,int) or quiet<4:raise ValueError('Reserve at least 4 clear modules per QR edge')
        code=encoder.QRCode(None,encoder.QRErrorCorrectLevel.M)
        code.addData(url);code.make()
        count=code.getModuleCount();u=side/(count+2*quiet)
        px=u*self.pt*self.g['dpi']/72
        if px<3:raise ValueError(f'QR too dense ({px:.2f} px/module). Enlarge box, shorten target or increase export resolution.')
        if self.g['physical'] and u*self.pt*25.4/72<.4:
            self.warnings.append('QR module under 0.4 mm. Test printed sample at expected distance.')
        extent=[x,y,x+side,y+side]
        self.reserve('qr',extent);self.link(url,extent);self.rect([x,y,side,side],bg)
        d=[];path=self.doc.beginPath()
        for j,row in enumerate(code.modules):
            for m in re.finditer('1+',''.join('1' if v else '0' for v in row)):
                left=x+(quiet+m.start())*u;top=y+(quiet+j)*u;length=(m.end()-m.start())*u
                path.rect(left,self.h-top-u,length,u)
                d.append(f'M{left:.5f} {top:.5f}h{length:.5f}v{u:.5f}h-{length:.5f}Z')
        self.doc.setFillColor(ink(fg));self.doc.drawPath(path,fill=1,stroke=0,fillMode=1)
        self.svg.append('<path id="qr" fill="'+fg+'" shape-rendering="crispEdges" d="'+''.join(d)+'"/></a>')
        return dict(modules=count,quiet=quiet,module_px=round(px,2),contrast=round(contrast,2),box=[x,y,side,side])
    def put(self,key,rows,tag,color,url):
        self.svg.append('<g data-copy='+quoteattr(key)+'>')
        if rows[0]['size']<(46 if key=='headline' else 16):
            self.warnings.append(f'{key} small at {rows[0]["size"]:.1f} per 1000')
        for row in rows:
            self.reserve(key,row['bounds'])
            if url:self.link(url,row['bounds'])
            x,y,n,sp,width=[row[k] for k in ('x','y','size','spacing','width')]
            text=row['text'];family=quoteattr(row['family'])
            self.doc.setFillColor(ink(color))
            t=self.doc.beginText(x,self.h-y);t.setFont(tag,n);t.setCharSpace(sp);t.textOut(text);self.doc.drawText(t)
            self.svg.append(f'<text xml:space="preserve" x="{x}" y="{y}" font-size="{n}" font-family={family} font-weight="{row["weight"]}" font-style="{row["style"]}" font-kerning="none" fill="{color}" textLength="{width}" letter-spacing="{sp}" lengthAdjust="spacingAndGlyphs">{escape(text)}</text>')
            self.rows.append(dict(row,key=key,color=color))
            if url:self.svg.append('</a>')
        self.svg.append('</g>')
    def save(self):
        self.doc.showPage();self.doc.save()
        self.out.with_suffix('.svg').write_text('\n'.join(self.svg+['</svg>']),encoding='utf-8')

