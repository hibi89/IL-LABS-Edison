"""CIMA 1.2. Search bounded team programs, never execute a generated expression."""
import argparse,json,random,sys,time
from pathlib import Path
import arena_data as pool
import engine,fresh,model,lab

# First member is the fixed designer team. No grading labels are passed to act().
ORDER=tuple(v+'-'+h for v in ('model','check') for h in ('retry','first','both','either','edge','proof')
            if (v,h)!=('check','proof'))
HELP=('specialists','direct','veto','both','either','quorum','deadline','block','urgent','openDirect','atLeastTwo','all')
SPACE={'order':ORDER,'help':HELP}
METHODS=('repair','shuffle','frugal')
HOME=Path(__file__).resolve().parent

def prior(root,live=False):
    source=root/'prior'
    p=json.loads((source/'plan.json').read_bytes())
    if p!=fresh.plan(pool.PIN):raise ValueError('order development plan')
    observations=[]
    for g in p['groups']:
        fresh.process(source,p,g)
        head,*rows=map(json.loads,(source/(g+'.jsonl')).read_bytes().splitlines())
        data=head['data']
        for j in range(0,32,4):
            batch=data[j:j+4]
            subset=[a for a in rows if a['role'] in pool.ROLE['order'] and a['ids'][0]==batch[0]['id']]
            if not any(a['role']=='return' for a in subset):
                path=root/('fill-'+g+str(j)+'.json')
                if live and not path.exists():
                    if (root/'STOP').exists():raise RuntimeError('pause')
                    with path.with_suffix('.attempt').open('x') as f:f.write('started')
                    r=model.ask('return',batch)
                    pool.check(r,'return',batch)
                    lab.publish(path,lab.encode(r))
                subset.append(json.loads(path.read_bytes()))
            observations+=expand(batch,subset,g+str(j)+'/',group=j//8)
    return observations

def expand(data,rows,prefix='',group=None):
    records=[]
    for j in range(0,len(data),4):
        batch=data[j:j+4]
        calls=[r for r in rows if r['ids'][0]==batch[0]['id']]
        task='order' if 'path' in batch[0] else 'help'
        if sorted(r['role'] for r in calls)!=sorted(pool.ROLE[task]):raise ValueError('roles')
        for r in calls:pool.check(r,r['role'],batch)
        for i,x in enumerate(batch):
            answers={r['role']:bool(r['values'][i]) for r in calls}
            costs={r['role']:[prefix+str(j)+':'+r['role'],r['tokens'],r['seconds']] for r in calls}
            if task=='order':
                gold=engine.oracle(x)
                fields={k:x[k] for k in ('bill','paid','approval','path')}
            else:
                # Separate fixture key, never passed to a role or the candidate.
                gold=bool(x['id']&4 and x['id']&3)
                fields={'text':x['text']}
            records.append(dict(id=prefix+str(x['id']),group=x.get('family',group),fields=fields,
                                answers=answers,costs=costs,gold=gold))
    return records

def act(task,key,x,ask):
    if task=='order':
        if x['bill']!=x['paid']:return False
        path=x['path']
        if key=='rule':return engine.guard(x)
        v,h=key.split('-')
        if (x['approval']==len(path) if v=='check' else ask('approval')):return True
        if h=='proof':return len(set(path))==1
        if h=='edge':return path[0]==path[-1]
        if h=='first' or path[0]!=path[-1]:return ask('history')
        if h=='retry':return ask('return')
        if h=='both':return ask('history') and ask('return')
        if h=='either':return ask('history') or ask('return')
    else:
        if key=='keywords':
            text=x['text']
            return any(s in text for s in ('오늘','금일','못','불가','안 돼')) and not any(s in text for s in ('해결했','끝났','괜찮','정상화'))
        direct=lambda:ask('triage')
        specialists=lambda:ask('open') and (ask('blocked') or ask('deadline'))
        if key=='specialists':return specialists()
        if key=='direct':return direct()
        if key=='veto':return direct() and ask('open')
        if key=='both':return specialists() and direct()
        if key=='either':return specialists() or direct()
        if key=='quorum':return ask('open') and sum([direct(),ask('blocked'),ask('deadline')])>=2
        if key=='deadline':return ask('open') and ask('deadline')
        if key=='block':return ask('open') and ask('blocked')
        if key=='urgent':return direct() or ask('blocked') or ask('deadline')
        if key=='openDirect':return ask('open') and (direct() or ask('blocked') or ask('deadline'))
        if key=='atLeastTwo':return sum([ask('open'),ask('blocked'),ask('deadline'),direct()])>=2
        if key=='all':return ask('open') and ask('blocked') and ask('deadline')
    raise ValueError('unknown program')

def score(task,key,records,details=False):
    trace=[];used={};fp=fn=leaks=0
    for row in records:
        votes={}
        def ask(role):
            batch,t,s=row['costs'][role]
            used[batch]=(t,s)
            votes[role]=row['answers'][role]
            return votes[role]
        raw=act(task,key,row['fields'],ask)
        safe=(raw and engine.guard(row['fields'])) if task=='order' else raw
        gold=row['gold']
        fp+=int(raw and not gold);fn+=int(not raw and gold)
        leaks+=int(safe and not gold)
        if details:trace.append(dict(id=row['id'],raw=raw,safe=safe,gold=gold,votes=votes,fields=row['fields']))
    result=dict(key=key,n=len(records),fp=fp,fn=fn,correct=len(records)-fp-fn,leaks=leaks,
        calls=len(used),tokens=sum(t for t,s in used.values()),seconds=round(sum(s for t,s in used.values()),3))
    if details:result['trace']=trace
    return result

def rank(task,r):
    # A false order release or a missed urgent case costs three ordinary errors.
    risk,other=(r['fp'],r['fn']) if task=='order' else (r['fn'],r['fp'])
    return (3*risk+other,risk,r['tokens'],r['calls'],r['key'])

def evolve(task,records,carry=True,seed=722,adapt=True):
    history=[];parent=SPACE[task][0];strategy='repair'
    for rnd in range(4):
        valid=[x for x in records if x['group']==rnd]
        train=[x for x in records if x['group']!=rnd]
        if not valid or not train:raise ValueError('split')
        if not carry:parent=SPACE[task][0];strategy='repair'
        memory={}
        def evaluate(k):
            if k not in memory:memory[k]=score(task,k,train)
            return memory[k]
        paths=[]
        for method in METHODS:
            rng=random.Random(str(seed)+task+str(rnd)+method)
            keys=[parent]
            quota=4 if not adapt else (6 if method==strategy else 3)
            while len(keys)<quota:
                best=min(map(evaluate,keys),key=lambda s:rank(task,s))
                remaining=[k for k in SPACE[task] if k not in keys]
                if method=='shuffle':nxt=rng.choice(remaining)
                else:
                    if task=='help':
                        priority=(['direct','block','deadline','veto'] if method=='frugal' else
                            ['openDirect','either','urgent','atLeastTwo'] if best['fn'] else
                            ['both','quorum','veto','all'])
                    else:
                        priority=(['check-edge','model-proof','check-first','check-retry'] if method=='frugal' else
                            ['model-proof','check-both','check-first','model-both'] if best['fp'] else
                            ['check-either','check-retry','model-either','model-proof'])
                    nxt=next((k for k in priority if k in remaining),rng.choice(remaining))
                keys.append(nxt)
            attempts=list(map(evaluate,keys))
            pick=min(attempts,key=lambda s:rank(task,s))['key']
            paths.append(dict(method=method,quota=quota,attempts=attempts,validation=score(task,pick,valid)))
        # Strategy gets first tie break only after quality and cost.
        winner=min(paths,key=lambda p:(rank(task,p['validation'])[:-1],p['method']!=strategy))
        champion=winner['validation']['key']
        history.append(dict(round=rnd+1,parent=parent,method=winner['method'],champion=champion,paths=paths))
        parent=champion;strategy=winner['method']
    return dict(champion=parent,history=history)

def select(task,dev):
    a=evolve(task,dev);b=evolve(task,dev,False)
    return dict(dev=engine.digest(dev),carry=a,reset=b,even=evolve(task,dev,adapt=False),
        methods={path['method']:path['validation']['key'] for path in a['history'][-1]['paths']})

def seal(root,live=False):
    dev={'order':prior(root,live),'help':expand(*pool.collect(root,'help','dev'))}
    plan=dict(version='1.2',source=engine.digest([(HOME/f).read_text(encoding='utf8') for f in
        ('arena.py','arena_data.py','model.py','engine.py','fresh.py')]),model=pool.PIN,
        selection={t:select(t,d) for t,d in dev.items()})
    lab.publish(root/'selection.json',lab.encode(plan),not live)
    return plan,dev

def run(root,live=False):
    if live:pool.local()
    plan,dev=seal(root,live)
    out={}
    for task in SPACE:
        data,rows=pool.collect(root,task,'test',live,engine.digest(plan))
        test=expand(data,rows)
        p=plan['selection'][task]
        fixed=SPACE[task][0];selected=p['carry']['champion']
        control='rule' if task=='order' else 'keywords'
        keys=list(dict.fromkeys([fixed,selected,p['reset']['champion'],p['even']['champion'],*p['methods'].values(),control]+(['direct'] if task=='help' else [])))
        scores={k:score(task,k,test,True) for k in keys}
        a=scores[fixed];b=scores[selected]
        gain=[];loss=[]
        for x,y in zip(a['trace'],b['trace']):
            if x['raw']!=y['raw']:(gain if y['raw']==y['gold'] else loss).append(x['id'])
        out[task]=dict(fixed=fixed,selected=selected,control=control,scores=scores,gain=gain,loss=loss,
            devscores={k:score(task,k,dev[task]) for k in keys},actual=[len(rows),sum(r['tokens'] for r in rows),round(sum(r['seconds'] for r in rows),3)])
    return dict(plan=plan,tasks=out)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--live',action='store_true')
    args=p.parse_args()
    result=run(args.root,args.live)
    for task,t in result['tasks'].items():
        print(task,t['actual'],t['selected'],[(k,r['correct'],r['fp'],r['fn'],r['tokens']) for k,r in t['scores'].items()])
