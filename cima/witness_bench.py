"""G2 tests unseen rules and treats a hold as a real productivity cost."""
import argparse,sys,random
from pathlib import Path
import lab,engine,witness,apprentice as g,apprentice_bench as bench
from batch_change import oracle
EXTRA=('unknown','threshold','capacity','rare','suffix')

def answer(policy,row):
    if policy=='threshold':return min(row[1])>0
    if policy=='capacity':return len(row[0])<=6
    if policy=='rare':return 17 not in row[1]
    if policy=='suffix':return row[1][-1]%3==0
    return bench.truth(policy,row)

def hidden(seed):
    pool=g.make(seed+9000,240)
    # Preserve frequent positive inputs while changing range and occurrence of value 17.
    out=[]
    for i,row in enumerate(pool):
        offset=(0,137,-67,0)[i%4]
        if i%7==0:offset=17-row[1][0]
        out.append(tuple([n+offset for n in x] for x in row))
    return out

def trial(seed):
    pool=g.make(seed,160)
    out={}
    for name in bench.SCENARIOS[:-1]+EXTRA:
        out[name]={}
        for method in ('split','random','check'):
            log=[]
            def grade(x):
                log.append(engine.digest(x))
                return answer(name,x)
            fit=witness.recommend(pool,grade,seed,method)
            if len(log)>12 or len(log)!=fit['asked']:raise ValueError('budget')
            out[name][method]=dict(team=fit['team'],asked=fit['asked'],seen=log,
                reason=fit.get('reason',''),history=fit if seed==801 else None)
    tests=hidden(seed)
    fingerprints=set(map(engine.digest,tests))
    for name,methods in out.items():
        gold=[answer(name,row) for row in tests]
        for method,s in methods.items():
            if fingerprints.intersection(s.pop('seen')):raise ValueError('leak')
            pred=[g.decide(s['team'],x) for x in tests]
            fp=sum(y is True and not t for y,t in zip(pred,gold))
            fn=sum(y is False and t for y,t in zip(pred,gold))
            s.update(fp=fp,fn=fn,n=len(tests),hold=pred.count(None))
    return out

def study(seeds):
    rows=[]
    for seed in seeds:
        rows.append(trial(seed))
        if seed%10==0:print(seed,flush=True)
    def stats(names):
        return {m:{k:sum(r[n][m][k] for r in rows for n in names) for k in ('n','hold','fp','fn','asked')}
                for m in ('split','random','check')}
    scores={k:stats([k]) for k in EXTRA}
    scores['known']=stats(bench.SCENARIOS[:-1])
    for name,v in scores.items():
        print(name,[(m,r['hold'],r['fp'],r['fn'],r['asked']) for m,r in v.items()])
    ok=all(scores['known']['check'][k]==0 for k in ('fp','fn','hold'))
    for name in EXTRA:ok &= scores[name]['check']['hold']==scores[name]['check']['n']
    return dict(rows=rows,scores=scores,passed=ok)

def freeze(root,write=False):
    lock=dict(seeds=[801,840],code=engine.digest([Path(f).read_text(encoding='utf8') for f in
              (__file__,witness.__file__,g.__file__,bench.__file__,sys.modules[oracle.__module__].__file__)]),
              criterion='zero errors and no holds on known policies, hold every unsupported policy')
    lab.publish(root/'g2-plan.json',lab.encode(lock),not write)
    return lock

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('action',choices=['freeze','run','verify'])
    a=p.parse_args()
    if a.action=='freeze':print(engine.digest(freeze(a.root,True)))
    else:
        plan=freeze(a.root)
        r=study(range(801,841))
        r.update(version=engine.digest(plan));print('passed',r['passed'])
        lab.publish(a.root/'g2-result.json',lab.encode(r),a.action=='verify')
