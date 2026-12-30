"""Learn policy changes without reading the scenario. Distinguish unanswerable requests."""
import argparse,random,sys
from pathlib import Path
import engine,lab,apprentice as g
from batch_change import oracle

SCENARIOS=('any','retain','added','both','front','bothFront','back','remove','group','unknown')
def truth(name,row):
    if not oracle(row):return False
    a,b,c,d=row
    p=[b.index(x) for x in a if x not in c]
    q=[b.index(x) for x in d]
    r=[a.index(x) for x in c]
    ordered=p==sorted(p)
    extra=q==sorted(q)
    front=max(q)<min(p,default=len(b))
    if name=='any':return True
    if name=='retain':return ordered
    if name=='added':return extra
    if name=='both':return ordered and extra
    if name=='front':return front
    if name=='bothFront':return ordered and extra and front
    if name=='back':return min(q)>max(p,default=-1)
    if name=='remove':return r==sorted(r)
    if name=='group':return max(q)-min(q)+1==len(q)
    if name=='unknown':return b[0]%2==0
    raise ValueError(name)

def hidden(seed,count):
    rng=random.Random(f'trial-G{seed}')
    out=[]
    for i in range(count):
        k=rng.randint(2,8)
        a=rng.sample(range(-500,0),k+rng.randrange(11))
        c=rng.sample(a,k);d=rng.sample(range(100,400),k)
        if i%3==0:c.sort(key=a.index)
        l=[x for x in a if x not in c];r=d[:]
        if i%4==0:r.reverse()
        if i%5==0:l.reverse()
        j=rng.randint(0,len(l));b=l[:j]+r+l[j:]
        if i%3==1:rng.shuffle(b)
        if i%3==2:b=r+l
        if i%7==0:b=l+r
        out.append((a,b,c,d))
    return out

def trial(seed):
    pool=g.make(seed,160);out={}
    for name in SCENARIOS:
        rows={}
        for mode,limit in [('basic',0),('random',3),('split',3)]:
            log=[]
            def grade(x):
                log.append(engine.digest(x))
                return truth(name,x)
            v=g.learn(pool,grade,seed,'random' if mode=='random' else 'split',limit)
            if len(log)!=v['asked'] or len(log)>12:raise ValueError('budget')
            rows[mode]=v
        out[name]=rows
    tests=hidden(seed,240)
    if set(map(engine.digest,pool))&set(map(engine.digest,tests)):raise ValueError('leak')
    for name,methods in out.items():
        gold=[truth(name,x) for x in tests]
        for mode,v in methods.items():
            pred=[g.decide(v['team'],x) for x in tests]
            fp=sum(y is True and not t for y,t in zip(pred,gold))
            fn=sum(y is False and t for y,t in zip(pred,gold))
            hold=pred.count(None)
            v.update(n=len(tests),fp=fp,fn=fn,hold=hold,loss=3*fp+fn+hold)
            if seed not in (601,701):v.pop('history')
    return out

def study(seeds):
    rows=[]
    for i in seeds:
        rows.append(trial(i))
        if i%10==0:print(i,flush=True)
    def sumstats(names):
        return {m:{k:sum(row[name][m][k] for row in rows for name in names)
                     for k in ('n','fp','fn','hold','loss','asked')} for m in rows[0]['any']}
    detail={name:sumstats([name]) for name in SCENARIOS}
    main=sumstats(SCENARIOS[:-1])
    print(main,flush=True)
    print('unknown',detail['unknown'],flush=True)
    print('split',[(n,d['split']['fp'],d['split']['fn'],d['split']['hold']) for n,d in detail.items()])
    ok=all(main['split']['loss']<main[k]['loss'] and main['split']['fp']<=main[k]['fp'] for k in ('random','basic'))
    return dict(main=main,detail=detail,rows=rows,passed=ok)

def plan(root,write=False):
    record=dict(code=engine.digest([Path(f).read_text(encoding='utf8') for f in (__file__,g.__file__,sys.modules[oracle.__module__].__file__)]),
                seeds=[701,740],bound=12,criteria='lower combined 3FP+FN+hold and no more FP than both controls on 9 known policies; unknown reported separately')
    lab.publish(root/'g-plan.json',lab.encode(record),not write)
    return record

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('root',type=Path);cli.add_argument('action',choices=['dev','freeze','run','verify'])
    args=cli.parse_args()
    if args.action=='dev':study(range(601,611))
    elif args.action=='freeze':print(engine.digest(plan(args.root,True)))
    else:
        lock=plan(args.root)
        result=study(range(701,741))
        result.update(version=engine.digest(lock))
        print('passed',result['passed'])
        lab.publish(args.root/'g-result.json',lab.encode(result),args.action=='verify')
