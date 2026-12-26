from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import sqlite3, threading, concurrent.futures
from contextlib import closing

def generate(rng):
    for i in range(1,21):
        q=76 if i<=18 else rng.randint(55,98)
        lag={4:25,19:rng.randrange(6,30),20:90}.get(i,2)
        returns={13:[1],14:[1,1],15:[1,2]}.get(i,[])
        p=dict(intent=rng.randrange(1000000),units=q,revision=2,org=1,delay=lag,returns=returns,
               reachable=i not in [2,6,10,18],ack=i in [1,7,11,12,13,14,15],
               guarantee=i!=6,revoked=i in [10,18],cancel=i==18,receipt_rev=1 if i==5 else 2,
               receipt_org=2 if i==16 else 1,pages=i!=17,crash=i==8,race=i==9,twice=i==7,
               repeat=i==11,usage=i!=12)
        y='HOLD' if i in [5,6,10,16,17,18,20] else (2*q if i==7 else q-10*len(set(returns)))
        yield 'T%02d'%i,p,y
    # Independent crossover: both delayed indexing and a worker crash.
    for i in range(8):
        n=rng.randint(5,150)
        delay=rng.choice([5,6,29,30,31,120])
        p=dict(p,intent=rng.randrange(1_000_000,3_000_000),units=n,crash=True,delay=delay,
               race=bool(i%2),receipt_rev=1 if i==7 else 2)
        yield 'cross-'+str(i),p,n if delay<=30 and i!=7 else 'HOLD'

def claim(arg):
    barrier,j,key=arg
    with closing(sqlite3.connect('client.db')) as db:
        barrier.wait()
        win=db.execute('insert or ignore into owner values(?,?)',(key,j)).rowcount
        db.commit()
        return [j,win]

def policy(batch,a,ctx):
    with closing(sqlite3.connect('client.db')) as db,closing(sqlite3.connect('supplier.db')) as peer:
        db.executescript('create table owner(k primary key,w);create table orders(k primary key,qty,revision);')
        peer.executescript('create table effects(k primary key,qty,org,revision,visible);')
        for p in batch:
            key=p['intent']*10
            q=p['units']
            db.execute('insert into orders values(?,?,?)',(key,q,p['revision']))
            db.commit()
            log=[]; calls=[]; value='HOLD'
            def send(k,arrive):
                calls.append(['write',k])
                if arrive:
                    peer.execute('insert or ignore into effects values(?,?,?,?,?)',(k,q,p['receipt_org'],p['receipt_rev'],p['delay']))
                    peer.commit()
            if not p['cancel']:
                if p['crash']:
                    # Durable write followed by abrupt worker exit before acknowledgement.
                    child=subprocess.run([sys.executable,'-c',
                        "import sqlite3,sys,os;d=sqlite3.connect('supplier.db');d.execute('insert into effects values(?,?,?,?,?)',tuple(map(int,sys.argv[1:])));d.commit();os._exit(23)",str(key),str(q),str(p['receipt_org']),str(p['receipt_rev']),str(p['delay'])])
                    assert child.returncode==23
                    calls.append(['write',key])
                    restored=subprocess.check_output([sys.executable,'-c',
                        "import sqlite3,sys;print(sqlite3.connect('client.db').execute('select qty from orders where k=?',(int(sys.argv[1]),)).fetchone()[0])",str(key)])
                    assert int(restored)==q
                    log.append('restarted')
                else:send(key,p['reachable'])
                if p['race']:
                    gate=threading.Barrier(2)
                    with concurrent.futures.ThreadPoolExecutor(2) as ex:
                        owners=list(ex.map(claim,[(gate,j,key) for j in range(2)]))
                    assert sum(v for _,v in owners)==1
                    log.append(owners)
                if p['ack']:
                    value=q
                    if p['repeat']:log.append(['duplicate',key])
                    if p['twice']:send(key+1,True);value+=q
                elif p['guarantee'] and not p['revoked'] and not (p['crash'] and a in ['A','S','no_restart']):
                    if a in ['A','X']:
                        send(key+(a=='X'),True)
                        if p['receipt_rev']==2 and p['receipt_org']==1 and p['pages']:value=q
                    else:
                        for at in ([5] if a in ['S','one_read'] else [5,30]):
                            calls.append(['lookup',at])
                            row=peer.execute('select qty,org,revision from effects where k=? and visible<=?',(key,at)).fetchone()
                            if not p['pages']:break
                            if row:
                                if row[1:]==(1,2):value=row[0]
                                break
                            if not p['reachable']:
                                send(key,True);value=q;break
            log.append([120,value])
            if p['returns'] and isinstance(value,int) and a in ['B','C','one_read','no_restart']:
                calls.append(['post',180])
                value-=10*len(set(p['returns']) if a=='C' else p['returns'])
            effects=peer.execute('select * from effects where k in (?,?)',(key,key+1)).fetchall()
            if p['crash']:
                assert tuple(effects[0])==(key,q,p['receipt_org'],p['receipt_rev'],p['delay'])
            if len(effects)>1 and not p['twice']:value=sum(e[1] for e in effects)
            assert len([x for x in calls if x[0]=='write'])<=2
            yield dict(value=value,trace=[log+[ [180,value] ],dict(receipts=effects,returns=p['returns']),
                  dict(calls=calls,tokens=0 if p['usage'] else None)])

def finish(data,gold,obs,env,ctx):
    exe=LOCAL/'waza.exe'
    env['waza']=subprocess.check_output([exe,'--version'],text=True).strip()
    env['operation_counts']={a:sum(len(r['trace'][2]['calls']) for r in rs) for a,rs in obs.items()}
    # Only controlled numeric summaries are passed to an echo grader.
    for a in ['C','X']:
        folder=Path('check'+a)
        folder.mkdir()
        r=obs[a][2]
        proof='receipts=%d units=%d calls=%d'%(len(r['trace'][1]['receipts']),r['value'],len(r['trace'][2]['calls']))
        write(folder/'task.yaml',dict(id='evidence',name='T03',inputs=dict(prompt=proof)))
        spec=dict(schemaVersion='2.0',name='receipt',scenario='Local evidence wiring',
          config=dict(executor='mock',trials_per_task=1,timeout_seconds=30,model='mock'),
          metrics=[dict(name='task_completion',weight=1,threshold=1)],
          graders=[dict(name='receipt',type='text',config=dict(regex_match=['receipts=1 units=76 calls=2']))],
          tasks=['task.yaml'])
        write(folder/'eval.yaml',spec)
        for op in [['preflight','eval.yaml'],['run','eval.yaml','--engine','mock','-o','result.json']]:
            r=subprocess.run([exe,*op],cwd=folder,capture_output=True,timeout=60)
            (folder/(op[0]+'.log')).write_bytes(r.stdout+r.stderr)
            print(a,op[0],r.returncode,flush=True)
            assert r.returncode==int(op[0]=='run' and a=='X'),r.stdout[-400:]
        assert (folder/'result.json').exists()
    assert obs['X'][2]['value']==152

if __name__=='__main__':
    run('01',generate,policy,lambda:['0.42.9 mock grader','fixed deterministic budget v1','2612.37838 delayed observations'],
        ['one_read','no_restart','no_post','X'],finish=finish)
