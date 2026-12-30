"""Build a local, interactive explanation of the synthetic counterexample experiment."""
from pathlib import Path
import json,sys
import engine,lab,question_bench

def data(root):
    raw=json.loads((root/'questions-result.json').read_bytes())
    finite=json.loads((root/'finite.json').read_bytes())
    coverage=json.loads((root/'coverage.json').read_bytes())
    if raw['version']!=engine.digest(question_bench.plan(root)):raise ValueError('version')
    steps=raw['runs'][0]['example']['contrast']
    changed=[dict(step=i,row=x['row'],before=x['before'],gold=x['actual'])
             for i,r in enumerate(steps) for x in r['added'] if x['before']!=x['actual']]
    if not changed:raise ValueError('no counterexample')
    return dict(steps=[dict(n=r['n'],rule=r['program']) for r in steps],changed=changed,
                scores=raw['totals'],coverage=coverage['scores'],finite=finite['report'],
                proof=engine.digest(raw))

def render(values):
    file=Path(__file__).with_name('inquiry.html')
    return file.read_text(encoding='utf8').replace('__RECORD__',lab.encode(values).decode().replace('<',r'\u003c'))

if __name__=='__main__':
    root=Path(sys.argv[1]);page=render(data(root))
    lab.publish(root/'inquiry.html',page.encode('utf8'))
