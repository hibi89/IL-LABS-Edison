"""F. Can a learner ask the right question about simultaneous edits?"""
from pathlib import Path
from collections import Counter
import random,argparse,sys
import engine,lab,coupled,questions,rules_bench,exposure,spark_rules as rules

def oracle(row):
    a,b,c,d=row
    if not a or len(a)!=len(set(a)) or not c or len(c)!=len(d):return False
    if any(i in a for i in d) or len(set(d))!=len(d):return False
    result=list(a)
    for i in c:
        if i not in result:return False
        result.remove(i)
    return sorted(result+d)==sorted(b)

def independent(row):
    a,b,c,d=row
    left,right=Counter(a),Counter(b)
    return (len(a)==len(b)==len(left)==len(right) and
            0<len(c)==len(d)==len(set(c))==len(set(d)) and
            left-right==Counter(c) and right-left==Counter(d))

def sample(seed,group,n):
    rng=random.Random(f'F/{seed}/{group}')
    out=[]
    for index in range(n):
        k=rng.randint(4,8) if group=='long' else 1 if group=='solo' else rng.randint(1,3)
        length=rng.randint(k+1,k+8) if group=='pool' else rng.randint(k,k+28)
        a=rng.sample(range(-999,999),length)
        c=rng.sample(a,k);d=rng.sample(range(1000,9999),k)
        b=[x for x in a if x not in c]+d
        # Paired duplicates never appear in the pool; available via paired synthesis.
        kind=index%12 if group=='pool' else rng.randrange(16)
        if kind==4:b[-1]=b[0]
        if kind==5:c[0]=d[0]
        if kind==6:d[0]=rng.choice(a)
        if kind==7:b=a[:]
        if kind==8:c.append(c[0])
        if kind==9:d.append(d[0])
        if kind==10:b.append(22222)
        if kind==11:b[-1]=-7777
        if kind==12:c.append(c[0]);d.append(d[0])
        if kind==13:c.append(c[-1]);d.append(-6666)
        if kind==14:c.append(-6666);d.append(d[0])
        if kind==15:c,d=d,c
        for x in (a,b,c,d):rng.shuffle(x)
        out.append((a,b,c,d))
    return out

def train(seed):
    pool=sample(seed,'pool',192);fitted={};heads={}
    for method in ('sample','contrast','coupled'):
        asked=[]
        def grade(x):
            asked.append(engine.digest(x))
            if independent(x)!=oracle(x):raise ValueError('observers')
            return oracle(x)
        h=coupled.learn(pool,grade,seed) if method=='coupled' else questions.induce(pool,grade,seed,method)
        if len(asked)!=52:raise ValueError('label budget')
        heads[method]=asked[:28]
        fitted[method]=h
    if len(set(map(tuple,heads.values())))!=1:raise ValueError('different start')
    return fitted

def measure(seed):
    h=train(seed)
    scores={}
    for group in ('solo','ordinary','long'):
        rows=sample(seed,group,384)
        if any(oracle(x)!=independent(x) for x in rows):raise ValueError('independent')
        gold=sum(int(oracle(x))<<i for i,x in enumerate(rows))
        bank=rules.compile_rows(rows);mask=(1<<len(rows))-1
        scores[group]={}
        for method,path in h.items():
            pred,units=rules.execute(path[-1]['program'],bank,mask)
            report=rules.confusion(pred,gold,mask)
            report['units']=units
            report['loss']=3*report['fp']+report['fn']
            if pred!=gold:report['example']=rows[next(i for i in range(len(rows)) if (pred^gold)>>i&1)]
            scores[group][method]=report
    return dict(seed=seed,scores=scores,programs={k:v[-1]['program'] for k,v in h.items()},
                paired=sum(q['kind']=='paired' for s in h['coupled'] for q in s['added']),
                example=h if seed in (301,401) else None)

def study(seeds):
    rows=[]
    for seed in seeds:
        rows.append(measure(seed))
        if seed%10==0:print(seed,flush=True)
    summary={g:{m:{k:sum(r['scores'][g][m][k] for r in rows) for k in ('n','fp','fn','loss','units')}
                for m in group} for g,group in rows[0]['scores'].items()}
    for k,v in summary.items():print(k,[(m,s['n'],s['fp'],s['fn']) for m,s in v.items()],flush=True)
    return dict(rows=rows,summary=summary)

def freeze(root,write=False):
    deps=[sys.modules[__name__],coupled,questions,rules,exposure]
    plan=dict(code=engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in deps]),
              confirm=[401,440],criterion='strict loss reduction vs contrast on ordinary and long; no higher loss solo; no extra FP or FN in any group')
    lab.publish(root/'f-plan.json',lab.encode(plan),not write)
    return plan

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('action',choices=['dev','freeze','run','verify'])
    a=p.parse_args()
    if a.action=='dev':
        r=study(range(301,311));print(r['rows'][0]['programs'])
        lab.publish(a.root/'f-dev.json',lab.encode(r))
    elif a.action=='freeze':print(engine.digest(freeze(a.root,True)))
    else:
        version=freeze(a.root)
        result=study(range(401,441))
        ok=True
        for g,v in result['summary'].items():
            left,right=v['coupled'],v['contrast']
            ok &= left['fp']<=right['fp'] and left['fn']<=right['fn']
            if g!='solo':ok &= left['loss']<right['loss']
        result.update(version=engine.digest(version),passed=ok)
        print('passed',ok)
        lab.publish(a.root/'f-result.json',lab.encode(result),a.action=='verify')
