"""Post-hoc sensitivity across search seeds. Same finite data for every seed."""
from pathlib import Path
from collections import Counter
import sys,arena,engine

def sensitivity(root):
    plan,dev=arena.seal(root)
    output={}
    for task,rows in dev.items():
        picked=[]
        for i in range(50):
            picked.append([arena.evolve(task,rows,carry,9100+i,adapt)['champion']
                          for carry,adapt in [(True,True),(False,True),(True,False)]])
        data=arena.expand(*arena.pool.collect(root,task,'test',False,engine.digest(plan)))
        table={k:arena.score(task,k,data) for k in arena.SPACE[task]}
        def paired(pos):
            c=Counter()
            for keys in picked:
                a,b=[table[keys[j]] for j in (0,pos)]
                c['same']+=keys[0]==keys[pos]
                d=a['correct']-b['correct']
                c['win' if d>0 else 'loss' if d<0 else 'tie']+=1
                c['cheaper']+=a['tokens']<b['tokens']
                c['safer']+=arena.rank(task,a)[0]<arena.rank(task,b)[0]
            return dict(c)
        output[task]=dict(frequency=[dict(Counter(keys[j] for keys in picked)) for j in range(3)],
                          reset=paired(1),even=paired(2))
    return output

if __name__=='__main__':print(sensitivity(Path(sys.argv[1])))
