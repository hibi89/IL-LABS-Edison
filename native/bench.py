"""One paired trial. Only aggregate, sanitized reports leave .runs."""
import argparse, hashlib, importlib.metadata as md, json, os, platform, random, statistics
import subprocess, sys, time, ctypes
from pathlib import Path
from native.pack import save, unfinished, digest

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT/'.local'
SRC = LOCAL/'src'
clock = time.perf_counter

def encode(v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',',':'))

def hashof(v):
    return hashlib.sha256(encode(v).encode()).hexdigest()

def write(p,v):
    Path(p).write_text(encode(v)+'\n',encoding='utf8')

def lines(p,items):
    with Path(p).open('x',encoding='utf8',newline='\n') as f:
        for x in items:
            f.write(encode(x)+'\n')

def peak():
    if os.name=='nt':
        buf=(ctypes.c_size_t*10)()
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),ctypes.byref(buf),ctypes.sizeof(buf)):
            return round(buf[1]/1048576,2)
    return None

def version(s):
    return md.version(s)

def quant(x,q=.95):
    return sorted(x)[int((len(x)-1)*q)] if x else None

def run(lane,generate,policy,versions,extras=(),setup=None,finish=None):
    start=clock()
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--run-id',required=True)
    args=parser.parse_args()
    out=args.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    os.chdir(out)
    home=out/'sandbox'
    home.mkdir()
    os.environ.update({k:str(home) for k in ('USERPROFILE','HOME','TEMP','TMP','HF_HOME','XDG_CACHE_HOME','APPDATA','LOCALAPPDATA')})
    os.environ.update(DO_NOT_TRACK='1',HF_HUB_OFFLINE='1',MLFLOW_DISABLE_TELEMETRY='true',
                      MLFLOW_ENABLE_SYSTEM_METRICS_LOGGING='false',AZURE_DEV_COLLECT_TELEMETRY='no',
                      OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
    item=next(i for i in json.loads((ROOT/'suite.json').read_text(encoding='utf8')) if i['id']==lane)
    sha=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    seed=int(hashof([args.run_id,lane])[:7],16)
    rng=random.Random(seed)
    env=dict(seed=seed,run=args.run_id,commit=sha,cpu=platform.processor(),os=platform.platform(),
             python=platform.python_version(),packages={d.name:d.version for d in md.distributions()},
             node=subprocess.check_output(['node','-v'],text=True).strip(),plan=digest(ROOT/'native/PLAN.md'),command='python -B run_all.py --stage full --id '+args.run_id)
    # Bind the inputs for the tested arm to the actual packaged resources.
    mapping={'01':['waza.exe'],'04':['src/intent/'],'05':['src/autoQA/'],'06':['model/']}
    for name,h in json.loads((ROOT/'native/resources.json').read_text()).items():
        if any(name.startswith(k) for k in mapping.get(lane,[])):
            with (LOCAL/name).open('rb') as f:
                assert hashlib.file_digest(f,'sha256').hexdigest()==h,name
    cases=list(generate(rng))
    data=[p for f,p,y in cases]
    gold=[y for f,p,y in cases]
    inputs=[dict(case_id=f'{lane}-{seed}-{i}',family_id=str(f),payload_sha256=hashof(p)) for i,(f,p,y) in enumerate(cases)]
    files={'inputs':'inputs.jsonl','ledger-of-scores':'scores.jsonl'}
    lines('inputs.jsonl',inputs)
    lines('private.jsonl',data)
    lines('oracle.jsonl',gold)
    env['families']=len(set(x['family_id'] for x in inputs))
    ctx=setup(data,env) if setup else {}
    env['setup_s']=clock()-start
    arms={}; observations={}; ledger=[]; regressions={}; aux=[]
    stats={}; good={}
    for arm in list('ASBC')+list(extras):
        folder=out/arm
        folder.mkdir()
        os.chdir(folder)
        batch=json.loads(encode(data))
        index=[dict(i,payload_sha256=hashof(p)) for i,p in zip(inputs,batch)]
        lines('order.jsonl',index)
        assert digest(Path('order.jsonl'))==digest(out/'inputs.jsonl')
        t=clock()
        rows=list(policy(batch,arm,ctx))
        took=clock()-t
        os.chdir(out)
        assert len(rows)==len(inputs)
        observations[arm]=rows
        ok=[]; errors=0; pending=0; false=0; missed=0; risks=0; positive=0
        for i,(r,y) in enumerate(zip(rows,gold)):
            pred=r['value']
            hold=lambda a:a in ('HOLD','WAIT','DENY','INVESTIGATE')
            if lane=='07':
                outcome='PENDING' if y is None else ('PASS' if abs(pred-y)<=5 else 'FAIL')
                if y is None: pending+=1
            else:
                outcome=('HOLD_OK' if hold(pred) else 'PASS') if y==pred else ('HOLD_BAD' if hold(pred) else 'FAIL')
                false+=int(hold(y) and not hold(pred))
                risks+=int(hold(y))
                missed+=int(not hold(y) and hold(pred))
                positive+=int(not hold(y))
            errors+=int(outcome in ('FAIL','HOLD_BAD'))
            ok.append(outcome in ('PASS','HOLD_OK'))
            rec=dict(**inputs[i],arm=arm,outcome=outcome,predicted=pred,actual=y)
            if lane=='07':rec.update(at=data[i]['at'],visible=data[i]['visible'],tolerance=5)
            (ledger if arm in item['comparison'] else aux).append(rec)
        arms[arm]=dict(inputs_sha256=digest(folder/'order.jsonl'),cases=len(ok),failures=errors,wall_s=took)
        stats[arm]=dict(**arms[arm],pending=pending,false_complete=false,risk=risks,overhold=missed,positive=positive,
                        cumulative_python_peak_MiB=peak())
        good[arm]=ok
        for base in 'AS':
            if base not in good or base==arm:continue
            key=base+'-'+arm
            regressions[key]={}
            for name,flag in [('wins',True),('losses',False)]:
                ids=[i for i,v in enumerate(ok) if v==flag and good[base][i]!=flag]
                regressions[key][name]=[dict(id=inputs[i]['case_id'],family=inputs[i]['family_id'],
                    before=observations[base][i]['value'],after=rows[i]['value'],expected=gold[i]) for i in ids]
                stats[arm][base+'_'+name]=len(ids)
    if finish:finish(data,gold,observations,env,ctx)
    lines(files['ledger-of-scores'],ledger)
    if aux:
        files['additional']='additional.jsonl'
        lines('additional.jsonl',aux)
    for j,k in enumerate(item['evidence']):
        files[k]=k+'.jsonl'
        lines(files[k],(dict(case_id=inputs[i]['case_id'],arm=a,record=r['trace'][j]) for a,rs in observations.items() for i,r in enumerate(rs)))
    limits=dict(deadline_s=1800,remote_inference=0,paid_calls=0,energy_and_review_cost=None,missing=0,
                elapsed_s=clock()-start,peak_MiB=peak(),arms=stats)
    for k,v in [('limits',limits),('environment',env),('regressions',dict(n=len(inputs),command=env['command'],pairs=regressions))]:
        files[k]=k+'.json'
        write(files[k],v)
    print(encode({a:[s['cases'],s['failures'],s['false_complete'],s['overhold']] for a,s in stats.items()}),flush=True)
    comps={k:dict(mode=item['required_modes'][k],version=v) for k,v in zip(item['combo'],versions())}
    if env.get('partial'):
        unfinished(out,lane,env['partial'])
    else:
        save(out,item,sha,comps,{a:arms[a] for a in item['comparison']},files)
