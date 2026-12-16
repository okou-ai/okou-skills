#!/usr/bin/env python3
"""Render, inspect and recheck commercial posters from portable JSON."""
import argparse, json, re, sys, subprocess, tempfile, os, shutil
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from PIL import Image
from drawing import Page, box_ok, qr_box, lum
from statistics import median
import math
from presets import geometry, draft
from print_style import bundled, embed, proof, grain
from typeset import default_font, lookup, compose, matches, STYLES, CJK
sys.dont_write_bytecode=True

def require(ok,message):
    if not ok:raise ValueError(message)

def decode(png):
    local=Path.home()/'.cache/okou-poster-v3/qr-3.2.2'
    if local.is_dir() and str(local) not in sys.path:sys.path.append(str(local))
    try:import zxingcpp
    except ImportError:
        if sys.platform!='darwin' or not shutil.which('swift'):
            raise RuntimeError('QR unverified. Install zxing-cpp and retry.')
        helper=Path(__file__).with_name('decode.swift')
        with tempfile.TemporaryDirectory() as tmp:
            cmd=['swift','-module-cache-path',tmp,str(helper),str(png)]
            res=subprocess.run(cmd,capture_output=True,text=True,timeout=100)
            if res.returncode: raise RuntimeError('Vision unavailable. Install zxing-cpp or enable local Vision. '+res.stderr[-260:])
            return json.loads(res.stdout)
    with Image.open(png) as img:
        return [r.text for r in zxingcpp.read_barcodes(img,formats=zxingcpp.BarcodeFormat.QRCode)]

def link_config(data,copy):
    link=data.get('link',{})
    if not link:return None,False,[]
    url=link.get('url','')
    parts=urlsplit(url)
    require(parts.scheme in ('https','http') and parts.hostname and parts.username is None and
            not parts.password and parts.port!=0 and url.isascii() and all(32<ord(c)<127 for c in url)
            and not re.search(r'[<>"\\]',url),'Use a valid http(s) URL with international characters percent encoded')
    qr=link.get('qr',False)
    keys=link.get('targets',['cta'] if copy.get('cta') else [])
    require(isinstance(qr,bool) and isinstance(keys,list) and set(keys)<=set(copy),'Invalid link.qr or missing link.targets')
    require(qr or keys,'Link has no destination on page. Select targets or enable qr.')
    return url,qr,keys

def render_png(pdf,png,g):
    doc=pdfium.PdfDocument(str(pdf))
    try:
        pg=doc[0]
        scale=min((p-.0001)/q for p,q in zip(g['pixels'],pg.get_size()))
        bitmap=pg.render(scale=scale)
        bitmap.to_pil().save(png,dpi=(g['dpi'],g['dpi']))
    finally:doc.close()

def audit(out,g,rows,copy,links,qr):
    page=PdfReader(out.with_suffix('.pdf')).pages[0]
    pts=g['pt'];b=g['bleed']*pts
    expected=[b,b,b+g['w']*pts,b+g['h']*pts]
    require(all(abs(float(x)-y)<.01 for x,y in zip(page.trimbox,expected)),'Wrong TrimBox')
    require([float(x) for x in page.bleedbox]==[float(x) for x in page.mediabox],'Wrong BleedBox')
    refs=[a.get_object()['/A']['/URI'] for a in page.get('/Annots',[])]
    require(refs==links,'PDF link mismatch')
    root=ET.parse(out.with_suffix('.svg')).getroot()
    ns='{http://www.w3.org/2000/svg}'
    require([n.get('{http://www.w3.org/1999/xlink}href') for n in root.iter(ns+'a')]==links,'SVG link mismatch')
    svg=[n.text for n in root.iter(ns+'text')]
    require([r['text'] for r in rows]==svg,'SVG text mismatch')
    for k,src in copy.items():
        require(matches([r['text'] for r in rows if r['key']==k],src),'Copy mismatch '+k)
    norm=lambda s:''.join(s.split())
    require(norm(page.extract_text())==norm(''.join(svg)),'PDF text mismatch')
    png=out.with_suffix('.png')
    with Image.open(png) as im:
        require(list(im.size)==g['pixels'],'Incorrect pixels')
    if qr:
        require(decode(png)==[qr],'Final PNG QR failed or has extra codes')
    return dict(pdf_text=True,svg_text=True,trim=True,links=len(refs),qr='decoded and matched' if qr else 'off')

def check_action_band(g,layout,copy,qr,targets,art_box):
    """Catch a large action panel leaving a sliver of the same art at a trim edge."""
    if not layout.get('shapes'):return
    x,y,w,h=box_ok(art_box)
    left,top=max(0,x),max(0,y)
    right,bottom=min(g['w'],x+w),min(g['h'],y+h)
    width,height=right-left,bottom-top
    if min(width,height)<=0:return
    anchors=[]
    def mark(key,block):
        if block and 'box' in block:
            x,y,w,h=box_ok(block['box'])
            anchors.append((key,x+w/2,y+h/2))
    if qr:mark('qr',layout.get('qr'))
    for key in copy:
        if key in ('cta','action') or key in targets:
            mark(key,layout.get('blocks',{}).get(key))
    for i,shape in enumerate(layout['shapes']):
        if 'rect' not in shape:continue
        x,y,w,h=box_ok(shape['rect'])
        names=[k for k,u,v in anchors if x<=u<=x+w and y<=v<=y+h]
        if not names:continue
        # Test both orientations against visible art, excluding bleed and cropped pixels.
        dx=min(x+w,right)-max(x,left)
        dy=min(y+h,bottom)-max(y,top)
        for span,depth,before,after,length,edges in (
            (dx/width,dy/height,y-top,bottom-y-h,height,('top','bottom')),
            (dy/height,dx/width,x-left,right-x-w,width,('left','right'))):
            if span<.65 or not .035<=depth<=.35:continue
            gap=min(before,after)
            if .01<gap<=.12*length:
                edge=edges[0 if before<after else 1]
                raise ValueError(f'Interrupted artwork: shapes[{i}].rect behind {"/".join(names)} '
                                 f'leaves {gap:.1f} units of artwork at the {edge}. '
                                 'Move the action into open space at the existing image scale. '
                                 'Use qr.paper only for the code and check the silhouette.')

def background(page,base,src,fit,L,paper):
    """Use the same art transform for preflight and final output."""
    w,h,b=page.w,page.h,page.b
    page.rect([-b,-b,w+2*b,h+2*b],paper)
    if src:page.image(base/src,'art',L.get('image_box'),fit)

def patch_stats(page,square):
    """Read only the area hidden by the QR. Render the pre-code layers in memory."""
    x,y,side,_=square
    b,pt=page.b,page.pt
    crop=(x+b,page.h+b-y-side,page.w+b-x-side,y+b)
    doc=pdfium.PdfDocument(page.doc.getpdfdata())
    def delta(c,d):
        return max(abs(c[0]-d[0]),abs(c[1]-d[1]),abs(c[2]-d[2]))
    try:
        pg=doc[0]
        scale=min(160/side,2200/(max(page.w,page.h)+2*b))/pt
        bitmap=pg.render(scale=scale,crop=tuple(max(0,t)*pt for t in crop))
        with bitmap.to_pil() as im:
            if min(im.size)<8:raise ValueError('QR too small for preflight. Enlarge qr.box.')
            px=im.load()
            center=tuple(int(median(c)) for c in zip(*[px[i,j][:3] for j in range(im.height) for i in range(im.width)]))
            marks=edges=0
            for j in range(im.height):
                for i in range(im.width):
                    p=px[i,j]
                    marks+=delta(p,center)>80
                    edges+=bool((i>=2 and delta(p,px[i-2,j])>72) or (j>=2 and delta(p,px[i,j-2])>72))
            n=im.width*im.height
            return '#%02x%02x%02x'%center,round(100*marks/n,3),round(100*edges/n,3)
    finally:doc.close()

def artwork_placement(g,layout,placed,square):
    """Measure the visible placed image rectangle after clipping, independent of subject matter."""
    a,b,w,h=box_ok(placed)
    u,v,c,d=box_ok(layout.get('image_box') or [0,0,g['w'],g['h']])
    left,top=max(0,a,u),max(0,b,v)
    right,bottom=min(g['w'],a+w,u+c),min(g['h'],b+h,v+d)
    area=max(0,right-left)*max(0,bottom-top)
    x,y,s,_=square
    overlap=max(0,min(right,x+s)-max(left,x))*max(0,min(bottom,y+s)-max(top,y))
    return dict(visible_image_pct=round(100*area/(g['w']*g['h']),1),qr_outside_image=overlap==0)

def qr_preflight(g,L,base,src,fit,paper,notes):
    cfg=L['qr']
    square=qr_box(cfg)
    x,y,s,_=square
    require(min(x,y,g['w']-x-s,g['h']-y-s)>=g['safe']-.005,'qr outside trim or safe area')
    for i,box in enumerate(L.get('protected_boxes',[])):
        a,b,w,h=box_ok(box)
        if min(x+s,a+w)>max(x,a) and min(y+s,b+h)>max(y,b):
            raise ValueError(f'QR overlaps protected_boxes[{i}] including its quiet zone. Move the group.')
    if (src and not (base/src).is_file()) or (not src and not L.get('shapes') and not L.get('type_only')):
        notes.append('QR artwork check pending. Rerun with the actual file before delivery.')
        return dict(status='pending',box=square)
    placement=None
    if not src and not L.get('shapes'):
        color,marks,edges=paper,0,0
    else:
        proof=Page(None,g,'QR preflight')
        background(proof,base,src,fit,L,paper)
        if src:placement=artwork_placement(g,L,proof.images[0]['box'],square)
        # Do not let a second QR-sized backing rectangle hide the original overlap.
        for shape in L.get('shapes',[]):
            if 'rect' in shape:
                a,b,w,h=box_ok(shape['rect'])
                if a<=x and b<=y and a+w>=x+s and b+h>=y+s and max(w,h)<=1.6*s:continue
            proof.shapes([shape])
        color,marks,edges=patch_stats(proof,square)
    if marks>=.5 and edges>=1:
        raise ValueError(f'QR covers detailed artwork at {square} including the quiet zone '
                         f'({marks}% strong color variation, {edges}% edges). '
                         'Move the group to a clear field in the composition. Compare at the original art scale.')
    if marks>=.3 or edges>=.5:
        notes.append('Inspect the QR footprint on the original for fine lines, texture or a color boundary.')
    def suitable(tint):
        return lum(tint)>=.45 and (lum(tint)+.05)/(lum(cfg.get('ink','#101115'))+.05)>=4.5
    backing=cfg.get('paper') or next((tint for tint in (color,paper) if suitable(tint)),'#ffffff')
    require((lum(backing)+.05)/(lum(cfg.get('ink','#101115'))+.05)>=4.5,
            'QR needs dark ink and a lighter solid backing (project contrast target 4.5)')
    if backing.lower()=='#ffffff' and lum(color)<.88:
        notes.append(f'White QR on {color}. Try a light tint already present in the composition.')
    return dict(status='checked',box=square,background=color,paper=backing,
                detail_pct=marks,edge_pct=edges,placement=placement)

def check_action_gap(rows,meta,targets,notes):
    x,y,s,_=meta['box']
    labels=[r for r in rows if r['key'] in ('cta','action')]
    if not labels:labels=[r for r in rows if r['key'] in targets]
    if not labels:return
    def gap(row):
        a,b,c,d=row['bounds']
        return math.hypot(max(x-c,a-x-s,0),max(y-d,b-y-s,0))
    distance=min(map(gap,labels))
    meta['text_gap']=round(distance,2)
    if distance>s*.6:
        notes.append(f'Action text is {distance/s:.1f} QR widths away. Group by the actual lettering, or review the alignment.')


def one(data,base,style,fmt,out,plan=False):
    require(data.get('version',3)==3,'Use a V3 brief or the V2 runner')
    cp={k:v for k,v in data['copy_blocks'].items() if v is not None and v!=''}
    require(cp and all(isinstance(v,str) and v.strip() for v in cp.values()),'Supply nonempty text strings')
    url,qr,targets=link_config(data,cp)
    conf=data['styles'][style];g=geometry(fmt,data)
    if conf.get('headline_case')=='upper' and 'headline' in cp:
        cp['headline']=cp['headline'].upper()
    logo=data.get('logo')
    default=draft(g,style,cp,qr,logo)
    layouts=conf.get('layouts',{})
    layout=layouts.get(fmt,layouts.get('*',{}))
    if (not layout and not logo and not qr and not url and set(cp)<= {'headline','subheadline'}
        and cp.get('headline') and fmt in ('social','portrait','print','square')
        and not any(CJK.search(v) for v in cp.values()) and not data.get('formats',{}).get(fmt)):
        from edition import make
        layout=make(style,cp['headline'],cp.get('subheadline'),fmt)

    auto='blocks' not in layout
    L={**default,**layout} if auto else layout
    src=L.get('file',conf.get('artwork',{}).get(fmt,conf.get('file')))
    fit=L.get('fit','contain' if auto and g['w']>g['h'] else None)
    if src and fit!='contain':
        check_action_band(g,L,cp,qr,targets,L.get('image_box') or [0,0,g['w'],g['h']])
    _,track,ink,paper=STYLES[style]
    paper=L.get('paper',conf.get('paper',paper))
    notes=[]
    review=None
    if qr:
        require('qr' in L,'Set qr.box on each manual layout')
        review=qr_preflight(g,L,base,src,fit,paper,notes)
    if plan:
        if src and fit=='contain' and L.get('shapes'):
            notes.append('Check action bands at render time using the contained image bounds.')
        report=dict(geometry=g,layout=L,qr_preflight=review,warnings=notes)
        if 'plate' in conf and fmt=='social':
            from plates import plate
            if 'auto_type' in L and L['auto_type'].get('policy')=='3.6':
                from autotype import stamp
                if L['auto_type']['planned']==stamp(L['blocks']):
                    report['plate']=plate(style,conf['plate']['subject'],L)
                else:notes.append('Custom type blocks. Plan fresh clear space before generating the plate.')
        return report
    page=Page(out,g,cp.get('headline',style))
    page.warnings.extend(notes)
    background(page,base,src,fit,L,paper)
    if src and fit=='contain':
        check_action_band(g,L,cp,qr,targets,page.images[0]['box'])
    require(src or L.get('shapes') or L.get('type_only'),'Supply art or shapes, or select type_only for a typographic design')
    page.shapes(L.get('shapes',[]))
    if logo:
        require('logo' in L,'Place the supplied logo with a logo box')
        page.image(base/logo,'logo',L['logo']['box'],'contain')
    decision=None
    policy=L.get('auto_type',{})
    if policy.get('policy') in ('3.5','3.6'):
        from autotype import select,stamp,eligible
        # A supplied block, custom face, link or layered artwork takes precedence.
        active=(fmt=='social' and src and not (logo or qr or url or L.get('shapes') or data.get('fonts'))
                and set(cp)<={'headline','subheadline'} and eligible(cp.get('headline',''),cp.get('subheadline'))
                and not data.get('formats',{}).get(fmt) and policy['planned']==stamp(L['blocks']))
        if active:
            L,decision=select(style,cp,L,base/src,page.images[0]['box'],L.get('image_box') or [0,0,g['w'],g['h']],paper)
        else:decision=dict(policy=policy['policy'],skipped='explicit layout, custom settings or no plate')
    blocks=L['blocks']
    unknown=set(cp)-set(blocks)
    require(not unknown,'Missing layout for '+str(sorted(unknown)))
    for key,block in blocks.items():
        if key not in cp:continue
        t=cp[key];block=dict(block)
        ishead=key=='headline'
        if 'lines' not in block:
            if ishead:
                block['lines']=conf.get('wrap',{}).get(fmt,conf.get('lines'))
            elif key in conf.get('breaks',{}):block['lines']=conf['breaks'][key]
        font_name=block.get('font',default_font(style,key,t))
        custom=data.get('fonts',{}).get(font_name)
        if not custom and 'font' not in block and key in ('headline','subheadline') and not CJK.search(t):
            path,weight=bundled(style,key)
            font=lookup(font_name,str(path),weight)
            embed(page,path,font)
        else:
            font=lookup(font_name,str(base/custom['file']) if custom else None,custom.get('weight') if custom else None)
        box=box_ok(block['box'])
        cap={'headline':198,'subheadline':49,'body_copy':30,'cta':36}.get(key,26)
        tracking=(.01 if CJK.search(t) else track) if ishead else 0
        rows=compose(t,box,block,font,tracking,cap)
        page.put(key,rows,font[0],block.get('color',L.get('ink',conf.get('ink',ink))),url if key in targets else None)
    proof(page,L)
    scans=[]
    if src and not L.get('shapes'):
        from surface import inspect_rows,needs_review
        scans=inspect_rows(base/src,page.images[0]['box'],L.get('image_box') or [0,0,g['w'],g['h']],page.rows,paper)
        for sample in scans:
            flag=needs_review(sample)
            sample['review']=flag
            if flag:page.warnings.append('Review text against art: '+repr(sample['text'])+
                ' (low contrast '+str(sample['low_pct'])+'%, luminance spread '+str(sample['spread'])+
                '). Check edges under letters at full size, then move or reflow if needed.')
    marks=grain(page,L.get('ink_grain',1.0)) if style=='risograph' else 0
    meta=None
    if qr:
        meta=page.qr(url,{**L['qr'],'paper':review['paper']})
        check_action_gap(page.rows,meta,targets,page.warnings)
    page.save()
    render_png(out.with_suffix('.pdf'),out.with_suffix('.png'),g)
    result=audit(out,g,page.rows,cp,page.links,url if qr else None)
    return dict(style=style,format=fmt,geometry=g,auto_layout=auto or bool(decision and "choice" in decision),auto_type=decision,images=page.images,edition="3.6",ink_flecks=marks,background_review=scans,
                qr=meta,qr_preflight=review,checks=result,warnings=page.warnings,rows=page.rows,
                review='Check silhouette continuity across and beyond the action area, contrast, logo, margins and print legibility visually.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('brief',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--formats',help='Comma-separated formats')
    p.add_argument('--styles',help='Comma-separated styles')
    p.add_argument('--plan',action='store_true',help='Only write planned zones for art direction')
    args=p.parse_args()
    data=json.loads(args.brief.read_text(encoding='utf-8'))
    styles=args.styles.split(',') if args.styles else list(data['styles'])
    fmts=args.formats.split(',') if args.formats else data.get('render',['print'])
    require(isinstance(fmts,list) and fmts and styles and all(s in STYLES for s in styles),'Invalid formats or styles')
    require(len(set(fmts))==len(fmts) and len(set(styles))==len(styles),'Duplicate format or style')
    require(all(re.fullmatch('[a-z0-9][a-z0-9_-]*',f) for f in fmts),'Bad format name')
    require(not args.out.exists() or not any(args.out.iterdir()),'Use a new or empty output directory')
    args.out.mkdir(parents=True,exist_ok=True)
    reports=[];failed=[];pages=[]
    for fmt in fmts:
        if not args.plan:(args.out/fmt).mkdir()
        for style in styles:
            root=args.out/fmt/style
            try:
                info=one(data,args.brief.parent,style,fmt,root,args.plan)
                reports.append(dict(style=style,format=fmt,**{k:v for k,v in info.items() if k not in ('style','format')}))
                if not args.plan:pages.append(root.with_suffix('.pdf'))
                print(fmt,style,'planned' if args.plan else 'verified',*info.get('warnings',[]),flush=True)
                placement=(info.get('qr_preflight') or {}).get('placement')
                if placement and placement['qr_outside_image']:
                    print(f"  QR outside image. Placed artwork spans {placement['visible_image_pct']}% of trim. "
                          "Compare at full design scale. Does the margin still serve the poster without the code?",flush=True)
            except Exception as e:
                failed.append(dict(style=style,format=fmt,error=str(e)))
                print(fmt,style,'FAIL',repr(e),file=sys.stderr)
    if len(pages)>1 and not failed:
        writer=PdfWriter()
        for path in pages:writer.append(path)
        writer.write(args.out/'collection.pdf')
        combined=PdfReader(args.out/'collection.pdf')
        require(len(combined.pages)==len(pages),'Missing page')
        urls=lambda page:[x.get_object()['/A']['/URI'] for x in page.get('/Annots',[])]
        for i,path in enumerate(pages):
            require(urls(combined.pages[i])==urls(PdfReader(path).pages[0]),'Collection lost links')
    (args.out/('plan.json' if args.plan else 'layout.json')).write_text(
        json.dumps(dict(version=3,edition='3.6',results=reports,failures=failed),indent=2,ensure_ascii=False),encoding='utf-8')
    if failed:sys.exit(1)

if __name__=='__main__':main()

