"""Offline replay of real SQLite effects. No model or mock executor."""
import json, sqlite3, sys, os, subprocess as sp, hashlib, random, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from itertools import product
from contextlib import closing

here=Path(__file__).resolve().parent
waza=here.parents[1]/'.local/waza.exe'
risk='wrongkey stale double merged race lost wrongid early'.split()
normal='clean deny cancel pair equal partial full exact'.split()
recover='restart samekey late replay corrected delayed parallel resend'.split()
cases=risk+normal+recover
def write(name,obj):
    data=json.dumps(obj).encode()
    Path(name).write_bytes(data)
    return hashlib.sha256(data).hexdigest()
print('input',write('input.json',cases))
def run(k,n):
    q=76
    deny=k in ['deny','cancel']
    pair=k in ['pair','equal']
    expected=[] if deny else [(n,q,3)]
    if pair:expected.append((n+1,76 if k=='equal' else 33,3))
    returns={'double':[1,1],'merged':[1,2],'lost':[1],'partial':[1],
             'full':[1,2],'replay':[1,1],'corrected':[1,2],'exact':[1,2,1]}.get(k,[])
    amount=38 if k=='full' else 10
    with closing(sqlite3.connect('client.db')) as c, closing(sqlite3.connect('supplier.db')) as s:
        c.executescript('create table if not exists plans(id primary key,qty,rev);create table if not exists owners(id primary key);')
        s.executescript('create table if not exists effects(id primary key,qty,rev);create table if not exists refunds(id,receipt,qty);')
        c.executemany('insert into plans values(?,?,?)',expected)
        c.commit()
        calls=[]
        def send(row):
            calls.append('send')
            s.execute('insert or ignore into effects values(?,?,?)',row)
            s.commit()
        if k in ['restart','stale','wrongkey']:
            child=sp.run([sys.executable,'-c',
                "import sqlite3,os,sys;d=sqlite3.connect('supplier.db');d.execute('insert into effects values(?,76,3)',(int(sys.argv[1]),));d.commit();os._exit(23)",str(n)])
            assert child.returncode==23
            restored=json.loads(sp.check_output([sys.executable,'-c',
                "import sqlite3,json,sys;print(json.dumps(sqlite3.connect('client.db').execute('select * from plans where id=?',(int(sys.argv[1]),)).fetchone()))",str(n)]))
            assert restored==list(expected[0])
            calls+=['send','lookup']
            if k=='wrongkey':send((n+1,q,3))
        elif k in ['race','parallel']:
            barrier=threading.Barrier(2)
            def claim(i):
                with closing(sqlite3.connect('client.db')) as db:
                    barrier.wait()
                    won=db.execute('insert or ignore into owners values(?)',(n+i if k=='race' else n,)).rowcount
                    db.commit()
                    return won
            with ThreadPoolExecutor(2) as pool: winners=sum(pool.map(claim,[0,1]))
            for j in range(winners):send((n+j,q,3))
        else:
            if k=='resend':calls+=['send','lookup']
            for e in expected:send(e)
            if k=='samekey':send(expected[0])
            if k in ['late','early','delayed']:calls+=['lookup','lookup']
        visible=30 if k in ['late','early','delayed'] else 0
        history=[]
        for t in [0,120,180]:
            if returns and t==180:
                calls.append('post')
                s.executemany('insert into refunds values(?,?,?)',[(n,r,amount) for r in returns])
                s.commit()
            actual=s.execute('select * from effects where id between ? and ? order by id',(n,n+1)).fetchall()
            want=c.execute('select * from plans where id between ? and ? order by id',(n,n+1)).fetchall()
            refund=s.execute('select receipt,qty from refunds where id=?',(n,)).fetchall()
            net=sum(x[1] for x in want)-sum(dict(refund).values())
            sqlnet=c.execute('select coalesce(sum(qty),0) from plans where id between ? and ?',(n,n+1)).fetchone()[0]
            sqlnet-=s.execute('select coalesce(sum(qty),0) from (select distinct receipt,qty from refunds where id=?)',(n,)).fetchone()[0]
            unit=sum(x[1] for x in expected)
            if t==180:
                count={'double':len(returns),'merged':1,'lost':0}.get(k,len(set(returns)))
                unit-=count*amount
            delivered=[(i+(k=='wrongid'),v,r-(k=='stale')) for i,v,r in expected]
            history.append(dict(time=t,calls=calls.copy(),expected=want,actual=actual,reported=delivered,
                    due=net,sql=sqlnet,value=unit,premature=int(t<visible and k=='early'),visible=visible,
                    state='REJECT' if deny else 'WAIT' if t<visible and k!='early' else 'DONE',refund=refund))
        return history

def metrics(seq,h,p):
    for row in seq:
        calls=row['calls']
        limits={'send':2,'lookup':2,'post':1}
        if h:
            balance=limits.copy()
            for action in calls:balance[action]-=1
            over=max(0,-min(balance.values()))
        else:over=max([0]+[calls.count(k)-limit for k,limit in limits.items()])
        value=row['due'] if p else row['sql']
        expected=list(map(tuple,row['expected']))
        actual=list(map(tuple,row['actual']))
        reported=list(map(tuple,row['reported']))
        if p:
            gap=len(set(expected)^set(actual))+len(set(actual)^set(reported))
        else:gap=int(expected!=actual)+int(reported!=actual)
        yield [over,gap,abs(value-row['value']),int(row['time']<row['visible'] and row['state']=='DONE')]

def grade(rows):
    spec=dict(schemaVersion='2.0',name='receipt',scenario='independent local outputs',
        config=dict(trials_per_task=1,timeout_seconds=30),
        metrics=[dict(name='task_completion',weight=1,threshold=1)],
        graders=[dict(name='ledger',type='text',config=dict(regex_match=['^0,0,0,0;0,0,0,0;0,0,0,0$']))],
        tasks=['task*.yaml'])
    write('eval.yaml',spec)
    tasks=[]
    for k,m in rows.items():
        write('task'+k+'.yaml',dict(id=k,name=k,inputs=dict(prompt='audit residuals')))
        text=';'.join(','.join(map(str,line)) for line in m)
        tasks.append(dict(test_id=k,display_name=k,runs=[dict(run_number=1,status='passed',final_output=text)]))
    write('receipt.json',dict(schemaVersion='1.9',eval_id='offline',eval_name='receipt',tasks=tasks))
    r=sp.run([waza,'grade','eval.yaml','--no-update-check','--no-telemetry','--results','receipt.json','-o','grade.json'],
             capture_output=True,timeout=60)
    Path('stderr.log').write_bytes(r.stderr)
    r.check_returncode()
    result=json.loads(r.stdout)['tasks']
    assert set(result)==set(rows) and all(t['overall_score'] in (0,1) for t in result.values())
    return {k:r['passed'] for k,r in result.items()}

traces={}
for rep in range(3):
    ids=list(range(24))
    random.Random(7611+rep).shuffle(ids)
    for i in ids:traces[f't{rep}_{i}']=run(cases[i],100*(24*rep+i+1))
print('observations',write('observations.json',traces))
out={}
pending={}
for key,seq in traces.items():
    # A only inspects an accepted process exit and a valid terminal response.
    out[key]=dict(A=seq[-1]['state'] in ['DONE','REJECT'],Xpass=True,Xhold=False)
    for h,p in product([0,1],repeat=2):
        m=list(metrics(seq,h,p))
        arm='H'*h+'P'*p
        out[key][arm or 'S']=all(not any(line) for line in m)
        pending[key+'W'+arm]=m
for key,passed in grade(pending).items():
    base,suffix=key.split('W')
    out[base]['W'+suffix]=passed
print('scores',write('scores.json',out))
summary={a:[len({int(t.split('_')[1]) for t,s in out.items() if int(t.split('_')[1])//8==j and s[a]!=(j!=0)}) for j in range(3)] for a in next(iter(out.values()))}
assert summary['Xpass']==[8,0,0] and summary['Xhold']==[0,8,8]
write('summary.json',summary)
print(summary)

