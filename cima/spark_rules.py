"""Type-derived scalar and set questions. The learner receives no business field names.
Programs are finite, auditable branching lists. No eval or supplied program text.
"""
from itertools import combinations,permutations
from collections import Counter
import random

def features(row):
    checks={}
    nums={};seq={}
    def add(name,v,cost):checks[name]=(bool(v),cost)
    for j,x in enumerate(row):
        tag=chr(65+j)
        if type(x)==int:nums[tag]=x
        elif isinstance(x,(str,tuple,list)):
            if not x:raise ValueError('empty sequence outside contract')
            nums['len('+tag+')']=len(x)
            add('ends('+tag+')',x[0]==x[-1],1)
            add('distinct('+tag+')',len(set(x))==len(x),3)
            add('constant('+tag+')',all(y==x[0] for y in x),3)
            add('sorted('+tag+')',all(y<=z for y,z in zip(x,x[1:])),3)
            if type(x)!=str:seq[tag]=set(x)
        else:raise TypeError('field type')
    for a,b in combinations(nums,2):
        for op,value in [('=',nums[a]==nums[b]),('<',nums[a]<nums[b]),('>',nums[a]>nums[b])]:
            add(a+op+b,value,1)
    for a,v in nums.items():
        add(a+'=1',v==1,1)
        for b,t in seq.items():
            if len(a)==1:add(a+' in '+b,v in t,2)
    for a,b in permutations(seq,2):
        add(a+' subset '+b,seq[a]<=seq[b],4)
        for c in seq:
            if c not in (a,b):
                add(a+' minus '+b+'='+c,seq[a]-seq[b]==seq[c],5)
    return checks

def compile_rows(rows):
    if not rows:raise ValueError('empty')
    first=features(rows[0])
    bits={n:0 for n in first}
    for i,row in enumerate(rows):
        checks=features(row)
        if checks.keys()!=first.keys():raise ValueError('mixed types')
        for k,(v,c) in checks.items():
            if v:bits[k]|=1<<i
    return {k:(bits[k],c) for k,(v,c) in first.items()}

def predict(program,row):
    probes=features(row)
    path=[]
    for name,match,value in program['steps']:
        answer=probes[name][0]
        path.append((name,answer))
        if answer==match:return value,path
    return program['default'],path

def execute(program,bank,mask):
    positive=spend=0
    for name,match,value in program['steps']:
        bits,cost=bank[name];spend+=cost*mask.bit_count()
        stop=mask&(bits if match else ~bits)
        if value:positive|=stop
        mask^=stop
    if program['default']:positive|=mask
    return positive,spend

def synthesize(bank,known,gold,depth=6,width=24):
    """Fit only on labelled bits. Per-level dominance pruning is exact for fixed prefix exposure."""
    if not known:raise ValueError('unlabelled')
    target=gold&known
    probes=[]
    masks={}
    for k,(v,c) in sorted(bank.items(),key=lambda t:(t[1][1],t[0])):
        for flip,hit in ((True,known&v),(False,known&~v)):
            if not hit or hit==known:continue
            if hit not in masks:
                masks[hit]=1;probes.append((k,flip,hit,c))
    options=[];beam=[(known,0,0,())];seen=0
    for j in range(depth+1):
        frontier={}
        for pool,dead,spent,steps in beam:
            yes=(pool&target).bit_count()
            no=pool.bit_count()-yes
            loss=dead+min(yes,3*no)
            options.append(((loss,spent,len(steps),steps),dict(steps=steps,default=yes>3*no)))
            if j==depth or not yes or not no:continue
            for name,match,hit,cost in probes:
                gone=hit&pool
                if not gone or gone==pool:continue
                pos=(gone&target).bit_count()
                neg=gone.bit_count()-pos
                val=pos>3*neg
                failures=dead+min(pos,3*neg)
                charges=spent+cost*pool.bit_count()
                rest=pool^gone
                nxt=steps+((name,match,val),)
                seen+=1
                prior=frontier.get(rest)
                quality=(failures,charges,nxt)
                if prior is None or quality<prior:frontier[rest]=quality
        def beamkey(item):
            remaining,(errors,price,path)=item
            positives=(remaining&target).bit_count()
            negatives=remaining.bit_count()-positives
            return (errors, min(positives,3*negatives),remaining.bit_count(),price,path)
        beam=[(rest,*rec) for rest,rec in sorted(frontier.items(),key=beamkey)[:width]]
        if not beam:break
    options.sort(key=lambda t:t[0])
    return options[0][1],seen

def confusion(pred,labels,mask):
    fp=(pred&~labels&mask).bit_count()
    fn=(~pred&labels&mask).bit_count()
    return dict(correct=mask.bit_count()-fp-fn,n=mask.bit_count(),fp=fp,fn=fn)

def disagreement(bank,known,labels,unseen,seed):
    rng=random.Random(seed)
    # Resample the labelled pool; uncertain unseen inputs receive priority.
    population=[i for i in range(known.bit_length()) if (known>>i)&1]
    predictions=[]
    for j in range(7):
        subset=sum(1<<i for i in rng.sample(population,max(2,len(population)*3//4)))
        team,_=synthesize(bank,subset,labels&subset,width=7)
        predictions.append(execute(team,bank,unseen)[0])
    def priority(i):
        votes=sum((p>>i)&1 for p in predictions)
        return (abs(2*votes-len(predictions)),rng.random())
    return sorted([i for i in range(unseen.bit_length()) if (unseen>>i)&1],key=priority)

def learn(rows,feedback,hidden,seed,active=True):
    bank=compile_rows(rows)
    n=len(rows);universe=(1<<n)-1
    selected=list(range(12));known=gold=0
    rounds=[]
    for gen in range(6):
        for i in selected:
            if known&(1<<i):raise ValueError('duplicate label')
            known|=1<<i
            if feedback(i):gold|=1<<i
        program,seen=synthesize(bank,known,gold)
        pred,spent=execute(program,bank,known)
        rounds.append(dict(picked=selected,labels=known.bit_count(),program=program,expanded=seen,
                           training=confusion(pred,gold,known),units=spent))
        if gen<5:
            if active:
                selected=disagreement(bank,known,gold,universe^known,seed*7+gen)[:8]
            else:
                selected=random.Random(seed*7+gen).sample([i for i in range(n) if not known>>i&1],8)
    # Model selection never observes the test labels.
    results=[]
    for item in rounds:
        prediction,cost=execute(item['program'],hidden[0],hidden[1])
        results.append(dict(prediction=prediction,units=cost))
    return rounds,results
