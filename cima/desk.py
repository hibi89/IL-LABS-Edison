"""Offline decision desk. No external scripts, model calls or server."""
import argparse, json, webbrowser
from pathlib import Path
import arena, lab, engine, arena_data as pool, invent, race, contrast

def analyse(root):
    study=arena.run(root)
    study['extra']=invent.freeze(root)
    study['race']=race.run(root)
    study['contrast']=contrast.run(root)
    _,dev=arena.seal(root)
    for task,t in study['tasks'].items():
        # Exploratory replay never changes the frozen selection.
        rows=pool.collect(root,task,'test',False,engine.digest(study['plan']))
        records=arena.expand(*rows)
        if task=='help':
            groups={}
            for row in records:
                code=''.join(str(int(row['answers'][k])) for k in pool.ROLE['help'])
                groups.setdefault(code,[0,0])[int(row['gold'])]+=1
            study['signals']=groups
        t['scores']['invent']=invent.audit(task,study['extra']['teams'][task]['circuit'],records)
        for k in arena.SPACE[task]:
            if k not in t['scores']:
                t['scores'][k]=arena.score(task,k,records,True)
        t['sandbox']=[arena.score(task,k,dev[task]) for k in arena.SPACE[task]]
        for side,r in study['race'][task].items():
            original=t['scores'][r['key']]['trace']
            r['changed']=[x['id'] for x,y in zip(original,r['trace'],strict=True) if x['raw']!=y['raw']]
    return study

def render(study):
    page=Path(__file__).with_name('desk.html').read_text(encoding='utf8')
    return page.replace('__FINGERPRINT__',engine.digest(study)).replace('__STORE__',
        lab.encode(study).decode('utf8').replace('<',r'\u003c'))

def build(root,verify=False):
    study=analyse(root)
    page=render(study).encode('utf8')
    folder=root/'reports'/engine.digest([engine.digest(study),engine.digest(page.decode())])[:16]
    if not verify:folder.mkdir(parents=True,exist_ok=True)
    lab.publish(folder/'results.json',lab.encode(study),verify)
    lab.publish(folder/'index.html',page,verify)
    return folder/'index.html'

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('root',type=Path,nargs='?',default=Path(__file__).with_name('records12'))
    cli.add_argument('--verify',action='store_true')
    cli.add_argument('--open',action='store_true')
    args=cli.parse_args()
    dest=build(args.root,args.verify)
    print('OK',dest)
    if args.open:webbrowser.open(dest.resolve().as_uri())
