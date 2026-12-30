"""CIMA 2.0 team builder. A tree routes a case to a role. Data is never code."""
import random,math
from collections import Counter
import observatory as obs, memory20 as memory

SENSORS=obs.ROLES
POLICIES=('repair','diversify','prune')
MODES=('select','random','recent','all','off')
FAMILIES=tuple('d0-'+str(i) for i in range(4))+tuple('d1-'+str(i) for i in range(6))+tuple('d2-'+str(i) for i in range(4))
SCHEDULE=tuple((FAMILIES[:p],FAMILIES[p:p+2]) for p in (6,8,10,12))
LOCAL=tuple(memory.features({'state':None,'need':None}))+('keywords',)

def build_features(rows,answers,mode,bank=None,cap=18,seed=31):
    training=bank is None
    table=memory.grouped(rows,mode,cap,seed) if training else None
    result=[]
    for r in rows:
        uid=r['uid']
        signals={} if mode=='off' else (table[uid] if training else memory.features(memory.inspect(r['text'],bank)))
        signals=dict(signals,keywords=memory.keyword(r['text']))
        features={**signals,**{k:v['value'] for k,v in answers[uid].items()}}
        result.append(dict(uid=uid,inputs=features,costs=answers[uid],gold=r['gold'],family=r['family']))
    return result

def prepare(dev,answers,mode,cap=18,seed=31):
    parts=[]
    for early,late in SCHEDULE:
        train=[r for r in dev if r['family'] in early]
        valid=[r for r in dev if r['family'] in late]
        if len(train)!=8*len(early) or len(valid)!=16:raise ValueError('incomplete family block')
        bank=memory.coach(train,mode,cap,seed)
        parts.append((build_features(train,answers,mode,cap=cap,seed=seed),build_features(valid,answers,mode,bank)))
    return parts

def leaves(e):
    return [e] if isinstance(e,str) else [e[0],*leaves(e[1]),*leaves(e[2])]

def depth(e):
    return 0 if isinstance(e,str) else 1+max(depth(e[1]),depth(e[2]))

def route(e,lookup):
    while not isinstance(e,str):
        e=e[1] if lookup(e[0]) else e[2]
    if e in ('yes','no'):return int(e=='yes')
    return lookup(e)

def cost_cap(rows):
    # Subsets of dev may span partially filled batches; allow exactly
    # the number of distinct direct batches covering the same positions.
    return len(set(r['costs']['direct']['call'] for r in rows))

def evaluate(e,rows,trace=False):
    calls={};fp=fn=0;errors=Counter();details=[]
    for row in rows:
        inspected={}
        def look(k):
            if k in row['costs']:
                call=row['costs'][k]
                calls[call['call']]=call
            inspected[k]=row['inputs'][k]
            return inspected[k]
        y=route(e,look);g=row['gold']
        if y!=g:
            fp+=y;fn+=g;errors[row['family']]+=3 if g else 1
        if trace:details.append(dict(uid=row['uid'],gold=g,raw=y,inspected=inspected))
    value=dict(n=len(rows),correct=len(rows)-fp-fn,fp=fp,fn=fn,risk=3*fn+fp,
        worst=max(errors.values(),default=0),calls=len(calls),tokens=sum(r['tokens'] for r in calls.values()),
        seconds=round(sum(r['seconds'] for r in calls.values()),3),nodes=len(leaves(e)))
    if trace:value['trace']=details
    return value

def rank(r,cap):
    # Hard budget, then loss, tail error, complexity, then model usage.
    over=max(0,r['calls']-cap)+max(0,math.ceil((r['tokens']-cap*400)/400))
    return (over,2*r['risk']+r['nodes']-1,r['worst'],r['fn'],r['tokens'],r['calls'])

def simplify(e):
    if isinstance(e,str):return e
    name,a,b=e
    if not isinstance(a,str) and a[0]==name:a=a[1]
    if not isinstance(b,str) and b[0]==name:b=b[2]
    if a==name:a='yes'
    if b==name:b='no'
    if a==b:return a
    if a=='yes' and b=='no':return name
    return (name,a,b)

def mutate(method,parent,rows,rng,used):
    keys=sorted(rows[0]['inputs'])
    errors=[]
    for row in rows:
        y=route(parent,row['inputs'].__getitem__)
        if y!=row['gold']:errors.append(row)
    options=[]
    if method=='repair' and errors:
        issue=rng.choices(errors,weights=[1+2*r['gold'] for r in errors])[0]
        good=[k for k in keys if issue['inputs'][k]==issue['gold']]
        rng.shuffle(good)
        for k in good:
            # Create a specialist that overrides one branch only.
            for gate in rng.sample(keys,min(len(keys),4)):
                options.append((gate,k,parent) if issue['inputs'][gate] else (gate,parent,k))
            options.append(k)
    if method=='prune':
        if not isinstance(parent,str):options.extend([parent[1],parent[2],parent[0]])
        cheap=[k for k in keys if k not in SENSORS]
        rng.shuffle(cheap)
        for k in cheap:
            options.extend([k,(k,parent,'no'),(k,'yes',parent)])
    if method=='diversify':
        def complement(k):
            return sum((3 if r['gold'] else 1) for r in errors if r['inputs'][k]==r['gold'])
        rng.shuffle(keys)
        for k in sorted(keys,key=complement,reverse=True):
            options.extend([k,(k,'yes',parent),(k,parent,'no')])
    for _ in range(50):
        a,b,c=rng.choices(keys,k=3)
        options.append((a,b,c) if rng.randrange(3) else b)
    for option in options:
        v=simplify(option)
        if v not in ('yes','no') and v not in used and depth(v)<=3:return v
    raise ValueError('no new team')

def evolve(parts,seed=731,variant='adaptive'):
    if variant not in ('adaptive','even','reset','random'):raise ValueError('variant')
    previous='direct';credit={k:0 for k in POLICIES};rounds=[]
    for gen,(train,valid) in enumerate(parts):
        if variant=='reset':
            previous='direct';credit={k:0 for k in POLICIES}
        top=max(POLICIES,key=credit.get)
        history=[];tc=cost_cap(train);vc=cost_cap(valid)
        memo={}
        def assess(expr):
            if expr not in memo:memo[expr]=evaluate(expr,train)
            return memo[expr]
        for mode in POLICIES:
            size=8 if variant in ('even','random') else (12 if mode==top else 6)
            rng=random.Random(f'cima20:{seed}:{gen}:{mode}')
            candidates=[previous]
            while len(candidates)<size:
                best=min(candidates,key=lambda expr:rank(assess(expr),tc))
                nxt=mutate('random' if variant=='random' else mode,best,train,rng,set(candidates))
                candidates.append(nxt)
            pick=min(candidates,key=lambda expr:rank(assess(expr),tc))
            history.append(dict(method=mode,quota=size,pick=pick,valid=evaluate(pick,valid),
                trials=[dict(expr=c,score=assess(c)) for c in candidates]))
        sorted_paths=sorted(history,key=lambda h:rank(h['valid'],vc))
        for h in history:
            better=sum(rank(o['valid'],vc)>rank(h['valid'],vc) for o in history)
            credit[h['method']]=credit[h['method']]*.5+better
        champion=sorted_paths[0]
        # A new program must survive a comparison against its fixed ancestor.
        ref=evaluate('direct',valid)
        chosen=champion['pick'] if rank(champion['valid'],vc)<rank(ref,vc) else 'direct'
        rounds.append(dict(parent=previous,allocation=top,proposals=history,
                           credit=dict(credit),selected=chosen,base=ref,cap=vc,
                           families=sorted(set(x['family'] for x in valid))))
        previous=chosen
    return dict(champion=previous,rounds=rounds)

def stable_program(result,parts):
    """Compare only solutions from rounds 1 and 2 on later family blocks.
    The second pair of blocks is used for selection and never reported as a test.
    """
    candidates=['direct']
    for item in result['rounds'][:2]:
        for p in item['proposals']:
            if p['pick'] not in candidates:candidates.append(p['pick'])
    def judge(e):
        grades=[rank(evaluate(e,val),cost_cap(val)) for _,val in parts[2:]]
        return (sum(r[0] for r in grades),sum(r[1] for r in grades),
                max(r[2] for r in grades),sum(r[3] for r in grades),sum(r[4] for r in grades))
    return min(candidates,key=judge)
