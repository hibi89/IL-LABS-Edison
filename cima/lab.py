"""Local research ledger and CLI. Python 3.11+, no hosted services."""
from pathlib import Path
import sqlite3,json,argparse,sys,os
from contextlib import closing
from engine import digest,plan,evaluate,score,generate,rank,VERSION
import trial,evidence
HOME=Path(__file__).resolve().parent
def source():
    return digest({k:(HOME/k).read_text(encoding='utf8') for k in ('engine.py','lab.py','trial.py','model.py','evidence.py')})
def init(db):
    db.executescript('''
    CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, spec TEXT NOT NULL, source TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY REFERENCES plans(id), result TEXT NOT NULL, checksum TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS cards(id TEXT PRIMARY KEY, experiment TEXT REFERENCES plans(id), detail TEXT NOT NULL);
    ''')
def verify(db,id):
    row=db.execute('SELECT spec,source,result,checksum FROM plans JOIN runs USING(id) WHERE id=?',(id,)).fetchone()
    if not row:raise ValueError('missing result')
    spec,src,r,h=row
    p=json.loads(spec);a=json.loads(r)
    if source()!=src or digest([p,src])!=id or digest(a)!=h or a!=evaluate(p):raise ValueError('verification failed')
    actual=dict(db.execute('SELECT id,detail FROM cards WHERE experiment=?',(id,)))
    if actual!=cards(id,p):raise ValueError('missing or changed cards')
    return p,a
def cards(id,p):
    result={}
    for track in p['searches']:
        for i,card in enumerate(track['cards']):
            key=f"{id}/{track['mode']}/{i}"
            result[key]=json.dumps(card,sort_keys=True)
    return result
def execute(db,p,freeze_only=False):
    src=source();id=digest([p,src]);spec=json.dumps(p,sort_keys=True)
    with db:
        db.execute('INSERT OR IGNORE INTO plans VALUES(?,?,?)',(id,spec,src))
        if db.execute('SELECT spec FROM plans WHERE id=?',(id,)).fetchone()!=(spec,):raise ValueError('bad freeze')
    if freeze_only:return id
    if not db.execute('SELECT 1 FROM runs WHERE id=?',(id,)).fetchone():
        answer=evaluate(p)
        with db:
            db.execute('INSERT INTO runs VALUES(?,?,?)',(id,json.dumps(answer),digest(answer)))
            db.executemany('INSERT INTO cards VALUES(?,?,?)',[(k,id,v) for k,v in cards(id,p).items()])
    verify(db,id)
    return id
def optimize(seed,n,budget,cycles):
    """Each generation uses new dev/select data, never the blind rows."""
    if not 1<=cycles<=10:raise ValueError('cycle limit')
    champion='0000';method='random';history=[]
    for i in range(cycles):
        p=plan(seed+i,n,budget)
        validation=generate(seed+i,'select',n//2)
        old=score(validation,champion)
        candidates=[score(validation,t['champion']) for t in p['searches']]
        # deterministic tie break in favor of current strategy
        winner=min(range(2),key=lambda j:(rank(candidates[j])[:5],p['searches'][j]['mode']!=method))
        proposed=candidates[winner]
        before=champion
        if rank(proposed)[:5]<rank(old)[:5] and not proposed['unsafe']:
            method=p['searches'][winner]['mode'];champion=proposed['key']
        history.append(dict(cycle=i+1,previous=before,candidate=proposed['key'],retained=champion,
                      strategy=method,correct_delta=proposed['correct']-old['correct'],call_delta=proposed['calls']-old['calls']))
    return history
def experiment(root,seed=2413,n=512,budget=8):
    root=Path(root);root.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect(root/'lab.sqlite')) as db:
        init(db);p=plan(seed,n,budget)
        history=optimize(seed,n,budget,3)
        id=execute(db,p)
        p,a=verify(db,id)
        # Cross-check a separate incumbent on an independent fixed test family
        test=generate(seed,'transfer',n)
        transfer=[score(test,k) for k in dict.fromkeys(['rule','0000',history[-1]['retained']])]
        return dict(id=id,source=source(),plan=p,answer=a,history=history,transfer=transfer)
def package(root,seed,n,budget,model_dir=None):
    from view import render
    data=experiment(root,seed,n,budget)
    if model_dir:
        d=Path(model_dir)
        data['model']=dict(pilot=evidence.replay(d/'pilot.jsonl'),blind=trial.check(d),freeze=trial.freeze(d/'pilot.jsonl'))
    folder=Path(root)/digest(data)[:16];folder.mkdir(exist_ok=True)
    for k,v in [('evidence.json',json.dumps(data,ensure_ascii=False,indent=1)),('report.html',render(data))]:
        f=folder/k
        if f.exists():
            if f.read_text(encoding='utf8')!=v:raise ValueError('existing artifact differs')
        else:
            with f.open('x',encoding='utf8') as out:out.write(v)
    return folder
def main():
    parser=argparse.ArgumentParser(description='CIMA 1.0 offline lab')
    parser.add_argument('action',choices=['run','freeze','verify'])
    parser.add_argument('--root',type=Path,default=HOME/'runs')
    parser.add_argument('--model-dir',type=Path)
    parser.add_argument('--seed',type=int,default=2413)
    parser.add_argument('--cases',type=int,default=512)
    parser.add_argument('--budget',type=int,default=8)
    a=parser.parse_args()
    if a.action=='run':
        folder=package(a.root,a.seed,a.cases,a.budget,a.model_dir)
        print(folder/'report.html')
        return
    if a.action=='verify':
        with closing(sqlite3.connect((a.root/'lab.sqlite').resolve().as_uri()+'?mode=ro',uri=True)) as db:
            ids=[row[0] for row in db.execute('SELECT id FROM plans')]
            if not ids:raise ValueError('empty')
            for id in ids:verify(db,id)
            print('verified',len(ids))
        if a.model_dir:print('model calls replayed',trial.check(a.model_dir)['actual_calls'])
    else:
        a.root.mkdir(exist_ok=True,parents=True)
        with closing(sqlite3.connect(a.root/'lab.sqlite')) as db:
            init(db);print(execute(db,plan(a.seed,a.cases,a.budget),True))
if __name__=='__main__':main()
