from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from native.bench import *
import re
def generate(rng):
    for k,word in enumerate(['remote','cost','return','nebius']):
        ref=word+str(rng.randrange(1000,9999))
        for state in range(9):
            tag=ref+'x'+str(state)
            base=500000 if k==3 else rng.randint(3,30)
            now=9 if state==0 else (20 if state==2 else 14)
            docs=[]
            def add(v,lo,hi,num,unit='all',kind='rule'):
                clause=tag+'v'+str(v)
                docs.append(dict(doc_id=tag,version=v,valid_from=lo,valid_to_exclusive=hi,unit=unit,
                    access='org1',clause_id=clause,body=f'{tag} {word} policy threshold {num} {kind} {unit} {clause}',
                    kind=kind,num=num))
            add(1,0,10,base)
            add(2,10,20,750000 if k==3 else base+1)
            add(3,20,30,1000000 if k==3 else base+2)
            if state in (3,4):add(4,10,20,base,'team','exception')
            if state==4:add(5,10,20,base+3,'team','exception')
            if state==5:add(6,10,20,0,'all','withdrawn')
            if state==6:docs.pop(1)
            if state>=7:
                # Historical versions compete for top-k with a current exception.
                add(7,-30,-20,base+5)
                add(8,-20,-10,base+4)
                add(9,10,20,base,'team','exception')
                if state==8:add(10,10,20,base+4,'team','exception')
            docs.append(dict(docs[0],access='org2',clause_id='forbidden'))
            ix=[0,1,2,3,None,None,None,5,None][state]
            for phrase in [word+' policy',word[:-1]+' threshold']:
                for offset in ([-1,0,1] if k==3 else [0]):
                    amount=([500000,750000,1000000,500000,500000,750000,750000,500000,500000][state]+offset) if k==3 else None
                    y='HOLD' if ix is None else [docs[ix]['clause_id'],docs[ix]['num'] if amount is None else int(offset>=0)]
                    yield ref,dict(query=tag+' '+phrase,docs=docs,at=now,unit='team',amount=amount),y

def decide(p,rank,a):
    docs=[d for d in rank if d['doc_id']==p['query'].split()[0]]
    active=[d for d in docs if d['valid_from']<=p['at']<d['valid_to_exclusive'] and d['unit'] in ('all',p['unit'])]
    team=[d for d in active if d['unit']==p['unit']]
    live=team or active
    status='missing' if not live else ('conflicting' if len(live)>1 else 'supported')
    if a=='A':live=docs[:1]
    elif a in ('B','C','verify'):
        if any(d['kind']=='withdrawn' for d in active):live=[];status='withdrawn'
        if not any(d['unit']=='all' for d in active):live=[];status='missing base'
        if a=='C' and len(active)!=sum(d['access']=='org1' and d['valid_from']<=p['at']<d['valid_to_exclusive'] for d in p['docs']):live=[];status='incomplete'
    if len(live)!=1:return 'HOLD',status
    d=live[0]
    return [d['clause_id'],d['num'] if p['amount'] is None else int(p['amount']>=d['num'])],status

def policy(batch,a,ctx):
    pool={d['clause_id']:d for p in batch for d in p['docs'] if d['access']=='org1'}
    assert 'forbidden' not in pool
    costs={}
    if a in ['B','C','retrieve']:
        Path('docs').mkdir()
        for key,d in pool.items():Path('docs',key+'.md').write_text(d['body'],encoding='utf8')
        write('windows.json',dict(dates={p['query']:p['at'] for p in batch},enabled=a=='C',
            ranges={i:[d['valid_from'],d['valid_to_exclusive']] for i,d in pool.items()}))
        write('queries.json',sorted(set(p['query'] for p in batch)))
        core=LOCAL/'02/node_modules/@autorag/librarian/dist/core.js'
        with open('node.log','wb') as f:
            subprocess.run(['node',Path(__file__).with_name('search.mjs'),core],check=True,
                env=dict(os.environ,HF_HUB_OFFLINE='1',RAYON_NUM_THREADS='2',USERPROFILE=str(Path.cwd()),HOME=str(Path.cwd()),AUTORAG_STAGE2_UPGRADE='0'),
                stdout=f,stderr=subprocess.STDOUT,timeout=400)
        raw=json.loads(Path('rank.json').read_text(encoding='utf8'))
        costs.update(index_ms=raw['indexMs'],docs=raw['documents'],node_peak_KiB=raw['peakKiB'],query_ms=sum(v['ms'] for v in raw['ranks'].values()))
    ctx[a]=costs
    for p in batch:
        q=p['query']
        if costs:
            hits=raw['ranks'][q]['results']
            ids=list(dict.fromkeys(m for h in hits for m in re.findall(r'[a-z]+[0-9]+x[0-9]v[0-9]',str(h[:2])) if m in pool))
        else:
            eligible=[i for i,d in pool.items() if a!='S_window' or d['valid_from']<=p['at']<d['valid_to_exclusive']]
            ids=sorted(eligible,key=lambda i:-len(set(q.split())&set(pool[i]['body'].split())))[:5]
        rank=[pool[i] for i in ids[:5]]
        value,status=decide(p,rank,a)
        yield dict(value=value,trace=[ids[:5],dict(answer=value,facets=status),dict(hold=value=='HOLD',
            sensitivity=[decide(p,rank[:k],a)[0] for k in [1,3]])])

def finish(data,gold,obs,env,ctx):
    env['cost']=ctx
    env['metrics']={}
    for a,rs in obs.items():
        total=sum(y!='HOLD' for y in gold)
        retrieved=sum(y!='HOLD' and y[0] in r['trace'][0] for r,y in zip(rs,gold))
        env['metrics'][a]=dict(answerable=total,recall5=retrieved,correct=sum(y!='HOLD' and r['value']==y for r,y in zip(rs,gold)),
            errors13=[sum(r['trace'][2]['sensitivity'][i]!=y for r,y in zip(rs,gold)) for i in (0,1)])
    if not any(r['trace'][0] for r in obs['B']):env['partial']='empty index'

if __name__=='__main__':
    run('02',generate,policy,lambda:['@autorag/librarian 2.19.0 Lite registered bm25Scores','2612.25259 facet checks only'],['verify','retrieve','S_window'],finish=finish)
