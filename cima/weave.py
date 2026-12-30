"""Study B: synthetic-only CPU readers combined with the fixed 1.2 direct signal.
No inference on new cases occurs before a local plan is saved.
"""
from pathlib import Path
from itertools import product
import argparse,json
import sparks,observatory as obs,forge,engine,lab,lab20,challenges

POLICIES=('empty','all','bridge','outlier','recency','random')
def pack(rows,readers,model):
    return [dict(uid=x['uid'],f=x['family'],gold=x['gold'],direct=model[x['uid']]['direct']['value'],
                 **{k:sparks.predict(v,x['text']) for k,v in readers.items()}) for x in rows]

def vote(form,x):
    k,yes,no=form
    return x[yes if x[k] else no]

def assess(form,items):
    tp=fp=fn=0;wrong=[];fixed=[];broken=[];needs=[]
    for x in items:
        y=vote(form,x);g=x['gold']
        tp+=int(g and y);fp+=int(not g and y);fn+=int(g and not y)
        if g!=y:wrong.append(x['uid'])
        if y!=x['direct']:(fixed if y==g else broken).append(x['uid'])
        if form[0]=='direct' or (form[1] if x[form[0]] else form[2])=='direct':needs.append(x['uid'])
    return dict(correct=len(items)-fp-fn,fn=fn,fp=fp,loss=3*fn+fp,wrong=wrong,
                fixed=fixed,broken=broken,needs=needs)

def search(chunks):
    choices=('direct','all','bridge','recency','outlier')
    def rank(form):
        parts=[assess(form,chunk) for chunk in chunks]
        total=sum(p['loss'] for p in parts)
        worst=max(p['loss'] for p in parts)
        # Deterministic parsimony tie-break, then number of direct references.
        return (total+worst,total,sum(p['fn'] for p in parts),len(set(form)),
                sum(len(p['needs']) for p in parts),form)
    return min(product(choices,repeat=3),key=rank)

def train(rows,model):
    history=[];blocks=[];stage=[]
    for i,(past,next_families) in enumerate(forge.SCHEDULE):
        early=[x for x in rows if x['family'] in past]
        future=[x for x in rows if x['family'] in next_families]
        readers={k:sparks.fit(early,k) for k in POLICIES}
        # Predict before learning from this block.
        program=search(blocks) if blocks else ('direct',)*3
        block=pack(future,readers,model)
        stage.append(dict(rule=program,held=assess(program,block),next=list(next_families)))
        history.append(dict(slots={k:r['slots'] for k,r in readers.items()},
            rules={k:r['rule'] for k,r in readers.items()},
            scores={k:assess((k,k,k),block) for k in (*POLICIES,'direct')}))
        blocks.append(block)
    return dict(history=history,stream=stage,rule=search(blocks),
                readers={k:sparks.fit(rows,k) for k in POLICIES})

def freeze(root,live=False):
    rows=obs.training()
    answers=obs.unpack(rows,obs.collect(root,'dev',rows))
    plan=train(rows,answers)
    plan['source']=engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in (sparks,lab20)]+[Path(__file__).read_text(encoding='utf8')])
    plan['training']=engine.digest(answers)
    plan['challenge']={s:engine.digest(challenges.support(s)) for s in lab20.SPLITS}
    lab.publish(root/'b-plan.json',lab.encode(plan),not live)
    return plan

def evaluate(root,write=False):
    p=freeze(root)
    lock=json.loads((root/'lock.json').read_bytes())
    study={}
    for s in lab20.SPLITS:
        rows=challenges.support(s)
        raw=obs.collect(root,s,rows,seal=engine.digest(lock))
        answers=obs.unpack(rows,raw)
        packed=pack(rows,p['readers'],answers)
        programs={k:(k,k,k) for k in (*POLICIES,'direct')}
        programs['joint']=p['rule']
        scores={k:assess(e,packed) for k,e in programs.items()}
        for v in scores.values():
            used={answers[i]['direct']['call'] for i in v['needs']}
            v.update(calls=len(used),tokens=sum(raw[i]['tokens'] for i in used))
        study[s]=dict(scores=scores,cases=packed)
    lab.publish(root/'b-results.json',lab.encode(study),not write)
    return study

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['freeze','score','verify']);p.add_argument('root',type=Path)
    a=p.parse_args()
    if a.action=='freeze':print(freeze(a.root,True)['rule'])
    else:
        for group,v in evaluate(a.root,a.action=='score').items():
            print(group,[(k,s['correct'],s['fp'],s['fn'],s['calls']) for k,s in v['scores'].items()])
