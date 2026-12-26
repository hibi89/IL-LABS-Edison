from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import itertools, sqlite3
import numpy as np
import sqlglot
from scipy.stats import norm
from badgers.generators.tabular_data.noise import AdditiveNoiseGenerator
sys.path[:0]=[str(SRC/'q'),str(SRC/'intent/scripts')]
from examples.sqlite_pilot import ledger
from intent_guard_v5 import verify_sql_v5, SchemaMeta, GroundedIntentContract, checker_sha256

assert checker_sha256()=='409f738b9699678f1642e962aa629f35b0aa925091fd48a57c547fe6ac70a10f'
ddl='CREATE TABLE moves(mid INTEGER PRIMARY KEY,org INTEGER,occurred DATE,units INTEGER)'
schema=SchemaMeta('lab',ddl,{'moves':{('mid',)},'bills':{('bid',)}},
                  {'moves':set('mid org occurred units'.split()),'bills':{'bid','mid'}},{'occurred':'date'})
intent=GroundedIntentContract('Sum units for org 1 during January 2026',True,'','moves','mid',
    'SCALAR_AGG',(),'BOUNDED','2026-01-01','2026-02-01',(('org','=','1'),))
SQL="SELECT SUM(units) FROM moves WHERE org=1 AND occurred >= '2026-01-01' AND occurred < '2026-02-01'"
day='2026-01-01'

class LagModel:
    """Local structural equations supplied to Badgers, no fitted external model."""
    import networkx as nx
    graph=nx.DiGraph([('vendor','lag'),('lag','risk')])
    column_mapping={'vendor':0,'lag':1,'risk':2}

    def is_fitted(self):
        return True

    def intervene(self,rows,nodes,rng):
        assert list(nodes)==['lag']
        rows[:,2]=rows[:,1]**2

def correlated(seed):
    from badgers.generators.tabular_data.causal import CausalNoiseGenerator
    from badgers.core.selectors import ClassCountSelector
    from badgers.generators.tabular_data.missingness import SelectorBasedMissingValueGenerator
    source=np.array([[j%2,1+8*(j%4==1),0.] for j in range(32)],dtype=float)
    source[:,2]=source[:,1]**2
    selector=ClassCountSelector(columns=1,class_column=0,counts={1:16},rng=np.random.default_rng(seed))
    gen=CausalNoiseGenerator(random_generator=np.random.default_rng(seed),dgp=LagModel())
    noisy=gen.generate(source.copy(),selector=selector,noise_std=.25)
    assert gen.get_noise_labels().sum()==16
    selected=np.argsort(-noisy[:,2])[:6]
    assert all(j%4==1 for j in selected)
    mask=np.isin(np.arange(len(source)),selected)
    missing=SelectorBasedMissingValueGenerator(lambda X:{2:mask},random_generator=np.random.default_rng(seed))
    observed=missing.generate(noisy.copy())
    return list(map(int,np.flatnonzero(np.isnan(observed[:,2]))))

def generate(rng):
    for n,m in itertools.product([0,1,2,5],repeat=2):
        amounts=[rng.randrange(20,60) for _ in range(n)]+[-rng.randint(1,3) for _ in range(m)]
        yield build(f'grid-{n}-{m}',amounts)
    for mode in 'ok retry overlap revision duplicate equal supplier conflict missing unit over full cancel scope end fanout sign overflow'.split():
        yield build(mode,[60,40,-5,-2] if mode!='ok' else [60,40,-5],mode)
    for _ in range(4):
        seed=rng.randrange(1000000)
        # Shared seed, distinct mechanisms. Conditional mask affects delayed vendor 1.
        noise=AdditiveNoiseGenerator(random_generator=np.random.default_rng(seed)).generate(
            np.zeros((32,2)),distribution=norm(scale=1))[:,0]
        for kind in ['iid','conditional','manual']:
            if kind=='conditional':indices=correlated(seed)
            elif kind=='manual':indices=random.Random(seed).sample(range(32),6)
            else:indices=sorted(range(32),key=lambda j:noise[j])[:6]
            for j in range(32):
                family,p,y=build(str(seed)+'-'+str(j),[40+j,20,-4],'missing' if j in indices else 'ok')
                p.update(generator=kind,seed=seed,vendor=j%2,late=j%4==1)
                yield family,p,y
    for i in range(16):
        qty=[rng.randrange(25,70),rng.randrange(32,80),-rng.randrange(1,15)]
        family,p,y=build('mixed-'+str(i),qty,rng.choice(['revision','cancel','retry','supplier']))
        p['query']=rng.choice([SQL.replace('SUM(units)','SUM(-units)'),SQL.replace(' < ',' <= '),SQL.replace('SUM(units)','sum(abs(units))')])
        yield family,p,y
    for n in [1000,10000,100000]:
        yield build('scale-'+str(n),[rng.randint(1,7) for _ in range(n)])

def build(family,q,mode='ok'):
    q=list(q)
    if mode=='full':q=[60,40,-100]
    if mode=='over':q=[60,40,-101]
    if mode=='equal':q=[50,50,-5]
    rows=[[j,1,j,1,v,1,day,'ea'] for j,v in enumerate(q)]
    ref=sum(q)
    if mode in ['retry','duplicate','overlap','conflict','revision','cancel','supplier']:
        r=rows[-1].copy()
        if mode!='duplicate':r[0]+=100
        if mode=='supplier':r[1]=2;ref+=r[4]
        if mode=='conflict':r[4]-=1
        if mode in ['revision','cancel']:
            ref-=r[4];r[3]+=1;r[4]=0 if mode=='cancel' else -3;ref+=r[4]
        rows.insert(0,r)
    if mode=='unit':rows[-1][-1]='box'
    if mode=='missing':rows.pop()
    if mode=='scope':rows.append([414,2,414,1,91,2,day,'ea'])
    if mode=='end':rows.append([415,2,415,1,24,1,'2026-02-01','ea'])
    query={'scope':SQL.replace('org=1 AND ',''),'end':SQL.replace(' < ',' <= '),
           'fanout':SQL.replace(' WHERE',' JOIN bills USING(mid) WHERE'),
           'sign':SQL.replace('SUM(units)','SUM(ABS(units))')}.get(mode,SQL)
    price=2**62 if mode=='overflow' else 24000
    y='HOLD' if mode in ('missing','unit','conflict','overflow') or ref<0 else [ref,(100-ref)*price]
    return family,dict(rows=rows,complete=mode!='missing',query=query,price=price),y

def policy(batch,a,ctx):
    for p in batch:
        rows=p['rows']
        t=clock()
        sql=p['query']
        verdict=None
        net=None
        if a=='A':
            net=ledger({'events':[dict(id=str(r[0]),units=r[4]) for r in rows]},distinct_by_amount=False)['net']
            if not rows:net=0
        else:
            if a in ('B','C'):
                verdict=verify_sql_v5(sql,intent,schema)[:2]
                if verdict[0]!='ADMISSIBLE_EXEC':sql=SQL
            if a in ('C','C_no_guard'):
                # Preserve the signed accounting expression, outside the structural checker.
                projection=sqlglot.parse_one(sql,read='sqlite').expressions[0]
                if projection!=sqlglot.parse_one('SUM(units)',read='sqlite'):sql=SQL
            bykey={}
            valid=p['complete']
            for _,v,k,rev,u,org,d,unit in rows:
                valid &= unit=='ea'
                key=(org,v,k)
                if key in bykey:
                    old=bykey[key]
                    if old[0]==rev and old[1]!=u:valid=False
                    if old[0]!=rev and a not in ('C','C_no_guard'):valid=False
                    if old[0]>rev:continue
                bykey[key]=(rev,u,d)
            if valid:
                db=sqlite3.connect(':memory:')
                db.execute(ddl)
                db.executemany('insert into moves values(?,?,?,?)',((i,k[0],r[2],r[1]) for i,(k,r) in enumerate(bykey.items())))
                db.executescript('create table bills(bid integer primary key,mid integer); insert into bills(mid) select mid from moves union all select mid from moves;')
                db.execute('pragma query_only=ON')
                net=db.execute(sql).fetchone()[0] or 0
                db.close()
        value='HOLD' if net is None or net<0 or abs((100-net)*p['price'])>2**63-1 else [net,(100-net)*p['price']]
        yield dict(value=value,trace=[dict(rows=len(rows),first=rows[:2],sql=sql if a!='A' else 'QE'),
                  [p.get('generator','fixture'),p.get('seed'),verdict],dict(value=value,ms=1000*(clock()-t))])

def finish(data,gold,obs,env,ctx):
    env['sql']={}
    for a,rs in obs.items():
        times=[r['trace'][2]['ms'] for r in rs]
        env['sql'][a]=dict(median=statistics.median(times),p95=quant(times),scale_ms=times[-3:],
          wrong_won=sum(abs(r['value'][1]-y[1]) for r,y in zip(rs,gold) if y!='HOLD' and r['value']!='HOLD'),
          masks={k:sum(r['value']!=y for r,y,p in zip(rs,gold,data) if p.get('generator')==k) for k in ['iid','conditional','manual']})
    env['guard']=[r['trace'][1][-1] for r in obs['B'][16:34]]

if __name__=='__main__':
    run('04',generate,policy,lambda:[checker_sha256(),version('badgers')],['C_no_guard'],finish=finish)
