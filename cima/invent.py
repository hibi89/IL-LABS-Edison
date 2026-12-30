"""Exploratory second arm. Synthesize ordered monotone circuits from observed roles.
No eval, model updates, or access to final rows during training.
"""
from functools import lru_cache
from pathlib import Path
from itertools import combinations
import json,sys
import arena,engine,lab

SENSORS={'order':('approval','check','history','return'),'help':('open','blocked','deadline','triage')}
@lru_cache(None)
def trees(labels):
    if len(labels)==1:return (labels[0],)
    return tuple((op,x,y) for i in range(1,len(labels)) for a in combinations(labels,i)
                 for x in trees(a) for y in trees(tuple(t for t in labels if t not in a)) for op in ('&','|'))

def candidates(task):
    labels=SENSORS[task]
    return [expr for i in range(1,5) for subset in combinations(labels,i)
            for expr in trees(subset) if task!='order' or expr!='check']

def program(expr,x,ask):
    if isinstance(expr,str):
        if expr=='check':return x['approval']==len(x['path'])
        return ask(expr)
    op,a,b=expr
    left=program(a,x,ask)
    if op=='&':return left and program(b,x,ask)
    if op=='|':return left or program(b,x,ask)
    raise ValueError('operator')

def audit(task,expr,records):
    trace=[];used={};fp=fn=leaks=0
    for row in records:
        x=row['fields'];votes={}
        def ask(k):
            bid,t,s=row['costs'][k]
            used[bid]=(t,s);votes[k]=row['answers'][k]
            return votes[k]
        raw=(task!='order' or x['bill']==x['paid']) and program(expr,x,ask)
        gold=row['gold'];safe=raw and (task!='order' or engine.guard(x))
        fp+=int(raw and not gold);fn+=int(not raw and gold);leaks+=int(safe and not gold)
        trace.append(dict(id=row['id'],raw=raw,safe=safe,gold=gold,votes=votes,fields=x))
    return dict(key='invent',trace=trace,n=len(trace),correct=len(trace)-fp-fn,fp=fp,fn=fn,leaks=leaks,
        calls=len(used),tokens=sum(t for t,s in used.values()),seconds=round(sum(s for t,s in used.values()),3))

def optimize(task,records,packed=True):
    # Masks encode row order. Each circuit returns positives and which rows
    # it must ask each role about. No gold label is part of these masks.
    pool=candidates(task)
    groups=[sum(1<<i for i,r in enumerate(records) if r['group']==g) for g in range(4)]
    gold=sum(1<<i for i,r in enumerate(records) if r['gold'])
    allow=sum(1<<i for i,r in enumerate(records) if task!='order' or r['fields']['bill']==r['fields']['paid'])
    @lru_cache(None)
    def compile_mask(expr):
        if isinstance(expr,str):
            mask=sum(1<<i for i,r in enumerate(records) if
                (r['fields']['approval']==len(r['fields']['path']) if expr=='check' else r['answers'][expr]))
            return mask,({} if expr=='check' else {expr:allow})
        op,x,y=expr
        a,first=compile_mask(x);b,second=compile_mask(y)
        after=a if op=='&' else ~a
        return (a&b if op=='&' else a|b),dict(first,**{k:after&v for k,v in second.items()})
    @lru_cache(None)
    def cost(k,mask):
        ids={r['costs'][k][0]:r['costs'][k][1] for i,r in enumerate(records) if mask>>i&1}
        return sum(ids.values()),len(ids)
    def rank(expr):
        if packed:
            pred,use=compile_mask(expr);pred&=allow
            usage=[cost(k,m) for k,m in use.items()]
            tokens=sum(x for x,y in usage);calls=sum(y for x,y in usage)
        else:
            result=audit(task,expr,records)
            pred=sum(1<<i for i,t in enumerate(result['trace']) if t['raw'])
            tokens=result['tokens'];calls=result['calls']
        major,minor=(pred&~gold,gold&~pred) if task=='order' else (gold&~pred,pred&~gold)
        losses=[3*(major&g).bit_count()+(minor&g).bit_count() for g in groups]
        return max(losses),sum(losses),major.bit_count(),tokens,calls,len(str(expr)),str(expr)
    ranks=[rank(e) for e in pool]
    idx=min(range(len(pool)),key=ranks.__getitem__)
    return dict(circuit=pool[idx],searched=len(pool),rank=ranks[idx][:-1],allRanks=engine.digest(ranks))

def freeze(root,write=False):
    plan,dev=arena.seal(root)
    p=dict(source=engine.digest(Path(__file__).read_text(encoding='utf8')),
           original=engine.digest(plan),teams={k:optimize(k,v) for k,v in dev.items()})
    lab.publish(root/'circuits.json',lab.encode(p),not write)
    return p

if __name__=='__main__':
    print(freeze(Path(sys.argv[1]),'--freeze' in sys.argv))
