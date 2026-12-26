"""Optional recapture from local exports of the three pinned public repos.
Never run a file directly from a development checkout or from an argument in a case.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha1
import os, subprocess, sys, json, shutil, platform, argparse
from common import ROOT,read,put,put_rows,fingerprint,digest
import cases,policies
sys.dont_write_bytecode=True

def isolate(src,sandbox):
    for family,meta in read(ROOT/'design/sources.json').items():
        for name,expected in meta["files"].items():
            target=sandbox/family/name
            data=(src/family/name).read_bytes()
            blob=sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
            if blob!=expected: raise ValueError(f'File differs from the pinned blob: {family}/{name}')
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as f: f.write(data)

def capture(source,out):
    if out.exists(): raise FileExistsError('Choose a fresh destination')
    config=read(ROOT/'design/plan.json')
    dest=out.resolve()
    source=source.resolve()
    if dest.is_relative_to(source): raise ValueError('Output must be outside the sources')
    node=shutil.which('node')
    if not node: raise RuntimeError('Only the optional recapture needs Node.js')
    env={k:os.environ[k] for k in ('PATH','SYSTEMROOT','WINDIR','TEMP','TMP') if k in os.environ}
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        isolate(source,tmp)
        sys.path[:0]=[str(tmp/'ml'),str(tmp/'q')]
        from benchmarks.operations import START,sample,snapshot,split
        from benchmarks.later import CUTOFF,END
        from benchmarks.hidden_shift import diagnostic
        from sovia_ml.operations import Advisor
        from examples.sqlite_pilot import ledger
        assert START+3600*config['first_hour']==CUTOFF and START+3600*config['end_exclusive']==END
        def raw(data):
            res=ledger(data,distinct_by_amount=False)
            return str(res['net']) if res['state']=='ok' else 'HOLD'
        # Build payloads and references separately. Only payloads go to the two arms.
        inputs={}; truth=[]
        for k,scope,x,y in cases.all_cases():
            if k in inputs: raise ValueError('Duplicate scenario')
            inputs[k]=x
            truth.append(dict(id=k,group=scope,input_hash=fingerprint(x),value=y))
        calls={k:x for k,x in inputs.items() if k.startswith('CALL-')}
        r=subprocess.run([node,str(ROOT/'voice.mjs'),str(tmp/'v/dialog.mjs')],cwd=tmp,
           input=json.dumps(calls),text=True,capture_output=True,check=True,timeout=20,env=env)
        voice=json.loads(r.stdout)
        a,b=[],[]
        for k,x in inputs.items():
            context=dict(id=k,input_hash=fingerprint(x))
            if k in calls:
                base,test=voice[k]
            else:
                base={'value':raw(x)}
                test={'value':policies.receipt_adapter(x,raw)}
            a.append(dict(**context,**base));b.append(dict(**context,**test))
        ml=[];labels=[]
        for seed in [config['legacy_seed']]+config['evaluation_seeds']:
            scope,rows=sample('nebius',seed,800)
            (train,later,_),_=split(rows,scope,CUTOFF,END,END+1)
            model=Advisor(train,scope,CUTOFF)
            for row in sorted(later,key=lambda r:r['at']):
                q=snapshot(row)
                s=model.score(q,q['at'])
                pred=s['baseline'] if s['candidate'] is None else s['candidate']
                key=str(seed)+'-'+row['case_id']
                ml.append(dict(seed=seed,id=key,at=q['at']-CUTOFF,kind=q['kind'],input_hash=fingerprint(q),
                               pred=pred,reason=s['reason'],simple=s['baseline']))
                available=row['available_at']
                ok=available is not None and available<END
                labels.append(dict(id=key,actual=row['outcome'] if ok else None,
                                   visible=available-CUTOFF if ok else None))
        diag=diagnostic()
        dest.mkdir(parents=True)
        put_rows(dest/'inputs.jsonl', [dict(id=k,payload=x) for k,x in inputs.items()])
        for k,data in [('truth',truth),('A',a),('B',b),('forecasts',ml),('outcomes',labels)]:
            put_rows(dest/(k+'.jsonl'),data)
        put(dest/'control.json',diag)
        put(dest/'manifest.json',dict(python=platform.python_version(),
            node=subprocess.check_output([node,'--version'],text=True,cwd=tmp,env=env).strip(),
            inputs={f.name:digest(f) for f in sorted(dest.iterdir())},
            source_files=digest(ROOT/'design/sources.json'),plan=digest(ROOT/'design/plan.json'),
            code={f:digest(ROOT/f) for f in ['capture.py','cases.py','voice.mjs','policies.py','common.py']}))
        print(f'{len(truth)} paired cases / {len(ml)} forecasts / control {diag}')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('destination',type=Path)
    args=p.parse_args()
    capture(args.source,args.destination)
