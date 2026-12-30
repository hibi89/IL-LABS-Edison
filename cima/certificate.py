"""F2 certificate. Restrict to an explicitly order-invariant family before counting permutations."""
from collections import Counter
from itertools import combinations,combinations_with_replacement,product,islice
from math import factorial,prod
from pathlib import Path
import json,argparse
import lab,engine,collision_bench as study,batch_change as task,spark_rules as rules

REQUIRED={'len(C)=len(D)','distinct(D)','A minus B=C','B minus A=D'}
def certify(p):
    decisions=list(p['steps'])
    if len(decisions)!=5:return None
    if p['default'] is False:
        name,match,value=decisions[-1]
        if value is not True:return None
        decisions[-1]=(name,not match,False)
    elif p['default'] is not True:return None
    guards=set()
    for name,match,value in decisions:
        if value is not False or type(match)!=bool:return None
        if match!=(name=='len(A)<len(B)'):return None
        guards.add(name)
    if guards==REQUIRED|{'len(A)=len(B)'}:return 'equal'
    if guards==REQUIRED|{'len(A)<len(B)'}:return 'at-most'
    return None

def orders(seq):
    return factorial(len(seq))//prod(factorial(n) for n in Counter(seq).values())

def check(programs):
    forms=[certify(p) for p in programs]
    if None in forms or len(forms)!=40:raise ValueError('uncertified')
    def generate(k,unique=False):
        choose=combinations if unique else combinations_with_replacement
        return [v for n in range(1,k+1) for v in choose(range(4),n)]
    a=generate(4,True);b=generate(4);c=generate(3)
    weight={v:orders(v) for v in a+b+c}
    data=product(a,b,c,c)
    tested=represented=valid=canonical_valid=0
    while True:
        rows=list(islice(data,1024))
        if not rows:break
        gold=0
        for i,row in enumerate(rows):
            copies=prod(weight[v] for v in row)
            represented+=copies
            if task.independent(row):
                gold|=1<<i;valid+=copies;canonical_valid+=1
        bank=rules.compile_rows(rows);mask=(1<<len(rows))-1
        for j,p in enumerate(programs):
            pred,_=rules.execute(p,bank,mask)
            if pred!=gold:raise ValueError(('mismatch',j,rows[((pred^gold)&-(pred^gold)).bit_length()-1]))
        tested+=len(rows)
    if represented!=64*340*84*84:raise ValueError('multiplicity')
    return dict(tested=tested,represented=represented,valid=valid,canonical_valid=canonical_valid,forms=dict(Counter(forms)))

def run(root,write=False):
    r=json.loads((root/'f2-result.json').read_bytes())
    if r['version']!=engine.digest(study.freeze(root)) or [s['seed'] for s in r['rows']]!=list(range(501,541)):
        raise ValueError('version')
    stats=check([s['programs']['linked'] for s in r['rows']])
    print(stats,flush=True)
    lab.publish(root/'certificate.json',lab.encode(dict(result=engine.digest(r),stats=stats)),not write)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('root',type=Path);cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    run(args.root,args.write)
