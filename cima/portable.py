"""Portable numerical twin of the selected Studio program. No network or raw user logs."""
from pathlib import Path
import random,json,math
import studio,engine,lab,tournament

def export_reader(name,rows):
    view,method=name.split('.')
    if method=='nearest':
        return dict(view=view,method=method,examples=[[r['text'],r['gold']] for r in rows])
    weights={}
    bias=0.
    if method=='centroid':
        sizes=[sum(x['gold']==j for x in rows) for j in (0,1)]
        for x in rows:
            factor=(2*x['gold']-1)/sizes[x['gold']]
            for k,v in studio.vector(x['text'],view).items():
                weights[k]=weights.get(k,0.)+factor*v
    elif method=='margin':
        order=rows[:];rng=random.Random(73)
        for _ in range(4):
            rng.shuffle(order)
            for x in order:
                vec=studio.vector(x['text'],view);y=x['gold']*2-1
                error=max(0,1-y*(studio.dot(weights,vec)+bias))
                if error:
                    factor=min(.5,error/1.05)*y
                    for k,v in vec.items():weights[k]=weights.get(k,0.)+factor*v
                    bias+=.05*factor
    else:raise ValueError('unknown fit')
    return dict(view=view,method=method,weights=weights,bias=bias)

def export(root):
    p=json.loads((root/'transfer/plan.json').read_bytes())
    fit=p['fit']
    a,b=tournament.course();corpus=a+sum(b,[])
    if engine.digest(corpus)!=fit['training']:raise ValueError('training data')
    selected=fit['chosen'];rule=fit['rule']
    if rule!=fit['alternatives'][selected]:raise ValueError('selection')
    bank=studio.remember(corpus,selected.split('/')[0],seed=fit['seed'])
    return dict(rule=rule,training=len(bank),objective=selected,signature=engine.digest(p),
                roles={k:export_reader(k,bank) for k in sorted(set(rule))})

def render(bundle,summary):
    page=Path(__file__).with_name('reader.html').read_text(encoding='utf8')
    return page.replace('__BUNDLE__',lab.encode(dict(model=bundle,summary=summary)).decode().replace('<',r'\u003c'))

def expected(bundle,examples):
    base,blocks=tournament.course()
    bank=studio.remember(base+sum(blocks,[]),bundle['objective'].split('/')[0])
    scores={}
    for k in bundle['roles']:
        reader=studio.fit(bank,*k.split('.'))
        scores[k]=[reader(t) for t in examples]
    return scores
