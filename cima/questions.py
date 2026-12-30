"""E2: create label requests outside the observed pool by testing accidental invariants.
The learner sees abstract collection slots, not task names, test data, or the scorer.
"""
import random,math
from collections import Counter
import spark_rules as rules,exposure

def alternatives(row,seed):
    """Preserve the source record at position 0, edit downstream collections.
    Only flat nonempty lists of integers with a unique source list are supported.
    """
    rng=random.Random(seed)
    if not all(isinstance(x,list) and x and all(type(v)==int for v in x) for x in row):
        raise ValueError('integer collection task only')
    if len(set(row[0]))!=len(row[0]):raise ValueError('trusted source must have unique ids')
    values=sorted({v for xs in row for v in xs})
    for j in range(1,len(row)):
        chosen={0,len(row[j])-1,rng.randrange(len(row[j]))}
        variants=set()
        for i in sorted(chosen):
            for x in [max(values)+1,*[v[0] for v in row],row[0][-1],rng.choice(values)]:
                q=row[j][:]
                q[i]=x
                variants.add(tuple(q))
                variants.add(tuple(row[j]+[x]))
            if len(row[j])>1:variants.add(tuple(row[j][:i]+row[j][i+1:]))
        variants.add(tuple(reversed(row[j])))
        for change in sorted(variants):
            if tuple(row[j])!=change:yield row[:j]+(list(change),)+row[j+1:]

def signature(x):
    return sum(int(v)<<i for i,(v,c) in enumerate(rules.features(x).values()))

def propose(rows,labels,program,seed,mode):
    known={signature(x) for x in rows}
    yes={signature(x) for x,y in zip(rows,labels) if y}
    if not yes:return []
    anchor=next(iter(sorted(yes)))
    different=0
    for y in yes:different|=y^anchor
    variants={}
    for i,(x,y) in enumerate(zip(rows,labels)):
        if not y:continue
        for alt in alternatives(x,seed+i):
            sig=signature(alt)
            if sig not in known and sig not in variants:variants[sig]=(alt,i)
    rng=random.Random(seed)
    if mode=='sample':
        return rng.sample(list(variants.values()),min(len(variants),8))
    chosen=[];flagged=0
    while variants and len(chosen)<8:
        def priority(sig):
            # Discover weak assumptions invisible to the existing team.
            hypothesis=(sig^anchor)&~different
            accepted=rules.predict(program,variants[sig][0])[0]
            novelty=min((sig^s).bit_count() for s in known)
            return (bool(accepted and hypothesis), (hypothesis&~flagged).bit_count(),
                    -hypothesis.bit_count() if accepted else novelty,novelty,rng.random())
        k=max(variants,key=priority)
        flagged|=(k^anchor)&~different
        known.add(k)
        chosen.append(variants.pop(k))
    return chosen

def induce(pool,grade,seed,mode):
    if mode not in ('sample','contrast'):raise ValueError('mode')
    source=rules.compile_rows(pool);sigs=exposure.signatures(source,len(pool))
    chosen=list(range(12));rows=[];labels=[];known=0
    for step in range(3):
        for j in chosen:
            rows.append(pool[j]);labels.append(bool(grade(pool[j])));known|=1<<j
        if step<2:chosen=exposure.novel(sigs,known,8,seed*7+step,'novel')
    history=[]
    for step in range(4):
        bank=rules.compile_rows(rows)
        target=sum(int(y)<<i for i,y in enumerate(labels))
        program,n=rules.synthesize(bank,(1<<len(rows))-1,target)
        stage=dict(program=program,n=len(rows),added=[])
        history.append(stage)
        if step==3:break
        queries=propose(rows,labels,program,seed*7+step+2,mode)
        for x,i in queries:
            y=bool(grade(x));guess,path=rules.predict(program,x)
            stage['added'].append(dict(row=x,parent=i,actual=y,before=guess,path=path))
            rows.append(x);labels.append(y)
        if len(queries)<8:
            for j in exposure.novel(sigs,known,8-len(queries),seed*7+step+2,'coverage'):
                known|=1<<j;rows.append(pool[j]);labels.append(bool(grade(pool[j])))
    if len(labels)!=52:raise ValueError('label cap')
    return history
