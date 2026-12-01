"""Shared PPTX helpers for the pptx-motion skill (lxml keeps namespace prefixes intact)."""
import re, zipfile, posixpath
from lxml import etree
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a':'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'mc':'http://schemas.openxmlformats.org/markup-compatibility/2006',
    'rel':'http://schemas.openxmlformats.org/package/2006/relationships'}
P='{%s}'%NS['p']; A='{%s}'%NS['a']
SHAPE_TAGS=('sp','grpSp','graphicFrame','pic','cxnSp')
W,H=1600,900   # all pixel boxes are expressed on a 1600x900 canvas
META_NAME=re.compile(r'page[-_ ]?num|slide ?number|footnote|footer|source|logo|date',re.I)
META_PH={'sldNum','ftr','dt'}
TITLE_PH={'title','ctrTitle'}

def slide_paths(z):
    """Slide part names in presentation order."""
    pres=etree.fromstring(z.read('ppt/presentation.xml'))
    rels=etree.fromstring(z.read('ppt/_rels/presentation.xml.rels'))
    tgt={r.get('Id'):r.get('Target') for r in rels}
    out=[]
    for s in pres.find('p:sldIdLst',NS):
        t=tgt[s.get('{%s}id'%NS['r'])]
        out.append(posixpath.normpath(posixpath.join('ppt',t)) if not t.startswith('/') else t.lstrip('/'))
    return out
def slide_size(z):
    s=etree.fromstring(z.read('ppt/presentation.xml')).find('p:sldSz',NS)
    return int(s.get('cx')),int(s.get('cy'))
def notes_path(z,slide_part):
    relp=posixpath.join(posixpath.dirname(slide_part),'_rels',posixpath.basename(slide_part)+'.rels')
    if relp not in z.namelist(): return None
    for r in etree.fromstring(z.read(relp)):
        if r.get('Type','').endswith('/notesSlide'):
            return posixpath.normpath(posixpath.join(posixpath.dirname(slide_part),r.get('Target')))
    return None
def sp_tree(root): return root.find('p:cSld/p:spTree',NS)
def top_shapes(root): return [e for e in sp_tree(root) if etree.QName(e).localname in SHAPE_TAGS]
def shape_id(e):
    c=e.find('.//p:cNvPr',NS); return c.get('id') if c is not None else None
def shape_name(e):
    c=e.find('.//p:cNvPr',NS); return c.get('name','') if c is not None else ''
def ph_type(e):
    ph=e.find('./*/p:nvPr/p:ph',NS)
    return None if ph is None else ph.get('type','body')
def xfrm(e):
    tag=etree.QName(e).localname
    x={'grpSp':'p:grpSpPr/a:xfrm','graphicFrame':'p:xfrm'}.get(tag,'p:spPr/a:xfrm')
    return e.find(x,NS)
def emu_box(e):
    x=xfrm(e)
    if x is None or x.find('a:off',NS) is None: return None
    o=x.find('a:off',NS); s=x.find('a:ext',NS)
    return [int(o.get('x')),int(o.get('y')),int(s.get('cx')),int(s.get('cy'))]
def to_px(b,sw,sh): return [round(b[0]/sw*W,1),round(b[1]/sh*H,1),round(b[2]/sw*W,1),round(b[3]/sh*H,1)]
def text_of(e): return ' '.join((t.text or '') for t in e.iter(A+'t')).strip()
def read_units(s):
    """Reading load: Latin words + 0.6 x CJK characters (≈ 4 units per second of silent reading)."""
    latin=len(re.findall(r"[A-Za-z0-9][A-Za-z0-9%.,/’'\-–]*",s))
    cjk=len(re.findall(r'[㐀-鿿豈-﫿]',s))
    return round(latin+0.6*cjk,1)
def is_meta(e):
    return ph_type(e) in META_PH or bool(META_NAME.search(shape_name(e))) or text_of(e).lower().startswith(('source:','来源','资料来源'))
def slide_bg(root):
    c=root.find('p:cSld/p:bg/p:bgPr/a:solidFill/a:srgbClr',NS)
    return c.get('val').upper() if c is not None else None
def table_rows(e):
    rows=[]
    for tr in e.iter(A+'tr'):
        rows.append({'h':int(tr.get('h','0')),'cells':[' '.join((t.text or '') for t in tc.iter(A+'t')).strip() for tc in tr.findall('a:tc',NS)]})
    return rows

def fix_duplicate_ids(root):
    """Shape ids must be unique per slide (animations target them). Some generators repeat ids
    (e.g. a table frame reusing another shape's id); renumber later duplicates deterministically."""
    seen=set(); dups=[]; allc=list(root.iter(P+'cNvPr'))
    nxt=max([int(c.get('id','0')) for c in allc]+[1])+1
    for c in allc:
        i=c.get('id')
        if i in seen:
            c.set('id',str(nxt)); dups.append((c.get('name',''),i,str(nxt))); nxt+=1
        seen.add(c.get('id'))
    return dups
