"""F2. New seeds, new holdout, paired comparison of mutation policies."""
from pathlib import Path
import sys,random,argparse
import engine,lab,collision,coupled,batch_change as f,spark_rules as rules,exposure,questions

def hard(seed,n):
    rng=random.Random(f'F2/{seed}')
    rows=[]
    for i in range(n):
        k=rng.randint(2,12)
        a=rng.sample(range(1000),rng.randint(k,k+24))
        c=rng.sample(a,k);d=rng.sample(range(1001,5000),k)
        b=[v for v in a if v not in c]+d
        case=i%8
        if case==0:
            b[-1]=d[0];d[-1]=d[0]
        elif case==1:
            c.extend(rng.choices(c,k=4));d.extend(rng.choices(d,k=4))
        elif case==2:
            b.pop();d.pop();c.pop()
        elif case==3:
            c[0]=c[1]
        elif case==4:
            b[-1]=c[-1];d[-1]=c[-1]
        elif case==5:
            b.extend(c);c.extend(c);d.extend(d)
        elif case==6:
            b=c[:];c=a[:];d=b[:]
        for x in (a,b,c,d):rng.shuffle(x)
        rows.append((a,b,c,d))
    return rows

def trial(seed):
    pool=f.sample(seed,'pool',192)
    histories={};heads=[]
    for name,method in [('paired',coupled.learn),('linked',collision.learn)]:
        log=[]
        def grade(row):
            log.append(engine.digest(row))
            if f.oracle(row)!=f.independent(row):raise ValueError('observer')
            return f.oracle(row)
        histories[name]=method(pool,grade,seed)
        if len(log)!=52:raise ValueError('labels')
        heads.append(log[:28])
    if heads[0]!=heads[1]:raise ValueError('initial')
    scores={}
    for group in ('solo','ordinary','long','hard'):
        rows=hard(seed,384) if group=='hard' else f.sample(seed,group,384)
        if any(f.oracle(x)!=f.independent(x) for x in rows):raise ValueError('observer')
        gold=sum(int(f.independent(x))<<i for i,x in enumerate(rows))
        bank=rules.compile_rows(rows);mask=(1<<len(rows))-1;scores[group]={}
        for name,path in histories.items():
            pred,units=rules.execute(path[-1]['program'],bank,mask)
            score=rules.confusion(pred,gold,mask);score.update(units=units,valid=gold.bit_count())
            if pred!=gold:score['example']=rows[next(i for i in range(len(rows)) if (pred^gold)>>i&1)]
            scores[group][name]=score
    return dict(seed=seed,scores=scores,programs={k:v[-1]['program'] for k,v in histories.items()},
                example=histories if seed in (301,501) else None)

def study(seeds):
    rows=[]
    for seed in seeds:
        rows.append(trial(seed))
        if seed%10==0:print(seed,flush=True)
    total={g:{m:{k:sum(r['scores'][g][m][k] for r in rows) for k in ('n','fp','fn','valid','units')}
               for m in group} for g,group in rows[0]['scores'].items()}
    passed=True
    for g,v in total.items():
        a,b=v['paired'],v['linked']
        passed &= b['fp']<=a['fp'] and b['fn']<=a['fn']
        if g in ('long','hard'):passed &= b['fp']<a['fp']
        print(g,[(m,s['n'],s['valid'],s['fp'],s['fn']) for m,s in v.items()])
    return dict(summary=total,rows=rows,passed=passed)

def freeze(root,write=False):
    deps=(sys.modules[__name__],collision,coupled,f,rules,exposure,questions)
    plan=dict(code=engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in deps]),
              confirm=[501,540],criterion='no higher FP or FN per group, fewer false accepts on both long and hard')
    lab.publish(root/'f2-plan.json',lab.encode(plan),not write)
    return plan

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('action',choices=['dev','freeze','run','verify'])
    a=p.parse_args()
    if a.action=='dev':
        r=study(range(301,311));print(r['rows'][0]['programs'])
        lab.publish(a.root/'f2-dev.json',lab.encode(r))
    elif a.action=='freeze':print(engine.digest(freeze(a.root,True)))
    else:
        version=freeze(a.root)
        result=study(range(501,541))
        result.update(version=engine.digest(version))
        print('passed',result['passed'])
        lab.publish(a.root/'f2-result.json',lab.encode(result),a.action=='verify')
