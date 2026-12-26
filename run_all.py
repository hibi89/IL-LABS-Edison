"""Run all public controls, optionally execute local adapters, and inventory evidence."""
import argparse, copy, hashlib, json, os, platform, re, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
from lab.examples import cases
from lab.probes import PROBES
from lab.evidence import check,sha

ROOT=Path(__file__).resolve().parent
LANES={'01':'recovery','02':'rag','03':'approval','04':'sql','05':'orbit','06':'speech','07':'tracking'}
def git(*args):
    try:
        return subprocess.check_output(['git','-C',str(ROOT),*args],stderr=subprocess.DEVNULL,text=True,timeout=10).strip()
    except (OSError,subprocess.SubprocessError):
        return ''
def write(path,obj):
    with path.open('x',encoding='utf-8',newline='\n') as f:
        f.write(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
def stamp():
    return datetime.now(timezone.utc).isoformat()
def suite():
    entries=json.loads((ROOT/'suite.json').read_text(encoding='utf-8'))
    if [c['id'] for c in entries]!=list(LANES):raise ValueError('lane list or order changed')
    for c in entries:
        k=c['id']
        if (c['slug']!=LANES[k] or c['branch']!='exp/'+k+'-'+LANES[k] or
                c['plan']!='plans/'+k+'-'+LANES[k]+'.md' or not (ROOT/c['plan']).is_file()):
            raise ValueError('lane contract mismatch '+k)
    return entries
def clean_env():
    allow={'SYSTEMROOT','WINDIR','TEMP','TMP','PATH','PATHEXT','LANG','LC_ALL','HOME','USERPROFILE','LOCALAPPDATA','APPDATA'}
    return {**{k:v for k,v in os.environ.items() if k.upper() in allow},
            'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','HF_HUB_OFFLINE':'1',
            'TRANSFORMERS_OFFLINE':'1','DO_NOT_TRACK':'1','MLFLOW_ENABLE_SYSTEM_METRICS_LOGGING':'false'}
def pilot(root):
    r=subprocess.run([sys.executable,'-B',str(ROOT/'pilot/run.py'),'--out',str(root/'pilot')],
                     cwd=ROOT,env=clean_env(),capture_output=True,timeout=180)
    if r.returncode:
        (root/'pilot-error.log').write_bytes(r.stderr[-8000:])
        raise RuntimeError('pilot replay failed, see local log')
    return json.loads((root/'pilot/results.json').read_text(encoding='utf-8'))
def probe(k,items):
    observations=[]
    for uid,x,y in items:
        answers={a:PROBES[k](copy.deepcopy(x),a) for a in ['A','S','B']}
        digest=hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        observations.append(dict(id=uid,input_sha256=digest,expected=y,**answers))
    summary=dict(kind='PUBLIC_MECHANISM',n=len(items))
    for a in ['A','S','B']:
        summary[a]=sum(o[a]==o['expected'] for o in observations)
    summary['loss_ids']=[o['id'] for o in observations if o['A']==o['expected']!=o['B']]
    summary['remaining']=[o['id'] for o in observations if o['B']!=o['expected']]
    return summary,observations
def reference(k,catalog,measured,folder):
    info={}
    if k!='07':
        info,details=probe(k,catalog[k])
        write(folder/'public-cases.json',details)
    if k in ['04','06','07']:
        if not measured: raise ValueError('pinned pilot unavailable')
        if k=='07':
            info={'kind':'FROZEN_FORECAST_REPLAY','profiles':measured['datasets']['v2']['overall'],
                  'control':measured['datasets']['v1']['control']}
        else:info['frozen_replay']=measured['totals']['SQL' if k=='04' else 'CALL']
    return info
def external(item,args,root):
    k=item['id']
    if args.stage=='reference':
        return dict(state='NOT_RUN',reason='reference only')
    if args.stage=='audit':
        location=args.evidence.resolve()/k
    else:
        location=root/'native'/k
        adapter=ROOT/'native'/(k+'-'+LANES[k])/'adapter.py'
        if not adapter.is_file():return dict(state='NOT_RUN',reason='implement '+adapter.relative_to(ROOT).as_posix())
        if adapter.is_symlink() or not adapter.resolve().is_relative_to(ROOT):raise ValueError('adapter outside lab')
        location.mkdir(parents=True,exist_ok=False)
        interpreter=ROOT/'.local'/k/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        python=str(interpreter) if interpreter.is_file() else sys.executable
        with (location/'process.log').open('xb') as log:
            attempt=subprocess.run([python,'-B',str(adapter),'--out',str(location),'--run-id',root.name],
                 cwd=location,env=clean_env(),stdout=log,stderr=subprocess.STDOUT,timeout=args.timeout)
        if attempt.returncode!=0:
            return dict(state='FAIL',reason=f'adapter exit {attempt.returncode}, see local process.log')
        if not (location/'manifest.json').is_file():raise ValueError('adapter did not produce manifest')
    return check(location/'manifest.json',item)
def cli(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument('--stage',choices=['reference','full','audit'],default='reference')
    p.add_argument('--evidence',type=Path,help='audit only, directory containing 01/manifest.json .. 07/manifest.json')
    p.add_argument('--id',help='unique local run ID, safe ASCII')
    p.add_argument('--timeout',default=1800,type=int,help='native time limit per lane, seconds')
    p.add_argument('--where',action='store_true')
    a=p.parse_args(argv)
    if (a.stage=='audit')!=(a.evidence is not None) or a.timeout<1:p.error('check evidence path and timeout')
    if a.evidence and not a.evidence.is_dir():p.error('missing evidence root')
    registry=suite()
    branch=git('branch','--show-current')
    if a.where:
        print('Current:',branch or 'DETACHED/EXPORT')
        for c in registry:print(c['branch'],c['plan'],'<--' if branch==c['branch'] else '')
        print('One tester -> run/all-v1. Published summaries -> results/v1.')
        return 0
    name=a.id or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,62}',name):p.error('invalid ID')
    root=ROOT/'.runs'/name
    if root.exists():p.error('run already exists, choose another ID')
    root.mkdir(parents=True,exist_ok=False)
    out={'run':name,'started_utc':stamp(),'stage':a.stage,'branch':branch or 'EXPORT',
         'commit':git('rev-parse','HEAD') or 'UNVERIFIED','python':platform.python_version(),
         'git_dirty':bool(git('status','--porcelain')) if branch else None,
         'registry_sha256':sha(ROOT/'suite.json'),'entries':[]}
    failures=False
    try:measured=pilot(root)
    except Exception as err:
        measured=None
        failures=True
        out['pilot_error']=str(err)
    catalog=cases()
    for item in registry:
        k=item['id'];start=time.monotonic()
        folder=root/k;folder.mkdir()
        record=dict(id=k,plan=item['plan'],name=item['name'],adoption='HOLD')
        try:record['reference']=reference(k,catalog,measured,folder)
        except Exception as err:
            failures=True
            record['reference']={'kind':'ERROR','reason':str(err)}
        try:record['native']=external(item,a,root)
        except Exception as err:
            record['native']={'state':'FAIL','reason':str(err)}
        if record['native']['state']=='FAIL':failures=True
        record['wall_s']=round(time.monotonic()-start,4)
        out['entries'].append(record)
        write(folder/'record.json',record)
        print(k,item['slug'],record['reference']['kind'],record['native']['state'],flush=True)
    out['finished_utc']=stamp()
    out['reviewable']=sum(v['native']['state']=='READY_FOR_REVIEW' for v in out['entries'])
    code=1 if failures else 2 if a.stage!='reference' and out['reviewable']<7 else 0
    out['exit']=code
    write(root/'summary.json',out)
    lines=['# test-lab / '+name,'','Reference = synthetic controls only. Native = evidence inventory. No automatic adoption.','',
           '|ID|Lane|Reference|Native|Action|','|---|---|---|---|---|']
    for v in out['entries']:
        a0=v['reference'];m=v['native']
        txt=(f"A {a0['A']} · S {a0['S']} · B {a0['B']} / {a0['n']}" if 'n' in a0 else a0['kind'])
        lines.append(f"|{v['id']}|{v['name']}|{txt}|{m['state']}|HOLD|")
    lines+=['','Local manifest inventory '+str(out['reviewable'])+'/7. See summary.json and each record.json for reasons.',
            'Do not publish this folder. Prepare a scrubbed report with templates/REPORT.md.']
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print('Local output:',root)
    return code

if __name__=='__main__':sys.exit(cli())
