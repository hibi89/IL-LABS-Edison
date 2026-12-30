"""E2 evaluation. Hold labels out until teams have frozen. Every path purchases 52 labels."""
from pathlib import Path
import json,random,sys,argparse
import questions,rules_bench as tasks,spark_rules as rules,exposure,engine,lab

MODES=('novel','sample','contrast')

def unexpected(seed,n):
    """Independent replacement requests. Different field lengths and joint edits."""
    rng=random.Random('E2new'+str(seed))
    result=[]
    for j in range(n):
        size=rng.choice([2,3,4,9,31,42,48])
        original=rng.sample(range(-500,500),size)
        delete=rng.choice(original);fresh=rng.randint(-2000,-501)
        following=[i for i in original if i!=delete]+[fresh]
        a=[delete];b=[fresh]
        kind=rng.randint(0,10)
        if kind==0:a=[fresh];b=[delete]
        if kind==1:following[-1]=rng.choice(following[:-1])
        if kind==2:following=rng.sample(original,len(original))
        if kind==3:b=[fresh,delete]
        if kind==4:a=[min(original)-10000]
        if kind==5:following[-1]=fresh+1;b=[fresh+1] if fresh+1 not in original else b
        if kind==6:following[0]=fresh;following[-1]=fresh
        if kind==7:b=[rng.choice(original)]
        if kind==8:a=[delete,delete];b=[fresh,fresh]
        if kind==9:following.extend([fresh,delete])
        rng.shuffle(following)
        result.append((original,following,a,b))
    return result

def freeze_versions():
    modules=(tasks,rules,questions,exposure)
    return engine.digest([Path(m.__file__).read_text(encoding='utf8') for m in modules]+[Path(__file__).read_text(encoding='utf8')])

def plan(path,write=False):
    x=dict(seed_range=[201,240],code=freeze_versions(),modes=MODES,
           criteria='contrast: lower loss on shifted and independent batches than novel, no higher loss on original; compare sample separately')
    lab.publish(path/'questions-plan.json',lab.encode(x),not write)
    return x

def trial(seed):
    pool=tasks.make('queue',seed,'pool',192)
    programs={}
    for mode in MODES:
        seen=[]
        def grade(x):
            seen.append(engine.digest(x))
            return tasks.oracle('queue',x)
        if mode=='novel':
            bank=rules.compile_rows(pool)
            history=exposure.run_policy(bank,exposure.signatures(bank,len(pool)),
                  lambda j:grade(pool[j]),seed,mode)
            programs[mode]=[dict(program=r['program'],n=r['labels'],added=[]) for r in history[2:]]
        else:programs[mode]=questions.induce(pool,grade,seed,mode)
        if len(seen)!=52:raise ValueError('query budget')
    # Freeze all teams before opening final inputs.
    proof=engine.digest(programs)
    data={}
    for name,n in [('blind',512),('shift',160),('new',256)]:
        rows=unexpected(seed,n) if name=='new' else tasks.make('queue',seed,name,n)
        gold=sum(int(tasks.oracle('queue',x))<<i for i,x in enumerate(rows))
        bits=rules.compile_rows(rows);mask=(1<<len(rows))-1
        data[name]={}
        for method in MODES:
            runs=[]
            for step in programs[method]:
                pred,units=rules.execute(step['program'],bits,mask)
                r=rules.confusion(pred,gold,mask)
                r['units']=units;r['loss']=r['fp']*3+r['fn']
                r['first']=next((j for j in range(n) if ((pred^gold)>>j)&1),None)
                runs.append(r)
            data[name][method]=runs
    return dict(seed=seed,proof=proof,scores=data,example=programs if seed==201 else None)

def run(path,write=False):
    p=plan(path)
    rows=[]
    for seed in range(201,241):
        rows.append(trial(seed))
        if seed%10==0:print(seed,flush=True)
    totals={}
    for name in ('blind','shift','new'):
        totals[name]={}
        for method in MODES:
            totals[name][method]=[{k:sum(r['scores'][name][method][j][k] for r in rows)
                    for k in ('n','fp','fn','correct','units','loss')} for j in range(4)]
    ok=all(totals[k]['contrast'][-1]['loss']<totals[k]['novel'][-1]['loss'] for k in ('shift','new'))
    ok=ok and totals['blind']['contrast'][-1]['loss']<=totals['blind']['novel'][-1]['loss']
    result=dict(version=engine.digest(p),runs=rows,totals=totals,passed=ok)
    lab.publish(path/'questions-result.json',lab.encode(result),not write)
    print('eligible',ok)
    for name,sets in totals.items():
        print(name,[(k,v[-1]['fp'],v[-1]['fn'],v[-1]['n']) for k,v in sets.items()])

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('path',type=Path)
    cli.add_argument('action',choices=['freeze','run','verify'])
    a=cli.parse_args()
    if a.action=='freeze':print(engine.digest(plan(a.path,True)))
    else:run(a.path,a.action=='run')
