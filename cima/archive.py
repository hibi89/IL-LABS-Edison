"""Read-only replay, including the old 32-case plan with the 16-case reader bug."""
from pathlib import Path
import json,trial,evidence,fresh,engine

def historical(d):
    p=trial.freeze(d/'pilot.jsonl')
    saved=json.loads((d/'freeze.json').read_bytes())
    if saved!=p:
        sources={name:Path(__file__).with_name(name).read_text(encoding='utf8')
                 for name in ('trial.py','engine.py','model.py','evidence.py')}
        sources['evidence.py']=sources['evidence.py'].replace('range(0,len(data),4)','range(0,16,4)')
        if dict(p,spec=engine.digest(sources))!=saved:raise ValueError('unrecognized historical freeze')
    old=evidence.replay(d/'pilot.jsonl')
    new=evidence.replay(d/'blind.jsonl',trial.inputs(saved),saved)
    for name,record in [('pilot',old),('blind',new)]:
        header,*batches=map(json.loads,(d/(name+'.jsonl')).read_bytes().splitlines())
        record['cases']=header['cases']
        votes={(b['role'],i):bool(value) for b in batches for i,value in zip(b['ids'],b['values'])}
        for row in record['results']:
            for t,x in zip(row['trace'],record['cases']):
                if row['key'] in ('owner','recall','majority'):
                    t['votes']=[votes[k,x['id']] for k in ('money','history','approval')]
                    if row['key']=='recall' and x['path'][0]==x['path'][-1] and not t['votes'][2]:
                        t['votes'].append(votes['return',x['id']])
        record['pools']={'shared':[record['actual_calls'],record['actual_tokens'],record['seconds']]}
    return {'pilot':old,'blind':new}

def read(d):
    if d is None:return {}
    records=historical(d) if (d/'freeze.json').exists() else {}
    if (d/'plan.json').exists():
        p=json.loads((d/'plan.json').read_bytes())
        if p!=fresh.plan(p['digest']):raise ValueError('modified plan')
        for group in p['groups']:
            records[group]=dict(fresh.process(d,p,group),digest=p['digest'],model=p['model'])
    if not records:raise ValueError('no experiment files')
    return records
