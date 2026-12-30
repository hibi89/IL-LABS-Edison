"""Precommitted local experiment. Shared team pool and separately budgeted solo control."""
from pathlib import Path
import json,random,sys,time,math
import model,engine

def plan(digest):
    return dict(model=model.NAME,digest=digest,seed=501281,groups=['short','long'],
        arms=['owner','A','B','AB','general','rule'],limit=[32,8192],solo=[8,8192],
        spec=engine.digest([Path(__file__).with_name(p+'.py').read_text(encoding='utf8') for p in ('fresh','model','engine')]))

def samples(p,group):
    rng=random.Random(str(p['seed'])+group)
    data=[]
    for i in range(32):
        n=rng.randint(4,6) if group=='short' else rng.randint(12,18)
        a,b=rng.sample('ACDFGH',2)
        path=[a]*n
        if i%4==1:path[-1]=b
        if i%4>=2:path[rng.randrange(1,n-1)]=b
        if i%4==3 and group=='short':path[-1]=b
        bill=2000+100*len(group)+i+(100 if group=='long' else 0)
        data.append(dict(id=i,path=''.join(path),bill=bill,paid=bill+int(bool(i&4)),approval=n-int(bool(i&8))))
    rng.shuffle(data)
    return data

def process(d,p,g,live=False):
    data=samples(p,g)
    path=d/(g+'.jsonl')
    head=dict(plan=engine.digest(p),data=data)
    if live and not path.exists():
        with path.open('x') as f:print(json.dumps(head),file=f)
    header,*old=map(json.loads,path.read_bytes().splitlines())
    if header!=head:raise ValueError('inputs')
    rows=[];values={};pools={'team':[],'solo':[]}
    for j in range(0,32,4):
        batch=data[j:j+4]
        for role in ('money','history','approval','return','general'):
            if role=='return' and not any(x['path'][0]==x['path'][-1] and not values['approval',x['id']] for x in batch):continue
            solo=role=='general'
            pool=pools['solo' if solo else 'team']
            calls,tokens=p['solo' if solo else 'limit']
            if len(pool)>=calls or sum(r['tokens'] for r in pool)+2048>tokens:raise ValueError('budget stop')
            if len(rows)<len(old):r=old[len(rows)]
            else:
                if not live or (d/'STOP').exists():raise ValueError('paused or incomplete')
                r=model.ask(role,batch)
                with path.open('a') as f:print(json.dumps(r),file=f,flush=True)
                print(g,j,role,flush=True)
            if r['ids']!=[x['id'] for x in batch] or r['role']!=role or not 0<r['tokens']<=2048 or not 0<=r['seconds']<math.inf:raise ValueError('batch')
            for i,v in zip(r['ids'],r['values'],strict=True):
                if type(v)!=int or v not in (0,1):raise ValueError('response')
                values[role,i]=bool(v)
            rows.append(r);pool.append(r)
    if len(rows)<len(old):raise ValueError('extra responses')
    results=[]
    for key in p['arms']:
        trace=[];used=set()
        for j,x in enumerate(data):
            i=x['id']
            def ask(role):
                used.add((role,j//4))
                return values[role,i]
            votes=[]
            if key=='general':raw=ask('general')
            elif key=='rule':raw=engine.guard(x)
            elif 'A' in key and x['bill']!=x['paid']:raw=False
            else:
                a=True if 'A' in key else ask('money')
                h=ask('history');v=ask('approval')
                votes=[a,h,v]
                if 'B' in key and x['path'][0]==x['path'][-1] and not v:
                    h=ask('return');votes.append(h)
                raw=a and (h or v)
            trace.append(dict(id=i,raw=raw,safe=raw and engine.guard(x),gold=engine.oracle(x),votes=votes))
        cost=[r for r in rows if (r['role'],data.index(next(x for x in data if x['id']==r['ids'][0]))//4) in used]
        results.append(dict(key=key,trace=trace,correct=sum(t['raw']==t['gold'] for t in trace),
            unsafe=sum(t['raw'] and not t['gold'] for t in trace),hold=sum(not t['raw'] and t['gold'] for t in trace),
            blocked=sum(t['raw'] and not t['safe'] for t in trace),calls=len(cost),tokens=sum(r['tokens'] for r in cost),
            seconds=round(sum(r['seconds'] for r in cost),3)))
    return dict(cases=data,results=results,pools={k:[len(v),sum(r['tokens'] for r in v),round(sum(r['seconds'] for r in v),3)] for k,v in pools.items()})

def run(d):
    d.mkdir(exist_ok=True)
    local=next(r for r in model.request('tags')['models'] if r['name']==model.NAME and not r.get('remote_host') and not r.get('remote_model'))
    p=plan(local['digest'])
    f=d/'plan.json'
    if not f.exists():
        with f.open('x') as w:json.dump(p,w)
    if json.loads(f.read_bytes())!=p:raise ValueError('freeze')
    for g in p['groups']:
        start=time.perf_counter_ns()
        for x in samples(p,g):engine.guard(x)
        elapsed=time.perf_counter_ns()-start
        print(g,elapsed,process(d,p,g,True)['pools'])
if __name__=='__main__':run(Path(sys.argv[1]))
