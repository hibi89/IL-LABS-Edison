"""Study D. Rebuild after feedback; never select a team on the final two blocks."""
import argparse,sys,json
from pathlib import Path
import engine,lab,observatory as obs,lab20,studio,transfer20,challenges,dialect,weave,sparks,memory20

SPLITS=('grid','dialog')
def course():
    base=obs.training()
    examples=challenges.support('matrix')+challenges.support('chats')
    blocks=[]
    for group in [('m0','m1','c0'),('m2','m3','c1'),('m4','m5','c2','c3'),('m6','m7','c4','c5')]:
        blocks.append([r for r in examples if r['family'] in group])
    return base,blocks

def freeze(root,write=False):
    base,blocks=course()
    fit=studio.apprenticeship(base,blocks)
    inputs={s:engine.digest(transfer20.rows(s)) for s in SPLITS}
    schema=engine.digest([Path(p.__file__).read_text(encoding='utf8') for p in
       (studio,transfer20,obs,dialect,sparks,memory20,weave,lab20,challenges)]+[Path(__file__).read_text(encoding='utf8')])
    plan=dict(name='D',schema=schema,new=inputs,fit=fit,
              target='both blocks: higher correct, no extra FP or FN vs direct, no local model calls')
    if write:(root/'transfer').mkdir(exist_ok=True)
    lab.publish(root/'transfer'/'plan.json',lab.encode(plan),not write)
    return plan

def measures(rows,predictions,reference):
    if len(rows)!=len(predictions):raise ValueError('length')
    trace=[dict(uid=r['uid'],gold=r['gold'],raw=y) for r,y in zip(rows,predictions,strict=True)]
    fp=sum(r['raw']==1 and not r['gold'] for r in trace)
    fn=sum(r['raw']==0 and r['gold'] for r in trace)
    bad=sum(r['raw'] is None for r in trace)
    saved=[];broken=[]
    for r,b in zip(trace,reference,strict=True):
        if r['uid']!=b['uid']:raise ValueError('mismatch')
        change=int(r['raw']==r['gold'])-int(b['raw']==b['gold'])
        if change:saved.append(r['uid']) if change>0 else broken.append(r['uid'])
    return dict(n=len(rows),correct=len(rows)-fp-fn-bad,fp=fp,fn=fn,invalid=bad,loss=3*fn+fp+bad*4,
                saved=saved,broken=broken,trace=trace)

def run(root,live=False,deadline=0):
    plan=freeze(root)
    design=plan['fit']
    old,blocks=course();corpus=old+sum(blocks,[])
    initial=weave.freeze(root)
    c=dialect.train(root)
    code=c['winner']
    combined=engine.digest([plan,initial,c])
    lab.publish(root/'transfer'/'selections.json',lab.encode(combined),not live)
    final={}
    for split in SPLITS:
        rows=transfer20.rows(split)
        raw=obs.collect(root,'transfer/'+split,rows,('direct','permuted'),live,deadline,combined)
        direct=dialect.control(rows,raw)
        pools=dialect.block(root,'transfer-'+split,rows,[code],combined,live,deadline)
        formatted=dialect.grade(rows,pools[code])
        texts=[x['text'] for x in rows]
        routes=studio.infer(design,corpus,texts)
        frozen='full/weighted'
        fixed=studio.infer(design,corpus,texts,frozen)
        scores={}
        predictions={'studio':[r['pred'] for r in routes],'fixed':[r['pred'] for r in fixed],
                     'keywords':[memory20.keyword(t) for t in texts],
                     'all':[sparks.predict(initial['readers']['all'],t) for t in texts]}
        packed=weave.pack(rows,initial['readers'],obs.unpack(rows,raw))
        predictions['joint']=[weave.vote(initial['rule'],x) for x in packed]
        for key,values in predictions.items():
            scores[key]=measures(rows,values,direct['trace'])
        s=scores['studio']
        verdict=s['correct']>direct['correct'] and s['fp']<=direct['fp'] and s['fn']<=direct['fn']
        final[split]=dict(rows=rows,eligible=verdict,scores=scores,routes=routes,
                          direct=direct,formatted=formatted)
    result=dict(inputs=combined,splits=final)
    lab.publish(root/'transfer'/'result.json',lab.encode(result),not live)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path);p.add_argument('--freeze',action='store_true')
    p.add_argument('--until',type=int,default=0)
    a=p.parse_args()
    if a.freeze:
        plan=freeze(a.root,True)
        print(plan['fit']['chosen'],plan['fit']['rule'],engine.digest(plan))
    else:
        for s,v in run(a.root,bool(a.until),a.until)['splits'].items():
            print(s,'direct',v['direct']['correct'],'format',v['formatted']['correct'],
                  [(k,a['correct'],a['fp'],a['fn']) for k,a in v['scores'].items()])
