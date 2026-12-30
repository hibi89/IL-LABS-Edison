"""Export an offline question tree. Leaves are fitted by local answers, never by the scenario key."""
import argparse
from pathlib import Path
import lab,engine,consensus,apprentice as g,consensus_bench as study

def export(seed=901):
    pool=g.make(seed,160)
    teams=g.teams(pool,3)
    def build(left,yes,no,depth):
        if len(left)==1:return dict(n=1,team=next(iter(left.values())))
        if depth>=12:return dict(n=len(left),team=None)
        i=consensus.choose(pool,left,yes|no,seed+depth)
        bit=1<<i
        return dict(n=len(left),q=i,
                    passBranch=build(g.state(left,yes|bit,no),yes|bit,no,depth+1),
                    failBranch=build(g.state(left,yes,no|bit),yes,no|bit,depth+1))
    root=build(teams,0,0,2)
    for i in (1,0):
        root=dict(n=len(teams),q=len(pool)+i,passBranch=root,failBranch=dict(n=0,team=None))
    items=pool+list(consensus.unanimous())
    names=('any','retain','added','both','front','bothFront','back','remove','group','capacity','low','unseenId')
    demos={}
    for name in names:
        labels=[study.answer(name,row) for row in items]
        fit=consensus.train(pool,lambda x:study.answer(name,x),seed)
        node=root;count=0
        while 'q' in node:
            node=node['passBranch' if labels[node['q']] else 'failBranch']
            count+=1
        if fit['team']!=node['team'] or count!=fit['asked']:raise ValueError('branch mismatch')
        demos[name]=labels
    return dict(root=root,items=items,demos=demos,seed=seed)

def render(data):
    html=Path(__file__).with_name('teach.html').read_text(encoding='utf8')
    return html.replace('__DATA__',lab.encode(data).decode('utf8').replace('<',r'\u003c'))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('path',type=Path)
    args=cli.parse_args()
    d=export()
    lab.publish(args.path,render(d).encode('utf8'))
    print(d['root']['n'],engine.digest(d))
