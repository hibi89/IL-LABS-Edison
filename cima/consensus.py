"""G3. Probe unanimous predictions before asking what separates the teams."""
import random
import apprentice as g

def unanimous():
    # Disjoint complete exchanges in contiguous bands. A, B, C and D are sorted.
    # Every operation in the grammar must return True for these rows.
    for n,start in ((64,1),(64,-64)):
        a=list(range(start+256,start+256+n));b=list(range(start,start+n))
        row=(a,b,a[:],b[:])
        if not g.valid(row) or not all(g.read(op,row) for op in g.grammar(3)):
            raise ValueError('unanimity')
        yield row

def choose(pool,left,seen,seed):
    if len(left)<=1:return None
    rng=random.Random(seed)
    ranked=[]
    for i,x in enumerate(pool):
        if seen>>i&1:continue
        n=sum(v>>i&1 for v in left)
        ranked.append((min(n,len(left)-n),-len(x[0]),rng.random(),i))
    best=max(ranked)
    if not best[0]:raise ValueError('equivalence')
    return best[-1]

def train(pool,grade,seed,budget=12,audit=True):
    if budget<4 or not all(g.valid(x) for x in pool):raise ValueError('input')
    events=[];yes=no=0
    def answer(row):
        y=grade(row)
        if type(y)!=bool:raise ValueError('feedback')
        return y
    def finish(team,reason,remaining):
        return dict(team=team,reason=reason,remaining=remaining,asked=len(events),history=events)
    if audit:
        for j,row in enumerate(unanimous()):
            y=answer(row)
            events.append(dict(kind='audit',index=j,actual=y))
            if not y:return finish(None,'outside',0)
    left=g.teams(pool,3)
    while len(left)>1 and len(events)<budget:
        i=choose(pool,left,yes|no,seed+len(events))
        y=answer(pool[i])
        if y:yes|=1<<i
        else:no|=1<<i
        updated=g.state(left,yes,no)
        events.append(dict(kind='split',index=i,actual=y,before=len(left),after=len(updated)))
        left=updated
    if not left:return finish(None,'outside',0)
    if len(left)>1:return finish(None,'ambiguous',len(left))
    return finish(next(iter(left.values())),'candidate',1)
