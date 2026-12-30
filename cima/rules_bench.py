"""Study E. A separate synthetic comparison. Only the measurement driver knows the tasks."""
from pathlib import Path
import random,argparse
import spark_rules as rules,engine,lab,arena_data

def make(task,seed,stage,n):
    rng=random.Random('E/'+task+str(seed)+stage)
    rows=[]
    for i in range(n):
        simple=i<12 and stage=='pool'
        size=rng.randint(3,6) if simple else rng.randint(7,15) if stage=='pool' else rng.randint(16,34)
        if task=='order':
            a,b=rng.sample('ABCDEFGH',2)
            path=[a]*size
            due=rng.randint(70,9900)
            kind=i%4 if simple else rng.randrange(4)
            if kind in (1,3):path[-1]=b
            if not simple and kind in (2,3):
                start=rng.randint(1,size-2)
                end=rng.randrange(start+1,size)
                path[start:end]=[b]*(end-start)
            length=len(path)
            current=rng.choice([True,False])
            approval=length if current else rng.randrange(0,length)
            paid=due if rng.randrange(3) else due+rng.choice([-1,1,5])
            if stage=='shift':
                if i%3==0:approval=length+1
                if i%3==1:path=[a]+[rng.choice('XYZ') for _ in range(length-2)]+[a]
                if i%3==2:paid=due+1024
            rows.append((due,paid,''.join(path),approval))
        elif task=='queue':
            before=rng.sample(range(5000),size);out=before[0];add=rng.randrange(6000,9000)
            after=before[1:]+[add];removed=[out];added=[add]
            kind=i%3 if simple else rng.randrange(12)
            if kind==1:after=before[:]
            if kind==2:after.pop()
            if kind==3:after[0]=9999
            if kind==4:removed*=2;added*=2
            if kind==5:after.append(after[0])
            if kind==6:removed=[before[1]]
            if kind==7:added=[add+1]
            if kind==8:removed*=2
            if kind==9:added*=2
            if stage=='shift':
                if i%5==0:added=[before[-1]]
                if i%5==1:after.append(9999)
                if i%5==2:removed+=[before[-1]];added+=[77777]
                if i%5==3:removed=[88888]
                if i%5==4:after=before[1:]+[add];removed=[out];added=[add]
            rng.shuffle(after)
            rows.append((before,after,removed,added))
        else:raise ValueError('task')
    return rows

def oracle(task,row):
    if task=='order':
        a,b,p,t=row
        return a==b and (t==len(p) or not any(x!=y for x,y in zip(p,p[1:])))
    old,latest,minus,plus=row
    if len(plus)!=1 or len(minus)!=1:return False
    state=old[:]
    if minus[0] not in state or plus[0] in state:return False
    state.remove(minus[0]);state.append(plus[0])
    return sorted(latest)==sorted(state)

def baseline(task,row):
    if task=='order':
        a,b,p,t=row
        return a==b and (p[0]==p[-1] or t==len(p))
    old,latest,minus,plus=row
    return len(old)==len(latest) and len(minus)==len(plus)==1

def run_seed(task,seed):
    pool=make(task,seed,'pool',192)
    blind=make(task,seed,'blind',512)
    mask=(1<<len(blind))-1
    inputs=rules.compile_rows(blind),mask
    outcomes={}
    for tag in ('active','random'):
        seen=[]
        def grade(i):
            seen.append(i)
            return oracle(task,pool[i])
        rounds,predictions=rules.learn(pool,grade,inputs,seed,tag=='active')
        if len(set(seen))!=52 or len(seen)!=52:raise ValueError('query budget')
        outcomes[tag]=rounds,predictions
    labels=sum(int(oracle(task,x))<<i for i,x in enumerate(blind))
    fixed=sum(int(baseline(task,x))<<i for i,x in enumerate(blind))
    result=dict(seed=seed,task=task,baseline=rules.confusion(fixed,labels,mask),
                pool=engine.digest(pool),test=engine.digest(blind))
    shift=make(task,seed,'shift',160)
    stress=rules.compile_rows(shift)
    smask=(1<<len(shift))-1
    slabels=sum(int(oracle(task,x))<<i for i,x in enumerate(shift))
    for tag,(rounds,predictions) in outcomes.items():
        for r,p in zip(rounds,predictions):
            r.update(test=rules.confusion(p['prediction'],labels,mask),cost=p['units'])
            if r is rounds[-1]:
                misses=[i for i in range(len(blind)) if (p['prediction']^labels)>>i&1]
                r['first_error']=misses[0] if misses else None
            r['shift']=rules.confusion(rules.execute(r['program'],stress,smask)[0],slabels,smask)
        result[tag]=rounds
    return result

def reference(program):
    cases=arena_data.inputs('order','test')
    observations=[(x['bill'],x['paid'],x['path'],x['approval']) for x in cases]
    return sum(rules.predict(program,x)[0]==oracle('order',x) for x in observations)

def study(n):
    rows=[run_seed(task,seed) for task in ('order','queue') for seed in range(41,41+n)]
    return dict(versions=engine.digest([Path(__file__).read_text(encoding='utf8'),Path(rules.__file__).read_text(encoding='utf8')]),
                n=n,rows=rows,old=reference(rows[0]['active'][-1]['program']))

def summary(results):
    for t in ('order','queue'):
        rows=[r for r in results['rows'] if r['task']==t]
        print(t,'baseline',sum(r['baseline']['correct'] for r in rows))
        for mode in ('active','random'):
            print(mode,'correct',[sum(r[mode][j]['test']['correct'] for r in rows) for j in range(6)],
                  'fp',sum(r[mode][-1]['test']['fp'] for r in rows),'shift',sum(r[mode][-1]['shift']['correct'] for r in rows),'first example',rows[0][mode][-1]['program'],flush=True)
    print('old',results['old'])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path);parser.add_argument('--n',type=int,default=20)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    result=study(args.n)
    lab.publish(args.path,lab.encode(result),not args.write)
    summary(result)
