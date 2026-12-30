"""Study B. Produce local readers from differences between near-identical requests.
The fitter has no access to the model endpoint or held-out texts.
"""
import math,random,re
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import product
from memory20 import normalize,mine,fragments
from engine import digest

@lru_cache(maxsize=4096)
def letters(span):
    words=re.findall(r'[가-힣0-9a-zA-Z]+',span.lower())
    s=normalize(span)
    fs={s[i:i+n]:n for n in range(1,5) for i in range(len(s)-n+1)}
    for w in words:
        for i in range(1,min(len(w),4)+1):
            fs['^'+w[:i]]=i+1
            fs[w[-i:]+'$']=i+1
    return fs

def key(a):return digest([a['family'],a['positive'],a['negative']])[:12]

def vector(a):
    p=letters(a['positive']);n=letters(a['negative'])
    return {f:p.get(f,0)-n.get(f,0) for f in sorted(set(p)^set(n))}

def inner(x,y,minimum=1):
    if len(x)>len(y):x,y=y,x
    return sum(v*y.get(k,0) for k,v in x.items() if abs(v)>=minimum)

def norm(v,minimum=1):
    return max(1,math.sqrt(inner(v,v,minimum)))

def choose(atoms,policy,cap=18,seed=51):
    if policy=='empty':return []
    if policy=='all':return list(atoms)
    if policy=='recency':return list(atoms[-cap:]) if cap else []
    if policy=='random':return random.Random(seed).sample(atoms,min(len(atoms),cap))
    if policy not in ('bridge','outlier'):raise ValueError('policy')
    # Keep phrases which predict the direction of independent contrasts.
    # Outlier control allocates the same slots in the opposite order.
    scores={};vec={key(a):vector(a) for a in atoms}
    for a in atoms:
        u=vec[key(a)];evidence=[]
        for b in atoms:
            if a['family']==b['family'] or a['axis']!=b['axis']:continue
            v=vec[key(b)]
            evidence.append(inner(u,v)/(norm(u)*norm(v)))
        scores[key(a)]=sum(evidence)/max(1,len(evidence))
    kept=[]
    for axis,n in (('state',cap//3),('need',cap-cap//3)):
        pool=[a for a in atoms if a['axis']==axis]
        kept.extend(sorted(pool,key=lambda a:(scores[key(a)],key(a)),reverse=policy=='bridge')[:n])
    return kept

def readers(kept):
    # Map both sides to the same vocabulary. Identical substrings cancel.
    out={'state':{},'need':{}}
    for axis in out:
        values=[vector(a) for a in kept if a['axis']==axis]
        for v in values:
            for f,x in v.items():out[axis][f]=out[axis].get(f,0)+x
    return out

def channels(rules,text):
    units=fragments(text) or ['']
    views=[]
    for unit in units:
        d=letters(unit)
        views.append({k:inner(d,v)/math.sqrt(max(1,len(d))) for k,v in rules.items()})
    state=[v['state'] for v in views]
    need=[v['need'] for v in views]
    # These summaries give the learner different scopes and recency priors.
    return (state[-1],max(state,key=abs),sum(state)/len(state),
            max(need),max(need[:-1] or need),sum(need)/len(need))

def evaluate(rule,features):
    i,j,x,y=rule
    return int(features[i]>x and features[j]>y)

def training(rows,policy,cap=18,seed=51):
    families=sorted({r['family'] for r in rows})
    atoms=mine(rows)
    folds={}
    for family in families:
        kept=choose([a for a in atoms if a['family']!=family],policy,cap,seed)
        model=readers(kept)
        for r in rows:
            if r['family']==family:folds[r['uid']]=channels(model,r['text'])
    return folds

def learn(rows,features):
    # All candidate gates are fitted on out-of-family inputs. Uniform budget.
    vectors=[features[r['uid']] for r in rows]
    thresholds=[]
    for i in range(6):
        values=sorted(v[i] for v in vectors)
        thresholds.append(sorted(set([0]+[values[(len(values)-1)*n//8] for n in range(1,8)])))
    gold=sum(r['gold']<<i for i,r in enumerate(rows))
    family=defaultdict(int)
    for i,r in enumerate(rows):family[r['family']]|=1<<i
    masks={(i,t):sum((v[i]>t)<<j for j,v in enumerate(vectors))
           for i,ts in enumerate(thresholds) for t in ts}
    candidates=[]
    for i,j in product(range(3),range(3,6)):
        for x,y in product(thresholds[i],thresholds[j]):
            bits=masks[i,x]&masks[j,y]
            fn=gold&~bits;fp=bits&~gold
            risk=3*fn.bit_count()+fp.bit_count()
            worst=max(3*(fn&g).bit_count()+(fp&g).bit_count() for g in family.values())
            candidates.append(((risk+worst,fn.bit_count(),fp.bit_count(),abs(x)+abs(y)),(i,j,x,y)))
    return min(candidates)[1],len(candidates)

def fit(rows,policy='bridge',cap=18,seed=51):
    vectors=training(rows,policy,cap,seed)
    rule,count=learn(rows,vectors)
    bank=choose(mine(rows),policy,cap,seed)
    return dict(policy=policy,rule=rule,patterns=readers(bank),slots=[key(a) for a in bank],
                tried=count,dev=digest([r['uid'] for r in rows]))

def predict(fitted,text):
    values=channels(fitted['patterns'],text)
    return evaluate(fitted['rule'],values)

def measure(fitted,rows):
    guesses=[predict(fitted,r['text']) for r in rows]
    fp=sum(int(x and not r['gold']) for x,r in zip(guesses,rows))
    fn=sum(int(not x and r['gold']) for x,r in zip(guesses,rows))
    return dict(n=len(rows),correct=len(rows)-fp-fn,fp=fp,fn=fn,loss=3*fn+fp)

def stream(rows,schedule,policy,seed=51):
    records=[];old=set()
    for train,valid in schedule:
        early=[r for r in rows if r['family'] in train]
        next_rows=[r for r in rows if r['family'] in valid]
        fitted=fit(early,policy,seed=seed)
        slots=set(fitted['slots'])
        records.append(dict(validation=measure(fitted,next_rows),before=len(old),kept=len(slots&old),
                            retired=sorted(old-slots),added=sorted(slots-old),rule=fitted['rule'],tried=fitted['tried']))
        old=slots
    return records
