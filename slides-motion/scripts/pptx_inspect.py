"""Inventory a PPTX for motion planning.
usage: python pptx_inspect.py deck.pptx OUTDIR [--pages PAGES_DIR]
writes OUTDIR/inventory.json, OUTDIR/inventory.md and (with --pages) OUTDIR/annotated/page-NNN.png
Boxes are on a 1600x900 canvas; ids are the top-level shape ids the plan must reference."""
import sys, os, json, zipfile, argparse
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pptx_common import *
ap=argparse.ArgumentParser(); ap.add_argument('pptx'); ap.add_argument('out'); ap.add_argument('--pages')
a=ap.parse_args(); os.makedirs(a.out,exist_ok=True)
z=zipfile.ZipFile(a.pptx); sw,sh=slide_size(z); slides=[]
for n,part in enumerate(slide_paths(z),1):
    root=etree.fromstring(z.read(part))
    dups=fix_duplicate_ids(root)      # same deterministic renumbering as compile_motion.py
    shapes=[]
    for e in top_shapes(root):
        b=emu_box(e); t=text_of(e); kind=etree.QName(e).localname
        d={'id':shape_id(e),'name':shape_name(e),'kind':kind,'ph':ph_type(e),'box':to_px(b,sw,sh) if b else None,
           'units':read_units(t),'meta':is_meta(e),'text':t}
        if kind=='grpSp': d['children']=[shape_name(c) for c in e if etree.QName(c).localname in SHAPE_TAGS]
        if kind=='graphicFrame' and e.find('.//a:tbl',NS) is not None: d['table_rows']=[' | '.join(r['cells']) for r in table_rows(e)]
        shapes.append(d)
    notes=[]
    np_=notes_path(z,part)
    if np_:
        nr=etree.fromstring(z.read(np_))
        for sp in nr.iter(P+'sp'):
            if ph_type(sp)=='body':   # keep paragraph boundaries: each paragraph is a candidate script segment
                notes=[t for t in (''.join((r.text or '') for r in p_.iter(A+'t')).strip() for p_ in sp.iter(A+'p')) if t]
    slides.append({'slide':n,'part':part,'renumbered':dups,'bg':slide_bg(root),'has_animation':root.find('p:timing',NS) is not None,
                   'has_transition':root.find('.//p:transition',NS) is not None,'notes':notes,'shapes':shapes})
json.dump({'slide_size_emu':[sw,sh],'canvas':[W,H],'slides':slides},open(f'{a.out}/inventory.json','w'),ensure_ascii=False,indent=1)
with open(f'{a.out}/inventory.md','w') as f:
    for s in slides:
        f.write(f"## Slide {s['slide']}  bg={s['bg']}  animation={'yes' if s['has_animation'] else 'no'}  notes={'yes' if s['notes'] else 'no'}\n")
        if s['renumbered']: f.write('renumbered duplicate ids: '+', '.join(f"{nm} {o}->{nw}" for nm,o,nw in s['renumbered'])+'\n')
        f.write('| id | kind | name | box x,y,w,h | units | text |\n|---|---|---|---|---|---|\n')
        for d in s['shapes']:
            tag=(' meta' if d['meta'] else '')+(f" ph={d['ph']}" if d['ph'] else '')
            f.write(f"| {d['id']} | {d['kind']}{tag} | {d['name'][:28]} | {','.join(str(round(v)) for v in d['box']) if d['box'] else '-'} | {d['units']} | {d['text'][:110].replace('|','/')} |\n")
            for i,r in enumerate(d.get('table_rows',[])): f.write(f"|  | row {i} | | | | {r[:110].replace('|','/')} |\n")
        if s['notes']:
            f.write('\nnotes (one line per paragraph):\n')
            for i,t in enumerate(s['notes'],1): f.write(f'  {i}. {t}\n')
        f.write('\n')
if a.pages:
    from PIL import Image, ImageDraw, ImageFont
    os.makedirs(f'{a.out}/annotated',exist_ok=True)
    try: font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',15)
    except Exception: font=ImageFont.load_default()
    COL={'sp':(37,99,235),'grpSp':(22,163,74),'graphicFrame':(234,88,12),'pic':(147,51,234),'cxnSp':(100,116,139)}
    for s in slides:
        p=f"{a.pages}/page-{s['slide']:03d}.png"
        if not os.path.exists(p): continue
        im=Image.open(p).convert('RGB').resize((W,H)); dr=ImageDraw.Draw(im)
        used=[]
        for d in s['shapes']:
            if not d['box']: continue
            x,y,w,h=d['box']; c=COL.get(d['kind'],(0,0,0))
            dr.rectangle([x,y,x+w,y+h],outline=c,width=2)
            lab=d['id']; tw=dr.textlength(lab,font=font); lx=x; ly=y-18 if y>=18 else y
            while any(abs(lx-ux)<uw and abs(ly-uy)<18 for ux,uy,uw in used): lx+=tw+12   # keep labels of stacked shapes readable
            used.append((lx,ly,tw+10))
            dr.rectangle([lx,ly,lx+tw+8,ly+18],fill=c)
            dr.text((lx+4,ly+1),lab,fill=(255,255,255),font=font)
        im.save(f"{a.out}/annotated/page-{s['slide']:03d}.png")
print(f"{len(slides)} slides -> {a.out}/inventory.md" + (f", annotated pages in {a.out}/annotated" if a.pages else ''))
