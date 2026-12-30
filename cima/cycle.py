"""CIMA 1.1: two bounded synthetic tasks. Dev failures alone guide proposals."""
import random
from collections import Counter
from engine import digest

TASKS=('order','queue')
# A exact primary comparison, B inspect full history on ambiguity,
# C combine by field ownership, D stop after a failed primary check.
KEYS=tuple(f'{i:04b}' for i in range(16))
ARMS=('0010','1010','0110','1110')
def cases(task,seed,split,n):
    if task not in TASKS:raise ValueError('unknown task')
    rng=random.Random(f'cima11:{task}:{seed}:{split}')
    data=[]
    for i in range(n):
        k=rng.randrange(16)
        length=rng.randint(8,15) if split=='blind' else rng.randint(3,7)
        if task=='order':
            bill=rng.randrange(10,100)*10+2
            path=[rng.choice('ABCD')]*length
            if k&1:path[rng.randrange(1,length-1)]='Z'
            if k&2:path[-1]='Y'
            x=dict(bill=bill,paid=bill+(1 if k&4 else 0),path=''.join(path),
                   approval=length if k&8 else length-1)
        else:
            start=rng.sample(range(100),length)
            delta=[['remove',start[0]],['add',101]]
            actual=start[1:]+[101]
            if k&1:actual=start[:]
            if k&2:actual.pop()
            if k&4:delta=delta+delta
            if k&8:actual.reverse()
            x=dict(snapshot=start,changes=delta,latest=actual)
        data.append(dict(id=f'{task}-{seed}-{split}-{i}',**x))
    return data
def truth(x):
    if 'bill' in x:
        return x['bill']==x['paid'] and (not any(a!=b for a,b in zip(x['path'],x['path'][1:])) or x['approval']==len(x['path']))
    state=set(x['snapshot'])
    for op,i in x['changes']:
        if op=='remove' and i in state:state.remove(i)
        elif op=='add' and i not in state:state.add(i)
        else:return False
    return sorted(state)==sorted(x['latest'])
def signals(x):
    if 'bill' in x:
        p=x['path']
        # Deliberately lossy sensor is an experimental control, not an LLM.
        return (x['bill']//10==x['paid']//10,x['bill']==x['paid'],
                p[0]==p[-1],len(set(p))==1,x['approval']==len(p))
    prior=x['snapshot'];events=x['changes'];latest=x['latest']
    # Synthetic contract: one removal followed by one new id.
    expected=set(prior)-{events[0][1]}|{events[1][1]}
    return (len(prior)==len(latest),Counter(latest)==Counter(list(expected)),
            len(events)%2==0,len(events)==2,False)
def decide(x,key,features=None):
    loose,exact,short,full,approved=features or signals(x)
    safety=exact and (full or approved)
    if key=='rule':return safety,safety,0,[exact,full,approved]
    if key not in KEYS:raise ValueError('unknown candidate')
    a,b,c,d=map(int,key)
    primary=exact if a else loose
    if (d or a) and not primary:return False,False,1,[False,None,None]
    recall=b and short and not approved
    history=full if recall else short
    raw=primary and (history or approved) if c else sum([primary,history,approved])>=2
    return raw,raw and safety,3+int(recall),[primary,history,approved]
def measure(data,key,details=False,prepared=None):
    tally=Counter();reasons=Counter();rows=[]
    examples={}
    for i,x in enumerate(data):
        features,gold=prepared[i] if prepared else (signals(x),truth(x))
        raw,safe,calls,votes=decide(x,key,features)
        if calls>4:raise ValueError('over budget')
        tally['unsafe']+=int(raw and not gold)
        tally['hold']+=int(not raw and gold)
        tally['leak']+=int(safe and not gold)
        tally['calls']+=calls
        tally['correct']+=int(raw==gold)
        if raw!=gold:
            loose,exact,short,full,valid=features
            reason='primary' if votes[0]!=exact else 'history' if short!=full and not valid and votes[1]!=full else 'merge'
            reasons[reason]+=1
            examples.setdefault(reason,x)
        if details:rows.append(dict(id=x['id'],raw=raw,safe=safe,gold=gold,votes=votes,calls=calls))
    result=dict(tally,key=key,n=len(data),reasons=dict(reasons),examples=examples)
    if details:result['trace']=rows
    return result
def rank(r):return (r['leak'],r['unsafe'],r['hold'],r['calls'])
def propose(current,issue,seen):
    bit={'primary':0,'history':1,'merge':2,'cost':3}[issue]
    def order(k):
        changes=sum(i!=j for i,j in zip(current,k))
        return (k[bit]!='1',changes,k)
    return min((k for k in KEYS if k not in seen),key=order)
def design(task,seed,n,budget,carry=True,cache=True):
    if type(seed)!=int or not 0<=seed<2**31 or n not in (128,256,512,1024) or type(budget)!=int or not 5<=budget<=16:raise ValueError('plan bounds')
    history=[];parent=None
    for gen in range(3):
        train=cases(task,seed,'train'+str(gen),n//2)
        dev=cases(task,seed,'select'+str(gen),n//2)
        memo={}
        prepared={flag:[(signals(x),truth(x)) for x in batch] for flag,batch in enumerate((train,dev))} if cache else {}
        def assess(batch,k):
            token=(batch is dev,k)
            if token not in memo:memo[token]=measure(batch,k,prepared=prepared.get(batch is dev))
            return memo[token]
        paths=[]
        for mode in ('failure','random'):
            prior=parent if carry else None
            start=prior['champion'] if prior else ARMS[0]
            rng=random.Random(f'{seed}:{task}:{gen}')
            seen={};cards=[];key=start
            while len(seen)<budget:
                val=assess(train,key);seen[key]=val
                best=min(seen.values(),key=rank)
                issue=max(best['reasons'],key=best['reasons'].get,default='cost')
                if len(seen)==budget:break
                cause=prior['hint'] if prior and len(seen)==1 else issue
                example=prior['example'] if prior and len(seen)==1 else best['examples'].get(cause)
                key=(propose(best['key'],cause,seen) if mode=='failure'
                     else rng.choice([k for k in KEYS if k not in seen]))
                cards.append(dict(parent=best['key'],issue=cause,proposal=key,example=example,
                    gain=assess(train,key)['correct']-best['correct'],cost=assess(train,key)['calls']-best['calls']))
            chosen=best['key']
            paths.append(dict(mode=mode,sequence=list(seen),champion=chosen,hint=issue,example=best['examples'].get(issue),
                development=list(seen.values()),cards=cards,validation=assess(dev,chosen),
                spend=sum(x['calls'] for x in seen.values())+assess(dev,chosen)['calls']))
        winner=min(paths,key=lambda t:(rank(t['validation']),t['spend']))
        history.append(dict(round=gen+1,parent=parent['champion'] if parent and carry else None,
            train=digest(train),selection=digest(dev),paths=paths,champion=winner['champion'],method=winner['mode']))
        parent=winner
    return dict(task=task,seed=seed,n=n,budget=budget,carry=carry,history=history,champion=parent['champion'])
def freeze(seed,n,budget):
    return {task:[design(task,seed,n,budget,carry) for carry in (True,False)] for task in TASKS}
def evaluate(frozen):
    answers={}
    for task in TASKS:
        inherited,cold=frozen[task]
        data=cases(task,inherited['seed'],'blind',inherited['n'])
        keys=list(dict.fromkeys(['rule',*ARMS,inherited['champion'],cold['champion']]))
        scores={key:measure(data,key,True) for key in keys}
        base=scores[ARMS[0]]['trace']
        for row in scores.values():
            row['rescued']=[a['id'] for a,b in zip(base,row['trace']) if a['raw']!=a['gold'] and b['raw']==b['gold']]
            row['broken']=[a['id'] for a,b in zip(base,row['trace']) if a['raw']==a['gold'] and b['raw']!=b['gold']]
        picked=scores[inherited['champion']];control=scores[cold['champion']]
        delta=rank(picked)[:3],rank(control)[:3]
        def spend(plan):return sum(p['spend'] for h in plan['history'] for p in h['paths'])
        costs=[spend(p)+scores[p['champion']]['calls'] for p in (inherited,cold)]
        benefit=picked['key']!=control['key'] and not any(rank(picked)[:2]) and delta[0]<=delta[1] and costs[0]<=costs[1] and (delta[0]!=delta[1] or costs[0]<costs[1])
        verdict='reject' if picked['unsafe'] or picked['leak'] else 'review' if rank(picked)<rank(scores['rule']) else 'keep'
        answers[task]=dict(cases=data,scores=scores,decision=verdict,carry_benefit=benefit,costs=costs)
    return answers
