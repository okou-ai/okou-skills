#!/usr/bin/env python3
"""Normalize people-search results and export an English CSV or relationship tracker.
Importing this module performs no I/O and never contacts a service.
"""
import argparse
import copy
import csv
from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit, parse_qsl, urlencode
from zoneinfo import ZoneInfo

SCHEMA_VERSION='1.0'
BUNDLE=Path(__file__).resolve().parents[1]


def today_local(time_zone='UTC'):
    return datetime.now(ZoneInfo(time_zone)).date()


def spec():
    return json.loads((BUNDLE/'templates/people-template.json').read_text(encoding='utf-8'))


def clean_string(value, field):
    if value is None:return ''
    if not isinstance(value,str):raise ValueError(field+' must be a string')
    if len(value)>45000:raise ValueError(field+' is too long; preserve the long source separately instead of truncating it')
    return value.strip()


def source_url(value,field,allow_user=False):
    s=clean_string(value,field)
    if allow_user and s=='user_provided':return s
    p=urlsplit(s)
    if p.scheme not in ['http','https'] or not p.hostname or p.username or p.password:
        raise ValueError(field+' must be an HTTP(S) source URL without credentials')
    return s


def identity_url(value):
    p=urlsplit(value)
    host=(p.hostname or '').lower().removeprefix('www.')
    path=p.path.rstrip('/')
    if host.endswith('linkedin.com'):path=path.lower();query=''
    else:query=urlencode([(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
        if not k.lower().startswith('utm_') and k.lower() not in ['trk','trackingid']])
    return host+path+('?' + query if query else '')


def parse_day(value,field='date'):
    if value is None or value=='':return None
    if not isinstance(value,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',value):
        raise ValueError(field+' must use YYYY-MM-DD')
    try:return date.fromisoformat(value)
    except ValueError:raise ValueError(field+' is not a valid calendar date') from None


def dataset_hash(data):
    return hashlib.sha256(json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def normalize_dataset(data):
    if not isinstance(data,dict):raise ValueError('Dataset must be an object')
    out=copy.deepcopy(data)
    if out.get('schema_version',SCHEMA_VERSION)!=SCHEMA_VERSION:raise ValueError('Unsupported schema_version')
    out['schema_version']=SCHEMA_VERSION
    cfg=spec()
    scenario=out.get('scenario','general')
    if scenario not in cfg['scenarios']:raise ValueError('Unknown scenario')
    out['scenario']=scenario
    out['time_zone']=clean_string(out.get('time_zone',cfg['time_zone']),'time_zone') or cfg['time_zone']
    try:zone=ZoneInfo(out['time_zone'])
    except (KeyError,ValueError):raise ValueError('time_zone must be a valid IANA time zone') from None
    reference_day=today_local(out['time_zone'])
    out['title']=clean_string(out.get('title','People Relationship Tracker'),'title') or 'People Relationship Tracker'
    out['request']=clean_string(out.get('request',''),'request')
    generated=out.get('generated_at') or datetime.now(zone).isoformat(timespec='seconds')
    try:when=datetime.fromisoformat(generated.replace('Z','+00:00'))
    except (AttributeError,ValueError):raise ValueError('generated_at must be ISO 8601 with a time zone') from None
    if when.tzinfo is None:raise ValueError('generated_at must include a time zone')
    out['generated_at']=generated
    if not isinstance(out.get('people',[]),list):raise ValueError('people must be an array')
    seen_ids=set();seen_profiles=set();weak_counts={};people=[]
    for i,raw in enumerate(out.get('people',[]),1):
        if not isinstance(raw,dict):raise ValueError(f'people[{i}] must be an object')
        p=copy.deepcopy(raw)
        verification=p.get('verification','confirmed')
        if verification not in ['confirmed','unverified']:raise ValueError(f'people[{i}].verification is invalid')
        p['verification']=verification
        for key in ['name','organization','role','match_reason','profile','profile_url']:
            original_value=p.get(key,'')
            p[key]=clean_string(original_value,f'people[{i}].{key}')
            if key=='profile' and original_value is not None:p[key]=original_value
        if verification=='confirmed' and (not p['name'] or not p['match_reason']):
            raise ValueError(f'people[{i}]: confirmed people need a name and match_reason')
        if verification=='unverified' and not p['name']:p['name']='Name unverified'
        if p['profile_url']:
            p['profile_url']=source_url(p['profile_url'],f'people[{i}].profile_url')
            key=identity_url(p['profile_url'])
            if key in seen_profiles:raise ValueError('Duplicate profile_url; resolve the identity without silently dropping a person')
            seen_profiles.add(key)
        else:key='|'.join(unicodedata.normalize('NFKC',p[k]).casefold() for k in ['name','organization','role'])
        provided=p.get('person_id')
        if provided:
            pid=clean_string(provided,f'people[{i}].person_id')
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',pid):raise ValueError('person_id must contain only letters, numbers, hyphens or underscores')
        else:
            pid='PER-'+hashlib.sha256(key.encode()).hexdigest()[:14]
            if not p['profile_url']:
                weak_counts[pid]=weak_counts.get(pid,0)+1
                if weak_counts[pid]>1:
                    p['identity_warning']='Duplicate weak identity: kept as a separate record; verify identity or assign a stable ID.'
                    pid+='-W'+str(weak_counts[pid])
        if pid.casefold() in seen_ids:raise ValueError('Duplicate person_id; export cannot silently merge records')
        seen_ids.add(pid.casefold());p['person_id']=pid
        sources=[]
        raw_sources=p.get('sources',[])
        if not isinstance(raw_sources,list):raise ValueError(f'people[{i}].sources must be an array')
        for item in raw_sources:
            entry={'url':item} if isinstance(item,str) else copy.deepcopy(item)
            if not isinstance(entry,dict):raise ValueError('Each source must be a URL or an object')
            entry['url']=source_url(entry.get('url',''),f'people[{i}].sources')
            sources.append(entry)
        if verification=='confirmed' and not sources:raise ValueError('Confirmed people need evidence sources')
        p['sources']=sources
        missing=p.get('missing',[])
        if not isinstance(missing,list) or not all(isinstance(x,str) for x in missing):raise ValueError('missing must be a string array')
        if verification=='unverified' and not any(x.strip() for x in missing):raise ValueError('Unverified leads need the missing requirements')
        p['missing']=missing
        contacts=[]
        if not isinstance(p.get('contacts',[]),list):raise ValueError('contacts must be an array')
        for contact in p.get('contacts',[]):
            if not isinstance(contact,dict):raise ValueError('Each contact must be an object')
            c=copy.deepcopy(contact)
            if c.get('kind') not in ['public_professional','verified_work','indirect','user_provided']:
                raise ValueError('Contact kind must document professional or authorized provenance')
            if c.get('channel') not in ['email','work_phone','profile','website','other']:raise ValueError('Unsupported contact channel')
            c['value']=clean_string(c.get('value',''),'contact.value')
            if not c['value']:raise ValueError('Contact value cannot be empty')
            if c['channel']=='email' and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',c['value']):raise ValueError('Invalid contact email; do not guess or repair it silently')
            c['source_url']=source_url(c.get('source_url',''),'contact.source_url',allow_user=c['kind']=='user_provided')
            contacts.append(c)
        p['contacts']=contacts
        f=copy.deepcopy(p.get('followup') or {})
        if not isinstance(f,dict):raise ValueError('followup must be an object')
        for key in ['stage','owner','next_action','notes']:
            f[key]=clean_string(f.get(key,''),'followup.'+key)
        if f['stage'] and f['stage'] not in cfg['scenarios'][scenario]['stages']:
            raise ValueError('Relationship stage does not belong to the selected scenario')
        flag=f.get('do_not_contact')
        if flag is not None and type(flag) is not bool:raise ValueError('do_not_contact must be true, false, or null')
        f['do_not_contact']=flag
        plan=f.get('plan','pause' if verification=='unverified' else 'continue')
        if plan not in ['continue','pause','none']:raise ValueError('Unknown followup plan')
        f['plan']=plan
        days={k:parse_day(f.get(k,''),'followup.'+k) for k in ['next_followup_on','created_on','closed_on']}
        for key in ['created_on','closed_on']:
            if days[key] and days[key]>reference_day:raise ValueError(key+' cannot be in the future')
        if days['created_on'] and days['closed_on'] and days['closed_on']<days['created_on']:
            raise ValueError('closed_on cannot be earlier than created_on')
        for key,d in days.items():f[key]=d.isoformat() if d else ''
        p['followup']=f
        people.append(p)
    out['people']=people
    idset={p['person_id'] for p in people};interactions=[]
    if not isinstance(out.get('interactions',[]),list):raise ValueError('interactions must be an array')
    for item in out.get('interactions',[]):
        if not isinstance(item,dict):raise ValueError('An interaction must be an object')
        e=copy.deepcopy(item)
        if e.get('person_id') not in idset:raise ValueError('Interaction references an unknown person_id')
        day=parse_day(e.get('date',''),'interaction.date')
        if day is None or day>reference_day:raise ValueError('Interactions need an actual date, not a future plan')
        e['date']=day.isoformat()
        for key in ['channel','summary','feedback','recorded_by','next_action']:
            e[key]=clean_string(e.get(key,''),'interaction.'+key)
        if not e['summary']:raise ValueError('Interactions need a factual summary')
        e['channel']=e['channel'] or 'Other'
        if e['channel'] not in ['Email','Phone','Instant message','Video meeting','In-person meeting','Other']:raise ValueError('Unknown interaction channel')
        e['source_url']=source_url(e.get('source_url',''),'interaction.source_url',allow_user=True)
        interactions.append(e)
    out['interactions']=interactions
    if not isinstance(out.get('coverage',[]),list):raise ValueError('coverage must be an array')
    out['coverage']=out.get('coverage',[])
    return out


def followup_status(person,today):
    f=person.get('followup') or {}
    if f.get('do_not_contact') is True:return 'Do not contact'
    if person.get('verification')=='unverified':return 'Unverified'
    if f.get('plan')=='pause':return 'Paused'
    if f.get('plan')=='none':return 'No follow-up'
    d=parse_day(f.get('next_followup_on',''),'next_followup_on')
    if d is None:return 'Needs scheduling'
    return 'Overdue' if d<today else 'Due today' if d==today else 'Scheduled'


def csv_safe(value):
    s='' if value is None else str(value)
    ignored_prefix=''.join(chr(i) for i in range(33))+'\ufeff'
    formula_like=s.lstrip(ignored_prefix).startswith(('=','+','-','@'))
    leading_control=bool(s) and ord(s[0])<32 and s[0] not in ['\r','\n']
    long_numeric_text=isinstance(value,str) and re.fullmatch(r'[0-9]{7,}',s) is not None
    if formula_like or leading_control or long_numeric_text:return "'"+s
    return s


def source_text(source):
    lines=[source['url']]
    for key,value in source.items():
        if key!='url':lines.append(key+': '+(value if isinstance(value,str) else json.dumps(value,ensure_ascii=False)))
    return '\n'.join(lines)


def person_row(person,data,today,computed=True):
    p=person;f=p['followup'];events=[e for e in data['interactions'] if e['person_id']==p['person_id']]
    last=max((e['date'] for e in events),default='')
    contact_display=[];contact_sources=[]
    kind_labels={'public_professional':'Public professional','verified_work':'Verified work','indirect':'Indirect channel','user_provided':'User provided'}
    for c in p['contacts']:
        description=kind_labels[c['kind']]+' · '+c['channel']+': '+c['value']
        contact_display.append(description)
        origin='User provided' if c['source_url']=='user_provided' else c['source_url']
        contact_sources.append(description+'\nSource: '+origin)
    notes=f['notes']
    if p['missing']:notes+=(('\n' if notes else '')+'To verify: '+'; '.join(p['missing']))
    if p.get('identity_warning'):notes+=(('\n' if notes else '')+p['identity_warning'])
    return [p['person_id'],p['name'],p['organization'],p['role'],p['match_reason'],p['profile'],
            '\n\n'.join([source_text(x) for x in p['sources']]+([p['profile_url']] if p['profile_url'] and p['profile_url'] not in [s['url'] for s in p['sources']] else [])),
            '\n'.join(contact_display),'\n\n'.join(contact_sources),'Confirmed' if p['verification']=='confirmed' else 'Unverified',
            f['stage'],f['owner'],f['next_followup_on'],f['next_action'],
            'Yes' if f['do_not_contact'] is True else 'No' if f['do_not_contact'] is False else '',
            f['created_on'],f['closed_on'],last if computed else '',len(events) if computed else '',
            followup_status(p,today) if computed else '',{'continue':'Continue','pause':'Pause','none':'No follow-up'}[f['plan']],notes]


def atomic_json(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(path)


def export_csv(data,out_dir,today=None):
    data=normalize_dataset(data);today=today or today_local(data['time_zone']);out_dir=Path(out_dir);out_dir.mkdir(parents=True,exist_ok=True)
    headers=[c['title'] for c in spec()['columns']]
    files=[];counts={}
    for verification,filename in [('confirmed','people.csv'),('unverified','leads-to-verify.csv')]:
        rows=[p for p in data['people'] if p['verification']==verification];counts[verification]=len(rows)
        if verification=='unverified' and not rows:continue
        path=out_dir/filename
        with path.open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.writer(stream,quoting=csv.QUOTE_ALL,lineterminator='\r\n')
            writer.writerow(headers)
            writer.writerows([[csv_safe(x) for x in person_row(p,data,today)] for p in rows])
        files.append(str(path))
    if data['interactions']:
        path=out_dir/'interactions.csv';names={p['person_id']:p['name'] for p in data['people']}
        with path.open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.writer(stream,quoting=csv.QUOTE_ALL,lineterminator='\r\n')
            writer.writerow(['Date','Person ID','Name','Channel','Interaction summary','Feedback / outcome','Recorded by','Next action','Source URL'])
            for e in data['interactions']:
                writer.writerow([csv_safe(v) for v in [e['date'],e['person_id'],names[e['person_id']],e['channel'],e['summary'],e['feedback'],e['recorded_by'],e['next_action'],e['source_url']]])
        files.append(str(path))
    result={'files':files,'confirmed_count':counts['confirmed'],'unverified_count':counts['unverified'],
            'interaction_count':len(data['interactions']),'dataset_sha256':dataset_hash(data),'evaluated_on':today.isoformat(),
            'csv_note':'Calculated CSV columns are export-time snapshots, without dropdowns or live formulas. Formula-like prefixes and long numeric text are escaped.'}
    atomic_json(out_dir/'export-manifest.json',result)
    return result


def should_offer_save(data,explicitly_requested=False,already_offered=False):
    return not explicitly_requested and not already_offered and sum(p.get('verification','confirmed')=='confirmed' for p in data.get('people',[]))>=2


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('prepare');p.add_argument('--input',required=True);p.add_argument('--output',required=True)
    p=sub.add_parser('csv');p.add_argument('--input',required=True);p.add_argument('--out-dir',required=True)
    p=sub.add_parser('empty');p.add_argument('--output',required=True);p.add_argument('--scenario',default='general',choices=list(spec()['scenarios']))
    p=sub.add_parser('sheets');p.add_argument('--input',required=True);p.add_argument('--state-dir',required=True);p.add_argument('--approved',action='store_true');p.add_argument('--capacity',type=int)
    args=parser.parse_args()
    if args.command=='empty':
        data=normalize_dataset({'schema_version':SCHEMA_VERSION,'title':'People Relationship Tracker — Blank Template','scenario':args.scenario,'people':[],'interactions':[],'coverage':[]})
        atomic_json(args.output,data);result={'path':str(Path(args.output)),'records':0}
    else:
        data=normalize_dataset(json.loads(Path(args.input).read_text(encoding='utf-8-sig')))
        if args.command=='prepare':
            atomic_json(args.output,data);result={'path':str(Path(args.output)),'confirmed_count':sum(p['verification']=='confirmed' for p in data['people']),'unverified_count':sum(p['verification']=='unverified' for p in data['people']),'dataset_sha256':dataset_hash(data)}
        elif args.command=='csv':result=export_csv(data,Path(args.out_dir))
        else:
            from sheets_writer import create_sheet
            result=create_sheet(data,Path(args.state_dir),approved=args.approved,capacity=args.capacity)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:main()
    except (ValueError,RuntimeError) as exc:raise SystemExit(str(exc))
