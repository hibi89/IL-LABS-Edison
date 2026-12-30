"""F. Mutate multiple columns when a single-column change cannot expose a blind spot."""
from itertools import combinations
import random
import questions,exposure,spark_rules as rules

def pairs(row):
    """Keep slot zero intact. Generate synchronized changes in similarly shaped columns."""
    for i,j in combinations(range(1,len(row)),2):
        a,b=row[i],row[j]
        if len(a)!=len(b):continue
        for u,v in [(a+[a[0]],b+[b[0]]),(a+[a[-1]],b+[b[0]]),
                    (a+b[:1],b+a[:1]),(a[:-1],b[:-1]),(b,a),
                    (a[::-1],b[::-1]),(a[:1]*len(a),b[:1]*len(b))]:
            if not u or not v or (u==a and v==b):continue
            out=list(row);out[i]=u;out[j]=v
            yield tuple(out)

def challenge(rows,labels,program,seed):
    """Try inputs that violate as few currently untested requirements as possible."""
    rng=random.Random(seed)
    sigs=[questions.signature(x) for x in rows]
    known=set(sigs)
    good=[s for s,y in zip(sigs,labels) if y]
    if not good:return []
    anchor=good[0];vary=0
    for s in good:vary|=s^anchor
    def gaps(s):return (s^anchor)&~vary
    seen={gaps(s) for s in sigs}
    variants={}
    for i,(row,label) in enumerate(zip(rows,labels)):
        if not label:continue
        for source,items in [('paired',pairs(row)),('single',questions.alternatives(row,seed+i))]:
            for z in items:
                sig=questions.signature(z)
                if sig in known or sig in variants:continue
                guessed=rules.predict(program,z)[0]
                variants[sig]=(z,i,source,guessed,rng.random())
    result=[];covered=0
    while variants and len(result)<8:
        def rank(s):
            x,i,source,guess,lot=variants[s]
            delta=gaps(s)
            return (bool(guess and delta),delta not in seen,bool(delta&~covered),
                    -delta.bit_count(),min((s^o).bit_count() for o in known),lot)
        s=max(variants,key=rank)
        covered|=gaps(s);seen.add(gaps(s));known.add(s)
        result.append(variants.pop(s)[:3])
    return result

def learn(pool,grade,seed):
    sigs=exposure.signatures(rules.compile_rows(pool),len(pool))
    known=0;rows=[];labels=[];history=[]
    def add(x):
        rows.append(x);labels.append(bool(grade(x)))
    for j in range(3):
        ids=range(12) if j==0 else exposure.novel(sigs,known,8,seed*7+j-1,'novel')
        for i in ids:
            add(pool[i]);known|=1<<i
    for j in range(4):
        y=sum(int(v)<<i for i,v in enumerate(labels))
        program,_=rules.synthesize(rules.compile_rows(rows),(1<<len(rows))-1,y)
        stage=dict(program=program,n=len(labels),added=[])
        history.append(stage)
        if j==3:break
        batch=challenge(rows,labels,program,seed*7+j+2)
        for x,parent,kind in batch:
            pred=rules.predict(program,x)[0]
            add(x)
            stage['added'].append(dict(row=x,parent=parent,kind=kind,before=pred,actual=labels[-1]))
        for i in exposure.novel(sigs,known,8-len(batch),seed*7+j+2,'coverage'):
            add(pool[i]);known|=1<<i
    if len(labels)!=52:raise ValueError('label count')
    return history
