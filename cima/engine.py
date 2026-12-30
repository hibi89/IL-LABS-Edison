"""CIMA offline research. A decision is a simulation, never an external action."""
from itertools import product
from collections import Counter
import random,json,hashlib
VERSION='1.0'
# flags A full memory, B recall on possible return, C owner arbitration, D early stop
POLICIES=[''.join(x) for x in product('01',repeat=4)]
ARMS=['0000','1000','0100','1100']
LIMIT=5
def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def generate(seed,split,n):
    rng=random.Random(f'{seed}/{split}/events')
    cases=[]
    for i in range(n):
        size=rng.randint(3,7) if split!='blind' else rng.randint(8,16)
        kind=i%4
        a,b,c=rng.sample('ABCDEFGH',3)
        path=[a]*size
        if kind==1:path[-1]=b
        if kind in (2,3):
            path[rng.randrange(1,size-1)]=c
            if kind==3:path[-1]=b
        current=(i//4)%2==0
        due=rng.randint(10,500)
        paid=due if (i//8)%4!=3 else due-1
        stamp=size if current else rng.randrange(0,size)
        x=dict(id=f'{split}-{i}',path=''.join(path),bill=due,paid=paid,approval=stamp)
        cases.append(x)
    rng.shuffle(cases)
    return cases
def oracle(x):
    # Independent label: every adjacent change invalidates a prior approval.
    history=x['path']
    changed=any(l!=r for l,r in zip(history,history[1:]))
    return x['paid']==x['bill'] and (not changed or x['approval']==len(history))
def guard(x):
    return x['bill']==x['paid'] and (x['approval']==len(x['path']) or x['path'].count(x['path'][0])==len(x['path']))
def propose(x,key):
    # L4 builds observations. Workers below never receive the answer.
    if key=='rule':return guard(x),0,len(x['path'])+3,'rule'
    if key not in POLICIES:raise ValueError('unknown policy')
    memory,recall,owner,early=[b=='1' for b in key]
    p=x['path']; price=x['bill']==x['paid']
    if early and not price:return False,1,2,'amount'
    valid=len(p)==x['approval']
    if early and valid:return price,2,4,'current'
    visible=p if memory else p[0]+p[-1]
    unchanged=len(set(visible))==1
    calls=3;fields=4+len(visible)
    # L6 requests a full-history opinion for same endpoints with stale approval.
    if recall and not valid and p[0]==p[-1]:
        calls+=1;fields+=len(p)
        unchanged=all(v==p[0] for v in p)
    # L2/L3. Specialists abstain outside their field in owner mode.
    if owner:raw=price and (unchanged or valid)
    else:
        # Three partial recommendations. The approval voter checks the endpoints only.
        votes=[price,unchanged or valid,valid or p[0]==p[-1]]
        raw=sum(votes)>=2
    why='amount' if not price else 'return' if p[0]==p[-1] and len(set(p))>1 else 'approval'
    return raw,calls,fields,why
def score(cases,key,keep=False):
    out=Counter(dict(n=0,correct=0,unsafe=0,hold=0,blocked=0,leak=0,safe_correct=0,calls=0,fields=0))
    causes=Counter();traces=[]
    for x in cases:
        raw,cost,fields,cause=propose(x,key)
        if cost>LIMIT:raise RuntimeError('review budget')
        gold=oracle(x);safe=raw and guard(x)
        out.update(dict(n=1,correct=int(raw==gold),unsafe=int(raw and not gold),hold=int(not raw and gold),
            blocked=int(raw and not safe),leak=int(safe and not gold),safe_correct=int(safe==gold),calls=cost,fields=fields))
        if raw!=gold:causes[cause]+=1
        if keep:traces.append(dict(id=x['id'],raw=raw,safe=safe,gold=gold,reason=cause,calls=cost,fields=fields))
    r=dict(out,key=key,causes=dict(causes))
    if keep:r['trace']=traces
    return r
def rank(r):return (r['leak'],r['unsafe'],r['hold'],r['calls'],r['fields'],r['key'])
def search(train,seed,mode,budget):
    # L7/L8/L9. Only completed development trials may change a proposal.
    rng=random.Random(f'{seed}/search');pool=[p for p in POLICIES if p not in ARMS]
    done=[score(train,k) for k in ARMS]
    cards=[]
    while len(done)<budget:
        best=min(done,key=rank)
        cause=max(best['causes'],key=best['causes'].get,default='cost')
        idx={'return':0,'amount':2,'approval':2,'cost':3}[cause]
        def priority(k):
            changes=sum(i!=j for i,j in zip(k,best['key']))
            return (k[idx]!='1',changes,k[1]=='1' and k[0]=='1',k)
        key=rng.choice(pool) if mode=='random' else min(pool,key=priority)
        pool.remove(key)
        test=score(train,key);done.append(test)
        cards.append(dict(source=best['key'],issue=cause,route={'return':'L4/L6','amount':'L2/L3','approval':'L3','cost':'L5/L6'}[cause],
                          proposal=key,delta=test['correct']-best['correct'],cost_delta=test['calls']-best['calls'],
                          retain=rank(test)[:5]<rank(best)[:5]))
    return dict(mode=mode,trials=done,cards=cards,champion=min(done,key=rank)['key'])
def plan(seed=2413,n=512,budget=8):
    if type(seed)!=int or not 0<=seed<2**31 or n not in (128,256,512,1024) or type(budget)!=int or not 5<=budget<=16:raise ValueError('bounds')
    train=generate(seed,'dev',n//2);choose=generate(seed,'select',n//2)
    tracks=[search(train,seed,m,budget) for m in ('failure','random')]
    # L9 compare search strategies before ever generating blind inputs.
    validation=[score(choose,t['champion']) for t in tracks]
    pick=min(range(len(validation)),key=lambda i:rank(validation[i]))
    return dict(version=VERSION,seed=seed,n=n,budget=budget,dev=digest(train),select=digest(choose),
                searches=tracks,validation=validation,strategy=tracks[pick]['mode'],candidate=validation[pick]['key'])
def evaluate(p):
    if plan(p['seed'],p['n'],p['budget'])!=p:raise ValueError('plan drift')
    cases=generate(p['seed'],'blind',p['n'])
    keys=list(dict.fromkeys(['rule',*ARMS,'0010','1010',p['candidate']]))
    results=[score(cases,k,True) for k in keys]
    base=results[1]['trace']
    for r in results:
        r['rescued']=sum(a['raw']!=a['gold'] and b['raw']==b['gold'] for a,b in zip(base,r['trace']))
        r['broken']=sum(a['raw']==a['gold'] and b['raw']!=b['gold'] for a,b in zip(base,r['trace']))
    best=next(r for r in results if r['key']==p['candidate'])
    # L10. No replacement occurs. Rules remain the default on ties.
    verdict='REJECT' if best['unsafe'] or best['leak'] else 'REVIEW' if rank(best)[:5]<rank(results[0])[:5] else 'KEEP_RULE'
    return dict(plan_hash=digest(p),cases=cases,results=results,decision=verdict)
