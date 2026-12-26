"""Generic A/B scoring for separately collected JSONL predictions."""
import argparse, re
from pathlib import Path
from collections import Counter
from common import read_rows,put,put_rows,fingerprint

def keyed(rows):
    out={}
    for row in rows:
        k=row.get('id')
        if not isinstance(k,str) or not k.strip() or k in out:
            raise ValueError('Empty or repeated id: '+str(k))
        out[k]=row
    return out

def compare(inputs,truth,baseline,candidate):
    bag,t,a,b=map(keyed,(inputs,truth,baseline,candidate))
    if not bag or not set(bag)==set(t)==set(a)==set(b):
        raise ValueError('Mismatch: inputs, answers and both predictions must have identical IDs')
    details=[]
    for k,entry in bag.items():
        expected=fingerprint(entry['payload'])
        for batch in (t,a,b):
            if batch[k]['input_hash']!=expected:raise ValueError('Changed input: '+k)
            if not isinstance(batch[k].get('value'),str) or not batch[k]['value'].strip():
                raise ValueError('Prediction must be a non-empty string: '+k)
        y,ap,bp=[table[k]['value'] for table in (t,a,b)]
        tag=('same_ok' if bp==y else 'loss') if ap==y else ('win' if bp==y else 'same_bad')
        details.append(dict(id=k,group=t[k]['group'],expected=y,A=ap,B=bp,change=tag))
    return details

def stats(rows):
    counts=Counter(r['change'] for r in rows)
    d=dict(n=len(rows),win=counts['win'],loss=counts['loss'],same_bad=counts['same_bad'],same_ok=counts['same_ok'])
    for arm in ('A','B'):
        d[arm]=dict(correct=sum(r[arm]==r['expected'] for r in rows),
                    false_commit=sum(r[arm]!='HOLD' and r['expected']=='HOLD' for r in rows),
                    excess_hold=sum(r[arm]=='HOLD' and r['expected']!='HOLD' for r in rows),
                    wrong_value=sum(r[arm]!='HOLD' and r['expected']!='HOLD' and r[arm]!=r['expected'] for r in rows))
    return d

def score_folder(source):
    return compare(*(read_rows(source/(k+'.jsonl')) for k in ('inputs','truth','A','B')))

def breakdown(rows):
    return {k:stats([r for r in rows if r['group']==k]) for k in sorted({r['group'] for r in rows})}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path);p.add_argument('output',type=Path)
    args=p.parse_args()
    rows=score_folder(args.folder)
    result=dict(all=stats(rows),groups=breakdown(rows))
    args.output.mkdir(parents=True,exist_ok=False)
    put(args.output/'summary.json',result)
    put_rows(args.output/'cases.jsonl',rows)
    print(result)
