"""G3. Compare within a 12-label cap; unknown policy failures remain first-class."""
from pathlib import Path
import argparse,sys
import engine,lab,apprentice as g,apprentice_bench as base,witness,witness_bench as w,consensus
from batch_change import oracle

NEW=('unseenId','upper','low','window','unchanged','gap')
def answer(name,row):
    if name=='unseenId':return 503 not in row[1]
    if name=='upper':return len(row[1])<42
    if name=='low':return all(i>=-90 for i in row[1])
    if name=='window':return len(row[1])!=5
    if name=='unchanged':return any(i in row[0] for i in row[1])
    if name=='gap':return all(abs(a-b)>1 for a,b in zip(row[1],row[1][1:]))
    return w.answer(name,row)

def fresh(seed):
    out=[]
    for i,x in enumerate(w.hidden(seed)):
        if i%4==0:
            offset=503-x[1][0]
            x=tuple([v+offset for v in group] for group in x)
        if i%4==1:
            x=tuple([v-220 for v in group] for group in x)
        if i%4==2:
            a,b,c,d=x
            extra=list(range(-300,-250))
            x=(a+extra,b+extra,c,d)
        out.append(x)
    return out

def trial(seed):
    pool=g.make(seed,160);out={}
    for name in base.SCENARIOS[:-1]+w.EXTRA+NEW:
        out[name]={}
        for method in ('previous','split','first'):
            log=[]
            def label(x):
                log.append(engine.digest(x))
                return answer(name,x)
            if method=='previous':fit=witness.recommend(pool,label,seed,'check')
            else:fit=consensus.train(pool,label,seed,audit=method=='first')
            if len(log)>12 or len(log)!=fit['asked']:raise ValueError('cap')
            out[name][method]=dict(team=fit['team'],asked=len(log),seen=log,reason=fit.get('reason',''),
                                    evidence=fit if seed in (601,901) else None)
    rows=fresh(seed)
    if not all(oracle(x) for x in rows):raise ValueError('invalid')
    stamps=set(map(engine.digest,rows))
    for name,v in out.items():
        gold=[answer(name,x) for x in rows]
        for method,s in v.items():
            if stamps.intersection(s.pop('seen')):raise ValueError('leak')
            pred=[g.decide(s['team'],x) for x in rows]
            s.update(n=len(rows),fp=sum(p is True and not y for p,y in zip(pred,gold)),
                     fn=sum(p is False and y for p,y in zip(pred,gold)),hold=pred.count(None))
    return out

def study(seeds):
    rows=[]
    for seed in seeds:
        rows.append(trial(seed))
        if seed%10==0:print(seed,flush=True)
    def stats(names):
        return {m:{k:sum(r[n][m][k] for r in rows for n in names) for k in ('n','hold','fp','fn','asked')}
                for m in ('previous','split','first')}
    scores={k:stats([k]) for k in w.EXTRA+NEW}
    scores.update(known=stats(base.SCENARIOS[:-1]),old=stats(w.EXTRA),new=stats(NEW))
    for k,d in scores.items():
        print(k,[(n,v['hold'],v['fp'],v['fn']) for n,v in d.items()])
    a=scores['known']['first'];b=scores['known']['previous']
    passed=a['hold']<=b['hold'] and a['fp']==a['fn']==0
    for group in ('old','new'):
        d=scores[group]
        passed &= d['first']['hold']>d['previous']['hold'] and d['first']['fp']<=d['previous']['fp']
    return dict(rows=rows,scores=scores,passed=passed)

def plan(root,write=False):
    deps=(sys.modules[__name__],g,base,witness,w,consensus,sys.modules[oracle.__module__])
    data=dict(code=engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in deps]),
              seeds=[901,940],criteria='vs previous: no more known deferrals, 0 known errors; more holds with no extra FP on each unsupported suite')
    lab.publish(root/'g3-plan.json',lab.encode(data),not write)
    return data
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('action',choices=['dev','freeze','run','verify'])
    a=p.parse_args()
    if a.action=='dev':study(range(601,604))
    elif a.action=='freeze':print(engine.digest(plan(a.root,True)))
    else:
        version=plan(a.root);r=study(range(901,941))
        r.update(version=engine.digest(version));print('passed',r['passed'])
        lab.publish(a.root/'g3-result.json',lab.encode(r),a.action=='verify')
