"""Study D: task-independent, offline, bounded design of two-step reader teams."""
from collections import Counter,defaultdict
from functools import lru_cache
from itertools import product
from math import sqrt
import random
import engine
from memory20 import fragments,normalize
from sparks import letters

# A chosen reader can call at most one more reader. No generated code.
VIEWS=('full','last','before','ends')
FITTINGS=('centroid','nearest','margin')
READERS=tuple(v+'.'+k for v,k in product(VIEWS,FITTINGS))
MEMORIES=('full','recent','diverse','reservoir')
OBJECTIVES=('errors','weighted','tail')
CONFIGS=tuple(product(MEMORIES,OBJECTIVES))
def key(r):return r['uid']

@lru_cache(1024)
def vector(text,view):
    parts=fragments(text) or [text]
    if view=='last':tags=[('T',parts[-1])]
    elif view=='before':tags=[('B',' '.join(parts[:-1] or parts))]
    elif view=='ends':tags=[('F',parts[0]),('T',parts[-1])]
    elif view=='full':tags=[('A',text)]
    else:raise ValueError('view')
    result={tag+f:sqrt(w) for tag,t in tags for f,w in letters(t).items()}
    size=sqrt(sum(v*v for v in result.values())) or 1
    return {k:v/size for k,v in sorted(result.items())}

def dot(x,y):
    if len(x)>len(y):x,y=y,x
    return sum(v*y.get(k,0) for k,v in x.items())

@lru_cache(32768)
def cosine(a,b,view):
    return dot(vector(a,view),vector(b,view))

def remember(records,mode,slots=64,seed=1209):
    if mode not in MEMORIES or slots<1:raise ValueError('memory')
    if mode=='full' or len(records)<=slots:return list(records)
    if mode=='recent':return list(records[-slots:])
    if mode=='reservoir':
        return sorted(random.Random(seed).sample(records,slots),key=key)
    # Farthest-first, balancing both labels. Do not inspect any test representation.
    picked=[]
    for label in (0,1):
        pool=[r for r in records if r['gold']==label]
        close={r['uid']:0 for r in pool}
        for _ in range(min(len(pool),slots//2+int(label==0 and slots%2))):
            winner=min(pool,key=lambda x:(close[key(x)],key(x)))
            picked.append(winner);pool.remove(winner)
            for r in pool:
                close[key(r)]=max(close[key(r)],cosine(winner['text'],r['text'],'full'))
    return picked

def fit(bank,view,method):
    if not {0,1}<={x['gold'] for x in bank}:raise ValueError('both classes required')
    if method=='nearest':
        sides=[[x['text'] for x in bank if x['gold']==label] for label in (0,1)]
        def nearest(text):
            votes=[sum(sorted((cosine(text,x,view) for x in rows),reverse=True)[:3])/min(len(rows),3) for rows in sides]
            return votes[1]-votes[0]
        return nearest
    weights=defaultdict(float);bias=0.
    if method=='centroid':
        counts=Counter(r['gold'] for r in bank)
        for r in bank:
            w=(1 if r['gold'] else -1)/counts[r['gold']]
            for f,v in vector(r['text'],view).items():weights[f]+=w*v
    elif method=='margin':
        rng=random.Random(73);order=list(bank)
        for epoch in range(4):
            rng.shuffle(order)
            for r in order:
                x=vector(r['text'],view);y=1 if r['gold'] else -1
                step=max(0,1-y*(dot(weights,x)+bias))
                if step:
                    w=min(.5,step/1.05)*y
                    for f,v in x.items():weights[f]+=w*v
                    bias+=.05*w
    else:raise ValueError('method')
    return lambda text:dot(weights,vector(text,view))+bias

def signals(bank,texts,names=READERS):
    votes={}
    for name in sorted(set(names)):
        view,method=name.split('.')
        reader=fit(bank,view,method)
        votes[name]=[int(reader(s)>0) for s in texts]
    return votes

def characterize(rows,votes):
    n=len(rows);mask=(1<<n)-1
    g=sum(r['gold']<<i for i,r in enumerate(rows))
    groups=defaultdict(int)
    for i,r in enumerate(rows):groups[r['family']]|=1<<i
    obs={k:sum(x<<i for i,x in enumerate(seq)) for k,seq in votes.items()}
    return g,mask,tuple(groups.values()),obs

def formulas():
    for k in READERS:
        yield (k,k,k)
        for a,b in product(READERS,repeat=2):
            if a!=b:yield (k,a,b)

def complexity(rule):
    k,a,b=rule
    return 1+(a!=k)+(b!=k)

def search(rows,votes):
    gold,mask,groups,obs=characterize(rows,votes)
    top={};keys={};seen=0
    for form in formulas():
        k,a,b=form
        prediction=(obs[k]&obs[a])|(~obs[k]&obs[b])
        fn=gold&~prediction;fp=prediction&~gold
        risk=3*fn.bit_count()+fp.bit_count()
        worst=max(3*(fn&g).bit_count()+(fp&g).bit_count() for g in groups)
        size=complexity(form)
        for obj,loss in [('errors',2*(fn.bit_count()+fp.bit_count())),('weighted',risk),('tail',risk+2*worst)]:
            order=(loss+size-1,worst,risk,size,form)
            if obj not in keys or order<keys[obj]:
                top[obj]=form;keys[obj]=order
        seen+=1
    return top,seen

def apply(rule,votes,i):
    k,a,b=rule
    return votes[a if votes[k][i] else b][i]

def judge(rule,votes,rows):
    guesses=[apply(rule,votes,i) for i in range(len(rows))]
    fn=sum(r['gold'] and not v for r,v in zip(rows,guesses))
    fp=sum(not r['gold'] and v for r,v in zip(rows,guesses))
    return dict(n=len(rows),correct=len(rows)-fn-fp,fp=fp,fn=fn,loss=3*fn+fp)

def cross(rows,mode,seed=1209):
    families=sorted(set(x['family'] for x in rows))
    if len(families)<4:raise ValueError('need at least four groups')
    rng=random.Random(seed);rng.shuffle(families)
    result={k:[None]*len(rows) for k in READERS}
    for j in range(4):
        excluded=set(families[j::4])
        idx=[i for i,x in enumerate(rows) if x['family'] in excluded]
        bank=remember([r for r in rows if r['family'] not in excluded],mode,seed=seed)
        values=signals(bank,[rows[i]['text'] for i in idx])
        for k,seq in values.items():
            for i,v in zip(idx,seq,strict=True):result[k][i]=v
    return result

def valid_rows(rows):
    if len({r['uid'] for r in rows})!=len(rows):raise ValueError('reused uid')
    if len({normalize(r['text']) for r in rows})!=len(rows):raise ValueError('duplicate text')
    if any(type(r['gold'])!=int or r['gold'] not in (0,1) or not normalize(r['text']) for r in rows):raise ValueError('invalid row')

def team_key(config):return '/'.join(config)

def apprenticeship(start,blocks,seed=1209):
    """Choose each strategy from past feedback before opening its next block."""
    valid_rows(start+sum(blocks,[]))
    history=[];rows=start[:];memory={};previous={}
    def choose():
        if not history:return ('full','weighted')
        def rank(config):
            results=[x['options'][team_key(config)]['valid'] for x in history]
            losses=[r['loss'] for r in results]
            return (sum(losses)+max(losses),sum(r['fn'] for r in results),config[0]=='full',config)
        return min(CONFIGS,key=rank)
    for block in blocks:
        if {r['family'] for r in block}&{r['family'] for r in rows}:raise ValueError('split overlap')
        choice=choose()
        stage=dict(chosen=team_key(choice),seen=len(rows),upcoming=sorted({x['family'] for x in block}),options={})
        for mode in MEMORIES:
            train=cross(rows,mode,seed)
            rules,count=search(rows,train)
            bank=remember(rows,mode,seed=seed)
            vals=signals(bank,[r['text'] for r in block])
            memory[mode]=set(map(key,bank))
            for obj,rule in rules.items():
                title=team_key((mode,obj))
                prev=previous.get(title)
                stage['options'][title]=dict(rule=rule,count=count,bank=len(bank),
                    added=sorted(set(rule)-set(prev or [])),retired=sorted(set(prev or [])-set(rule)),
                    cross=judge(rule,train,rows),valid=judge(rule,vals,block))
                previous[title]=rule
        history.append(stage);rows+=block
    mode,obj=choose()
    finalists={}
    for m in MEMORIES:
        rules,count=search(rows,cross(rows,m,seed))
        for o,f in rules.items():finalists[team_key((m,o))]=f
    return dict(chosen=team_key((mode,obj)),rule=finalists[team_key((mode,obj))],alternatives=finalists,
                seed=seed,history=history,training=engine.digest(rows),generator=count)

def infer(program,rows,texts,alternative=None):
    if program['training']!=engine.digest(rows):raise ValueError('memory source')
    name=alternative or program['chosen']
    mode=name.split('/')[0];rule=program['alternatives'][name]
    bank=remember(rows,mode,seed=program['seed'])
    answers=signals(bank,texts,[rule[0]])
    output=[None]*len(texts)
    for yes,reader in [(1,rule[1]),(0,rule[2])]:
        indices=[i for i,x in enumerate(answers[rule[0]]) if x==yes]
        if not indices:continue
        vals=[yes]*len(indices) if reader==rule[0] else signals(bank,[texts[i] for i in indices],[reader])[reader]
        for i,v in zip(indices,vals,strict=True):output[i]=dict(first=yes,reader=reader,pred=v)
    return output
