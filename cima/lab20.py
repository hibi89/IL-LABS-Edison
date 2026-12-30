"""End-to-end frozen development, collection and comparison for the 2.0 study."""
from pathlib import Path
import sys,argparse,json,statistics,time
from collections import Counter
import engine,lab,observatory as obs,forge,memory20 as memory,challenges

SPLITS=('matrix','chats')
VARIANTS=('adaptive','reset','even','random')
SEED=731
def source():
    return engine.digest({n:Path(__file__).with_name(n+'.py').read_text(encoding='utf8')
        for n in ('lab20','challenges','forge','memory20','observatory','patient',
                  'arena_data','contrast','engine','model','capacity')})

def measure_dev(dev,answers):
    plans={};programs={}
    for mode in forge.MODES:
        parts=forge.prepare(dev,answers,mode)
        bank=memory.coach(dev,mode)
        variants=VARIANTS if mode=='select' else ('adaptive',)
        for variant in variants:
            k=mode if variant=='adaptive' else 'strategy-'+variant
            result=forge.evolve(parts,seed=SEED,variant=variant)
            winner=forge.stable_program(result,parts)
            programs[k]=dict(expr=winner,memory=mode)
            plans[k]=dict(result=result,bank=bank,winner=winner)
            if k=='select':
                programs['last']=dict(expr=result['champion'],memory=mode)
    for k in (*obs.ROLES,'keywords','recall'):
        programs[k]=dict(expr=k,memory='select' if k=='recall' else 'off')
    return plans,programs

def freeze(root,write=False):
    data=obs.training()
    raw=obs.collect(root,'dev',data)
    plans,programs=measure_dev(data,obs.unpack(data,raw))
    lock=dict(study='CIMA-2.0-A',source=source(),training=engine.digest(raw),seed=SEED,
        programs=programs,decisions=engine.digest(plans),main='select',control='direct',
        split={s:engine.digest(challenges.support(s)) for s in SPLITS},
        criteria='per split at most baseline errors of each class, higher accuracy, no extra calls/tokens',
        training_cost=[len(raw),sum(r['tokens'] for r in raw),round(sum(r['seconds'] for r in raw),3)])
    lab.publish(root/'development.json',lab.encode(plans),not write)
    lab.publish(root/'lock.json',lab.encode(lock),not write)
    return lock,plans

def compare(base,other):
    changes={'saved':[],'broken':[],'shared':[]}
    for b,r in zip(base['trace'],other['trace'],strict=True):
        if b['uid']!=r['uid'] or b['gold']!=r['gold']:raise ValueError('misaligned')
        wrong=b['raw']!=b['gold'];miss=r['raw']!=r['gold']
        if wrong or miss:
            changes['shared' if wrong and miss else 'saved' if wrong else 'broken'].append(r['uid'])
    changes['pass']=other['correct']>base['correct'] and all(other[k]<=base[k] for k in ('fn','fp','tokens','calls'))
    return changes

def evaluate_split(rows,answers,programs,plans):
    result={};cache={}
    for k,policy in programs.items():
        m=policy['memory']
        if m not in cache:cache[m]=forge.build_features(rows,answers,m,plans[m]['bank'])
        result[k]=forge.evaluate(policy['expr'],cache[m],True)
    for k,r in result.items():r['delta']=compare(result['direct'],r)
    return result

def run(root,live=False,deadline=0):
    lock,plans=freeze(root,write=live)
    results={}
    for split in SPLITS:
        records=challenges.support(split)
        runs=obs.collect(root,split,records,live=live,deadline=deadline,seal=engine.digest(lock))
        signals=obs.unpack(records,runs)
        scores=evaluate_split(records,signals,lock['programs'],plans)
        results[split]=dict(scores=scores,records=records,pool=[len(runs),sum(r['tokens'] for r in runs),
             round(sum(r['seconds'] for r in runs),3)],signals=signals,
             reorder=sum(a['direct']['value']!=a['permuted']['value'] for a in signals.values()))
        if live:print(split,[(k,v['correct'],v['fp'],v['fn'],v['calls']) for k,v in scores.items()],flush=True)
    result=dict(lock=lock,results=results,eligible=all(r['scores']['select']['delta']['pass'] for r in results.values()))
    lab.publish(root/'result.json',lab.encode(result),not live)
    return result

def regression(root):
    original=obs.training()
    raw=obs.collect(root,'dev',original)
    votes=obs.unpack(original,raw)
    # The seven IDs are from the original 1.2 failure report. Diagnostic only.
    ids=['d1-'+str(i) for i in (47,11,45,43,23,27,37,19,13,5,21)]
    failed=[r for r in original if r['uid'] in ids and r['gold']==1]
    if len(failed)!=7:raise ValueError('regression set')
    return {k:[r['uid'] for r in failed if votes[r['uid']][k]['value']] for k in obs.ROLES}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['freeze','collect','verify'])
    p.add_argument('root',type=Path);p.add_argument('--until',type=int,default=0)
    a=p.parse_args()
    if a.action=='freeze':
        plan,_=freeze(a.root,True)
        print(plan['programs'])
    else:
        if a.action=='collect' and not a.until:raise ValueError('specify a local experiment end epoch')
        report=run(a.root,a.action=='collect',a.until)
        print('Verified',engine.digest(report),report['eligible'])
