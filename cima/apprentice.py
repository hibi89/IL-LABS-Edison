"""G. Ask how to handle ordered lists after a verified unordered exchange.
Candidate operations only access the four input columns. No label or scenario names.
"""
from itertools import combinations,permutations
import random

def valid(row):
    if len(row)!=4 or any(not x or len(x)>64 or any(type(v)!=int for v in x) for x in row):return False
    a,b,c,d=row
    return (len(set(a))==len(a)==len(b) and len(set(d))==len(d)==len(c)
            and set(a)-set(b)==set(c) and set(b)-set(a)==set(d))

def grammar(level):
    yield from (('sorted',i) for i in range(4))
    if level>=1:
        # Compare two views of either column restricted to common identities.
        for i,j in combinations(range(4),2):yield ('overlap',i,j)
    if level>=2:
        for i,j in permutations(range(4),2):
            yield ('leading',i,j)
    if level>=3:
        for i,j in permutations(range(4),2):
            yield ('adjacent',i,j)

def read(op,row):
    k,i,*rest=op
    source=row[i]
    if k=='sorted':return all(a<=b for a,b in zip(source,source[1:]))
    other=row[rest[0]]
    if k=='overlap':return [v for v in source if v in other]==[v for v in other if v in source]
    bits=[v in other for v in source]
    if k=='leading':return bits==sorted(bits,reverse=True)
    if k=='adjacent':return sum(1 for i,v in enumerate(bits) if v and (not i or not bits[i-1]))<=1
    raise ValueError(k)

def make(seed,count):
    """Plausible alternatives derived by independent permutation of source and result views."""
    rng=random.Random(seed)
    out=[]
    for i in range(count):
        k=rng.randint(1,4);rest=rng.randint(1,5)
        values=rng.sample(range(1,98),2*k+rest)
        a=values[:k+rest];d=values[k+rest:]
        ids=set(rng.sample(a,k))
        c=[x for x in a if x in ids]
        left=[x for x in a if x not in ids]
        if rng.getrandbits(1):rng.shuffle(c)
        if rng.getrandbits(1):rng.shuffle(left)
        right=d[:]
        if rng.getrandbits(1):rng.shuffle(right)
        b=left+right
        mode=rng.randrange(5)
        if mode==0:b=right+left
        elif mode==1:rng.shuffle(b)
        elif mode==2:b=sorted(b)
        elif mode==3:
            i=rng.randint(1,rest);b=left[:i]+right+left[i:]
        out.append((a,b,c,d))
    return out

def teams(pool,level):
    # Use only observable predictions for equivalence. Cheaper descriptions win ties.
    full=(1<<len(pool))-1;probes={}
    for op in grammar(level):
        votes=sum(int(read(op,row))<<i for i,row in enumerate(pool))
        if votes not in (0,full):probes.setdefault(votes,op)
    out={full:()}
    for depth in range(1,4):
        for members in combinations(probes,depth):
            mask=full
            for m in members:mask &= m
            if mask:out.setdefault(mask,tuple(probes[m] for m in members))
    return out

def state(alternatives,yes,no):
    return {votes:team for votes,team in alternatives.items() if votes&yes==yes and not votes&no}

def ask(pool,candidates,known,seed,mode):
    free=[i for i in range(len(pool)) if not known>>i&1]
    rng=random.Random(seed)
    if not free:return None
    if mode=='random':return rng.choice(free)
    if mode!='split':raise ValueError(mode)
    def score(i):
        n=sum(m>>i&1 for m in candidates)
        return (min(n,len(candidates)-n),-len(pool[i][0]),rng.random())
    i=max(free,key=score)
    return i if score(i)[0]>0 else None

def learn(pool,feedback,seed,mode='split',ceiling=3,budget=12):
    if not all(valid(x) for x in pool):raise ValueError('invalid proposed exchange')
    yes=no=0;history=[];level=0
    while True:
        universe=teams(pool,level)
        while True:
            left=state(universe,yes,no)
            if not left:
                history.append(dict(level=level,reason='conflict',size=0))
                break
            if (yes|no).bit_count()>=budget:break
            i=ask(pool,left,yes|no,seed+len(history),mode)
            if i is None:
                if level<ceiling:break
                # Strongest family agrees throughout the unlabelled pool.
                return dict(team=next(iter(left.values())),history=history,level=level,
                            asked=(yes|no).bit_count(),remaining=len(left))
            answer=feedback(pool[i])
            if type(answer)!=bool:raise ValueError('feedback')
            history.append(dict(level=level,i=i,answer=answer,size=len(left)))
            if answer:yes|=1<<i
            else:no|=1<<i
        if level==ceiling or ((yes|no).bit_count()>=budget and left):break
        level+=1
    return dict(team=next(iter(left.values()),None),history=history,level=level,
                asked=(yes|no).bit_count(),remaining=len(left))

def decide(team,row):
    if not valid(row):return False
    if team is None:return None
    return all(read(op,row) for op in team)
