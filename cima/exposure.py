"""After the failure of disagreement-only sampling, try query selection by input coverage."""
from collections import Counter
from pathlib import Path
import random,argparse
import engine,lab,rules_bench as tasks,spark_rules as rules

TAGS=('random','active','novel','coverage','mixed')
def signatures(bank,n):
    values=[bits for bits,_ in bank.values()]
    return [sum((b>>i&1)<<j for j,b in enumerate(values)) for i in range(n)]

def novel(sig,known,n,seed,method):
    rng=random.Random(seed)
    have={s for i,s in enumerate(sig) if known>>i&1}
    todo=[i for i in range(len(sig)) if not known>>i&1]
    freq=Counter(sig[i] for i in todo)
    rem=Counter(sig[i] for i in range(len(sig)) if known>>i&1)
    order=[]
    while len(order)<n:
        def score(i):
            v=sig[i]
            distance=min((v^s).bit_count() for s in have)
            if method=='coverage':return (v not in have,freq[v]/(1+rem[v]),distance,rng.random())
            return (distance,freq[v]/(1+rem[v]),rng.random())
        i=max(todo,key=score)
        order.append(i);todo.remove(i);have.add(sig[i]);rem[sig[i]]+=1
    return order

def run_policy(bank,sig,feedback,seed,method):
    """Only the selected 52 rows pass through feedback. No oracle in the learner."""
    got=gold=0;rounds=[];full=(1<<len(sig))-1
    pick=list(range(12))
    for j in range(6):
        for i in pick:
            if got>>i&1:raise ValueError('duplicate query')
            got|=1<<i
            if feedback(i):gold|=1<<i
        program,count=rules.synthesize(bank,got,gold)
        rounds.append(dict(program=program,expanded=count,labels=got.bit_count(),picked=pick,
                           distinct=len({v for i,v in enumerate(sig) if got>>i&1})))
        if j==5:break
        state=seed*7+j
        rest=[i for i in range(len(sig)) if not got>>i&1]
        if method=='random':pick=random.Random(state).sample(rest,8)
        elif method=='active':pick=rules.disagreement(bank,got,gold,full^got,state)[:8]
        elif method in ('coverage','novel'):pick=novel(sig,got,8,state,method)
        elif method=='mixed':
            spread=novel(sig,got,4,state,'coverage')
            pick=spread+random.Random(state).sample([i for i in rest if i not in spread],4)
        else:raise ValueError('bad method')
    return rounds

def run(task,seed,methods=TAGS):
    pool=tasks.make(task,seed,'pool',192)
    bank=rules.compile_rows(pool)
    sig=signatures(bank,len(pool))
    programs={tag:run_policy(bank,sig,lambda i:tasks.oracle(task,pool[i]),seed,tag) for tag in methods}
    # No access to final inputs, even for unsupervised selection, until all models are frozen.
    for split,n in [('blind',512),('shift',160)]:
        batch=tasks.make(task,seed,split,n)
        labels=sum(int(tasks.oracle(task,x))<<i for i,x in enumerate(batch))
        data=rules.compile_rows(batch);mask=(1<<n)-1
        for rounds in programs.values():
            for r in rounds:
                pred,units=rules.execute(r['program'],data,mask)
                r[split]=dict(rules.confusion(pred,labels,mask),units=units)
    return dict(task=task,seed=seed,programs=programs)

def summarize(rows,task,tag):
    results={}
    for split in ('blind','shift'):
        stages=[]
        for j in range(6):
            records=[r['programs'][tag][j] for r in rows if r['task']==task]
            counts={k:sum(r[split][k] for r in records) for k in ('n','correct','fp','fn','units')}
            counts.update(loss=3*counts['fp']+counts['fn'],distinct=sum(r['distinct'] for r in records))
            stages.append(counts)
        results[split]=stages
    return results

def choose(data):
    def quality(series):
        # Priority to terminal score; cumulative loss breaks ties, then inspection units.
        q=series['blind']
        return (q[-1]['loss'],sum(a['loss'] for a in q),q[-1]['units'])
    return {t:min(options,key=lambda k:quality(options[k])) for t,options in data.items()}

def prepare(path,write=False):
    rows=[run(t,i) for t in ('order','queue') for i in range(41,61)]
    data={t:{tag:summarize(rows,t,tag) for tag in TAGS} for t in ('order','queue')}
    src=engine.digest([Path(f).read_text(encoding='utf8') for f in (__file__,tasks.__file__,rules.__file__)])
    plan=dict(development=data,selected=choose(data),source=src,evidence=engine.digest(rows),
              confirmation=[121,150],criterion='strictly fewer weighted errors than random on blind and no extra shift errors per task')
    lab.publish(path/'coverage-plan.json',lab.encode(plan),not write)
    return plan

def confirm(path,write=False):
    plan=prepare(path)
    rows=[run(t,i) for t in ('order','queue') for i in range(121,151)]
    data={t:{tag:summarize(rows,t,tag) for tag in TAGS} for t in ('order','queue')}
    result=dict(selection=plan['selected'],observations=engine.digest(rows),scores=data,passed={})
    for t,k in plan['selected'].items():
        s=data[t][k];r=data[t]['random']
        result['passed'][t]=s['blind'][-1]['loss']<r['blind'][-1]['loss'] and s['shift'][-1]['loss']<=r['shift'][-1]['loss']
    lab.publish(path/'coverage.json',lab.encode(result),not write)
    return result

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('path',type=Path)
    cli.add_argument('action',choices=['prepare','confirm','verify'])
    a=cli.parse_args()
    if a.action=='prepare':
        result=prepare(a.path,True)
        print(result['selected'])
        panels=result['development']
    else:
        result=confirm(a.path,a.action=='confirm')
        print(result['passed'])
        panels=result['scores']
    for t,rows in panels.items():
        for k,v in rows.items():
            print(t,k,[x['correct'] for x in v['blind']],v['blind'][-1]['fp'],v['shift'][-1]['correct'])
