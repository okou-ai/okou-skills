"""Compile a semantic motion plan into native PowerPoint transitions + animations.
usage: python pptx_compile.py in.pptx motion-plan.json out.pptx [--report report.json] [--summary summary.md]
The plan says WHAT appears per beat and WHY; this script owns HOW (presets, durations, grouping, XML).
Exit code 1 on plan errors (fix the plan, never hand-edit XML)."""
import sys, os, json, zipfile, argparse, copy, re
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pptx_common import *
DUR={'fade':400,'rise':500,'grow':600,'wipe':600,'pulse':250}
PRESET={'fade':(10,'entr',0),'rise':(42,'entr',0),'grow':(22,'entr',8),'wipe':(22,'entr',8),'pulse':(6,'emph',0)}
READ_WPS,ORIENT,MIN_HOLD,SPEAK_UPS=4.0,0.6,1.6,2.5     # reading units/s, orientation s, min hold s, narration units/s
TRANS={'fade':'<p:transition xmlns:p="%s" spd="fast"><p:fade/></p:transition>'%NS['p'],'none':None}

def E(xml): return etree.fromstring(xml)
class Ids:
    def __init__(s): s.n=2
    def __call__(s): s.n+=1; return s.n
def tgt(spid): return f'<p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl>'
def vis(ids,spid):
    return (f'<p:set><p:cBhvr><p:cTn id="{ids()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn>{tgt(spid)}'
            '<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>')
def effect(ids,spid,eff,node,grp,delay=0):
    pid,cls,sub=PRESET[eff]; d=DUR[eff]
    head=(f'<p:par><p:cTn id="{ids()}" presetID="{pid}" presetClass="{cls}" presetSubtype="{sub}" fill="hold" grpId="{grp}" nodeType="{node}">'
          f'<p:stCondLst><p:cond delay="{delay}"/></p:stCondLst><p:childTnLst>')
    if eff=='fade':
        body=vis(ids,spid)+f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{ids()}" dur="{d}"/>{tgt(spid)}</p:cBhvr></p:animEffect>'
    elif eff=='rise':   # Float In with a calm 1.5% offset and ease-out
        body=(vis(ids,spid)+f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{ids()}" dur="{d}"/>{tgt(spid)}</p:cBhvr></p:animEffect>'
              f'<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{ids()}" dur="{d}" fill="hold"/>{tgt(spid)}<p:attrNameLst><p:attrName>ppt_x</p:attrName></p:attrNameLst></p:cBhvr>'
              '<p:tavLst><p:tav tm="0"><p:val><p:strVal val="#ppt_x"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_x"/></p:val></p:tav></p:tavLst></p:anim>'
              f'<p:anim calcmode="lin" valueType="num"><p:cBhvr><p:cTn id="{ids()}" dur="{d}" decel="100000" fill="hold"/>{tgt(spid)}<p:attrNameLst><p:attrName>ppt_y</p:attrName></p:attrNameLst></p:cBhvr>'
              '<p:tavLst><p:tav tm="0"><p:val><p:strVal val="#ppt_y+.015"/></p:val></p:tav><p:tav tm="100000"><p:val><p:strVal val="#ppt_y"/></p:val></p:tav></p:tavLst></p:anim>')
    elif eff in ('wipe','grow'):   # grow = a data bar extending from its baseline (left)
        body=vis(ids,spid)+f'<p:animEffect transition="in" filter="wipe(left)"><p:cBhvr><p:cTn id="{ids()}" dur="{d}"/>{tgt(spid)}</p:cBhvr></p:animEffect>'
    elif eff=='pulse':  # Grow/Shrink 104%; autoRev on the leaf (LibreOffice ignores it on the container)
        body=f'<p:animScale><p:cBhvr><p:cTn id="{ids()}" dur="{d}" autoRev="1" fill="hold"/>{tgt(spid)}</p:cBhvr><p:by x="104000" y="104000"/></p:animScale>'
    return head+body+'</p:childTnLst></p:cTn></p:par>'
def item_end(it): return it.get('delay',0)+DUR[it['eff']]*(2 if it['eff']=='pulse' else 1)

def build_timing(beats,kinds):
    """beats: [[{spid,eff,start:'click'|'with'|'after',delay}]]"""
    ids=Ids(); grp={}; bld=[]; pars=[]
    for items in beats:
        groups=[[]]
        for it in items:
            if it['start']=='after' and groups[-1]: groups.append([])
            groups[-1].append(it)
        cid=ids(); inner=[]; t0=0
        for gi,g in enumerate(groups):
            gid=ids(); effs=[]
            for k,it in enumerate(g):
                node='clickEffect' if gi==0 and k==0 else ('afterEffect' if k==0 else 'withEffect')
                gnum=grp.get(it['spid'],0); grp[it['spid']]=gnum+1
                kind=kinds.get(it['spid'])
                if kind=='sp': bld.append(f'<p:bldP spid="{it["spid"]}" grpId="{gnum}" animBg="1"/>')
                elif kind=='graphicFrame': bld.append(f'<p:bldGraphic spid="{it["spid"]}" grpId="{gnum}"><p:bldAsOne/></p:bldGraphic>')
                effs.append(effect(ids,it['spid'],it['eff'],node,gnum,it.get('delay',0)))
            inner.append(f'<p:par><p:cTn id="{gid}" fill="hold"><p:stCondLst><p:cond delay="{t0}"/></p:stCondLst><p:childTnLst>{"".join(effs)}</p:childTnLst></p:cTn></p:par>')
            t0+=max(item_end(it) for it in g)
        pars.append(f'<p:par><p:cTn id="{cid}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst>{"".join(inner)}</p:childTnLst></p:cTn></p:par>')
    if not pars: return None
    return E(f'<p:timing xmlns:p="{NS["p"]}"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
             '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>'+''.join(pars)+
             '</p:childTnLst></p:cTn><p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
             '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq>'
             '</p:childTnLst></p:cTn></p:par></p:tnLst>'+(f'<p:bldLst>{"".join(bld)}</p:bldLst>' if bld else '')+'</p:timing>')

def group_unit(root,members,new_id,sw,sh):
    """Wrap top-level shapes into one native group so they animate as one object (keeps child coordinates)."""
    tree=sp_tree(root); kids=list(tree)
    idx=sorted(kids.index(m) for m in members)
    boxes=[emu_box(m) for m in members]
    x0=min(b[0] for b in boxes); y0=min(b[1] for b in boxes); x1=max(b[0]+b[2] for b in boxes); y1=max(b[1]+b[3] for b in boxes)
    g=E(f'<p:grpSp xmlns:p="{NS["p"]}" xmlns:a="{NS["a"]}"><p:nvGrpSpPr><p:cNvPr id="{new_id}" name="motion-unit-{new_id}"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        f'<p:grpSpPr><a:xfrm><a:off x="{x0}" y="{y0}"/><a:ext cx="{x1-x0}" cy="{y1-y0}"/><a:chOff x="{x0}" y="{y0}"/><a:chExt cx="{x1-x0}" cy="{y1-y0}"/></a:xfrm></p:grpSpPr></p:grpSp>')
    tree.insert(idx[0],g)
    for i in idx: g.append(kids[i])       # original z-order kept inside the group
    contiguous=idx==list(range(idx[0],idx[0]+len(idx)))
    return g,contiguous,[x0,y0,x1-x0,y1-y0]

def add_highlight(root,spec,new_id,sw,sh,bg):
    """Highlight band: table rows (behind the table when cell fill == slide background) or a px box (behind everything)."""
    tree=sp_tree(root); color=spec.get('color','FFD34D').lstrip('#').upper(); alpha=int(spec.get('alpha',30))*1000
    if 'table' in spec:
        gf=[e for e in top_shapes(root) if shape_id(e)==str(spec['table'])][0]
        b=emu_box(gf); y=b[1]; top=bot=None; behind=True
        for tr in gf.iter(A+'tr'):
            h=int(tr.get('h','0')); txt=' '.join((t.text or '') for t in tr.iter(A+'t'))
            if any(r in txt for r in spec['rows']):
                top=y if top is None else top; bot=y+h
                for tcPr in tr.iter(A+'tcPr'):
                    f=tcPr.find('a:solidFill',NS)
                    if f is None: continue
                    c=f.find('a:srgbClr',NS)
                    if c is not None and bg and c.get('val','').upper()==bg and c.find('*') is None:
                        f.addprevious(E(f'<a:noFill xmlns:a="{NS["a"]}"/>')); tcPr.remove(f)
                    else: behind=False
            y+=h
        if top is None: raise SystemExit(f"highlight: no table row contains {spec['rows']}")
        box=[b[0],top,b[2],bot-top]
        if not behind: alpha=int(spec.get('alpha',35))*1000
    else:
        x,y,w,h=spec['box']; box=[round(x/W*sw),round(y/H*sh),round(w/W*sw),round(h/H*sh)]
    sp=E(f'<p:sp xmlns:p="{NS["p"]}" xmlns:a="{NS["a"]}"><p:nvSpPr><p:cNvPr id="{new_id}" name="motion-highlight"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>'
         f'<a:xfrm><a:off x="{box[0]}" y="{box[1]}"/><a:ext cx="{box[2]}" cy="{box[3]}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
         f'<a:solidFill><a:srgbClr val="{color}"><a:alpha val="{alpha}"/></a:srgbClr></a:solidFill><a:ln><a:noFill/></a:ln></p:spPr></p:sp>')
    if 'table' in spec:
        (gf.addprevious if behind else gf.addnext)(sp)
    else:
        first=top_shapes(root); (first[0].addprevious(sp) if first else tree.append(sp))
    return to_px(box,sw,sh)

def write_notes(z,files,slide_part,lines):
    np_=notes_path(z,slide_part)
    if not np_: return False
    root=etree.fromstring(files.get(np_) or z.read(np_))
    for sp in root.iter(P+'sp'):
        if ph_type(sp)=='body':
            tb=sp.find('p:txBody',NS)
            for p_ in tb.findall('a:p',NS): tb.remove(p_)
            for ln in lines:
                p_=E(f'<a:p xmlns:a="{NS["a"]}"><a:r><a:rPr lang="en-US" dirty="0"/><a:t></a:t></a:r></a:p>'); p_.find('.//a:t',NS).text=ln; tb.append(p_)
            files[np_]=etree.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True); return True
    return False

def hold_for(units,say,extra):
    if say: return round(max(MIN_HOLD,0.4+read_units(say)/SPEAK_UPS)+extra,1)
    return round(max(MIN_HOLD,ORIENT+units/READ_WPS)+extra,1)

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('plan'); ap.add_argument('dst')
    ap.add_argument('--report'); ap.add_argument('--summary'); a=ap.parse_args()
    plan=json.load(open(a.plan)); z=zipfile.ZipFile(a.src); sw,sh=slide_size(z); parts=slide_paths(z)
    errors=[]; warns=[]; files={}; report={'slides':[],'overlays':[],'warnings':warns}
    deck_tr=plan.get('transition','fade'); planned={s['slide']:s for s in plan['slides']}
    highlights=sum(1 for s in plan['slides'] for b in s.get('beats',[]) if b.get('highlight'))
    if highlights>2: warns.append(f'{highlights} highlights in the deck; keep it to 1-2')
    summary=['| Slide | Beats | Arrangement |','|---|---|---|']
    for n,part in enumerate(parts,1):
        root=etree.fromstring(z.read(part)); s=planned.get(n,{'slide':n,'beats':[]})
        for nm,o,nw in fix_duplicate_ids(root): warns.append(f'slide {n}: duplicate shape id fixed ({nm} {o}->{nw})')
        for ac in root.findall('mc:AlternateContent',NS):          # existing motion is replaced, never merged
            if ac.find('.//p:transition',NS) is not None or ac.find('.//p:timing',NS) is not None: root.remove(ac)
        for tag in ('p:transition','p:timing'):
            for el in root.findall(tag,NS): root.remove(el)
        shapes={shape_id(e):e for e in top_shapes(root)}; bg=slide_bg(root)
        next_id=max(int(i) for i in re.findall(r'<p:cNvPr[^>]* id="(\d+)"',etree.tostring(root).decode()))+1
        unit_of={}; beats_items=[]; sched=[]; seen=set()
        for k,b in enumerate(s.get('beats',[]),1):
            if b.get('motion','fade') not in ('fade','rise','grow'): errors.append(f'slide {n} beat {k}: motion must be fade, rise or grow'); continue
            items=[]; units_read=0
            for unit in b.get('show',[]):
                umotion=b.get('motion','fade')
                if isinstance(unit,dict):   # {"ids": [...], "motion": "fade"} overrides the beat's motion for this unit
                    umotion=unit.get('motion',umotion); unit=unit.get('ids',[])
                    if umotion not in ('fade','rise','grow'): errors.append(f'slide {n} beat {k}: motion must be fade, rise or grow'); continue
                unit=[str(u) for u in (unit if isinstance(unit,list) else [unit])]
                bad=[u for u in unit if u not in shapes]
                if bad: errors.append(f'slide {n} beat {k}: no top-level shape {bad}; use ids from inventory.md'); continue
                dup=[u for u in unit if u in seen]
                if dup: errors.append(f'slide {n} beat {k}: shape {dup} already appears in an earlier beat'); continue
                seen.update(unit)
                for u in unit:
                    e=shapes[u]
                    if ph_type(e) in TITLE_PH or is_meta(e): warns.append(f'slide {n}: {u} ({shape_name(e)}) is a title, page number or source; it should not take a beat')
                units_read+=sum(read_units(text_of(shapes[u])) for u in unit)
                if len(unit)>1:
                    if any(ph_type(shapes[u]) for u in unit):
                        warns.append(f'slide {n} beat {k}: unit {unit} contains a placeholder and cannot be grouped; its shapes appear together instead')
                        for u in unit: items.append({'spid':u,'eff':umotion,'start':'with'}); unit_of[u]=u
                        continue
                    # Group only runs of adjacent shapes, so no shape outside the unit is moved
                    # (moving shapes would change stacking and reading order). The runs appear together.
                    kids=list(sp_tree(root)); pos={u:kids.index(shapes[u]) for u in unit}; runs=[]
                    for u in sorted(unit,key=pos.get):
                        if runs and pos[u]==pos[runs[-1][-1]]+1: runs[-1].append(u)
                        else: runs.append([u])
                    if len(runs)>1: warns.append(f'slide {n} beat {k}: unit {unit} is not adjacent in the shape order; its {len(runs)} adjacent parts are grouped separately and appear together, so nothing is reordered')
                    for run in runs:
                        if len(run)>1:
                            group_unit(root,[shapes[u] for u in run],next_id,sw,sh)
                            for u in run: unit_of[u]=str(next_id)
                            items.append({'spid':str(next_id),'eff':umotion,'start':'with'}); next_id+=1
                        else:
                            unit_of[run[0]]=run[0]; items.append({'spid':run[0],'eff':umotion,'start':'with'})
                else:
                    unit_of[unit[0]]=unit[0]; items.append({'spid':unit[0],'eff':umotion,'start':'with'})
            extra=0
            if b.get('highlight'):
                box=add_highlight(root,b['highlight'],next_id,sw,sh,bg); report['overlays'].append({'slide':n,'box':box})
                items.append({'spid':str(next_id),'eff':'wipe','start':'with','delay':300}); next_id+=1; extra=0.6
            if b.get('pulse'):
                pid=unit_of.get(str(b['pulse']),str(b['pulse']))
                if pid not in unit_of.values() and pid not in shapes: errors.append(f'slide {n} beat {k}: pulse target {b["pulse"]} not found')
                else: items.append({'spid':pid,'eff':'pulse','start':'after','delay':150}); extra=0.6
            if not items:   # narration only: the segment talks about what is already on screen, so no click
                sched.append({'label':b.get('label',''),'hold':hold_for(0,b.get('say'),0),'targets':[],'narration_only':True}); continue
            items[0]['start']='click'
            beats_items.append(items)
            sched.append({'label':b.get('label',''),'hold':hold_for(units_read,b.get('say'),extra),'targets':[i['spid'] for i in items]})
        kinds={shape_id(e):etree.QName(e).localname for e in top_shapes(root)}
        tr=s.get('transition',deck_tr); anchor=root.find('p:clrMapOvr',NS)
        if anchor is None: anchor=root.find('p:cSld',NS)
        timing=build_timing(beats_items,kinds) if beats_items else None
        if timing is not None: anchor.addnext(timing)
        if TRANS.get(tr): anchor.addnext(E(TRANS[tr]))
        files[part]=etree.tostring(root,xml_declaration=True,encoding='UTF-8',standalone=True)
        entry_units=sum(read_units(text_of(e)) for i,e in shapes.items() if i not in seen and not is_meta(e))
        report['slides'].append({'slide':n,'transition':tr,'entry_hold':hold_for(entry_units,s.get('entry_say'),0),'beats':sched})
        if plan.get('write_notes') and (s.get('entry_say') or any(b.get('say') for b in s.get('beats',[]))):
            lines=[s['entry_say']] if s.get('entry_say') else []; click=0
            for b in s.get('beats',[]):
                if not b.get('say') and not (b.get('show') or b.get('highlight') or b.get('pulse')): continue
                if b.get('show') or b.get('highlight') or b.get('pulse'):
                    click+=1
                    if b.get('say'): lines.append(f"[click {click}] {b['say']}")
                elif b.get('say'): lines.append(b['say'])
            if not write_notes(z,files,part,lines): warns.append(f'slide {n} has no notes page; script not written')
        visual=lambda b: b.get('show') or b.get('highlight') or b.get('pulse')
        labels='; '.join(b.get('label','')+('' if visual(b) else ' [narration only]') for b in s.get('beats',[])) or 'all at once'
        summary.append(f"| {n} {s.get('claim','')} | {sum(1 for b in s.get('beats',[]) if visual(b))} | {labels} |")
    if errors:
        print('Plan errors; fix motion-plan.json and run again:'); [print(' -',e) for e in errors]; sys.exit(1)
    with zipfile.ZipFile(a.dst,'w',zipfile.ZIP_DEFLATED) as out:
        for info in z.infolist(): out.writestr(info,files.get(info.filename) or z.read(info.filename))
    tot=sum(s['entry_hold']+0.5+sum(b['hold'] for b in s['beats']) for s in report['slides'])
    report['total_seconds']=round(tot,1); report['clicks']=sum(1 for s in report['slides'] for b in s['beats'] if not b.get('narration_only'))
    if a.report: json.dump(report,open(a.report,'w'),ensure_ascii=False,indent=1)
    if a.summary: open(a.summary,'w').write('\n'.join(summary)+'\n')
    print(f"OK {a.dst}: {report['clicks']} clicks")
    for w in warns: print(' note:',w)
if __name__=='__main__': main()
