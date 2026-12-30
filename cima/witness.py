"""G2. Challenge consensus on inputs with the same observable feature vector."""
import random
import apprentice as g

def views(row):
    # These preserve every order relation. Include compact and offset names.
    keys=sorted(set(row[0]+row[3]))
    for shift in (1001,-1001,1):
        yield tuple([x+shift for x in group] for group in row)
    dense={n:i for i,n in enumerate(keys)}
    yield tuple([dense[x] for x in group] for group in row)

def recommend(pool,feedback,seed,mode,budget=12):
    trace=[]
    def label(row):
        v=feedback(row)
        if type(v)!=bool:raise ValueError('feedback')
        trace.append((row,v))
        return v
    fit=g.learn(pool,label,seed,budget=budget)
    if mode=='split':return fit
    if mode not in ('check','random'):raise ValueError(mode)
    if fit['team'] is None:return fit
    # Prefer testing at least one accepted example. Failure blocks the proposed team.
    sorted_rows=sorted(trace,key=lambda item:(not item[1],len(item[0][0])))
    choices=[]
    if mode=='check':
        for row,answer in sorted_rows:
            for x in views(row):
                if not g.valid(x) or any(g.read(op,row)!=g.read(op,x) for op in g.grammar(3)):
                    raise ValueError('broken invariant')
                choices.append((x,answer,row))
    else:
        extras=[x for x in pool if all(x!=p for p,_ in trace)]
        random.Random(seed).shuffle(extras)
        choices=[(x,g.decide(fit['team'],x),None) for x in extras]
    fit['audit']=[]
    for x,expected,parent in choices:
        if len(trace)>=budget:break
        if any(x==known for known,_ in trace):continue
        actual=label(x)
        fit['audit'].append(dict(row=x,parent=parent,expected=expected,actual=actual))
        if actual!=expected:
            fit['team']=None;fit['reason']='unexpected'
            break
    fit['asked']=len(trace)
    if not fit['audit']:
        fit['team']=None;fit['reason']='no audit budget'
    return fit
