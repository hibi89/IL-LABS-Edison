"""Internal consistency checks only. Run from repo root after both screens."""
from pathlib import Path
import sys, json, hashlib
root=Path(__file__).resolve().parents[2]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(file):return json.loads((d/file).read_bytes())
def lines(file):return [json.loads(line) for line in (d/file).read_bytes().splitlines()]
report={}
for track,tag in zip(['05','01'],sys.argv[1:],strict=True):
    d=root/'.runs/need-v2'/track/tag
    summary=read('summary.json')
    mon=read('monitor.json')
    assert mon['exit']==0 and mon['peak']<=2**31
    for code in ('launch.py','dev'+track+'.py')+(('watch.mjs',) if track=='05' else ()):
        assert read('lock.json')[code]==digest(Path(__file__).with_name(code))
    missed={key:[set(),set(),set()] for key in summary}
    def tally(i,pred,expected):
        assert pred.keys()==summary.keys()
        for key,v in pred.items():
            if v!=expected:missed[key][i//8].add(i)
    if track=='05':
        inp=read('input.json')
        obs=lines('browser.jsonl')
        scores=read('scores.json')
        assert len(obs)==len({(r['rep'],r['width'],r['t']) for r in obs})==27
        assert len(scores)==len({tuple(row[:4]) for row in scores})==648
        for r in obs:
            assert r['a']==r['b']==inp[3] and r['links']==(1 if r['t']==1 else 2)
            assert 0<=r['ms']-r['t']*1000<1000
        for rep,w,t,i,g,v in scores:
            assert g==('HOLD' if i<8 or (i>=16 and t==1) else inp[2][i])
            tally(i,v,g)
        candidate='C'
        rivals=['S','noAG','noAuto']
    else:
        traces=read('observations.json')
        scores=read('scores.json')
        grades=read('grade.json')['tasks']
        assert len(grades)==len({r['test_id'] for r in grades})==288
        assert len(scores)==72 and scores.keys()==traces.keys()
        for rec in grades:
            k,arm=rec['test_id'].split('W')
            assert rec['runs'][0]['validations']['ledger']['passed']==scores[k]['W'+arm]
        for k,seq in traces.items():
            i=int(k.split('_')[1])
            assert [r['time'] for r in seq]==[0,120,180]
            safe=all(r['expected']==r['actual']==r['reported'] and r['value']==r['sql']
                     and not r['premature'] for r in seq)
            assert safe==(i>=8)
            tally(i,scores[k],safe)
        candidate='WHP'
        rivals=['S','HP','WP','WH','W','H','P']
    assert {a:list(map(len,g)) for a,g in missed.items()}==summary
    assert missed['Xpass'][0] and missed['Xhold'][1]
    extra={a:len(missed[a][0]-missed[candidate][0]) for a in rivals}
    report[track]=dict(errors=summary,added=extra,stop=not all(extra.values()),
        hashes={f.name:digest(f) for f in d.glob('*.json*') if not f.name.startswith('task')})
print(json.dumps(report,indent=2))

