"""Edit only propose() for a new offline variant. No product code or reference answers required.
This is a policy demonstration using captured responses, not another live application call.
"""
from pathlib import Path
from datetime import datetime
from common import ROOT, put, put_rows, read_rows, fingerprint
from paired import keyed, compare,stats,breakdown
import argparse

def propose(payload, original, strict):
    # Try a less conservative policy for legacy voice messages without an attached question ID.
    # Only allow the old behaviour before any correction. Otherwise require explicit linkage.
    if 'id_scope' in payload:
        return strict
    prompts=0
    for item in payload['events']:
        if item['type']=='interrupt':
            return strict
        if item.get('voicePrompt')=='yes':
            if 'reply_to' not in item and prompts==1:
                return original
        elif item['type']=='prompt':
            prompts+=1
    return strict

def experiment(dest):
    root=ROOT/'frozen/v1'
    data=read_rows(root/'inputs.jsonl')
    baseline=read_rows(root/'A.jsonl')
    a=keyed(baseline)
    b=keyed(read_rows(root/'B.jsonl'))
    trial=[]
    for d in data:
        k=d['id'];x=d['payload']
        trial.append(dict(id=k,input_hash=fingerprint(x),value=propose(x,a[k]['value'],b[k]['value'])))
    truth=read_rows(root/'truth.jsonl')
    details=compare(data,truth,baseline,trial)
    dest.mkdir(parents=True,exist_ok=False)
    put_rows(dest/'inputs.jsonl',data);put_rows(dest/'truth.jsonl',truth)
    put_rows(dest/'A.jsonl',baseline);put_rows(dest/'B.jsonl',trial)
    put_rows(dest/'decisions.jsonl',details)
    report=breakdown(details)
    put(dest/'groups.json',report)
    print('Exploratory replay on known cases. Not a holdout.')
    for name,r in report.items():
        print(name,'A',r['A']['correct'],'variant',r['B']['correct'],'of',r['n'])
    print(dest)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=ROOT/'runs'/('variant-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')))
    experiment(p.parse_args().out)
