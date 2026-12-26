"""Extend the base audit to supplemental arms and input/answer bindings."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from native.bench import ROOT,hashof
from lab.evidence import check,validate_pairs,sha

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def rows(p):
    with p.open(encoding='utf8') as f:
        for line in f:yield json.loads(line)

def audit(path):
    for item in read(ROOT/'suite.json'):
        out=path/item['id']
        manifest=out/'manifest.json'
        assert check(manifest,item)['state']=='READY_FOR_REVIEW'
        arms=read(out/'limits.json')['arms']
        more={k:v for k,v in arms.items() if k not in item['comparison']}
        if more:validate_pairs(out/'inputs.jsonl',out/'additional.jsonl',more)
        expected={}
        for r,p,y in zip(rows(out/'inputs.jsonl'),rows(out/'private.jsonl'),rows(out/'oracle.jsonl'),strict=True):
            assert hashof(p)==r['payload_sha256']
            expected[r['case_id']]=y
        for arm,v in arms.items():
            assert sha(out/arm/'order.jsonl')==v['inputs_sha256']==sha(out/'inputs.jsonl')
        for f in ['scores.jsonl']+(['additional.jsonl'] if more else []):
            for row in rows(out/f):
                y=expected[row['case_id']]
                assert row['actual']==y
                if y is None:assert row['outcome']=='PENDING'
                else:
                    pred=row['predicted']
                    ok=abs(pred-y)<=5 if item['id']=='07' else pred==y
                    assert ok==(row['outcome'] in ['PASS','HOLD_OK'])
        print(item['id'],len(arms),len(expected),read(manifest)['tested_commit'])

if __name__=='__main__':audit(Path(sys.argv[1]))
