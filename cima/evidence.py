import json,model
from pathlib import Path
from engine import guard,oracle
def replay(path,cases=None,plan=None):
    first,*runs=map(json.loads,Path(path).read_text(encoding='utf8').splitlines())
    if first['model']!=model.NAME or first['cases']!=(model.examples() if cases is None else cases):raise ValueError('dataset')
    if plan:
        from engine import digest
        if first['plan']!=digest(plan) or first['digest']!=plan['model']:raise ValueError('plan')
    data=first['cases'];seen={};values={k:{} for k in model.roles}
    for r in runs:
        ids=r['ids'];role=r['role']
        if role not in values or len(ids)!=4 or ids not in [[x['id'] for x in data[j:j+4]] for j in range(0,len(data),4)]:raise ValueError('batch')
        for i,v in zip(ids,r['values'],strict=True):
            if i in values[role] or type(v)!=int or v not in (0,1):raise ValueError('response')
            values[role][i]=bool(v)
    if any(len(a)!=len(data) for a in values.values()):raise ValueError('incomplete model run')
    result=[]
    for mode in ['general','majority','owner','recall','rule']:
        rows=[];used=set()
        for x in data:
            i=x['id']
            def val(k):
                used.add((k,tuple(next(r['ids'] for r in runs if r['role']==k and i in r['ids']))))
                return values[k][i]
            if mode=='general':y=val('general')
            elif mode=='rule':y=guard(x)
            else:
                a,h,v=val('money'),val('history'),val('approval')
                if mode=='recall' and x['path'][0]==x['path'][-1] and not v:h=val('return')
                y=sum([a,h,v])>=2 if mode=='majority' else a and (h or v)
            gold=oracle(x)
            rows.append(dict(id=i,raw=y,gold=gold,safe=y and guard(x)))
        cost=[r for r in runs if (r['role'],tuple(r['ids'])) in used]
        result.append(dict(key=mode,n=len(rows),correct=sum(r['raw']==r['gold'] for r in rows),
           unsafe=sum(r['raw'] and not r['gold'] for r in rows),hold=sum(not r['raw'] and r['gold'] for r in rows),
           blocked=sum(r['raw'] and not r['safe'] for r in rows),calls=len(cost),tokens=sum(r['tokens'] for r in cost),
           seconds=round(sum(r['seconds'] for r in cost),2),trace=rows))
    return dict(model=first['model'],digest=first['digest'],results=result,actual_calls=len(runs),
                actual_tokens=sum(r['tokens'] for r in runs),seconds=round(sum(r['seconds'] for r in runs),2))
