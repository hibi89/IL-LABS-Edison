"""Independent conditional calls, same inputs, alternating first team per batch.
This is a timing rerun, not a second independent test set."""
import sys,json
from pathlib import Path
import arena,arena_data as pool,engine,lab

def paired(root,plan,task,live=False):
    data=pool.inputs(task,'test')
    chosen=plan['selection'][task]['carry']['champion']
    keys={'fixed':arena.SPACE[task][0],'selected':chosen}
    folder=root/'paired'/task
    if live:folder.mkdir(parents=True,exist_ok=True)
    header=dict(plan=engine.digest(plan),inputs=engine.digest(data),programs=keys,
                source=engine.digest(Path(__file__).read_text(encoding='utf8')),cap=[12*len(pool.ROLE[task]),24576])
    lab.publish(folder/'plan.json',lab.encode(header),not live)
    runs={s:dict(key=k,calls=0,tokens=0,seconds=0,correct=0,fp=0,fn=0,times=[],trace=[]) for s,k in keys.items()}
    for j in range(0,len(data),4):
        batch=data[j:j+4]
        for side in (list(keys) if j%8==0 else list(reversed(keys))):
            memo={};r=runs[side];before=r['seconds']
            for i,x in enumerate(batch):
                fields={k:v for k,v in x.items() if k not in ('id','family')}
                def ask(role):
                    if role not in pool.ROLE[task]:raise ValueError('scope')
                    if role not in memo:
                        if r['calls']>=header['cap'][0] or r['tokens']+2048>header['cap'][1]:raise RuntimeError('budget')
                        f=folder/f'{j}-{side}-{role}.json'
                        if live and not f.exists():
                            if (root/'STOP').exists():raise RuntimeError('pause')
                            with f.with_suffix('.attempt').open('x') as marker:marker.write('started')
                            row=pool.ask(role,batch)
                            pool.check(row,role,batch)
                            lab.publish(f,lab.encode(row))
                        a=json.loads(f.read_bytes())
                        pool.check(a,role,batch)
                        r['calls']+=1;r['tokens']+=a['tokens'];r['seconds']+=a['seconds']
                        memo[role]=a['values']
                    return bool(memo[role][i])
                v=arena.act(task,keys[side],fields,ask)
                gold=engine.oracle(x) if task=='order' else bool(x['id']&4 and x['id']&3)
                r['correct']+=int(v==gold);r['fp']+=int(v and not gold);r['fn']+=int(not v and gold)
                r['trace'].append(dict(id=str(x['id']),raw=v,gold=gold))
            r['times'].append(round(r['seconds']-before,3))
        if live:print(task,j+4,runs['fixed']['calls'],runs['selected']['calls'],flush=True)
    for r in runs.values():r['seconds']=round(r['seconds'],3)
    return runs

def run(root,live=False):
    plan,_=arena.seal(root)
    for task in arena.SPACE:pool.collect(root,task,'test',False,engine.digest(plan))
    if live:pool.local()
    return {t:paired(root,plan,t,live) for t in arena.SPACE}
if __name__=='__main__':
    result=run(Path(sys.argv[1]),'--live' in sys.argv)
    for k,v in result.items():
        print(k,{s:{n:m for n,m in r.items() if n not in ('trace','times')} for s,r in v.items()})
