"""Freeze selection before blind generation. Never feed a blind result to selection."""
import model,evidence,engine
from pathlib import Path
import json,sys,random,time
def freeze(pilot):
    sample=evidence.replay(pilot)
    def rank(x):return (x['unsafe'],x['hold'],x['calls'],x['tokens'],x['key'])
    return dict(rule='min(unsafe,hold,batches,tokens,key) excluding deterministic control',n=32,
                candidate=min(sample['results'][:-1],key=rank)['key'],model=sample['digest'],
                seed=82751,source=engine.digest(sample),
                spec=engine.digest({p:Path(__file__).with_name(p).read_text(encoding='utf8') for p in ('trial.py','engine.py','model.py','evidence.py')}))
def inputs(plan):
    return [dict(x,id=i) for i,x in enumerate(engine.generate(plan['seed'],'blind',plan['n']))]
def run(dir):
    d=Path(dir);d.mkdir(exist_ok=True)
    p=freeze(d/'pilot.jsonl')
    f=d/'freeze.json'
    if not f.exists():
        with f.open('x') as w:json.dump(p,w)
    if json.loads(f.read_bytes())!=p:raise ValueError('changed plan')
    local=next(x for x in model.request('tags')['models'] if x['name']==model.NAME)
    if local['digest']!=p['model'] or local.get('remote_host') or local.get('remote_model'):raise ValueError('model mismatch')
    data=inputs(p);file=d/'blind.jsonl'
    head=dict(model=model.NAME,digest=p['model'],cases=data,plan=engine.digest(p))
    rows=[]
    if file.exists():
        h,*rows=map(json.loads,file.read_text().splitlines())
        if h!=head:raise ValueError('header mismatch')
    else:
        with file.open('x') as log:print(json.dumps(head),file=log)
    tasks=[(r,data[j:j+4]) for j in range(0,len(data),4) for r in model.roles]
    for prev,(role,batch) in zip(rows,tasks):
        if prev['role']!=role or prev['ids']!=[x['id'] for x in batch]:raise ValueError('partial mismatch')
    with file.open('a') as log:
        for role,batch in tasks[len(rows):]:
            if (d/'STOP').exists():return
            row=model.ask(role,batch)
            print(json.dumps(row),file=log,flush=True)
            if role=='return':print('finished',batch[-1]['id']+1,flush=True)
    print(check(d)['actual_calls'])
def check(d):
    p=freeze(d/'pilot.jsonl')
    if p!=json.loads((d/'freeze.json').read_bytes()):raise ValueError('freeze')
    return evidence.replay(d/'blind.jsonl',inputs(p),p)
if __name__=='__main__':run(sys.argv[1])
