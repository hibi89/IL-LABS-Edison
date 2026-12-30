"""Time two implementations of identical exploratory search."""
import arena,invent,time,statistics,sys
from pathlib import Path

def benchmark(root):
    _,dev=arena.seal(root)
    for task,rows in dev.items():
        measurements=[[],[]];results=[]
        for i in range(4):
            for packed in (i%2,1-i%2):
                start=time.perf_counter()
                results.append(invent.optimize(task,rows,bool(packed)))
                measurements[packed].append(time.perf_counter()-start)
        if not all(r==results[0] for r in results):raise ValueError('ranking mismatch')
        old,new=[statistics.median(v) for v in measurements]
        print(task,results[0]['searched'],round(old,5),round(new,5),round(old/new,2))
if __name__=='__main__':benchmark(Path(sys.argv[1]))
