#!/usr/bin/env python3
"""Create a NEW private spreadsheet from the clean template. Never edit an existing workbook."""
import copy
from datetime import date, datetime
import json
import math
import os
from pathlib import Path
import re
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo
from people_export import normalize_dataset, dataset_hash, spec, person_row, today_local, atomic_json

BASE='https://sheets.googleapis.com/v4/spreadsheets'
SID={'Overview':101,'People':102,'Unverified leads':103,'Interactions':104,'Instructions':105,'Options':106}
C={'navy':'#17324D','teal':'#087F8C','ink':'#243B53','muted':'#627D98','input':'#2459A6','auto':'#EDF7F3','pale':'#F3F7FA','red':'#B42318','redbg':'#FEECE9','amber':'#995B00','amberbg':'#FFF3D6'}


def rgb(h):return {k:int(h[i:i+2],16)/255 for k,i in [('red',1),('green',3),('blue',5)]}

def rg(sheet,r0=None,r1=None,c0=None,c1=None):
    d={'sheetId':SID[sheet]}
    for k,v in [('startRowIndex',r0),('endRowIndex',r1),('startColumnIndex',c0),('endColumnIndex',c1)]:
        if v is not None:d[k]=v
    return d


def val(x):
    if x is None or x=='':return {}
    return {'userEnteredValue':{'numberValue':x} if isinstance(x,(int,float)) and not isinstance(x,bool) else {'stringValue':str(x)}}


def f(x):return {'userEnteredValue':{'formulaValue':x}}

def serial(s):return (date.fromisoformat(s)-date(1899,12,30)).days if s else ''


def build_plan(data,capacity=None):
    data=normalize_dataset(data);cfg=spec();scenario=cfg['scenarios'][data['scenario']]
    groups={v:[p for p in data['people'] if p['verification']==v] for v in ['confirmed','unverified']}
    needed=max(len(groups['confirmed']),len(groups['unverified']),len(data['interactions']))
    capacity=capacity or max(cfg['default_capacity'],math.ceil((needed+20)/100)*100)
    if not isinstance(capacity,int) or not max(needed,10)<=capacity<=10000:raise ValueError('capacity must cover all records and be at most 10000')
    end=capacity+4;requests=[]
    props=[]
    for name,rows,cols in [('Overview',max(100,capacity+40),8),('People',end,22),('Unverified leads',end,22),('Interactions',end,10),('Instructions',65,8),('Options',max(30,capacity*2+4),6)]:
        gp={'rowCount':rows,'columnCount':cols,'hideGridlines':True}
        if name in ['People','Unverified leads','Interactions']:gp.update(frozenRowCount=4,frozenColumnCount=2)
        props.append({'properties':{'sheetId':SID[name],'title':name,'hidden':name=='Options','gridProperties':gp,
                                     'tabColorStyle':{'rgbColor':rgb(C['teal'] if name=='Overview' else C['navy'])}}})
    create={'properties':{'title':data['title'],'locale':cfg['locale'],'timeZone':data['time_zone'],'autoRecalc':'HOUR'},'sheets':props}
    def put(name,r,c,rows,raw=False):
        requests.append({'updateCells':{'start':{'sheetId':SID[name],'rowIndex':r,'columnIndex':c},
           'rows':[{'values':row if raw else [val(v) for v in row]} for row in rows],'fields':'userEnteredValue'}})
    def fmt(name,r0,r1,c0,c1,**v):
        requests.append({'repeatCell':{'range':rg(name,r0,r1,c0,c1),'cell':{'userEnteredFormat':v},
            'fields':','.join('userEnteredFormat.'+k for k in v)}})
    def merge(name,r0,r1,c0,c1):requests.append({'mergeCells':{'range':rg(name,r0,r1,c0,c1),'mergeType':'MERGE_ALL'}})
    def dim(name,kind,a,b,px):requests.append({'updateDimensionProperties':{'range':{'sheetId':SID[name],'dimension':kind,'startIndex':a,'endIndex':b},'properties':{'pixelSize':px},'fields':'pixelSize'}})
    def protect(name,description,r0=None,r1=None,c0=None,c1=None):requests.append({'addProtectedRange':{'protectedRange':{'range':rg(name,r0,r1,c0,c1),'description':description,'warningOnly':True}}})
    def dv(name,col,condition,message):requests.append({'setDataValidation':{'range':rg(name,4,end,col,col+1),'rule':{'condition':condition,'strict':True,'showCustomUi':True,'inputMessage':message}}})
    def cf(name,r0,r1,c0,c1,condition,bg,fg=None):
        format={'backgroundColor':rgb(bg)}
        if fg:format['textFormat']={'foregroundColor':rgb(fg),'bold':True}
        requests.append({'addConditionalFormatRule':{'index':0,'rule':{'ranges':[rg(name,r0,r1,c0,c1)],'booleanRule':{'condition':condition,'format':format}}}})
    def header(name,title,subtitle,cols):
        frozen=name in ['People','Unverified leads','Interactions']
        merge(name,0,2,0,2 if frozen else cols);put(name,0,0,[[title]])
        fmt(name,0,2,0,cols,backgroundColor=rgb(C['navy']),textFormat={'fontSize':23,'bold':True,'foregroundColor':rgb('#FFFFFF')})
        dim(name,'ROWS',0,2,30)
        if frozen:
            merge(name,0,2,2,cols);put(name,0,2,[[subtitle]])
            fmt(name,0,2,2,cols,textFormat={'fontSize':11,'foregroundColor':rgb('#DBEAFE')},wrapStrategy='WRAP')
            merge(name,2,3,0,2);merge(name,2,3,2,cols)
            put(name,2,0,[['Blue text: input | Green fill: calculated']]);put(name,2,2,[['Verification is not permission to contact. Do not contact takes priority. No messages, public sharing, or automatic syncing.']])
        else:
            merge(name,2,3,0,cols);put(name,2,0,[[subtitle]])
        fmt(name,2,3,0,cols,backgroundColor=rgb(C['pale']),textFormat={'fontSize':10,'foregroundColor':rgb(C['muted'])},wrapStrategy='WRAP')
        dim(name,'ROWS',2,3,40)
    for sheet in create['sheets']:
        p=sheet['properties'];name=p['title'];g=p['gridProperties']
        fmt(name,0,g['rowCount'],0,g['columnCount'],backgroundColor=rgb('#FFFFFF'),textFormat={'fontFamily':'Arial','fontSize':10,'foregroundColor':rgb(C['ink'])},verticalAlignment='MIDDLE',wrapStrategy='CLIP')
        dim(name,'ROWS',0,g['rowCount'],29)
    headers=[c['title'] for c in cfg['columns']]
    for name,verification in [('People','confirmed'),('Unverified leads','unverified')]:
        put(name,3,0,[headers]);body=[]
        for i in range(capacity):
            r=i+5
            values=person_row(groups[verification][i],data,today_local(data['time_zone']),computed=False) if i<len(groups[verification]) else ['']*22
            if any(len(str(x))>45000 for x in values):raise ValueError('A combined cell exceeds the spreadsheet limit; preserve it as a source attachment')
            values=[val(x) for x in values]
            for col in [12,15,16]:
                if i<len(groups[verification]):values[col]=val(serial(person_row(groups[verification][i],data,today_local(data['time_zone']),computed=False)[col]))
            values[17]=f(f'=IF($A{r}="","",IF(COUNTIFS(\'Interactions\'!$B$5:$B${end},$A{r},\'Interactions\'!$A$5:$A${end},">0")=0,"",INT(MAXIFS(\'Interactions\'!$A$5:$A${end},\'Interactions\'!$B$5:$B${end},$A{r}))))')
            values[18]=f(f'=IF($A{r}="","",COUNTIFS(\'Interactions\'!$B$5:$B${end},$A{r},\'Interactions\'!$A$5:$A${end},">0"))')
            values[19]=f(f'=IF($A{r}="","",IF($O{r}="Yes","Do not contact",IF($J{r}="Unverified","Unverified",IF($U{r}="Pause","Paused",IF($U{r}="No follow-up","No follow-up",IF($M{r}="","Needs scheduling",IF($M{r}<TODAY(),"Overdue",IF($M{r}=TODAY(),"Due today","Scheduled"))))))))')
            body.append(values)
        for start in range(0,len(body),200):put(name,start+4,0,body[start:start+200],True)
        header(name,name,scenario['title']+' · Confirmed people and unverified leads are kept separate. Profiles and sources remain in their own columns.',22)
        fmt(name,3,4,0,22,backgroundColor=rgb(C['navy']),textFormat={'bold':True,'foregroundColor':rgb('#FFFFFF')},wrapStrategy='WRAP');dim(name,'ROWS',3,4,46)
        fmt(name,4,end,0,22,textFormat={'fontSize':10,'foregroundColor':rgb(C['input'])})
        fmt(name,4,end,17,20,backgroundColor=rgb(C['auto']),textFormat={'fontSize':10,'foregroundColor':rgb('#137663')})
        for col in [0,7]:fmt(name,4,end,col,col+1,numberFormat={'type':'TEXT'})
        for col in [4,5,6,7,8,13,21]:fmt(name,4,end,col,col+1,wrapStrategy='WRAP')
        for col in [12,15,16,17]:fmt(name,4,end,col,col+1,numberFormat={'type':'DATE','pattern':'yyyy-mm-dd'})
        fmt(name,4,end,18,19,numberFormat={'type':'NUMBER','pattern':'0'})
        for col,cfgcol in enumerate(cfg['columns']):dim(name,'COLUMNS',col,col+1,cfgcol['width'])
        requests.append({'setBasicFilter':{'filter':{'range':rg(name,3,end,0,22)}}})
        border={'style':'SOLID','color':rgb('#E8EDF3')};requests.append({'updateBorders':{'range':rg(name,3,end,0,22),'innerHorizontal':border,'innerVertical':border}})
        protect(name,'Calculated last contact date, interaction count, and reminder. Do not overwrite.',4,end,17,20)
        dv(name,0,{'type':'CUSTOM_FORMULA','values':[{'userEnteredValue':f'=OR(A5="",AND(REGEXMATCH(TO_TEXT(A5),"^[A-Za-z0-9_-]+$"),COUNTIF($A$5:$A${end},A5)=1))'}]},'Use a stable, unique ID, not a name. Do not keep the same person in both lists.')
        for col,source,message in [(9,"='Options'!$E$5:$E$6",'Confirmed or Unverified does not indicate permission to contact.'),(10,f"='Options'!$A$5:$A${len(scenario['stages'])+4}",'Use an evidence-based relationship stage. Leave unknown values blank.'),(14,"='Options'!$C$5:$C$6",'Select Yes for Do not contact. A blank does not indicate marketing consent.'),(20,"='Options'!$B$5:$B$7",'Relationship stage and follow-up plans are separate. Follow-up can continue after closure.')]:
            dv(name,col,{'type':'ONE_OF_RANGE','values':[{'userEnteredValue':source}]},message)
        dv(name,12,{'type':'CUSTOM_FORMULA','values':[{'userEnteredValue':'=OR(M5="",AND(ISNUMBER(M5),M5=INT(M5),M5>=DATE(2000,1,1)))'}]},'Planned follow-up date. Leave blank if unknown.')
        dv(name,15,{'type':'CUSTOM_FORMULA','values':[{'userEnteredValue':'=OR(P5="",AND(ISNUMBER(P5),P5=INT(P5),P5>=DATE(2000,1,1),P5<=TODAY()))'}]},'Actual record creation date. Do not substitute an export or registration date.')
        dv(name,16,{'type':'CUSTOM_FORMULA','values':[{'userEnteredValue':'=OR(Q5="",AND(ISNUMBER(Q5),Q5=INT(Q5),Q5>=DATE(2000,1,1),Q5<=TODAY(),OR(P5="",Q5>=P5)))'}]},'Actual closure date: on or after the known creation date and no later than today.')
        for label,bg,fg in [('Do not contact',C['redbg'],C['red']),('Overdue',C['redbg'],C['red']),('Due today',C['amberbg'],C['amber']),('Unverified','#F1EDF8','#736183'),('Paused','#F1EDF8','#736183'),('No follow-up','#EDF2F7',C['muted'])]:
            cf(name,4,end,19,20,{'type':'TEXT_EQ','values':[{'userEnteredValue':label}]},bg,fg)
        cf(name,4,end,14,15,{'type':'TEXT_EQ','values':[{'userEnteredValue':'Yes'}]},C['redbg'],C['red'])
    # The log includes only explicitly supplied, dated interactions. No research date becomes a contact.
    logheaders=['Interaction date','Person ID','Name (calculated)','Channel','Summary','Feedback / outcome','Recorded by','Suggested next step','Source URL','List (calculated)']
    body=[]
    for i in range(capacity):
        r=i+5;values=[{} for _ in range(10)]
        if i<len(data['interactions']):
            e=data['interactions'][i]
            raw=[serial(e['date']),e['person_id'],'',e['channel'],e['summary'],e['feedback'],e['recorded_by'],e['next_action'],e['source_url'],'']
            values=[val(x) for x in raw]
        values[2]=f(f'=IF($B{r}="","",IFNA(VLOOKUP($B{r},\'People\'!$A$5:$B${end},2,FALSE),IFNA(VLOOKUP($B{r},\'Unverified leads\'!$A$5:$B${end},2,FALSE),"⚠ Person ID not found")))')
        values[9]=f(f'=IF($B{r}="","",IF(COUNTIF(\'People\'!$A$5:$A${end},$B{r})>0,"Confirmed",IF(COUNTIF(\'Unverified leads\'!$A$5:$A${end},$B{r})>0,"Unverified","⚠ Person ID not found")))')
        body.append(values)
    put('Interactions',3,0,[logheaders])
    for start in range(0,len(body),200):put('Interactions',start+4,0,body[start:start+200],True)
    header('Interactions','Interactions','One completed interaction per row. Research, event registrations, meeting bookings, and drafts do not count as contact.',10)
    fmt('Interactions',3,4,0,10,backgroundColor=rgb(C['navy']),textFormat={'bold':True,'foregroundColor':rgb('#FFFFFF')},wrapStrategy='WRAP');dim('Interactions','ROWS',3,4,46)
    fmt('Interactions',4,end,0,10,textFormat={'foregroundColor':rgb(C['input'])})
    for col in [2,9]:fmt('Interactions',4,end,col,col+1,backgroundColor=rgb(C['auto']),textFormat={'foregroundColor':rgb('#137663')});protect('Interactions','Calculated lookup. Do not overwrite.',4,end,col,col+1)
    fmt('Interactions',4,end,0,1,numberFormat={'type':'DATE','pattern':'yyyy-mm-dd'})
    for col in [4,5,7,8]:fmt('Interactions',4,end,col,col+1,wrapStrategy='WRAP')
    for col,w in enumerate([140,160,160,125,320,260,140,260,250,130]):dim('Interactions','COLUMNS',col,col+1,w)
    requests.append({'setBasicFilter':{'filter':{'range':rg('Interactions',3,end,0,10)}}})
    dv('Interactions',0,{'type':'CUSTOM_FORMULA','values':[{'userEnteredValue':'=OR(A5="",AND(ISNUMBER(A5),A5>=DATE(2000,1,1),A5<TODAY()+1))'}]},'Actual interaction date, not a future plan.')
    dv('Interactions',1,{'type':'ONE_OF_RANGE','values':[{'userEnteredValue':f"='Options'!$F$5:$F${capacity*2+4}"}]},'Select a stable Person ID from either list.')
    dv('Interactions',3,{'type':'ONE_OF_RANGE','values':[{'userEnteredValue':"='Options'!$D$5:$D$10"}]},'Channel used for the actual interaction.')
    # Config and live ID range; adding rows within capacity automatically updates the log dropdown.
    put('Options',3,0,[['Relationship stage','Follow-up plan','Do not contact','Channel','Verification','Person ID']])
    for i in range(max(len(scenario['stages']),6)):
        put('Options',4+i,0,[[scenario['stages'][i] if i<len(scenario['stages']) else '',['Continue','Pause','No follow-up'][i] if i<3 else '',['No','Yes'][i] if i<2 else '',['Email','Phone','Instant message','Video meeting','In-person meeting','Other'][i] if i<6 else '',['Confirmed','Unverified'][i] if i<2 else '']])
    ids=[]
    for name in ['People','Unverified leads']:
        for i in range(capacity):ids.append([f(f'=IF(\'{name}\'!A{i+5}="","",\'{name}\'!A{i+5})')])
    put('Options',4,5,ids,True);protect('Options','Template settings and live Person IDs. Edit with care.')
    # Overview: full provenance stays in the tables; the overview never pretends an unverified lead is confirmed.
    header('Overview','People overview',scenario['title']+' · Organize records and reminders within this spreadsheet. No automatic sending, public sharing, or syncing.',8)
    for col,w in enumerate([150,210,145,150,145,150,260,150]):dim('Overview','COLUMNS',col,col+1,w)
    a=f"'People'!$A$5:$A${end}";t=f"'People'!$T$5:$T${end}";j=f"'People'!$J$5:$J${end}"
    la=f"'Unverified leads'!$A$5:$A${end}";lj=f"'Unverified leads'!$J$5:$J${end}";lt=f"'Unverified leads'!$T$5:$T${end}"
    cards=[('Confirmed people',f'=COUNTIFS({a},"<>",{j},"Confirmed")'),('Unverified leads',f'=COUNTIFS({la},"<>",{lj},"Unverified")+COUNTIFS({a},"<>",{j},"Unverified")'),
       ('Due today',f'=COUNTIFS({a},"<>",{t},"Due today")'),('Overdue',f'=COUNTIFS({a},"<>",{t},"Overdue")'),
       ('Needs scheduling',f'=COUNTIFS({a},"<>",{t},"Needs scheduling")'),('Do not contact (both lists)',f'=COUNTIFS({a},"<>",{t},"Do not contact")+COUNTIFS({la},"<>",{lt},"Do not contact")'),
       ('Recorded interactions',f'=COUNTIFS(\'Interactions\'!$B$5:$B${end},"<>",\'Interactions\'!$A$5:$A${end},">0")'),('Scenario',scenario['title'])]
    for idx,(title,value) in enumerate(cards):
        r=5 if idx<4 else 10;c=(idx%4)*2
        merge('Overview',r,r+1,c,c+2);merge('Overview',r+1,r+4,c,c+2)
        put('Overview',r,c,[[title]]);put('Overview',r+1,c,[[f(value) if value.startswith('=') else val(value)]],True)
        fmt('Overview',r,r+4,c,c+2,backgroundColor=rgb(C['pale']),horizontalAlignment='CENTER')
        fmt('Overview',r,r+1,c,c+2,textFormat={'fontSize':11,'foregroundColor':rgb(C['muted'])})
        fmt('Overview',r+1,r+4,c,c+2,textFormat={'fontSize':28,'bold':True,'foregroundColor':rgb(C['red'] if idx==3 else C['teal'])},numberFormat={'type':'NUMBER','pattern':'0'})
    merge('Overview',16,17,0,4);put('Overview',16,0,[['Confirmed people · Relationship stage']]);fmt('Overview',16,17,0,4,backgroundColor=rgb(C['teal']),textFormat={'bold':True,'foregroundColor':rgb('#FFFFFF')})
    put('Overview',17,0,[['Relationship stage','People']]);labels=scenario['stages']+['Not set']
    for i,label in enumerate(labels,18):
        value='' if label=='Not set' else label
        put('Overview',i,0,[[val(label),f(f'=COUNTIFS({a},"<>",{j},"Confirmed",\'People\'!$K$5:$K${end},"{value}")')]],True)
    requests.append({'addChart':{'chart':{'spec':{'title':'Relationship stages (confirmed people)','fontName':'Arial','basicChart':{'chartType':'BAR','legendPosition':'NO_LEGEND','headerCount':0,
        'domains':[{'domain':{'sourceRange':{'sources':[rg('Overview',18,18+len(labels),0,1)]}}}],
        'series':[{'series':{'sourceRange':{'sources':[rg('Overview',18,18+len(labels),1,2)]}},'targetAxis':'BOTTOM_AXIS','colorStyle':{'rgbColor':rgb(C['teal'])}}]}},
        'position':{'overlayPosition':{'anchorCell':{'sheetId':SID['Overview'],'rowIndex':16,'columnIndex':4},'widthPixels':690,'heightPixels':320,'offsetXPixels':5}}}}})
    merge('Overview',28,29,0,8);put('Overview',28,0,[['Verification is not permission to contact. Follow-up may continue after completion or a won deal. Unverified, Do not contact, Paused, and No follow-up records are excluded from the due list.']]);fmt('Overview',28,29,0,8,wrapStrategy='WRAP',textFormat={'fontSize':10,'foregroundColor':rgb(C['muted'])});dim('Overview','ROWS',28,29,42)
    merge('Overview',30,31,0,8);put('Overview',30,0,[['Follow-ups due (confirmed people only)']]);fmt('Overview',30,31,0,8,backgroundColor=rgb(C['teal']),textFormat={'bold':True,'foregroundColor':rgb('#FFFFFF')})
    put('Overview',32,0,[['Person ID','Name','Organization','Relationship stage','Follow-up date','Reminder','Owner','Next action']]);fmt('Overview',32,33,0,8,backgroundColor=rgb(C['navy']),textFormat={'bold':True,'foregroundColor':rgb('#FFFFFF')},wrapStrategy='WRAP');dim('Overview','ROWS',32,33,42)
    refs=[f"'People'!${c}$5:${c}${end}" for c in ['A','B','C','K','M','T','L','N']]
    due=f'=IFNA(SORT(FILTER({{{",".join(refs)}}},{a}<>"",{j}="Confirmed",REGEXMATCH({t},"^(Overdue|Due today)$")),5,TRUE),"No follow-ups due")'
    put('Overview',33,0,[[f(due)]],True);fmt('Overview',33,capacity+33,0,8,wrapStrategy='WRAP');fmt('Overview',33,capacity+33,4,5,numberFormat={'type':'DATE','pattern':'yyyy-mm-dd'})
    protect('Overview','Calculated overview. Do not overwrite formulas.')
    # Short instructions, neutral across sales, recruiting and partnership.
    header('Instructions','Instructions','The template contains no real customer data. It is populated from the current people-search results. Unspecified dates and statuses stay blank.',8)
    for col in range(8):dim('Instructions','COLUMNS',col,col+1,170)
    paragraphs=[
      '1. Keep confirmed people in People and unverified leads in Unverified leads. Record unmet requirements in Notes. Do not remove confirmed people just because contact details are missing.',
      '2. Blue text marks input cells; green fill marks calculated columns. Keep Person IDs stable. Do not deduplicate by name or keep the same ID in both lists.',
      '3. Profiles, match evidence, source links, and contact sources are preserved. This spreadsheet does not replace full profiles; the original report and private structured data remain available.',
      '4. Choose an evidence-based relationship stage for the current scenario; leave it blank if unknown. Relationship stage and follow-up plan are separate: follow-up can continue after completion or a won deal.',
      '5. A Yes in Do not contact takes priority and excludes the record from the due list. Blank or No does not indicate marketing consent. This template sends no messages.',
      '6. Next follow-up is a planned date; leave it blank if unknown. Log only completed interactions with supported dates. Registrations, research, drafts, and bookings do not count as contact.',
      f'7. Creation and closure dates are known facts. Do not substitute export, research, or event registration dates. Dates use {data["time_zone"]}; formulas recalculate on changes and hourly.',
      '8. Once a lead is verified, move it to People and set Verification to Confirmed. Do not keep it in both lists. The template does not automatically determine whether requirements are met.',
      '9. Last contact and interaction count reflect only this spreadsheet\'s log, not any source history that has not been imported. The template never invents interactions.',
      f'10. Each list and the interaction log have capacity for {capacity} data rows after the headers. Before exceeding this limit, extend formulas, validation, filters, ID options, and the overview together.',
      '11. This is a newly created, private Google Sheet. It is not publicly shared, does not automatically overwrite existing spreadsheets, and has no background syncing or outreach tasks.',
      '12. CSV preserves fields and values as of export, not dropdowns, dashboards, or live formulas. Text with unsafe formula prefixes is escaped; phone numbers stay as text.',
      '13. To change the export format later, reuse the private people.json without another paid search. Never include real results in public templates or test resources.',
    ]
    for idx,text in enumerate(paragraphs,5):
        merge('Instructions',idx,idx+1,0,8);put('Instructions',idx,0,[[text]]);fmt('Instructions',idx,idx+1,0,8,wrapStrategy='WRAP',textFormat={'fontSize':11,'foregroundColor':rgb(C['ink'])});dim('Instructions','ROWS',idx,idx+1,46)
    protect('Instructions','General instructions. Keep the rules consistent when editing.')
    return {'create':create,'requests':requests,'capacity':capacity,'confirmed_count':len(groups['confirmed']),'unverified_count':len(groups['unverified']),'interaction_count':len(data['interactions'])}


def _http(method,suffix,state,payload=None,params=None,name='http'):
    token=os.environ.get('GOOGLE_SHEETS_TOKEN')
    if not token:raise RuntimeError('Google Sheets connector unavailable; diagnose it with Okou before creating anything.')
    if suffix:
        sid=suffix.split(':',1)[0].split('/',1)[0]
        receipt=json.loads((state/'created.json').read_text())
        if sid!=receipt['spreadsheetId']:raise RuntimeError('Only the exact spreadsheet created by this state may be accessed.')
    url=BASE+('/'+suffix if suffix else '')+('?' + urllib.parse.urlencode(params,doseq=True) if params else '')
    if method not in ['GET','POST'] or (method=='POST' and suffix and not suffix.endswith(':batchUpdate')):raise RuntimeError('Unsupported operation')
    req=urllib.request.Request(url,method=method,
        data=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode() if payload is not None else None,
        headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(req,timeout=180) as response:status,raw=response.status,response.read()
    except urllib.error.HTTPError as exc:status,raw=exc.code,exc.read()
    except (urllib.error.URLError,TimeoutError):
        atomic_json(state/(name+'-uncertain.json'),{'outcome':'uncertain','operation':method,'path':suffix})
        raise RuntimeError('Request outcome uncertain. Inspect the exact operation; do not automatically repeat it.') from None
    (state/(name+'.json')).write_bytes(raw)
    if not 200<=status<300:raise RuntimeError(f'Google Sheets HTTP {status}; inspect {state/(name+".json")} and diagnose the connector before any retry.')
    return json.loads(raw)


def create_sheet(data,state_dir,approved=False,capacity=None):
    if not approved:raise RuntimeError('Creating a Google Sheet requires the user to choose and authorize it first.')
    data=normalize_dataset(data);plan=build_plan(data,capacity);state=Path(state_dir)
    state.mkdir(parents=True,exist_ok=True)
    sha=dataset_hash(data);manifest={'dataset_sha256':sha,'template_version':spec()['template_version'],'capacity':plan['capacity']}
    if (state/'intent.json').exists():
        prior=json.loads((state/'intent.json').read_text())
        if any(prior.get(k)!=v for k,v in manifest.items()):raise RuntimeError('This state belongs to a different input; do not overwrite or reuse its spreadsheet.')
        if (state/'complete.json').exists():
            done=json.loads((state/'complete.json').read_text());sid=done['spreadsheetId']
            _http('GET',sid,state,params={'fields':'spreadsheetId,spreadsheetUrl'},name='idempotent-read')
            return dict(done,reused_existing=True)
        raise RuntimeError('An unfinished creation intent exists. Inspect current state; never automatically create a second spreadsheet or replay a batch.')
    manifest['started_at']=datetime.now(ZoneInfo(data['time_zone'])).isoformat(timespec='seconds')
    atomic_json(state/'intent.json',manifest)
    created=_http('POST','',state,payload=plan['create'],name='create-response')
    sid=created.get('spreadsheetId','')
    if not re.fullmatch(r'[A-Za-z0-9_-]{20,200}',sid):raise RuntimeError('Unexpected spreadsheet ID; stop before configuring it.')
    receipt={'spreadsheetId':sid,'spreadsheetUrl':created['spreadsheetUrl'],'dataset_sha256':sha}
    atomic_json(state/'created.json',receipt)
    # Keep each body comfortably below the Sheets API's recommended payload size.
    batches=[];batch=[];size=0
    for request in plan['requests']:
        n=len(json.dumps(request,ensure_ascii=False,separators=(',',':')).encode())
        if n>1400000:raise RuntimeError('A request is too large; stop and split it without replaying creation.')
        if batch and size+n>1400000:batches.append(batch);batch=[];size=0
        batch.append(request);size+=n
    if batch:batches.append(batch)
    for i,batch in enumerate(batches,1):
        atomic_json(state/f'batch-{i:02d}-intent.json',{'request_count':len(batch)})
        _http('POST',sid+':batchUpdate',state,payload={'requests':batch},name=f'batch-{i:02d}-response')
    done=dict(receipt,template_version=spec()['template_version'],capacity=plan['capacity'],
        confirmed_count=plan['confirmed_count'],unverified_count=plan['unverified_count'],interaction_count=plan['interaction_count'],
        private_by_default=True,existing_workbooks_modified=False)
    atomic_json(state/'complete.json',done)
    return done
