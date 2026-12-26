from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import itertools
sys.path.insert(0,str(SRC/'ml'))
from benchmarks.operations import sample,snapshot,split
from benchmarks.later import CUTOFF,END
from sovia_ml.operations import Advisor

def generate(rng):
    for seed in rng.sample(range(30000,99000),2):
        scope,rows=sample('nebius',seed,800)
        (train,later,_),_=split(rows,scope,CUTOFF,END,END+1)
        model=Advisor(train,scope,CUTOFF)
        base=[]
        for row in sorted(later,key=lambda r:r['at']):
            q=snapshot(row)
            s=model.score(q,q['at'])
            base.append((row,s['baseline'] if s['candidate'] is None else s['candidate'],s['candidate'] is None))
        kind=sorted(set(r['kind'] for r,_,_ in base))[0]
        for profile in ['steady','all','burst','toggle','type','ramp','late']:
            for j,(r,pred,fallback) in enumerate(base):
                shift=dict(steady=0,all=8,burst=8*(60<=j<160),toggle=8*((j//10)%2),
                   type=8*(r['kind']==kind),ramp=min(8,j//30),late=8*(j>=111 and r['kind']!=kind))[profile]
                v=r['available_at']
                if profile=='late' and v is not None:
                    v+=int(60*(r['outcome']+shift))
                    if j>=len(base)-24:v=END
                ok=v is not None and v<END
                y=r['outcome']+shift if ok else None
                yield str(seed)+'-'+r['case_id'],dict(seed=seed,profile=profile,idx=j,kind=r['kind'],at=r['at'],
                      base=pred,skip=fallback,visible=v if ok else None),y

def adjust(history,a):
    if a=='A' or len(history)<20:return 0
    h=history[-20:]
    x,y=statistics.median(h[:10]),statistics.median(h[10:])
    if a!='S' and (x*y<=0 or min(abs(x),abs(y))<2):return 0
    return min(10,max(-10,statistics.median(h)))

def replay(rows,a,releases):
    events=iter(sorted(set(releases)))
    event=next(events,None)
    history={}
    for p in rows:
        while event and event[0]<p['at']:
            t,j,k,e=event
            history.setdefault(k if a=='C' else '*',[]).append(e)
            event=next(events,None)
        h=history.get(p['kind'] if a=='C' else '*',[])
        change=0 if p['skip'] else adjust(h,a)
        yield p['base'] if p['skip'] else max(1,p['base']+change),len(h)

def batches(data):
    offset=0
    for key,g in itertools.groupby(data,lambda p:(p['seed'],p['profile'])):
        rows=list(g)
        yield key,offset,rows
        offset+=len(rows)

def setup(data,env):
    actual=[json.loads(line) for line in Path('oracle.jsonl').read_text().splitlines()]
    streams={}
    for key,i,rows in batches(data):
        streams[key]=[(p['visible'],j,p['kind'],actual[i+j]-p['base']) for j,p in enumerate(rows) if p['visible'] is not None]
    return streams

def policy(batch,a,ctx):
    for key,i,rows in batches(batch):
        for p,(pred,n) in zip(rows,replay(rows,a,ctx[key])):
            yield dict(value=pred,trace=[dict(seed=key[0],profile=key[1]),dict(at=p['at'],visible=p['visible'],history=n),
                           dict(change=pred-p['base'],baseline=p['base'])])

def measure(err):
    ab=list(map(abs,err))
    return dict(mae=statistics.mean(ab),median=statistics.median(ab),p95=quant(ab),
        under=sum(e>5 for e in err),over=sum(e< -5 for e in err),n=len(err))

def finish(data,gold,obs,env,ctx):
    os.environ['MLFLOW_ALLOW_FILE_STORE']='true'
    os.environ['MLFLOW_DISABLE_AGENT_HINT']='true'
    t=clock()
    import mlflow
    from mlflow import MlflowClient
    uri=(Path.cwd()/'track').as_uri()
    mlflow.set_tracking_uri(uri)
    client=MlflowClient(tracking_uri=uri)
    exp=client.create_experiment('local',artifact_location=(Path.cwd()/'art').as_uri())
    parent=client.create_run(exp,tags={'data':digest(Path('inputs.jsonl')),'source':env['commit']}).info.run_id
    env['init_s']=clock()-t
    records=[];store=read=on=0
    for key,i,rows in batches(data):
        for a,allrows in obs.items():
            t=clock()
            rerun=list(replay(rows,a,ctx[key]))
            on+=clock()-t
            values=allrows[i:i+len(rows)]
            assert [x['value'] for x in values]==[v for v,n in rerun]
            assert list(replay(rows,a,list(reversed(ctx[key]))+ctx[key][:2]))==rerun
            errors=[(p,y-v['value']) for p,y,v in zip(rows,gold[i:],values) if y is not None]
            scores=measure([e for p,e in errors])
            t=clock()
            rid=client.create_run(exp,tags={'mlflow.parentRunId':parent,'seed':str(key[0]),'profile':key[1],'policy':a}).info.run_id
            client.log_metric(rid,'mae',scores['mae'])
            client.log_metric(rid,'mature',scores['n'])
            client.set_terminated(rid)
            store+=clock()-t
            t=clock()
            retrieved=client.get_run(rid)
            assert abs(retrieved.data.metrics['mae']-scores['mae'])<1e-8
            read+=clock()-t
            records.append(dict(arm=a,profile=key[1],seed=key[0],run_id=rid,metrics=scores,
                types={k:measure([e for p,e in errors if p['kind']==k]) for k in set(p['kind'] for p,e in errors)},
                remaining=measure([e for p,e in errors if p['idx']>=160]) if key[1]=='burst' else None))
            for r in values:r['trace'][0]['id']=rid
    client.set_terminated(parent)
    # Interrupted local writer. Discard invalid checkpoint and replay the last good plan.
    t=clock()
    good=dict(plan=env['plan'],prediction=[r['value'] for r in obs['C']])
    write('last.json',good)
    rc=subprocess.run([sys.executable,'-c',"import os;open('stage.json','w').write('{');os._exit(29)"]).returncode
    assert rc==29
    def restore(d):
        if d.get('plan')!=env['plan'] or len(d.get('prediction',[]))!=len(data):
            return json.loads(Path('last.json').read_text())
        return d
    try:stage=json.loads(Path('stage.json').read_text())
    except ValueError:stage={}
    for fault in [stage,dict(good,plan='wrong'),dict(plan=env['plan'])]:
        assert restore(fault)['prediction']==[r['value'] for r in policy(data,'C',ctx)]
    env.update(recovery_s=clock()-t,store_s=store,read_s=read,on_replay_s=on,tracking=records,parent=parent,
        bytes=sum(f.stat().st_size for f in Path('track').rglob('*') if f.is_file()))

if __name__=='__main__':
    run('07',generate,policy,lambda:[version('mlflow-skinny')],setup=setup,finish=finish)
