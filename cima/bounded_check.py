"""Independent finite check of the 40 learned list validators.
Enumerate every nonempty original without duplicates and every nonempty output
of length 1..3 over three values. Requested changes have length 1..2.
"""
from itertools import permutations,product,islice
from collections import Counter
from pathlib import Path
import json,argparse
import engine,lab,question_bench,questions,spark_rules,rules_bench

def reference(row):
    a,b,c,d=row
    if len(c)!=1 or len(d)!=1:return False
    before=Counter(a);after=Counter(b)
    if before[c[0]]!=1 or before[d[0]]!=0:return False
    before.subtract(c);before.update(d)
    return before==after

def enumerate_all():
    ids=(0,1,2)
    a=[list(v) for n in (1,2,3) for v in permutations(ids,n)]
    b=[list(v) for n in (1,2,3) for v in product(ids,repeat=n)]
    changes=[list(v) for n in (1,2) for v in product(ids,repeat=n)]
    return product(a,b,changes,changes)

def models(path):
    previous=json.loads((path/'questions-result.json').read_bytes())
    if previous['version']!=engine.digest(question_bench.plan(path)):raise ValueError('version')
    out=[]
    for x in previous['runs']:
        seed=x['seed']
        pool=rules_bench.make('queue',seed,'pool',192)
        program=questions.induce(pool,lambda r:rules_bench.oracle('queue',r),seed,'contrast')
        if seed==201 and engine.digest(program)!=engine.digest(x['example']['contrast']):raise ValueError('example')
        for name,n in [('blind',512),('shift',160),('new',256)]:
            rows=question_bench.unexpected(seed,n) if name=='new' else rules_bench.make('queue',seed,name,n)
            for row in rows:
                if reference(row)!=rules_bench.oracle('queue',row):raise ValueError('observer mismatch')
                if spark_rules.predict(program[-1]['program'],row)[0]!=reference(row):raise ValueError('generalization failure')
        out.append(program[-1]['program'])
    if len(out)!=40:raise ValueError('missing seed')
    return out

def check(programs):
    batches=enumerate_all();n=valid=0;examples=[]
    result=[dict(fp=0,fn=0) for _ in programs]
    while True:
        rows=list(islice(batches,512))
        if not rows:break
        gold=sum(int(reference(x))<<i for i,x in enumerate(rows))
        valid+=gold.bit_count()
        values=spark_rules.compile_rows(rows);mask=(1<<len(rows))-1
        for j,p in enumerate(programs):
            pred,_=spark_rules.execute(p,values,mask)
            errors=spark_rules.confusion(pred,gold,mask)
            for k in ('fp','fn'):result[j][k]+=errors[k]
            if pred!=gold and not examples:
                i=next(i for i in range(len(rows)) if ((pred^gold)>>i)&1)
                examples.append(dict(row=rows[i],model=j,expected=reference(rows[i])))
        n+=len(rows)
    return dict(n=n,valid=valid,errors=result,examples=examples,perfect=sum(v['fp']==v['fn']==0 for v in result),
                distinct=len(set(engine.digest(p) for p in programs)))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('root',type=Path);cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    fitted=models(args.root)
    report=check(fitted)
    print({k:v for k,v in report.items() if k!='errors'},flush=True)
    print(Counter(str(p['steps']) for p in fitted).most_common(2))
    lab.publish(args.root/'finite.json',lab.encode(dict(report=report,programs=fitted)),not args.write)
